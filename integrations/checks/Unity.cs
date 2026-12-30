using System;
using System.Text.Json;
using System.Threading.Tasks;
using UnityEngine.Networking;

// Keep an in-flight request alive independently of the caller's IEnumerator.
// Each Complete() resumes Score.cs on the test thread, as on Unity's main thread.
class Check
{
#if UNITY_WEBGL
    internal const string Mode = "WebGL";
#elif UNITY_EDITOR
    internal const string Mode = "Editor";
#else
#error Select the Unity editor or WebGL build
#endif

    static void Main()
    {
        Environment.SetEnvironmentVariable("SCORE_API_KEY", "editor-key");
        int calls = 0;
        Score.Reply reply = null;
        var caller = Score.Progress("Alex", 75, result => { calls++; reply = result; });
        if (!caller.MoveNext()) throw new Exception("Request did not start");
        ((IDisposable)caller).Dispose(); // No further frames from this game object.

        UnityWebRequest.Pending.Complete(503, "{}");
        if (calls != 0 || UnityEngine.Time.realtimeSinceStartupAsDouble != 0.5)
            throw new Exception("Expected a delayed retry");
        UnityWebRequest.Pending.Complete(200, "{\"updated\":true,\"progress\":75}");
        if (calls != 1 || !reply.ok || reply.progress != 75)
            throw new Exception("Lost the callback after the caller was destroyed");

        caller = Score.Player("Alex", result => { calls++; reply = result; });
        if (!caller.MoveNext()) throw new Exception("Lookup did not start");
        UnityWebRequest.Pending.Complete(429, "{\"error\":{\"code\":\"rate_limited\"}}");
        if (caller.MoveNext() || calls != 2 || reply.status != 429 || reply.retryAfter != 12)
            throw new Exception("Expected one rate limit response");
        Console.WriteLine($"Unity {Mode} callback, retry and rate limit passed");
    }
}

namespace UnityEngine
{
    public class TextAsset { public string text = "build-key"; }
    public static class Resources { public static T Load<T>(string name) where T : new() => new T(); }
    public static class Time { public static double realtimeSinceStartupAsDouble { get; internal set; } }

    public static class Awaitable
    {
        public static Task FromAsyncOperation(UnityWebRequestAsyncOperation op) => op.Source.Task;
        public static Task NextFrameAsync()
        {
            Time.realtimeSinceStartupAsDouble += 0.25;
            return Task.CompletedTask;
        }
    }

    public static class JsonUtility
    {
        static readonly JsonSerializerOptions Options = new() { IncludeFields = true };
        public static string ToJson(object value) => JsonSerializer.Serialize(value, Options);
        public static T FromJson<T>(string json) => JsonSerializer.Deserialize<T>(json, Options);
    }
}

namespace UnityEngine.Networking
{
    public class DownloadHandlerBuffer { public string text; }
    public class UploadHandlerRaw { public UploadHandlerRaw(byte[] data) { } }
    public class UnityWebRequestAsyncOperation { internal TaskCompletionSource<bool> Source = new(); }

    public class UnityWebRequest : IDisposable
    {
        public enum Result { Success, ConnectionError, ProtocolError, DataProcessingError }
        public Result result;
        public DownloadHandlerBuffer downloadHandler;
        public UploadHandlerRaw uploadHandler;
        public int timeout, redirectLimit;
        public long responseCode;
        public static UnityWebRequest Pending;
        readonly UnityWebRequestAsyncOperation operation = new();
        public UnityWebRequest(string url, string method) { }
        public string GetResponseHeader(string name) => name == "Retry-After" ? "12" : null;
        public void SetRequestHeader(string name, string value)
        {
            string expected = Check.Mode == "WebGL" ? "build-key" : "editor-key";
            if (name == "X-API-Key" && value != expected) throw new Exception("Wrong key source");
        }

        public UnityWebRequestAsyncOperation SendWebRequest()
        {
            Pending = this;
            return operation;
        }

        internal void Complete(int status, string body)
        {
            responseCode = status;
            result = status == 200 ? Result.Success : Result.ProtocolError;
            downloadHandler.text = body;
            operation.Source.SetResult(true);
        }

        public void Dispose() => Pending = null;
    }
}
