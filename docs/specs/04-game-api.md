# S04 · Game API

[Specifications](README.md) · [Participation](02-players.md) · [Scoring](03-scoring.md)

Use one versioned HTTPS API for all supported engines. The key identifies a
single game and environment. Requests use no website session or cookies.
Rate-limit game traffic and validate all inputs. The server trusts the game's
report of play and cannot establish that the submitted result was earned.

The website's public `/docs/api` page lists the deployment's base URL,
all seven endpoints, request and response examples, units, limits and
error codes in English and German. Opening it needs no game key.

## HTTP contract for 0.1.0

Send the game key in `X-API-Key`. Send POST bodies as `application/json`.
Use only the fields listed for each endpoint. The game and environment
come from the key. URL parameters must occur at most once.

The API accepts lowercase and mixed-case player names on every endpoint.
Apply the [name rules](02-players.md) on the server even when clients have
already converted the input. Return player names in uppercase.

| Method and path | Input | Behavior |
| --- | --- | --- |
| `GET /v1/player?name=ALEX` | Name | Read jam existence, previous play, current progress and personal best without writing |
| `POST /v1/player/confirm` | Name | Confirm participation in this game, including at zero progress |
| `POST /v1/progress` | Name, absolute progress | Keep the highest whole percentage |
| `POST /v1/highscore` | Name, integer in the configured unit | Keep the better value using the configured direction |
| `POST /v1/achievement` | Name, achievement identifier | Unlock once |
| `GET /v1/achievements` | None | List the game's achievement definitions |
| `GET /v1/leaderboard` | None | Read the game's ordered personal bests |

### Example lookup response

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

### Example progress request and response

Send the new absolute value. A separate confirmation request is optional.

```json
{ "name": "ALEX", "progress": 75 }
```

If the previous value was 80, the request succeeds and returns the retained value.

```json
{ "updated": false, "progress": 80 }
```

### First results and retries

Any first accepted result also confirms participation. This includes zero
progress, an integer high score and an unlock by developer-defined ID.
Reject unknown IDs and invalid values before recording any participation.
The examples below show first calls for a name. Successful writes return
HTTP 200. A repeated request that changes nothing returns `updated: false`.
A confirmation returns the same fields as a player lookup after recording play.

```json
{ "name": "ALEX" }
```

**High score.** Send an integer in the [configured unit and range](03-scoring.md).

```json
{ "name": "ALEX", "value": 83456 }
```

The response contains the personal best retained by the server.

```json
{ "updated": true, "highscore": 83456 }
```

**Achievement.** Send the identifier defined by the game owner.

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

Each game key has a shared budget of 600 requests in a 60-second window
starting with its first authenticated request. Preflight requests are free.
The counter is shared across workers in PostgreSQL. JSON bodies are limited
to 4 KiB. Browser games can read the response body and `Retry-After` across
origins. Omit cookies and avoid storing keys in the query string.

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
