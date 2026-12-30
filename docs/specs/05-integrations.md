# S05 · Generated integrations and web exports

[Specifications](README.md) · [Game API](04-game-api.md)

Choose Godot, Unity, Unreal or Python in the dashboard. For Godot, select GDScript
or C#. The download beside the selection contains the versioned API address,
request code, setup instructions and a short example in that language.
The same file works with development and production keys.

The templates and generated files use [MIT-0](../../LICENSE). A developer
can ship the file with a game without adding credits or a license notice.

| Client | Download | Browser support |
| --- | --- | --- |
| Godot 4 GDScript | `Score.gd` | Web export with `score.key` in the non-resource file filter |
| Godot 4 C# | `Score.cs` | No web export |
| Unity 6 C# | `Score.cs` | Web build with `Assets/Resources/score-key.txt` |
| Unreal Engine 5.4+ C++ | `JamScore.h` | Desktop builds only |
| Python 3.10+ | `score.py` | Does not run in a browser |

The dashboard lists the file location, key source and web support
beside the download. Expand **Export settings** for the file filter and
key precedence. **API documentation** opens the selected client's examples.
The downloaded file includes setup notes and editor help for each method.

The [Unreal client](../../integrations/README.md#unreal-engine-54) is a
single header for a C++ game module with the `HTTP` and `Json` dependencies.
It reads `SCORE_API_KEY` first, then `Content/Score/score.key`. A packaged
game includes the `Score` directory. Each call returns its result through a
callback. The player lookup distinguishes a missing score from a score
of zero.

## Name prompt example

Each file ends with a commented example using the client's own methods.
Godot, Unity and Unreal leave the controls to the game. The Python example runs
in a terminal.

1. Look up the [arcade name](02-players.md) without recording a visit.
   Ask again for invalid input. If the connection fails, retry later or
   continue offline.
2. If a first-time player picked a name with `played_this_game` set to
   true, explain that the results will be shared. Offer a different
   name, check the replacement and allow cancellation before saving.
3. Use the uppercase name from the lookup. Confirm it to record a visit
   immediately, or let the first accepted result record the visit.

The method comments explain the integer units and how to unlock an
achievement by its stable ID.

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

Both Godot clients use real time for the five-second timeout and the
half-second delay before a single retry, even at zero time scale. In Unity
the callback can outlive the object that started the request. In Python,
schedule a task in an async game loop. Calling `asyncio.run()` each frame
can block the game until the request and its retry finish.

## Acceptance checks

- [ ] Mouse and keyboard selections update the download, filename and key instructions together. The two C# downloads have different contents.
- [ ] Each generated file contains the lookup and confirmation example and works with its documented configuration.
- [ ] An Unreal C++ game can submit progress from the editor and a packaged desktop build with the environment variable unset.
- [ ] The example suggests a different name on a mismatch and checks the replacement before confirming it.
- [ ] Cancelling at the name prompt or after a collision warning records no participation.
- [ ] A failed lookup is distinguishable from a successful lookup for an unused name.
- [ ] A development build can confirm participation and submit progress from a different HTTPS origin and an itch.io iframe.
- [ ] Verify Godot GDScript and Unity browser exports can read successful responses, invalid-key errors and HTTP 429 responses.
- [ ] A timeout never blocks gameplay. Retrying a submission leaves the same result.
- [ ] With the Godot scene paused and time scale zero, a silent server produces `network_error` after two attempts.
- [ ] Destroying the Unity coroutine owner during a request still delivers exactly one callback.
- [ ] Godot C# reports a malformed key as `invalid_key` before connecting.
- [ ] A generated client can submit integer results and unlock an achievement by ID without calling confirm first.

## Browser checks

The [client guide](../../integrations/README.md) covers setup and scoring.
Run `python -m integrations.check_clients` to compile the generated game
clients. The [test guide](../../integrations/testing.md) lists prerequisites,
which engine interfaces are stubbed and how to verify real builds on itch.io.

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
and each engine export. The [release checklist](../../integrations/testing.md#https-and-itchio-release-check)
includes a [Unity test component](../../integrations/unity/README.md) and
a way to exercise HTTP 429 with four requests.
