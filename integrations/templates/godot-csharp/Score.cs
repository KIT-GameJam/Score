// SPDX-License-Identifier: MIT-0
// Godot 4 .NET native builds. Copy Score.cs into the project. Set SCORE_API_KEY
// in the environment or put the key alone in res://score.key. Ignore that file
// in Git and include score.key in the export's non-resource filters if needed.
//
// try
// {
//     var player = await Score.Player("Alex");
//     var name = player.GetProperty("name").GetString()!;
//     // After the player accepts the name, choose any or all of these.
//     await Score.Confirm(name);
//     await Score.Progress(name, 75);
//     await Score.Highscore(name, 83456);
//     await Score.Unlock(name, "first_win");
// }
// catch (Score.Failure error) { Godot.GD.Print(error.Code); }
//
// @GUIDE@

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

    public static Task<JsonElement> Player(string name) =>
        Send("/player?name=" + Uri.EscapeDataString(name));

    public static Task<JsonElement> Confirm(string name) =>
        Send("/player/confirm", new { name });

    public static Task<JsonElement> Progress(string name, int progress) =>
        Send("/progress", new { name, progress });

    public static Task<JsonElement> Highscore(string name, long value) =>
        Send("/highscore", new { name, value });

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
