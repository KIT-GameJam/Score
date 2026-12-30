# SPDX-License-Identifier: MIT-0
"""Score for Python 3.10+ (standard library).

    File   Place score.py beside your game.
    Key    Set SCORE_API_KEY before starting Python.
    Web    Not supported by this client.

Use a development key for testing. If you use .env, load it in your game
and keep it out of Git. Players can read bundled keys.

In an async game loop, schedule calls with asyncio.create_task() and check
the result when done. Calling asyncio.run() inside a frame can freeze the
game for over ten seconds when the server is unreachable.
"""

import asyncio
import http.client
import json
import os
from urllib.parse import urlencode, urlsplit

_BASE = urlsplit("@API_BASE@")


class ScoreError(Exception):
    """A failed request. Check code and status to handle it.

    Network and server errors get one automatic retry. On HTTP 429,
    wait retry_after seconds before trying again.
    """

    def __init__(self, code, message, status=0, retry_after=0):
        super().__init__(message)
        self.code = code
        self.status = status
        self.retry_after = retry_after


async def player(name):
    """Look up a name without recording play. Use 3–32 ASCII letters or digits.

    Return the uppercase name, played_this_game and current scores.
    """
    return await _request("/player?" + urlencode({"name": name}))


async def confirm(name):
    """Record a visit. The first accepted result also confirms the name."""
    return await _request("/player/confirm", {"name": name})


async def progress(name, progress):
    """Save the highest whole percentage (0–100) for the jam total."""
    return await _request("/progress", {"name": name, "progress": progress})


async def highscore(name, value):
    """Submit an integer (±9007199254740991) and return the personal best.

    Use whole points or counts, milliseconds for time, centimetres for distance,
    and hundredths for percentage or currency.
    """
    return await _request("/highscore", {"name": name, "value": value})


async def unlock(name, achievement):
    """Unlock an achievement once per player. Define the ID in the dashboard first.

    For example, await score.unlock(name, "first_win").
    """
    return await _request("/achievement", {"name": name, "achievement": achievement})


async def achievements():
    """List this game's achievement IDs, names and descriptions."""
    return await _request("/achievements")


async def leaderboard(limit=25, offset=0):
    """Get ranked personal bests. Skip offset entries and request 1–100 per page."""
    return await _request(
        "/leaderboard?" + urlencode({"limit": limit, "offset": offset})
    )


async def _request(path, data=None):
    key = os.getenv("SCORE_API_KEY", "").strip()
    if not key or not key.isascii() or not key.isprintable():
        raise ScoreError("invalid_key", "Set SCORE_API_KEY first.")
    for attempt in range(2):
        try:
            return await asyncio.wait_for(
                asyncio.to_thread(_send, key, path, data), timeout=6
            )
        except ScoreError as error:
            if attempt or error.status < 500:
                raise
        except (OSError, asyncio.TimeoutError, http.client.HTTPException) as error:
            if attempt:
                raise ScoreError("network_error", "Score is unreachable.") from error
        await asyncio.sleep(0.5)


def _send(key, path, data):
    # A direct connection avoids following redirects with the game's key.
    connection = (
        http.client.HTTPSConnection
        if _BASE.scheme == "https"
        else http.client.HTTPConnection
    )
    client = connection(_BASE.hostname, _BASE.port, timeout=5)
    headers = {"X-API-Key": key}
    body = None
    if data is not None:
        headers["Content-Type"] = "application/json"
        body = json.dumps(data).encode()
    try:
        client.request(
            "GET" if body is None else "POST", _BASE.path + path, body, headers
        )
        response = client.getresponse()
        try:
            result = json.loads(response.read())
        except ValueError:
            result = None
        if response.status == 200 and isinstance(result, dict):
            valid_player = isinstance(result.get("name"), str) and isinstance(
                result.get("played_this_game"), bool
            )
            if not path.startswith("/player") or valid_player:
                return result
        error = result.get("error", {}) if isinstance(result, dict) else {}
        if not isinstance(error, dict):
            error = {}
        wait = response.getheader("Retry-After", "0")
        raise ScoreError(
            error.get("code", "invalid_response"),
            error.get("message", "Unexpected response from Score."),
            response.status,
            int(wait) if wait.isdecimal() else 0,
        )
    finally:
        client.close()


# Optional demo · demo.py
#
# Save these lines beside score.py and run python demo.py with a development
# key. Accepting a name submits 75% progress. Cancel leaves scores untouched.
#
# import asyncio
# import score
#
# async def example():
#     try:
#         while name := input("Arcade name (Enter to cancel): "):
#             if not (3 <= len(name) <= 32 and name.isascii() and name.isalnum()):
#                 print("Use 3–32 ASCII letters or digits.")
#                 continue
#
#             player = await score.player(name)
#             if player["played_this_game"] and input("Played before? [y/N] ").lower() != "y":
#                 print("Choose a different name or share the existing results.")
#                 choice = input("Share results? [y]es, [n]ew name, Enter to cancel: ")
#                 if not choice:
#                     return
#                 if choice.lower() != "y":
#                     continue
#
#             print(await score.progress(player["name"], 75))
#             return
#     except score.ScoreError as error:
#         print("Scoring unavailable", error.code)
#
# asyncio.run(example())
