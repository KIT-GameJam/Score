# S05 · Generated integrations and web exports

[Specifications](README.md) · [Game API](04-game-api.md)

The developer selects an engine and language in the dashboard and downloads
one source file. Each file should include the API base URL and version,
request handling, configuration instructions and a short example. Changing
from development to production should only require changing the key.

The templates and generated files use [MIT-0](../../LICENSE). A developer
can ship the file with a game without adding credits or a license notice.

| Initial target | Suggested file | Browser test |
| --- | --- | --- |
| Godot GDScript | `Score.gd` | Godot web export |
| Godot C# | `Score.cs` | Native target initially |
| Unity C# | `Score.cs` | Unity web export |
| Python | `score.py` | Native target initially |

Browser-native JavaScript and TypeScript clients are possible additions.
A small HTML test page can exercise the browser contract independently.

## Example to include as a comment

Adapt this optional interaction to the engine using the [name and
participation rules](02-players.md). Let the game control the prompts.
Games can also skip explicit confirmation and submit a result directly.
Explain integer scales and use stable achievement IDs in the generated file.

```text
Repeat
    Ask for a name and whether the player has played this game before
    If cancelled, leave without recording participation
    If the input is invalid, explain the name rules and restart the loop
    Convert ASCII letters to uppercase and look up the name without recording participation
    If the lookup failed, retry or leave the loop with online scoring off
    If the player says no and the name has played this game
        Explain that continuing shares the existing record
        Recommend a different name and offer to change it, leave or continue
        If changing the name, restart the loop
        If leaving, exit without recording participation
    If the game records participation immediately, confirm the accepted name
    Otherwise the first accepted result will confirm the name
    Exit the loop
```

## Web and network behavior

Read the key from developer configuration such as `.env` or the engine's
equivalent. A web build needs the value supplied during export or through
runtime configuration. Keep it out of the generated source. Treat any
credential delivered to a player as discoverable and limit its permissions
to the [game API](04-game-api.md).

Use asynchronous HTTPS requests. Allow cross-origin requests on game routes
without cookies. Handle preflight for JSON and `X-API-Key` without requiring
a key on the preflight itself. Apply CORS headers to error responses too.
Bound retries, report failures and keep the game playable during outages.

## Acceptance checks

- [ ] Each generated file contains the lookup and confirmation example and works with its documented configuration.
- [ ] The example suggests a different name on a mismatch and checks the replacement before confirming it.
- [ ] Cancelling at the name prompt or after a collision warning records no participation.
- [ ] A failed lookup is distinguishable from a successful lookup for an unused name.
- [ ] A development build can confirm participation and submit progress from a different HTTPS origin and an itch.io iframe.
- [ ] Verify Godot GDScript and Unity browser exports can read successful responses, invalid-key errors and HTTP 429 responses.
- [ ] A timeout never blocks gameplay. Retrying a submission leaves the same result.
- [ ] A generated client can submit integer results and unlock an achievement by ID without calling confirm first.
