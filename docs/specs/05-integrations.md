# S05 · Generated integrations and web exports

[Specifications](README.md) · [Game API](04-game-api.md)

The dashboard offers labeled icons for Godot, Unity and Python. Only Godot
needs a GDScript or C# choice. Keep the file download beside that choice,
show where the selected client reads its key and link to `/docs/api`.
Each file should include the API base URL and version,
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
without cookies. Handle preflight for JSON, `X-API-Key` and the
[`X-Unity-Version` header](https://docs.unity.com/en-us/engine/6000.6/script-reference/unityengine/networking/unitywebrequest/setrequestheader)
without requiring a key on the preflight itself. Apply CORS headers to error responses too.
Bound retries, report failures and keep the game playable during outages.

## Acceptance checks

- [ ] Mouse and keyboard selections update the download, filename and key instructions together. The two C# downloads have different contents.
- [ ] Each generated file contains the lookup and confirmation example and works with its documented configuration.
- [ ] The example suggests a different name on a mismatch and checks the replacement before confirming it.
- [ ] Cancelling at the name prompt or after a collision warning records no participation.
- [ ] A failed lookup is distinguishable from a successful lookup for an unused name.
- [ ] A development build can confirm participation and submit progress from a different HTTPS origin and an itch.io iframe.
- [ ] Verify Godot GDScript and Unity browser exports can read successful responses, invalid-key errors and HTTP 429 responses.
- [ ] A timeout never blocks gameplay. Retrying a submission leaves the same result.
- [ ] A generated client can submit integer results and unlock an achievement by ID without calling confirm first.

## Browser checks

The [client guide](../../integrations/README.md) includes key configuration,
native and web tests, and a checklist for live itch.io verification.

From the project root with Docker Compose 2.24.4 or newer, run

```sh
python -m pip install -r tests/browser/requirements.txt
python -m playwright install chromium --only-shell
python tests/browser/smoke.py
```

The [smoke test](../../tests/browser/smoke.py) builds a fresh stack with
an isolated PostgreSQL volume and a random loopback port. Chromium accepts
Caddy's temporary local certificates in this browser context only. A
sandboxed frame serves the [HTML fixture](../../integrations/browser/index.html)
from a different HTTPS origin than the parent page or game API. It checks
lookup, confirmation, direct submission, 400, 401, 429, offline failure
and retry after a lost response. The stack and its volumes are removed on exit.

For the hosted check, zip just `index.html` at the archive root and use a
restricted itch.io HTML project. Run it inside the embedded player against
an accessible test API over HTTPS. Enter the API base ending in `/v1` and a
temporary development key in the form. Repeat the checks, use the browser's
offline mode for loss of connectivity, then revoke the key. The HTML ZIP
must contain no credentials.

For engine exports that need a key at build time, use an isolated test
game and a fresh development key for each restricted build. Keep production
keys out of all test builds. Revoke the temporary key after each run.
Record the browser, runtime and result separately for the HTML fixture
and each engine export. The [release checklist](../../integrations/README.md#https-and-itchio-release-check)
includes a [Unity test component](../../integrations/unity/README.md) and
a way to exercise HTTP 429 with four requests.
