// SPDX-License-Identifier: MIT-0
// Unity 6 · C#
//
// Script   Assets/Score.cs
// Editor   Set SCORE_API_KEY before opening Unity.
// Builds   Put the key alone in Assets/Resources/score-key.txt.
//          SCORE_API_KEY takes priority outside the browser.
// Web      Requires the key file and a reachable HTTPS API.
//
// Use a development key for tests. Keep score-key.txt out of Git and assume
// anyone with a build can read the key.

using System;
using System.Collections;
using System.Globalization;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading.Tasks;
using UnityEngine;
using UnityEngine.Networking;

/// <summary>Run a request with <c>StartCoroutine</c> to receive a <see cref="Reply"/>.</summary>
/// <remarks>Requests retry once on network or server errors. Callbacks can outlive
/// the calling object. Check that any scene objects still exist before using them.</remarks>
public static class Score
{
    const string ApiBase = "@API_BASE@";

    [Serializable] public class Problem { public string code, message; }
    [Serializable] public class Entry { public int rank; public string name; public long value; }
    [Serializable] public class Badge { public string achievement, name, description; }

    /// <summary>Check <c>ok</c> before reading results. On failure, use <c>error.code</c>.</summary>
    [Serializable]
    public class Reply
    {
        [NonSerialized] public long status;

        /// <summary>Retry-After delay in seconds on HTTP 429.</summary>
        [NonSerialized] public int retryAfter;

        public bool ok => status == 200;
        public Problem error;
        public string name, achievement, unit, direction;
        public bool exists_in_jam, played_this_game, updated, unlocked;
        [NonSerialized] public long? highscore, progress;
        public int total;
        public Entry[] entries;
        public Badge[] achievements;
    }

    // Send only the fields accepted by each route.
    [Serializable] class PlayerBody { public string name; }
    [Serializable] class ProgressBody : PlayerBody { public int progress; }
    [Serializable] class HighscoreBody : PlayerBody { public long value; }
    [Serializable] class UnlockBody : PlayerBody { public string achievement; }

    /// <summary>Looks up a name without recording play. Use 3–32 ASCII letters or digits.</summary>
    /// <remarks>Check the uppercase name, <c>played_this_game</c> and scores in the reply.</remarks>
    public static IEnumerator Player(string name, Action<Reply> done) =>
        Send("/player?name=" + Uri.EscapeDataString(name), done);

    /// <summary>Records a visit. The first accepted result also confirms the name.</summary>
    public static IEnumerator Confirm(string name, Action<Reply> done) =>
        Send("/player/confirm", done, new PlayerBody { name = name });

    /// <summary>Saves the highest whole percentage (0–100) for the jam total.</summary>
    /// <example><c>StartCoroutine(Score.Progress(name, 75, done))</c></example>
    public static IEnumerator Progress(string name, int progress, Action<Reply> done) =>
        Send("/progress", done, new ProgressBody { name = name, progress = progress });

    /// <summary>Submits an integer (±9007199254740991) and returns the personal best.</summary>
    /// <remarks>Use whole points or counts, milliseconds for time, centimetres for distance,
    /// and hundredths for percentage or currency.</remarks>
    public static IEnumerator Highscore(string name, long value, Action<Reply> done) =>
        Send("/highscore", done, new HighscoreBody { name = name, value = value });

    /// <summary>Unlocks an achievement once per player. Define the ID in the dashboard first.</summary>
    /// <example><c>StartCoroutine(Score.Unlock(name, "first_win", done))</c></example>
    public static IEnumerator Unlock(string name, string achievement, Action<Reply> done) =>
        Send("/achievement", done, new UnlockBody { name = name, achievement = achievement });

    /// <summary>Lists this game's achievement IDs, names and descriptions.</summary>
    public static IEnumerator Achievements(Action<Reply> done) => Send("/achievements", done);

    /// <summary>Gets ranked personal bests. Skip offset entries and request 1–100 per page.</summary>
    public static IEnumerator Leaderboard(Action<Reply> done, int limit = 25, int offset = 0) =>
        Send(FormattableString.Invariant($"/leaderboard?limit={limit}&offset={offset}"), done);

    static Reply Failure(string code, long status = 0) =>
        new Reply { status = status, error = new Problem { code = code } };

