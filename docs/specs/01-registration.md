# S01 · Jams, registration and keys

[Specifications](README.md)

A developer opens a jam's leaderboard and selects **Register a game**.
The sign-in screen and registration form name that jam. Signing in with
itch.io returns the developer to the same jam. The form asks only for
the game title. An existing registration opens the game settings.
The registration is immediately available without administrator approval.
The developer is its sole owner for the initial release. Participation in
an external itch.io jam is not checked initially.

Jam names, game titles and achievement names need visible text. Reject
Unicode direction overrides and control characters. Allow international
names and emoji.

The [sign-in flow](../deployment.md#organizer-access-and-sign-in) uses a
server-side session and itch.io's numeric user ID. A changed username
updates the display name. Matching a local account's username never
grants access to that account. The profile request is the only itch.io
API access required. Keep the optional numeric jam ID with the server-side
sign-in attempt. A matching cancellation or failure lets the developer
retry for the same jam. The callback never accepts a destination URL.
After fetching the profile, check that the attempt is still current.
Only one callback may complete a given attempt.

Opening the dashboard directly shows a list of jams for a new owner,
opens a single owned game or lists multiple games alongside their jams.
Changing jam starts a fresh form. Match the exact jam ID in the path and
reject matrix parameters on dashboard routes. A missing jam cannot select
another jam or game automatically. A removed game reserves its owner's slot
until restored. Hide its details and disable registration for that owner.

The dashboard lets owners configure their game, achievements, high-score
unit and sorting direction. It offers [integration downloads](05-integrations.md)
and two game keys using the same API.

Keep the selected jam visible even when two games have the same title.
Ask before discarding changes to a registration, game or achievement.
This includes signing out or navigating to another jam. Request a browser
warning for reloads and closing the tab. Saving one form preserves drafts
in the others. If a high score locks the unit and ranking during an edit,
show their saved values and keep the draft title.

Open the achievement form on demand, keep the draft after a validation
error and return focus to the initiating button after saving or cancelling.
Keep controls focused while their requests run and block repeated submissions.
After registration, move focus to the new game's heading.

Place **Reset test results** beside the development key, even when the key
is inactive. The dialog title identifies test results. Show the game,
jam and two choices. Default to **High scores only** each time. Show
what else is cleared when **All test results** is selected. Apply the
selected reset only on confirmation. Clearing personal bests keeps
progress, unlocks and participation. A full reset also clears these so
players count as new to this game. Both preserve the game configuration,
achievement definitions, keys and production data. See the
[undo rules](07-moderation.md).

Each achievement has a developer-defined identifier unique within the
game. A game can have up to five achievements. Show the count, including
hidden achievements, and disable adding more at the limit. Existing
achievements remain editable. Preserve line breaks in descriptions. Display text
can change without invalidating existing clients. Follow
the [scoring rules](03-scoring.md) when changing units or direction.

| Key | Data visibility | Who can reset results |
| --- | --- | --- |
| Development | Isolated test data, excluded from public pages | Owner or global administrator |
| Production | Public standings and statistics | Global administrator only |

The key selects the game and environment. A game key never grants dashboard
permissions. Display each randomly generated key once at creation. Store
only a hash and non-secret metadata. Later views show the environment,
status and a short identifying prefix. A lost key must be replaced.
Disabling an owner suspends both keys. A replacement keeps the current
[request budget](04-game-api.md#limits-and-errors). A write waiting for
the game lock must check that its key is still active before saving.
Creating a key fails if one already exists, even when another tab created
it after the page loaded. Replacing an active key requires confirmation.
Keep the dashboard open until a pending write returns so a newly issued
key can be shown to its owner. Only the **Close** button dismisses the
new key. Escape, clicking outside the dialog, Back and in-app navigation
must leave it visible. Request a browser warning before unloading the page.
After closing, return focus to the key action for that environment.

Time out each dashboard request after 15 seconds. If the connection fails
during a write, ask the owner to check whether the change took effect.
Never retry a write automatically.

## Acceptance checks

- [ ] Starting registration from a jam preserves its ID through sign-in, cancellation and retry. A stale callback cannot redirect a newer attempt.
- [ ] Following the link again after registration opens that jam's game, even if another game has the same title.
- [ ] A signed-in developer can register immediately. A second registration by the same developer in the same jam fails.
- [ ] The same developer can reuse a game title in another jam with independent keys and results.
- [ ] Another developer cannot change the game's settings, manage keys or reset test data.
- [ ] Cancelling navigation during a write, a key reveal or an edit preserves the previous browser history entry.
- [ ] Reloading the dashboard never reveals the full key. Replacing a key invalidates the previous one and preserves results.
- [ ] An owner can edit achievement text while keeping the same identifier. Duplicate identifiers in one game are rejected.
- [ ] Switching keys changes the data environment without changing the API URL.
- [ ] Resetting development data leaves production progress, personal bests, unlocks and rarity untouched.
- [ ] Registration and scoring continue independently of physical sites and submission deadlines.
