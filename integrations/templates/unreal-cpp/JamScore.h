// SPDX-License-Identifier: MIT-0
// Unreal Engine 5.4+ · C++
//
// Header   Put JamScore.h beside your actor's .cpp and include "JamScore.h".
// Build.cs Add "HTTP" and "Json" to PrivateDependencyModuleNames.
// Editor   Set SCORE_API_KEY before opening the editor or use the key file.
// Desktop  Put the key alone in Content/Score/score.key. SCORE_API_KEY takes priority.
// Package  In Packaging → Additional Non-Asset Directories to Package, add Score.
// Web      Not supported by this client.
//
// Keep score.key out of Git. Anyone with a copy of the game can read the key.
#pragma once

#include "CoreMinimal.h"
#include "Containers/Ticker.h"
#include "Dom/JsonObject.h"
#include "GenericPlatform/GenericPlatformHttp.h"
#include "HAL/PlatformMisc.h"
#include "HttpModule.h"
#include "Interfaces/IHttpRequest.h"
#include "Interfaces/IHttpResponse.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"

/** Call on the game thread. Capture actors and widgets weakly in callbacks. */
struct FJamScore
{
    struct FEntry
    {
        int32 Rank = 0;
        FString Name;
        int64 Value = 0;
    };

    struct FBadge
    {
        FString Achievement, Name, Description;
    };

    /** Check IsOk() before reading the fields for this operation. */
    struct FResult
    {
        int32 Status = 0;
        FString ErrorCode;
        /** Retry-After delay in seconds on HTTP 429. */
        int32 RetryAfter = 0;
        bool IsOk() const { return Status == 200 && ErrorCode.IsEmpty(); }

        FString Name;
        bool bExistsInJam = false;
        bool bPlayedThisGame = false;
        bool bUpdated = false;
        // A missing score and a score of zero are different.
        bool bHasProgress = false;
        int32 Progress = 0;
        bool bHasHighscore = false;
        int64 Highscore = 0;

        bool bUnlocked = false;
        FString Achievement;
        TArray<FBadge> Achievements;
        FString Unit, Direction;
        int32 Total = 0;
        TArray<FEntry> Entries;
    };

    using FCallback = TFunction<void(const FResult&)>;

    /** Look up 3–32 ASCII letters or digits without recording a visit. Returns the uppercase name. */
    static void Player(const FString& Name, FCallback Done)
    {
        Send(TEXT("/player?name=") + FGenericPlatformHttp::UrlEncode(Name), MoveTemp(Done));
    }

    /** Count a visit now. The first accepted result also counts the player. */
    static void Confirm(const FString& Name, FCallback Done)
    {
        Send(TEXT("/player/confirm"), MoveTemp(Done), Body(Name));
    }

    /** Save the highest whole percentage (0–100) for the jam total. */
    static void Progress(const FString& Name, int32 Percent, FCallback Done)
    {
        Send(TEXT("/progress"), MoveTemp(Done), Body(Name, TEXT("progress"), Percent));
    }

    /**
     * Submit a personal best (±9007199254740991). Use whole points or counts,
     * milliseconds for time, centimetres for distance and hundredths for percentage or currency.
     */
    static void Highscore(const FString& Name, int64 Value, FCallback Done)
    {
        Send(TEXT("/highscore"), MoveTemp(Done), Body(Name, TEXT("value"), Value));
    }

    /** Award an achievement once per player. Use its dashboard ID, e.g. "first_win". */
    static void Unlock(const FString& Name, const FString& Achievement, FCallback Done)
    {
        Send(TEXT("/achievement"), MoveTemp(Done), Body(Name, TEXT("achievement"), Achievement));
    }

    /** List this game's achievement IDs, names and descriptions. */
    static void Achievements(FCallback Done)
    {
        Send(TEXT("/achievements"), MoveTemp(Done));
    }

