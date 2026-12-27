// SPDX-License-Identifier: MIT-0
// Unity 6, including Web. Copy into Assets and put the key alone in
// Assets/Resources/score-key.txt. Ignore that file in Git. For native builds
// and the editor, the SCORE_API_KEY environment variable takes precedence.
//
// In a MonoBehaviour, run these as coroutines. Check result.ok before reading.
// StartCoroutine(Score.Player("Alex", result => {
//     if (!result.ok) { Debug.Log(result.error.code); return; }
//     // After the player accepts the name, choose any or all of these.
//     StartCoroutine(Score.Confirm(result.name, OnResult));
//     StartCoroutine(Score.Progress(result.name, 75, OnResult));
//     StartCoroutine(Score.Highscore(result.name, 83456, OnResult));
//     StartCoroutine(Score.Unlock(result.name, "first_win", OnResult));
// }));
// void OnResult(Score.Reply result) { if (!result.ok) Debug.Log(result.error.code); }
//
// @GUIDE@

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

    public static IEnumerator Player(string name, Action<Reply> done) =>
        Send("/player?name=" + Uri.EscapeDataString(name), done);

    public static IEnumerator Confirm(string name, Action<Reply> done) =>
        Send("/player/confirm", done, new PlayerBody { name = name });

    public static IEnumerator Progress(string name, int progress, Action<Reply> done) =>
        Send("/progress", done, new ProgressBody { name = name, progress = progress });

    public static IEnumerator Highscore(string name, long value, Action<Reply> done) =>
        Send("/highscore", done, new HighscoreBody { name = name, value = value });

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
