// Only the declarations needed to syntax-check JamScore.h. No Unreal SDK needed.
#pragma once
#include <functional>
#include <utility>

using int32 = int;
using int64 = long long;
using TCHAR = char;
#define TEXT(s) s
#define MoveTemp std::move
template<class T> using TFunction = std::function<T>;

struct FString {
    FString();
    FString(const TCHAR*);
    const TCHAR* operator*() const;
    bool IsEmpty() const;
    void Empty();
    bool Contains(const TCHAR*) const;
    bool StartsWith(const TCHAR*) const;
    FString TrimStartAndEnd() const;
    void TrimStartAndEndInline();
    static FString Printf(const TCHAR*, ...);
};
FString operator+(const TCHAR*, const FString&);
FString operator/(const FString&, const TCHAR*);
bool operator==(const FString&, const TCHAR*);

template<class T> struct TSharedPtr {
    bool IsValid() const;
    T* operator->() const;
    T& operator*() const;
};
template<class T> struct TArray {
    const T* begin() const;
    const T* end() const;
    void Add(T);
};

namespace FCString { int32 Atoi(const TCHAR*); }
namespace FGenericPlatformHttp { FString UrlEncode(const FString&); }
namespace FPlatformMisc { FString GetEnvironmentVariable(const TCHAR*); }
namespace FPaths { FString ProjectContentDir(); }
namespace FFileHelper { bool LoadFileToString(FString&, const TCHAR*); }

struct IHttpResponse {
    int32 GetResponseCode() const;
    FString GetContentAsString() const;
    FString GetHeader(const TCHAR*) const;
};
using FHttpResponsePtr = TSharedPtr<IHttpResponse>;
using FHttpRequestPtr = TSharedPtr<struct IHttpRequest>;
struct Completion {
    void BindLambda(TFunction<void(FHttpRequestPtr, FHttpResponsePtr, bool)>);
};
struct IHttpRequest {
    void SetURL(const FString&);
    void SetTimeout(float);
    void SetVerb(const FString&);
    void SetHeader(const FString&, const FString&);
    void SetContentAsString(const FString&);
    Completion& OnProcessRequestComplete();
    bool ProcessRequest();
};
struct FHttpModule {
    static FHttpModule& Get();
    FHttpRequestPtr CreateRequest();
};
struct FTickerDelegate {
    static FTickerDelegate CreateLambda(TFunction<bool(float)>);
};
struct FTSTicker {
    static FTSTicker& GetCoreTicker();
    void AddTicker(FTickerDelegate, float);
};

struct Writer {
    void WriteObjectStart();
    template<class T> void WriteValue(const TCHAR*, const T&);
    void WriteObjectEnd();
    bool Close();
};
template<class = void> struct TJsonWriterFactory {
    static TSharedPtr<Writer> Create(FString*);
};
enum class EJson { Boolean, Null };
struct FJsonValue {
    bool TryGetObject(const TSharedPtr<struct FJsonObject>*&) const;
};
struct FJsonObject {
    template<EJson> bool HasTypedField(const TCHAR*) const;
    template<class T> bool TryGetNumberField(const TCHAR*, T&) const;
    bool TryGetBoolField(const TCHAR*, bool&) const;
    bool TryGetStringField(const TCHAR*, FString&) const;
    bool TryGetObjectField(const TCHAR*, const TSharedPtr<FJsonObject>*&) const;
    bool TryGetArrayField(const TCHAR*, const TArray<TSharedPtr<FJsonValue>>*&) const;
};
template<class = void> struct TJsonReaderFactory {
    static TSharedPtr<struct Reader> Create(const FString&);
};
namespace FJsonSerializer {
    bool Deserialize(TSharedPtr<Reader>, TSharedPtr<FJsonObject>&);
}