    /** Read 1–100 ranked personal bests, skipping Offset entries. */
    static void Leaderboard(FCallback Done, int32 Limit = 25, int32 Offset = 0)
    {
        Send(FString::Printf(TEXT("/leaderboard?limit=%d&offset=%d"), Limit, Offset), MoveTemp(Done));
    }

private:
    // Write integer tokens directly so large personal bests never use decimal or exponent notation.
    template <typename T = int32>
    static FString Body(const FString& Name, const TCHAR* Field = nullptr, const T& Value = T{})
    {
        FString Json;
        const auto Writer = TJsonWriterFactory<>::Create(&Json);
        Writer->WriteObjectStart();
        Writer->WriteValue(TEXT("name"), Name);
        if (Field)
        {
            Writer->WriteValue(Field, Value);
        }
        Writer->WriteObjectEnd();
        Writer->Close();
        return Json;
    }

    static void Send(const FString& Path, FCallback Done, const FString& Json = FString())
    {
        FString Key = FPlatformMisc::GetEnvironmentVariable(TEXT("SCORE_API_KEY")).TrimStartAndEnd();
        if (Key.IsEmpty())
        {
            FFileHelper::LoadFileToString(Key, *(FPaths::ProjectContentDir() / TEXT("Score/score.key")));
            Key.TrimStartAndEndInline();
        }
        if (Key.IsEmpty() || Key.Contains(TEXT("\r")) || Key.Contains(TEXT("\n")))
        {
            FResult Error;
            Error.ErrorCode = TEXT("invalid_key");
            Done(Error);
            return;
        }
        Request(Path, Json, Key, MoveTemp(Done), true);
    }

