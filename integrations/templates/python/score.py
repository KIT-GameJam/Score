# SPDX-License-Identifier: MIT-0
# Python 3.10+ standard library. This client cannot run in a browser.
# Put score.py beside your game. Set SCORE_API_KEY to your development key
# before starting Python. If you use .env, load it in your game and keep it
# out of Git. Players can read bundled keys. See the demo at the end.

import asyncio
import http.client
import json
import os
from urllib.parse import urlencode, urlsplit

_BASE = urlsplit("@API_BASE@")


class ScoreError(Exception):
    def __init__(self, code, message, status=0, retry_after=0):
        super().__init__(message)
        self.code = code
        self.status = status
        self.retry_after = retry_after


# Look up 3–32 ASCII letters or digits without recording play. Names come back uppercase.
# Catch ScoreError on each call. On HTTP 429, error.retry_after gives the
# Retry-After delay in seconds. Let the player keep playing offline.
async def player(name):
    return await _request("/player?" + urlencode({"name": name}))


# To record play before the first result, call await score.confirm(name).
async def confirm(name):
    return await _request("/player/confirm", {"name": name})


# At 75% completion, use await score.progress(name, 75). Only the highest
# whole percentage (0–100) counts toward the jam total.
async def progress(name, progress):
    return await _request("/progress", {"name": name, "progress": progress})


# Use whole points or counts, milliseconds for time, centimetres for distance,
# and hundredths for percentage or currency. Range ±9007199254740991.
async def highscore(name, value):
    return await _request("/highscore", {"name": name, "value": value})


# Define first_win in the dashboard before calling await score.unlock(name, "first_win").
async def unlock(name, achievement):
    return await _request("/achievement", {"name": name, "achievement": achievement})


async def achievements():
    return await _request("/achievements")


async def leaderboard(limit=25, offset=0):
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


# Copy this example to demo.py next to score.py. Run python demo.py with a
# development key. This saves 75% progress for the chosen name.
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
#             player = await score.player(name)
#             if player["played_this_game"] and input("Played before? [y/N] ").lower() != "y":
#                 print("Choose a different name or share the existing results.")
#                 choice = input("Share results? [y]es, [n]ew name, Enter to cancel: ")
#                 if not choice:
#                     return
#                 if choice.lower() != "y":
#                     continue
#             print(await score.progress(player["name"], 75))
#             return
#     except score.ScoreError as error:
#         print("Scoring unavailable", error.code)
#
# asyncio.run(example())
