# Unity 6 smoke test

Use an empty Unity project and a **restricted, private test deployment**.
This helper writes synthetic progress. It cannot tell which environment a
key selects. Never include it in a release or use a production key.

1. Put [ScoreSmoke.cs](ScoreSmoke.cs) and the dashboard's unmodified Unity
   `Score.cs` in `Assets`. Verify its HTTPS API address. Unset
   `SCORE_API_KEY` before starting the Editor. Put a fresh development key
   alone in `Assets/Resources/score-key.txt` and exclude it from Git.
   Anyone with the build can extract this key.
2. Attach `ScoreSmoke` to an active GameObject in a saved scene. Enter Play
   mode, then repeat in a Web build served from another private HTTPS
   origin with that scene included. Use a fresh key and rebuild for each
   run. Enable the checkbox only after verifying the test setup.
3. Use the [isolated quota setup](../testing.md#checking-http-429) to leave
   three requests on this development key. Keep other traffic off the key.

## What to check

Each button starts one client call. Within a minute click **Look up**,
**Send**, **Send**, **Look up**. Expect HTTP 200 for an unused name, saved
progress and unchanged replay, then HTTP 429 with `rate_limited` and a
positive `Retry-After` delay. The buttons stay disabled during the wait.
Afterward, **Look up** should verify the retained progress.

In the browser's network tools, switch offline after the scene loads.
Click **Send** once. The client makes one automatic retry. Leave it offline
until the network error appears, restore connectivity and click **Send**
again. Expect an unchanged replay. Finally revoke the development key and
click **Look up** for HTTP 401 with `invalid_key`.

Capture only the on-screen result lines, Unity version, build target and
browser version. Missing headers, unreadable errors and network failures
are separate outcomes. Discard the key and builds after checking both targets.
The helper covers lookup and progress only. A successful Editor run still
requires a separate browser check for WebAssembly and CORS.
