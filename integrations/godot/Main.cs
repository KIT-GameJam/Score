using System;
using System.Text.Json;
using System.Threading.Tasks;
using Godot;

public partial class Main : Node
{
    public override async void _Ready()
    {
        try
        {
            System.Environment.SetEnvironmentVariable("SCORE_API_KEY", "bad\u00e9");
            await ExpectError(0, "invalid_key");
            System.Environment.SetEnvironmentVariable("SCORE_API_KEY", "invalid");
            await ExpectError(401, "invalid_key");
            System.Environment.SetEnvironmentVariable("SCORE_API_KEY", null);
            var player = await Score.Player("Alex");
            var confirmed = await Score.Confirm("Alex");
            GetTree().Paused = true;
            Engine.TimeScale = 0;
            var progress = await Score.Progress("Kim", 75);
            var best = await Score.Highscore("Alex", 9007199254740991);
            var definitions = await Score.Achievements();
            var unlocked = await Score.Unlock("Sam", "first_win");
            var board = await Score.Leaderboard();
            var retry = await Score.Progress("Kim", 75);
            await ExpectError(429, "rate_limited");
            if (player.GetProperty("name").GetString() != "ALEX" ||
                player.GetProperty("played_this_game").GetBoolean() ||
                player.GetProperty("highscore").ValueKind != JsonValueKind.Null ||
                !confirmed.GetProperty("played_this_game").GetBoolean() ||
                progress.GetProperty("progress").GetInt32() != 75 || progress.GetProperty("updated").GetBoolean() ||
                best.GetProperty("highscore").GetInt64() != 9007199254740991 ||
                definitions.GetProperty("achievements")[0].GetProperty("achievement").GetString() != "first_win" ||
                !unlocked.GetProperty("unlocked").GetBoolean() ||
                board.GetProperty("entries")[0].GetProperty("value").GetInt64() != 9007199254740991 ||
                retry.GetProperty("updated").GetBoolean())
                throw new Exception("Unexpected Score results");
            GD.Print("SCORE_TEST_OK");
            GetTree().Quit();
        }
        catch (Exception ex)
        {
            GD.Print(ex.ToString());
            GetTree().Quit(1);
        }
    }

    private static async Task ExpectError(int status, string code)
    {
        try { await Score.Player("Alex"); }
        catch (Score.Failure error) when (error.Status == status && error.Code == code &&
                                        (status != 429 || error.RetryAfter > 0)) { return; }
        throw new Exception("Expected " + code);
    }
}
