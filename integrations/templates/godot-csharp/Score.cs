// SPDX-License-Identifier: MIT-0
// Godot 4 .NET. Copy Score.cs into your project. This client cannot run in a browser.
// Set SCORE_API_KEY to your development key before opening the editor.
// For exports, put the key alone in res://score.key and add score.key to
// the non-resource export filter. Keep it out of Git. Players can read exported keys.
// See the name screen example at the end of this file.

#nullable enable
using System;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;

public static class Score
{
    private const string ApiBase = "@API_BASE@";
    private static readonly HttpClient Client = new HttpClient(new HttpClientHandler
    {
        AllowAutoRedirect = false,
        UseCookies = false
    }) { Timeout = TimeSpan.FromSeconds(5) };

    public sealed class Failure : Exception
    {
        public readonly string Code;
        public readonly int Status;
        public readonly int RetryAfter;

        internal Failure(string code, int status = 0, int retryAfter = 0) : base(code)
        {
            Code = code;
            Status = status;
            RetryAfter = retryAfter;
        }
    }

    // Look up 3–32 ASCII letters or digits without recording play. Names come back uppercase.
    // Catch Score.Failure on each call. On HTTP 429, error.RetryAfter gives the
    // Retry-After delay in seconds. Let the player keep playing offline.
    public static Task<JsonElement> Player(string name) =>
        Send("/player?name=" + Uri.EscapeDataString(name));

    // Optional. The first accepted result also confirms the name.
    public static Task<JsonElement> Confirm(string name) =>
        Send("/player/confirm", new { name });

    // At 75% completion, use await Score.Progress(name, 75). Only the highest
    // whole percentage (0–100) counts toward the jam total.
    public static Task<JsonElement> Progress(string name, int progress) =>
        Send("/progress", new { name, progress });

    // Use whole points or counts, milliseconds for time, centimetres for distance,
    // and hundredths for percentage or currency. Range ±9007199254740991.
    public static Task<JsonElement> Highscore(string name, long value) =>
        Send("/highscore", new { name, value });

    // Define first_win in the dashboard before calling await Score.Unlock(name, "first_win").
    public static Task<JsonElement> Unlock(string name, string achievement) =>
        Send("/achievement", new { name, achievement });

    public static Task<JsonElement> Achievements() => Send("/achievements");

    public static Task<JsonElement> Leaderboard(int limit = 25, int offset = 0) =>
        Send(FormattableString.Invariant($"/leaderboard?limit={limit}&offset={offset}"));

    private static async Task<JsonElement> Send(string path, object? data = null)
    {
        string key = Environment.GetEnvironmentVariable("SCORE_API_KEY")?.Trim() ?? "";
        if (key.Length == 0 && Godot.FileAccess.FileExists("res://score.key"))
            key = Godot.FileAccess.GetFileAsString("res://score.key").Trim();
        if (key.Length == 0 || key.Contains('\n') || key.Contains('\r'))
            throw new Failure("invalid_key");

        for (int attempt = 0; attempt < 2; attempt++)
        {
            if (attempt > 0) await Task.Delay(500);
            using var request = new HttpRequestMessage(
                data == null ? HttpMethod.Get : HttpMethod.Post, ApiBase + path);
            request.Headers.Add("X-API-Key", key);
            if (data != null)
                request.Content = new StringContent(JsonSerializer.Serialize(data), Encoding.UTF8, "application/json");
            try
            {
                using var response = await Client.SendAsync(request);
                int status = (int)response.StatusCode;
                if (status >= 500 && attempt == 0) continue;
                int wait = (int)(response.Headers.RetryAfter?.Delta?.TotalSeconds ?? 0);
                try
                {
                    using var document = JsonDocument.Parse(await response.Content.ReadAsStringAsync());
                    var result = document.RootElement;
                    if (result.ValueKind == JsonValueKind.Object)
                    {
                        if (status == 200 && (!path.StartsWith("/player", StringComparison.Ordinal) ||
                            (result.TryGetProperty("name", out var name) && name.ValueKind == JsonValueKind.String &&
                             result.TryGetProperty("played_this_game", out var played) &&
                             played.ValueKind is JsonValueKind.True or JsonValueKind.False)))
                            return result.Clone();
                        if (result.TryGetProperty("error", out var error) && error.ValueKind == JsonValueKind.Object &&
                            error.TryGetProperty("code", out var code) && code.ValueKind == JsonValueKind.String)
                            throw new Failure(code.GetString()!, status, wait);
                    }
                }
                catch (JsonException) { }
                throw new Failure("invalid_response", status, wait);
            }
            catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException)
            {
                // Retry a transient network failure once.
            }
        }
        throw new Failure("network_error");
    }
}

// Ask for a name and whether the player has played this game before.
// Show the text returned by await JoinGame(text, playedBefore).
// On Cancel, close the prompt. For a different name, call JoinGame again.
// Set share to true only when the player agrees to share the existing results.
//
// async System.Threading.Tasks.Task<string> JoinGame(string text, bool playedBefore, bool share = false)
// {
//     try
//     {
//         var player = await Score.Player(text);
//         if (!playedBefore && !share && player.GetProperty("played_this_game").GetBoolean())
//             return "Choose a different name or share the existing results.";
//         var name = player.GetProperty("name").GetString()!;
//         await Score.Confirm(name);
//         return "Playing as " + name;
//     }
//     catch (Score.Failure error)
//     {
//         return error.Code == "invalid_input" ? "Use 3–32 ASCII letters or digits." : error.Code;
//     }
// }
