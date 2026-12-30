# Add Score to a game

Open your jam and select **Register a game**. In the dashboard, create
a **Development** key and copy it while it’s visible. Test results stay
off the public leaderboards.

Under **Integration**, select your engine and download the file.
**API documentation** opens the examples for that language.

| Engine | Download | Key file or variable | Web export |
| --- | --- | --- | --- |
| [Godot 4, GDScript](#godot-4) | `Score.gd` | `res://score.key` | Yes |
| [Godot 4, C#](#godot-4) | `Score.cs` | `res://score.key` | No |
| [Unity 6, C#](#unity-6) | `Score.cs` | `Assets/Resources/score-key.txt` | Yes |
| [Unreal Engine 5.4+, C++](#unreal-engine-54) | `JamScore.h` | `Content/Score/score.key` | No |
| [Python 3.10+](#python) | `score.py` | `SCORE_API_KEY` | No |

## Godot 4

Create `score.key` beside `project.godot`. Paste just the key into the
file. The editor and desktop builds check `SCORE_API_KEY` first.

### GDScript

Add `Score.gd` as an autoload named `Score`. In a function such as
`_ready()`, send 75% progress.

```gdscript
var result := await Score.progress("Alex", 75)
if result.has("error"):
    push_warning(result.error.code)
else:
    print(int(result.progress))
```

### Godot .NET

Add the Godot version of `Score.cs` to your project. In an async C#
method, send the same progress value.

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

### Export settings

In each [export preset](https://docs.godotengine.org/en/stable/tutorials/export/exporting_projects.html),
open **Resources** and add `score.key` to the filter for non-resource files.
Unset `SCORE_API_KEY` to test the bundled key.

For a [web export](https://docs.godotengine.org/en/stable/tutorials/export/exporting_for_web.html),
use GDScript, the Compatibility renderer and the Web preset. Leave threads
disabled for a single-threaded itch.io build. Godot 4 can’t export C# games
to the web.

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

The callback runs even if the object that started the coroutine is
destroyed. Before updating a menu, check that it still exists with
`if (!this) return;` or check the target widget directly.

## Unreal Engine 5.4+

Use an actor in your level with a C++ class. This client targets desktop builds.

1. Copy `JamScore.h` beside the actor’s `.cpp` file. Add `#include "JamScore.h"`
   below the actor’s own include.
2. In your module’s `.Build.cs` constructor, add the two dependencies.

   ```csharp
   PrivateDependencyModuleNames.AddRange(new[] { "HTTP", "Json" });
   ```

3. Create `Content/Score/score.key` and paste just the development key into it.
   The editor and desktop builds check `SCORE_API_KEY` first.
4. Put the example after `Super::BeginPlay()` in `BeginPlay()`.
   Rebuild the project, press **Play** and check the Output Log.

```cpp
FJamScore::Progress(TEXT("Alex"), 75, [](const FJamScore::FResult& Result)
{
    if (Result.IsOk())
    {
        UE_LOG(LogTemp, Display, TEXT("%d"), Result.Progress);
    }
    else
    {
        UE_LOG(LogTemp, Warning, TEXT("%s"), *Result.ErrorCode);
    }
});
```

When a callback needs an actor or widget, capture a `TWeakObjectPtr` and
check it before use. The level may have changed while the request was in flight.

For a packaged game, open **Project Settings → Packaging**. Under
[Additional Non-Asset Directories to Package](https://dev.epicgames.com/documentation/unreal-engine/project-section-of-the-unreal-engine-project-settings),
add `Score`. Unreal resolves the path relative to `Content`. Rebuild after
changing the key file.

## Python

Put `score.py` next to your main script. Set the environment variable
`SCORE_API_KEY` before starting Python. If your game uses a `.env` file,
load it before the first call. The client uses the Python standard library
and does not run in a browser.

Save this terminal example as `test_score.py` in the same directory and run
`python test_score.py`.

```python
import asyncio
import score


async def main():
    result = await score.progress("Alex", 75)
    print(result["progress"])


try:
    asyncio.run(main())
except score.ScoreError as error:
    print(error.code)
```

**Keep `asyncio.run()` out of the game loop.** It waits for the response
and can freeze a frame for over ten seconds during an outage. In a game
that already runs asyncio, schedule the request once at the end of a
level with `pending = asyncio.create_task(score.progress("Alex", 75))`.
Keep the task and check `pending.done()` on later frames. Once it’s done,
read `pending.result()` inside a `try` block and catch `score.ScoreError`.
For a synchronous game loop, run the terminal example’s async call on a
worker thread.

## Check the result

For a new name, each example prints `75`. Change the value to `60` and run
it again. You should still see `75`. Score keeps the highest progress for
each name in each game.

| Event | Request | Result |
| --- | --- | --- |
| Finished 3 of 4 levels | `/progress` with `75` | 75 points toward the jam total |
| Finished a race in 1:23.456 | `/highscore` with `83456` | Personal best on the game leaderboard |
| Won a round | `/achievement` with `first_win` | One unlock per name |

For the race, select **Time (ms)** and **Lower is better** before the
first submission. Even a development high score locks both settings until
you reset those results. For the unlock, create `first_win` in the dashboard.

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
| Unreal | Check `Result.IsOk()` and `Result.ErrorCode` | `Result.RetryAfter` |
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