    // JsonUtility cannot represent nullable numbers. These two fields occur
    // only in flat result objects. Keep a missing score distinct from zero.
    static long? OptionalNumber(string json, string field)
    {
        var match = Regex.Match(json, "\"" + field + "\"\\s*:\\s*(-?[0-9]+)");
        if (long.TryParse(match.Groups[1].Value, NumberStyles.Integer, CultureInfo.InvariantCulture, out long value))
            return value;
        return null;
    }

    static Reply Decode(UnityWebRequest request, string path)
    {
        string json = request.downloadHandler.text;
        long status = request.responseCode;
        Reply result;
        try { result = JsonUtility.FromJson<Reply>(json); }
        catch (ArgumentException) { result = null; }
        if (result == null || (status != 200 && string.IsNullOrEmpty(result.error?.code)))
            return Failure("invalid_response", status == 200 ? 0 : status);
        result.status = status;
        if (status == 200 && path.StartsWith("/player", StringComparison.Ordinal) &&
            (string.IsNullOrEmpty(result.name) || !Regex.IsMatch(json, "\"played_this_game\"\\s*:\\s*(true|false)")))
            return Failure("invalid_response");
        if (status == 200 && !path.StartsWith("/leaderboard", StringComparison.Ordinal) && path != "/achievements")
        {
            result.highscore = OptionalNumber(json, "highscore");
            result.progress = OptionalNumber(json, "progress");
        }
        if (status == 429) int.TryParse(request.GetResponseHeader("Retry-After"), out result.retryAfter);
        return result;
    }

    static IEnumerator Send(string path, Action<Reply> done, object data = null)
    {
        // Destroying the caller stops its coroutine, but the request still calls done.
        var pending = SendAsync(path, done, data);
        while (!pending.IsCompleted) yield return null;
        pending.GetAwaiter().GetResult();
    }

    static async Task SendAsync(string path, Action<Reply> done, object data)
    {
        string key = null;
#if !UNITY_WEBGL || UNITY_EDITOR
        key = Environment.GetEnvironmentVariable("SCORE_API_KEY")?.Trim();
#endif
        if (string.IsNullOrEmpty(key))
            key = Resources.Load<TextAsset>("score-key")?.text.Trim();
        if (string.IsNullOrEmpty(key) || !Regex.IsMatch(key, @"\A[!-~]+\z"))
        {
            done(Failure("invalid_key"));
            return;
        }

        for (int attempt = 0; attempt < 2; attempt++)
        {
            if (attempt > 0)
            {
                double retryAt = Time.realtimeSinceStartupAsDouble + 0.5;
                while (Time.realtimeSinceStartupAsDouble < retryAt) await Awaitable.NextFrameAsync();
            }
            using (var request = new UnityWebRequest(ApiBase + path, data == null ? "GET" : "POST"))
            {
                request.downloadHandler = new DownloadHandlerBuffer();
                request.timeout = 5;
                request.redirectLimit = 0;
                request.SetRequestHeader("X-API-Key", key);
                if (data != null)
                {
                    request.uploadHandler = new UploadHandlerRaw(Encoding.UTF8.GetBytes(JsonUtility.ToJson(data)));
                    request.SetRequestHeader("Content-Type", "application/json");
                }
                await Awaitable.FromAsyncOperation(request.SendWebRequest());
                bool offline = request.result == UnityWebRequest.Result.ConnectionError ||
                               request.result == UnityWebRequest.Result.DataProcessingError;
                if (attempt == 0 && (offline || request.responseCode >= 500)) continue;
                done(offline ? Failure("network_error") : Decode(request, path));
                return;
            }
        }
    }
}

// Optional name prompt for a MonoBehaviour
//
// On submit, call JoinGame(text, playedBefore, message => label.text = message).
// Call again for a different name. Set share only with the player's consent.
// Cancel closes the prompt without submitting.

/*
void JoinGame(string text, bool playedBefore, System.Action<string> show, bool share = false)
{
    StartCoroutine(Score.Player(text, player =>
    {
        if (!this) return; // The menu might be gone.
        if (!player.ok)
        {
            show(player.error.code == "invalid_input"
                ? "Use 3–32 ASCII letters or digits." : player.error.code);
            return;
        }
        if (player.played_this_game && !playedBefore && !share)
        {
            show("Choose a different name or share the existing results.");
            return;
        }

        StartCoroutine(Score.Confirm(player.name, reply =>
        {
            if (this) show(reply.ok ? "Playing as " + reply.name : reply.error.code);
        }));
    }));
}
*/
