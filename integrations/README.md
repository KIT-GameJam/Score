# Add Score to a game

Open your jam, select **Register a game** and enter its title. In the
dashboard, create a **Development** key and copy it while it’s visible.
Test results stay off the public leaderboards.

Download the file for your game under **Integration**. It already contains
the API address. Choose **API documentation** beside the download for a
runnable example in the same language.

| Game | File | Runs in a browser? |
| --- | --- | --- |
| [Godot 4 with GDScript](#godot-4) | `Score.gd` | Yes |
| [Godot 4 with C#](#godot-4) | `Score.cs` | No |
| [Unity 6 with C#](#unity-6) | `Score.cs` | Yes |
| [Python 3.10+](#python) | `score.py` | No |

## Godot 4

1. **GDScript** — Add `Score.gd` as an autoload named `Score`.
   **C#** — Add the Godot version of `Score.cs` to your .NET project.
2. Create `score.key` beside `project.godot`. Paste just the key into the file.
3. In each [export preset](https://docs.godotengine.org/en/stable/tutorials/export/exporting_projects.html),
   open **Resources** and add `score.key` to the filter for non-resource files.

In the editor and in desktop builds, the environment variable
`SCORE_API_KEY` overrides the file. Unset it to test the bundled key.

For a [browser game](https://docs.godotengine.org/en/stable/tutorials/export/exporting_for_web.html),
use GDScript, the Compatibility renderer and the Web preset. Leave threads
disabled for a single-threaded itch.io export. Godot 4 C# projects have no
web export.

In a GDScript function, try sending 75% progress.

```gdscript
var result := await Score.progress("Alex", 75)
if result.has("error"):
    push_warning(result.error.code)
else:
    print(int(result.progress))
```

In an async C# method, use the same value.

```csharp
try
{
    var result = await Score.Progress("Alex", 75);
    Godot.GD.Print(result.GetProperty("progress").GetInt32());
}
catch (Score.Failure error)
{
    Godot.GD.PushWarning(error.Code);
}
```

## Unity 6

1. Copy the Unity version of `Score.cs` into `Assets/`.
2. Create `Assets/Resources/score-key.txt` and paste just the key into it.
   [Unity includes this file in the build](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/resources/load).
3. In a `MonoBehaviour` method such as `Start()`, run the request as a coroutine.

```csharp
StartCoroutine(Score.Progress("Alex", 75, result =>
{
    if (result.ok) Debug.Log(result.progress);
    else Debug.LogWarning(result.error.code);
}));
```

Web builds read the key from the file. The editor and desktop builds
check `SCORE_API_KEY` first. If a key works in the editor but fails in
the browser, check the file and rebuild.

## Python

Put `score.py` next to your main script. Set the environment variable
`SCORE_API_KEY` before starting Python. If your game uses a `.env` file,
load it before the first call. The client uses the Python standard library
and does not run in a browser.

Save this as `test_score.py` in the same directory and run `python test_score.py`.

```python
import asyncio
import score


async def main():
    try:
        result = await score.progress("Alex", 75)
        print(result["progress"])
    except score.ScoreError as error:
        print(error.code)


asyncio.run(main())
```

## Check the result

For a new name, each example prints `75`. Change the value to `60` and run
it again. You should still see `75`. Score keeps the highest progress for
each name in each game.

| What happened in the game? | What to send |
| --- | --- |
| A player finished 3 of 4 levels | Send `75` as progress. It contributes 75 points to the jam. |
| A player finished a race in 1:23.456 | Select **Time (ms)** and **Lower is better**, then send `83456` as a high score. Only this game’s leaderboard changes. |
| A player won their first round | Create `first_win` in the dashboard and unlock it by that ID. Each name can earn it once. |

Set the unit and ranking before sending a high score. Even a development
high score locks both settings until you reset those results.

The [API reference](../docs/specs/04-game-api.md) lists all seven requests.
See [score units](../docs/specs/03-scoring.md#personal-best) for the integers
to send for distance, currency and percentage high scores.

## Choosing a name

A player can use 3–32 letters (A–Z, a–z) or digits. `Alex` and `ALEX` share
a record in the same jam. Test results are separate from public results.
Look up the name before saving a result.

- If `played_this_game` is true and the player says this is their first visit,
  offer to change the name, share the results or cancel. Check any new name.
- If the lookup fails, retry later or let the player continue offline.
- To count a player before they score, confirm their chosen name. Otherwise
  the first accepted result records their participation.

Each download ends with a [name prompt](../docs/specs/02-players.md) example.

## Connection errors

The clients retry a network or server error once after half a second.
A repeated submission can return `updated: false` if the server saved the
first one. For HTTP 429, wait for the delay in seconds before calling again.

| Client | Check for an error | Delay in seconds |
| --- | --- | --- |
| Godot GDScript | `result.has("error")` | `result.error.retry_after` |
| Godot C# | Catch `Score.Failure` | `error.RetryAfter` |
| Unity | Check `result.ok` | `result.retryAfter` |
| Python | Catch `score.ScoreError` | `error.retry_after` |

## Publishing

Switch to a **Production** key for public results. If the key is in a file,
update it and rebuild. For an itch.io game, the API address in the downloaded
client must be reachable over HTTPS. A client downloaded from a local
development server points at your own computer.

Keep key files out of Git. Anyone with a copy of the game can read the
bundled key. Replacing it in the dashboard disables the old key immediately,
including in copies players already have.

You can distribute the downloaded file under [MIT-0](../LICENSE) without
adding credits. For release testing, see the [client checks](testing.md).