    static void Request(const FString& Path, const FString& Json, const FString& Key,
                        FCallback Done, bool bCanRetry)
    {
        const auto Http = FHttpModule::Get().CreateRequest();
        Http->SetURL(TEXT("@API_BASE@") + Path);
        Http->SetTimeout(5.0f);
        Http->SetVerb(Json.IsEmpty() ? TEXT("GET") : TEXT("POST"));
        Http->SetHeader(TEXT("X-API-Key"), Key);
        if (!Json.IsEmpty())
        {
            Http->SetHeader(TEXT("Content-Type"), TEXT("application/json"));
            Http->SetContentAsString(Json);
        }

        Http->OnProcessRequestComplete().BindLambda(
            [Path, Json, Key, Done = MoveTemp(Done), bCanRetry]
            (FHttpRequestPtr, FHttpResponsePtr Response, bool bConnected)
            {
                const bool bOffline = !bConnected || !Response.IsValid() || Response->GetResponseCode() <= 0;
                if (bCanRetry && (bOffline || Response->GetResponseCode() >= 500))
                {
                    // The core ticker keeps running while the game's pause menu is open.
                    FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda(
                        [Path, Json, Key, Done](float)
                        {
                            Request(Path, Json, Key, Done, false);
                            return false;
                        }), 0.5f);
                    return;
                }
                FResult Result;
                if (bOffline)
                {
                    Result.ErrorCode = TEXT("network_error");
                }
                else
                {
                    Decode(Path, *Response, Result);
                }
                Done(Result);
            });
        // Unreal also fires the completion delegate on a failed start.
        Http->ProcessRequest();
    }

    static void Decode(const FString& Path, const IHttpResponse& Response, FResult& Result)
    {
        Result.Status = Response.GetResponseCode();
        Result.ErrorCode = TEXT("invalid_response");
        if (Result.Status == 429)
        {
            Result.RetryAfter = FCString::Atoi(*Response.GetHeader(TEXT("Retry-After")));
        }

        TSharedPtr<FJsonObject> Data;
        const auto Reader = TJsonReaderFactory<>::Create(Response.GetContentAsString());
        if (!FJsonSerializer::Deserialize(Reader, Data) || !Data.IsValid())
        {
            return;
        }
        if (Result.Status != 200)
        {
            const TSharedPtr<FJsonObject>* Error = nullptr;
            if (Data->TryGetObjectField(TEXT("error"), Error))
            {
                (*Error)->TryGetStringField(TEXT("code"), Result.ErrorCode);
            }
            return;
        }
        if (ReadResult(Path, *Data, Result))
        {
            Result.ErrorCode.Empty();
        }
    }

    static bool ReadResult(const FString& Path, const FJsonObject& Data, FResult& Result)
    {
        if (Path.StartsWith(TEXT("/player")))
        {
            Result.bHasProgress = Data.TryGetNumberField(TEXT("progress"), Result.Progress);
            Result.bHasHighscore = Data.TryGetNumberField(TEXT("highscore"), Result.Highscore);
            return Data.TryGetStringField(TEXT("name"), Result.Name) && !Result.Name.IsEmpty()
                && Data.HasTypedField<EJson::Boolean>(TEXT("exists_in_jam"))
                && Data.TryGetBoolField(TEXT("exists_in_jam"), Result.bExistsInJam)
                && Data.HasTypedField<EJson::Boolean>(TEXT("played_this_game"))
                && Data.TryGetBoolField(TEXT("played_this_game"), Result.bPlayedThisGame)
                && (Result.bHasProgress || Data.HasTypedField<EJson::Null>(TEXT("progress")))
                && (Result.bHasHighscore || Data.HasTypedField<EJson::Null>(TEXT("highscore")));
        }
        if (Path == TEXT("/achievements") || Path.StartsWith(TEXT("/leaderboard?")))
        {
            return ReadList(Path == TEXT("/achievements"), Data, Result);
        }
        if (!Data.TryGetBoolField(TEXT("updated"), Result.bUpdated))
        {
            return false;
        }
        if (Path == TEXT("/progress"))
        {
            Result.bHasProgress = Data.TryGetNumberField(TEXT("progress"), Result.Progress);
            return Result.bHasProgress;
        }
        if (Path == TEXT("/highscore"))
        {
            Result.bHasHighscore = Data.TryGetNumberField(TEXT("highscore"), Result.Highscore);
            return Result.bHasHighscore;
        }
        return Data.TryGetStringField(TEXT("achievement"), Result.Achievement)
            && Data.TryGetBoolField(TEXT("unlocked"), Result.bUnlocked);
    }

    static bool ReadList(bool bBadges, const FJsonObject& Data, FResult& Result)
    {
        const TArray<TSharedPtr<FJsonValue>>* Items = nullptr;
        if (!Data.TryGetArrayField(bBadges ? TEXT("achievements") : TEXT("entries"), Items))
        {
            return false;
        }
        if (!bBadges && !(Data.TryGetStringField(TEXT("unit"), Result.Unit)
            && Data.TryGetStringField(TEXT("direction"), Result.Direction)
            && Data.TryGetNumberField(TEXT("total"), Result.Total)))
        {
            return false;
        }

        for (const auto& Item : *Items)
        {
            const TSharedPtr<FJsonObject>* Object = nullptr;
            if (!Item.IsValid() || !Item->TryGetObject(Object))
            {
                return false;
            }
            const auto& Row = *Object;
            if (bBadges)
            {
                FBadge Badge;
                if (!Row->TryGetStringField(TEXT("achievement"), Badge.Achievement)
                    || !Row->TryGetStringField(TEXT("name"), Badge.Name)
                    || !Row->TryGetStringField(TEXT("description"), Badge.Description))
                {
                    return false;
                }
                Result.Achievements.Add(MoveTemp(Badge));
            }
            else
            {
                FEntry Entry;
                if (!Row->TryGetNumberField(TEXT("rank"), Entry.Rank)
                    || !Row->TryGetStringField(TEXT("name"), Entry.Name)
                    || !Row->TryGetNumberField(TEXT("value"), Entry.Value))
                {
                    return false;
                }
                Result.Entries.Add(MoveTemp(Entry));
            }
        }
        return true;
    }
};

// Optional name prompt. Call JoinGame on submit and again for a different name.
// Set bShare only with the player's consent. Cancel closes the prompt without submitting.
// Keep Show valid until both callbacks finish. Use a weak pointer for a widget.

/*
void JoinGame(const FString& Text, bool bPlayedBefore, TFunction<void(FString)> Show, bool bShare = false)
{
    FJamScore::Player(Text, [bPlayedBefore, bShare, Show](const FJamScore::FResult& Player)
    {
        if (!Player.IsOk())
        {
            Show(Player.ErrorCode == TEXT("invalid_input")
                ? TEXT("Use 3–32 ASCII letters or digits.") : Player.ErrorCode);
            return;
        }
        if (Player.bPlayedThisGame && !bPlayedBefore && !bShare)
        {
            Show(TEXT("Choose a different name or share the existing results."));
            return;
        }
        FJamScore::Confirm(Player.Name, [Show](const FJamScore::FResult& Result)
        {
            Show(Result.IsOk() ? TEXT("Playing as ") + Result.Name : Result.ErrorCode);
        });
    });
}
*/
