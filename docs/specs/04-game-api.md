# S04 · Game API

[Specifications](README.md) · [Participation](02-players.md) · [Scoring](03-scoring.md)

Open **API documentation** in your game's dashboard for the API address
and examples in cURL, Godot GDScript, Godot C#, Unity C#, Unreal C++ and Python.
The same page is public at `/docs/api` in English and German. It never
asks for a key. See the [integration guide](../../integrations/README.md)
to add a client to your game.

The contents list links to setup, HTTP requests, each endpoint, score
units and errors. A link such as `/docs/api?client=python#progress`
opens that operation directly. Switching languages keeps the same topic.

## Send a test result

Copy the base URL, including `/v1`, from the top of the API page. In Bash,
run the two `read` commands separately. Paste the URL at the first prompt
and your game's development key at the second. The key stays hidden.

```bash
read -rp 'Base URL: ' SCORE_API
read -rsp 'Development key: ' SCORE_API_KEY
```

```bash
curl -sS -H @- \
  -H 'Content-Type: application/json' \
  -d '{"name":"Alex","progress":75}' \
  "$SCORE_API/progress" \
  <<< "X-API-Key: $SCORE_API_KEY"
```

For a new player the server returns HTTP 200 and saves 75 points.

```json
{ "updated": true, "progress": 75 }
```

Send `60` for the same name. The response shows the value the server kept.

```json
{ "updated": false, "progress": 75 }
```

## HTTP contract for 0.1.0

Use HTTPS for deployed games. Send the game key in `X-API-Key` and omit
cookies. The key selects one game and environment. Only production
results appear on public leaderboards. Anyone who has the key can submit
results for that game. The server validates the data and trusts the game
to report what the player earned.

Send POST bodies as `application/json`. Extra fields and unknown or repeated
query parameters are rejected. [Names](02-players.md) use 3–32 ASCII letters
or digits. The server converts them to uppercase, so `Alex` and `ALEX`
share results in the same jam and environment.

| Method and path | Input | Behavior |
| --- | --- | --- |
| `GET /v1/player` | `?name=Alex` | Look up a name without saving it |
| `POST /v1/player/confirm` | `name` | Count a player before they score |
| `POST /v1/progress` | `name`, `progress` | Keep the highest whole percentage from 0 to 100 |
| `POST /v1/highscore` | `name`, `value` | Keep the personal best in the game's unit |
| `POST /v1/achievement` | `name`, `achievement` | Unlock an achievement once |
| `GET /v1/achievements` | None | List all achievements for this game |
| `GET /v1/leaderboard` | Optional `?limit=25&offset=0` | List personal bests in rank order |

### Look up and confirm a name

For `GET /v1/player?name=Alex`, the API returns `ALEX`. This name is known
elsewhere in the jam and has yet to play the current game.

```json
{
  "name": "ALEX",
  "exists_in_jam": true,
  "played_this_game": false,
  "progress": null,
  "highscore": null
}
```

If `played_this_game` is true and the player says this is their first visit,
offer to check another name. If the player accepts the name, you can count
them immediately by posting this body to `/v1/player/confirm`.

```json
{ "name": "Alex" }
```

The response has the same fields as a lookup. A newly confirmed player has
zero progress and no personal best.

```json
{
  "name": "ALEX",
  "exists_in_jam": true,
  "played_this_game": true,
  "progress": 0,
  "highscore": null
}
```

You can skip confirmation. The first accepted result counts the player,
even at zero progress. Invalid submissions leave participation unchanged.
Successful writes return HTTP 200. If a response gets lost, you can repeat
the request. A result already saved returns `updated: false`.

### Submit a personal best

