using System;
using System.Diagnostics;
using System.Threading.Tasks;

namespace Godot
{
    static class FileAccess
    {
        public static bool FileExists(string path) => false;
        public static string GetFileAsString(string path) => throw new NotSupportedException();
    }
}

class Check
{
    static async Task ExpectFailure(string key, string code)
    {
        Environment.SetEnvironmentVariable("SCORE_API_KEY", key);
        try { await Score.Player("Alex"); }
        catch (Score.Failure error) when (error.Code == code && error.Status == 0) { return; }
        throw new Exception($"Expected {code}");
    }

    static async Task Main()
    {
        await ExpectFailure("bad\u00e9", "invalid_key");
        await ExpectFailure("bad\u0001key", "invalid_key");
        var clock = Stopwatch.StartNew();
        await ExpectFailure("test-key", "network_error");
        if (clock.Elapsed.TotalSeconds < 9.5) throw new Exception("Expected timeout and retry");
        Console.WriteLine("Godot C# invalid keys, timeout and retry passed");
    }
}
