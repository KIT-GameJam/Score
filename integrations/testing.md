# Testing the game clients

For game setup and examples, see the [integration guide](README.md).

## Automated checks

From the repository root with `SCORE_ENV=development`, run
`python manage.py test integrations`. This checks the templates and sends
real requests from a generated Python client to Django on loopback. It
includes a simulated timeout after a committed write, repeated offline
failures, invalid keys and rate limits.

Run `python -m integrations.check_clients` with headless Godot 4
(`SCORE_GODOT` or `godot`), a .NET SDK and a C++20 compiler (`c++` or
`cl` in a Visual Studio developer shell). CI uses Godot 4.5.1 to check
the GDScript deadline with gameplay paused and the game clock stopped.
Both Godot clients must time out and retry against a silent loopback
socket. The C# checks use small engine stubs to exercise malformed keys
and Unity callbacks after the caller stops. The C++ check compiles the
Unreal header against declarations only. Use real builds for release testing.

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

## Unreal Engine desktop check

Use a fresh game with **Points**, **Higher is better**, an achievement
with ID `first_win` and a disposable development key. Download the header
from the test deployment. Follow the [C++ setup](README.md#unreal-engine-54)
in a blank project with a single instance of the test actor.

1. Start the editor with `SCORE_API_KEY` set and no key file. Run the
   **Save progress** example. Check for `75` in the Output Log. Change
   the request to `60` and run it again. The log should still show `75`.
2. Use **Look up a player** for a fresh name. Expect `bPlayedThisGame`
   and `bHasProgress` to be false. Confirm the name and look it up again.
   Expect both flags true, `Progress` equal to zero and `bHasHighscore` false.
3. Use the other examples one at a time. Submit `9007199254740991LL`
   and check that the first leaderboard entry has that exact value.
   List achievements and unlock `first_win` twice. On the second call,
   `bUnlocked` stays true and `bUpdated` is false.
4. Close the editor and unset the variable. Package a Development build
   with `Content/Score/score.key` and the `Score` directory included.
   Run it with `-log` and check that the progress example still works.
5. Try an invalid key, then the [quota check](#checking-http-429).
   Expect `invalid_key` and `rate_limited` respectively. Check
   `Result.RetryAfter` on the second error. Revoke the test key.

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