Choose the [unit and ranking](03-scoring.md#personal-best) before the first
high score in either environment. For a race timed in milliseconds, send
1:23.456 to `POST /v1/highscore` as an integer.

```json
{ "name": "ALEX", "value": 83456 }
```

The response contains the personal best retained by the server.

```json
{ "updated": true, "highscore": 83456 }
```

### Unlock and list achievements

Send the exact ID from the dashboard to `POST /v1/achievement`.

```json
{ "name": "ALEX", "achievement": "first_win" }
```

The first unlock returns the following response. A retry leaves `unlocked`
true even when `updated` is false.

```json
{ "updated": true, "achievement": "first_win", "unlocked": true }
```

For `GET /v1/achievements`, the identifier in each definition is the value
to send when awarding an achievement. A game with no definitions returns
an empty array in the same envelope.

```json
{
  "achievements": [
    { "achievement": "first_win", "name": "First win", "description": "Win a round." }
  ]
}
```

### Leaderboard response

`GET /v1/leaderboard?limit=25&offset=0` returns the game's personal bests.
Default to 25 entries, allow 1–100 per request and require a nonnegative
offset. Rank across the whole board before slicing it into pages. Ties
retain their rank across page boundaries.

```json
{
  "unit": "time_ms",
  "direction": "lower",
  "total": 2,
  "entries": [
    { "rank": 1, "name": "ALEX", "value": 83456 },
    { "rank": 2, "name": "SAM", "value": 91200 }
  ]
}
```

### Limits and errors

Each game gets 600 requests per environment in a 60-second window
starting with its first authenticated request. Replacing a key or revoking
it and creating another keeps the current count. Preflight requests are free.
The counter is shared across workers in PostgreSQL. JSON bodies are limited
to 4 KiB. Browser games can read the response body and `Retry-After` across
origins. Omit cookies and avoid storing keys in the query string.

Each game can have up to [five achievements](03-scoring.md#achievements)
and [1,000 player names per environment](02-players.md#lookup-and-confirmation).
If a game is full, existing players can continue to submit results.

Use the following envelope for game API errors. Clients branch on the
stable code. Treat the message as diagnostic text.

```json
{ "error": { "code": "invalid_input", "message": "Progress must be an integer from 0 to 100." } }
```

| HTTP | Code | Client action |
| --- | --- | --- |
| 400 | `invalid_input` | Correct the input or unknown achievement ID |
| 401 | `invalid_key` | Check the game key |
| 403 | `name_unavailable` | Offer a different name |
| 403 | `player_limit` | Continue playing without saving a new name |
| 404 | `not_found` | Check the URL |
| 405 | `method_not_allowed` | Check the HTTP method |
| 413 | `body_too_large` | Reduce request size |
| 429 | `rate_limited` | Wait for the number of seconds in `Retry-After` |
| 500 | `internal_error` | Retry a limited number of times without exposing server details |

### Versioning

During 0.1.0, `/v1/` is a draft URL prefix. Breaking changes are allowed.
Update examples, generated files and tests together whenever the contract
changes. Developers may need to download a new integration file.

## Acceptance checks

- [ ] A lookup for a valid unused name returns both flags false. Invalid names result in a validation error.
- [ ] Confirming `alex` and submitting results for `Alex` updates one player. Lookups and leaderboards return `ALEX`.
- [ ] Duplicate writes preserve the outcome, including after an interrupted response.
- [ ] An invalid or revoked key cannot read or write game data. A caller cannot override the game or environment selected by the key.
- [ ] A key cannot unlock an achievement belonging to another game, reset results or change settings.
- [ ] Exceeding the rate limit returns HTTP 429. Validation, authentication and rate-limit errors are readable by browser games.
- [ ] Normal play and website administration use separate routes and authentication mechanisms.
- [ ] Each result endpoint accepts a first valid write without a confirmation call. A rejected first write leaves lookup flags unchanged.
- [ ] Achievement lookup uses the stable identifier after a display name change. Neither interface language affects the JSON contract.
- [ ] Paging preserves shared ranks. An excessive page size, oversized body and exhausted quota return 400, 413 and 429 respectively.
