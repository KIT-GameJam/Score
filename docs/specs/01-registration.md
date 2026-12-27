# S01 · Jams, registration and keys

[Specifications](README.md)

A developer signs in with itch.io, selects a jam and registers one game.
The registration is immediately available without administrator approval.
The developer is its sole owner for the initial release. Participation in
an external itch.io jam is not checked initially.

The [sign-in flow](../deployment.md#organizer-access-and-sign-in) uses a
server-side session and itch.io's numeric user ID. A changed username
updates the display name. Matching a local account's username never
grants access to that account. The profile request is the only itch.io
API access required.

The dashboard lets owners configure their game, achievements, high-score
unit and sorting direction. It offers [integration downloads](05-integrations.md)
and two game keys using the same API.

Keep the selected jam visible even when two games have the same title.
Open the achievement form on demand, keep the draft after a validation
error and return focus to the initiating button after saving or cancelling.
Keep development reset options in a separate expandable section and ask
for confirmation before resetting results.

Each achievement has a developer-defined identifier unique within the
game. Display text can change without invalidating existing clients. Follow
the [scoring rules](03-scoring.md) when changing units or direction.

| Key | Data visibility | Who can reset results |
| --- | --- | --- |
| Development | Isolated test data, excluded from public pages | Owner or global administrator |
| Production | Public standings and statistics | Global administrator only |

The key selects the game and environment. A game key never grants dashboard
permissions. Display each randomly generated key once at creation. Store
only a hash and non-secret metadata. Later views show the environment,
status and a short identifying prefix. A lost key must be replaced.

## Acceptance checks

- [ ] A signed-in developer can register immediately. A second registration by the same developer in the same jam fails.
- [ ] The same developer can reuse a game title in another jam with independent keys and results.
- [ ] Another developer cannot change the game's settings, manage keys or reset test data.
- [ ] Reloading the dashboard never reveals the full key. Replacing a key invalidates the previous one and preserves results.
- [ ] An owner can edit achievement text while keeping the same identifier. Duplicate identifiers in one game are rejected.
- [ ] Switching keys changes the data environment without changing the API URL.
- [ ] Resetting development data leaves production progress, personal bests, unlocks and rarity untouched.
- [ ] Registration and scoring continue independently of physical sites and submission deadlines.
