# Game integrations

Download a single file for your game in the dashboard. It already points
at the [game API](../docs/specs/04-game-api.md). Supply the development key
separately, then switch to the production key for release. Keys in exported
games are discoverable. Keep keys out of Git and use an isolated test game
when sharing builds. The generated source is [MIT-0](../LICENSE).

| Target | Setup | Check for failure |
| --- | --- | --- |
| Python 3.10+ | Put `score.py` beside the game. Set `SCORE_API_KEY` before starting Python. | Catch `score.ScoreError` around awaited calls. |
| Godot 4 GDScript | Register `Score.gd` as an autoload named `Score`. Set `SCORE_API_KEY` or supply `res://score.key`. | Check `result.has("error")` after `await`. |
| Godot 4 .NET native | Add `Score.cs` to the project. Set `SCORE_API_KEY` or supply `res://score.key`. | Catch `Score.Failure` around awaited calls. |
| Unity 6 | Put `Score.cs` under `Assets`. Put only the key in `Assets/Resources/score-key.txt`. `SCORE_API_KEY` takes precedence in the editor and native builds. | Start a coroutine and check `result.ok` in the callback. |

These clients have no third-party dependencies. Each file contains a
usage example and a suggested [name prompt](../docs/specs/02-players.md).
A lookup does not record participation. Let someone cancel or change
their name before confirmation. The first accepted result automatically
confirms participation even if the game skips this step.

The clients retry a transient network or server failure once after half a
second. A retry can report an unchanged result if the first request reached
the server. On HTTP 429 wait for the returned delay in seconds. Use
`error.retry_after` in Python or GDScript, `error.RetryAfter` in Godot C#
and `result.retryAfter` in Unity. Keep offline play available.

For [Godot web builds](https://docs.godotengine.org/en/stable/tutorials/export/exporting_for_web.html),
use the standard editor, GDScript, the Compatibility renderer and a Web
preset with threads disabled. Add `score.key` to the non-resource export
filters or set `Score.api_key` from your own runtime configuration. For
[Unity web builds](https://docs.unity.com/en-us/engine/6000.0/manual/platform-specific/webgl/develop/networking)
include the key resource at build time. Browser exports require a reachable
HTTPS API. A developer machine's environment variables do not reach players.

## Reproducible client checks

From the repository root with `SCORE_ENV=development`, run
`python manage.py test integrations`. This checks the templates and sends
real requests from a generated Python client to Django on loopback. It
includes a simulated timeout after a committed write, repeated offline
failures, invalid keys and rate limits.

Optional engine checks need Godot 4.8 Standard with matching web export
templates, Godot 4.8 .NET, the .NET 10 SDK or newer, and Python Playwright
with Chromium. Set `SCORE_GODOT` and `SCORE_GODOT_DOTNET` to the respective
editor executables. On Windows choose the console executables.

```sh
python -m pip install -r tests/browser/requirements.txt
python -m playwright install chromium --only-shell
python manage.py test integrations.check_godot
```

The runner creates temporary projects with disposable development keys.
It runs both languages headlessly and exports a GDScript game for a
sandboxed Chromium iframe. The build and Django API run on different
local HTTP ports. All three checks exercise every endpoint, an invalid
key, an exact high score of 9007199254740991 and an automatic retry
after a committed result while gameplay is paused. They verify HTTP 429 with
`Retry-After`. Run an individual test by appending `.GodotTests.test_native`,
`.GodotTests.test_web` or `.GodotTests.test_csharp` to the test label.

## HTTPS and itch.io release check

Use the standalone [browser fixture](browser/index.html) with a disposable
game on a test deployment. The fixture asks for the key at runtime and
sends it only in the request header. Each button sends one request.

For a ZIP with only `index.html` at its root, run the following from the
repository root. Choose a new output path and check the archive listing
before uploading it.

```sh
python -m zipfile -c ../score-browser-test.zip integrations/browser/index.html
python -m zipfile -l ../score-browser-test.zip
```

1. Serve the fixture from a second HTTPS origin. Also preview it on a
   private [itch.io HTML project](https://itch.io/docs/creators/html5)
   by uploading the ZIP and choosing an embedded viewport.
2. Verify the API host, enter the HTTPS address ending in `/v1` and a
   development key. Look up a fresh name twice. Both flags should stay
   false. Confirm it, then repeat the lookup with different capitalization.
   Expect the uppercase name, both flags true and progress zero.
3. Use a second fresh name and submit progress directly. Resend the same
   value, then submit a lower one. Both retain the highest percentage.
4. Enter an invalid key and expect HTTP 401 with `invalid_key`. Restore
   the development key and use the [short quota check](#checking-http-429).
   Wait for the reported delay before continuing.
5. In browser developer tools choose offline mode, send a request and
   check for `network_error`. Restore networking. Use throttling and a
   short timeout to interrupt a submission, then resend it with a normal
   timeout. Verify the retained progress with a lookup.
6. Repeat in actual Godot and Unity web builds. The [Unity test
   component](unity/README.md) works in a blank scene. Upload each complete
   web build as a ZIP with `index.html` at its root to a restricted project.
   Check the in-game success and error handlers. Record browser, engine
   version, origin and outcomes, leaving credentials out of evidence.
   Revoke each disposable key afterwards.

## Checking HTTP 429

On an isolated test deployment, an organizer can leave three requests
on a single development key for the next minute. This avoids generating
hundreds of requests. Pause other use of this key. Open
`docker compose exec app python manage.py shell` and replace `GAME_ID`
with the test game's numeric ID from admin and `PREFIX` with the eight
characters visible in the dashboard. Keep the full key out of the shell.

```python
from django.conf import settings
from django.utils import timezone
from jams.models import GameKey

GameKey.objects.active().filter(
    game_id=int("GAME_ID"), environment="development", prefix="PREFIX"
).update(window_start=timezone.now(), requests=settings.GAME_REQUESTS_PER_MINUTE - 3)
```

Expect one updated row. If the count is zero, verify the game, key and
deployment before continuing. Within a minute send four valid requests
using that key, such as four lookups. The fourth should return HTTP 429
with `rate_limited` and a positive `Retry-After` delay in seconds. Wait
that long, then check that a lookup succeeds. The normal quota resumes
automatically. Other keys keep their existing budgets.
