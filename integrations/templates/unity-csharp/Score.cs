// SPDX-License-Identifier: MIT-0
// Unity 6. Copy Score.cs into Assets. Set SCORE_API_KEY to your development key
// before opening the editor. Browser builds use Assets/Resources/score-key.txt
// and need a reachable HTTPS API. Put only the key in that file before building.
// Other builds use the file when SCORE_API_KEY is unset. Keep it out of Git.
// Players can read keys in builds. See the MonoBehaviour example at the end.

using System;
using System.Collections;
using System.Globalization;
using System.Text;
using System.Text.RegularExpressions;
using UnityEngine;
using UnityEngine.Networking;

public static class Score
{
    const string ApiBase = "@API_BASE@";

    [Serializable] public class Problem { public string code, message; }
    [Serializable] public class Entry { public int rank; public string name; public long value; }
    [Serializable] public class Badge { public string achievement, name, description; }

    [Serializable]
    public class Reply
    {
        [NonSerialized] public long status;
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

    // Look up 3–32 ASCII letters or digits without recording play. Names come back uppercase.
    // Check reply.ok in each callback. On HTTP 429, reply.retryAfter gives the
    // Retry-After delay in seconds. Let the player keep playing offline.
    public static IEnumerator Player(string name, Action<Reply> done) =>
        Send("/player?name=" + Uri.EscapeDataString(name), done);

    // Optional. The first accepted result also confirms the name.
    public static IEnumerator Confirm(string name, Action<Reply> done) =>
        Send("/player/confirm", done, new PlayerBody { name = name });

    // At 75% completion, use StartCoroutine(Score.Progress(name, 75, done)).
    // Only the highest whole percentage (0–100) counts toward the jam total.
    public static IEnumerator Progress(string name, int progress, Action<Reply> done) =>
        Send("/progress", done, new ProgressBody { name = name, progress = progress });

    // Use whole points or counts, milliseconds for time, centimetres for distance,
    // and hundredths for percentage or currency. Range ±9007199254740991.
    public static IEnumerator Highscore(string name, long value, Action<Reply> done) =>
        Send("/highscore", done, new HighscoreBody { name = name, value = value });

    // Define first_win in the dashboard before using StartCoroutine(Score.Unlock(name, "first_win", done)).
    public static IEnumerator Unlock(string name, string achievement, Action<Reply> done) =>
        Send("/achievement", done, new UnlockBody { name = name, achievement = achievement });

    public static IEnumerator Achievements(Action<Reply> done) => Send("/achievements", done);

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
        string key = null;
#if !UNITY_WEBGL || UNITY_EDITOR
        key = Environment.GetEnvironmentVariable("SCORE_API_KEY")?.Trim();
#endif
        if (string.IsNullOrEmpty(key))
            key = Resources.Load<TextAsset>("score-key")?.text.Trim();
        if (string.IsNullOrEmpty(key) || key.Contains("\n") || key.Contains("\r"))
        {
            done(Failure("invalid_key"));
            yield break;
        }

        for (int attempt = 0; attempt < 2; attempt++)
        {
            if (attempt > 0) yield return new WaitForSecondsRealtime(0.5f);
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
                yield return request.SendWebRequest();
                bool offline = request.result == UnityWebRequest.Result.ConnectionError ||
                               request.result == UnityWebRequest.Result.DataProcessingError;
                if (attempt == 0 && (offline || request.responseCode >= 500)) continue;
                done(offline ? Failure("network_error") : Decode(request, path));
                yield break;
            }
        }
    }
}

// Ask for a name and whether the player has played this game before.
// In a MonoBehaviour, call JoinGame(text, playedBefore, message => label.text = message).
// On Cancel, close the prompt. For a different name, call JoinGame again.
// Set share to true only when the player agrees to share the existing results.
//
// void JoinGame(string text, bool playedBefore, System.Action<string> show, bool share = false)
// {
//     StartCoroutine(Score.Player(text, player =>
//     {
//         if (!player.ok)
//         {
//             show(player.error.code == "invalid_input"
//                 ? "Use 3–32 ASCII letters or digits." : player.error.code);
//             return;
//         }
//         if (player.played_this_game && !playedBefore && !share)
//         {
//             show("Choose a different name or share the existing results.");
//             return;
//         }
//         StartCoroutine(Score.Confirm(player.name, reply =>
//             show(reply.ok ? "Playing as " + reply.name : reply.error.code)));
//     }));
// }
