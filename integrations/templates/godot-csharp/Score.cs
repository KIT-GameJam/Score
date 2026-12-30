// SPDX-License-Identifier: MIT-0
// Godot 4 · C# (.NET)
//
// Project   Copy Score.cs into your Godot project.
// Editor    Set SCORE_API_KEY before opening Godot.
// Export    Put the key alone in res://score.key. Include score.key
//           in the non-resource export filter.
// Web       Not supported in Godot 4 with C#.
//
// Use a development key for tests. Keep score.key out of Git and assume
// anyone with an exported build can read the key.

#nullable enable
using System;
using System.Linq;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;

/// <summary>Await each request for its JSON response. Catch <see cref="Failure"/> on error.</summary>
/// <remarks>Requests retry once on network or server errors.</remarks>
public static class Score
{
    private const string ApiBase = "@API_BASE@";
    private static readonly HttpClient Client = new HttpClient(new HttpClientHandler
    {
        AllowAutoRedirect = false,
        UseCookies = false
    }) { Timeout = TimeSpan.FromSeconds(5) };

    /// <summary>A failed Score request. Use <see cref="Code"/> to handle the error.</summary>
    public sealed class Failure : Exception
    {
        public readonly string Code;
        public readonly int Status;

        /// <summary>Retry-After delay in seconds on HTTP 429.</summary>
        public readonly int RetryAfter;

        internal Failure(string code, int status = 0, int retryAfter = 0) : base(code)
        {
            Code = code;
            Status = status;
            RetryAfter = retryAfter;
        }
    }

    /// <summary>Looks up a name without recording play. Use 3–32 ASCII letters or digits.</summary>
    /// <returns>The uppercase name, <c>played_this_game</c> and current scores.</returns>
    public static Task<JsonElement> Player(string name) =>
        Send("/player?name=" + Uri.EscapeDataString(name));

    /// <summary>Records a visit. The first accepted result also confirms the name.</summary>
    public static Task<JsonElement> Confirm(string name) =>
        Send("/player/confirm", new { name });

    /// <summary>Saves the highest whole percentage (0–100) for the jam total.</summary>
    /// <example>At 75% completion, call <c>await Score.Progress(name, 75)</c>.</example>
    public static Task<JsonElement> Progress(string name, int progress) =>
        Send("/progress", new { name, progress });

    /// <summary>Submits an integer (±9007199254740991) and returns the personal best.</summary>
    /// <remarks>Use whole points or counts, milliseconds for time, centimetres for distance,
    /// and hundredths for percentage or currency.</remarks>
    public static Task<JsonElement> Highscore(string name, long value) =>
        Send("/highscore", new { name, value });

    /// <summary>Unlocks an achievement once per player. Define the ID in the dashboard first.</summary>
    /// <example><c>await Score.Unlock(name, "first_win")</c></example>
    public static Task<JsonElement> Unlock(string name, string achievement) =>
        Send("/achievement", new { name, achievement });

    /// <summary>Lists this game's achievement IDs, names and descriptions.</summary>
    public static Task<JsonElement> Achievements() => Send("/achievements");

    /// <summary>Gets ranked personal bests. Skip offset entries and request 1–100 per page.</summary>
    public static Task<JsonElement> Leaderboard(int limit = 25, int offset = 0) =>
        Send(FormattableString.Invariant($"/leaderboard?limit={limit}&offset={offset}"));

    private static async Task<JsonElement> Send(string path, object? data = null)
    {
        string key = Environment.GetEnvironmentVariable("SCORE_API_KEY")?.Trim() ?? "";
        if (key.Length == 0 && Godot.FileAccess.FileExists("res://score.key"))
            key = Godot.FileAccess.GetFileAsString("res://score.key").Trim();
        if (key.Length == 0 || key.Any(c => c < '!' || c > '~'))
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

// Optional name prompt for a menu script
//
// On submit, show the result of await JoinGame(text, playedBefore).
// Call again for a different name. Set share only with the player's consent.
// Cancel closes the prompt without submitting.

/*
async System.Threading.Tasks.Task<string> JoinGame(
    string text, bool playedBefore, bool share = false)
{
    try
    {
        var player = await Score.Player(text);
        if (!playedBefore && !share && player.GetProperty("played_this_game").GetBoolean())
            return "Choose a different name or share the existing results.";

        var name = player.GetProperty("name").GetString()!;
        await Score.Confirm(name);
        return "Playing as " + name;
    }
    catch (Score.Failure error)
    {
        return error.Code == "invalid_input" ? "Use 3–32 ASCII letters or digits." : error.Code;
    }
}
*/
