# S04 · Game API

[Specifications](README.md) · [Participation](02-players.md) · [Scoring](03-scoring.md)

Use one versioned HTTPS API for all supported engines. The key identifies a
single game and environment. Requests use no website session or cookies.
Rate-limit game traffic and validate all inputs. The server trusts the game's
report of play and cannot establish that the submitted result was earned.

## Proposed HTTP contract

The paths and JSON field names below are draft choices. Keep the semantics
consistent across generated clients. Send the game key in `X-API-Key`.

The API accepts lowercase and mixed-case player names on every endpoint.
Apply the [name rules](02-players.md) on the server even when clients have
already converted the input. Return player names in uppercase.

| Method and path | Input | Behavior |
| --- | --- | --- |
| `GET /v1/player?name=ALEX` | Name | Read jam existence, previous play, current progress and personal best without writing |
| `POST /v1/player/confirm` | Name | Confirm participation in this game, including at zero progress |
| `POST /v1/progress` | Name, absolute progress | Keep the highest whole percentage |
| `POST /v1/highscore` | Name, value | Keep the better value using the configured direction |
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

After confirming the name, send the new absolute value.

```json
{ "name": "ALEX", "progress": 75 }
```

If the previous value was 80, the request succeeds and returns the retained value.

```json
{ "updated": false, "progress": 80 }
```

**Open decision.** Require explicit confirmation before the first result,
or allow a result to confirm participation implicitly. The proposed default
is explicit confirmation so that a game can resolve a name collision before
writing anything. Generated clients should always confirm first.

## Acceptance checks

- [ ] A lookup for a valid unused name returns both flags false. Invalid names result in a validation error.
- [ ] Confirming `alex` and submitting results for `Alex` updates one player. Lookups and leaderboards return `ALEX`.
- [ ] Duplicate writes preserve the outcome, including after an interrupted response.
- [ ] An invalid or revoked key cannot read or write game data. A caller cannot override the game or environment selected by the key.
- [ ] A key cannot unlock an achievement belonging to another game, reset results or change settings.
- [ ] Exceeding the rate limit returns HTTP 429. Validation, authentication and rate-limit errors are readable by browser games.
- [ ] Normal play and website administration use separate routes and authentication mechanisms.
