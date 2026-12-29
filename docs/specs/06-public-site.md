# S06 · Public website and live standings

[Specifications](README.md) · [Scoring](03-scoring.md)

Visitors select a jam, browse its games and see the combined progress
leaderboard. A game's page shows its own high scores in the selected unit
and its achievements with unlock rates. Public reads require no account.
Screenshots, external game links and presentation mode are outside the
initial scope.

## Player pages

Link each displayed name to a public page scoped to its jam. Show the
uppercase name, jam total and a breakdown by game with progress, personal
bests in the game's units and unlocked achievements. Make it clear that
multiple people can share an arcade name. Anyone can view these pages
without signing in. Use only visible production records.

## Interface

Use itch.io as a reference for a simple, readable layout with clear links,
compact lists and prominent scores. Keep the public site and developer
dashboard usable on small screens. Provide English and German interface
text, including validation, empty states and errors. Format numbers for
the selected language. Preserve developer-supplied text, identifiers and
player names when switching languages.

In light mode, use the Mist palette with a pale grey page, a white header
and red links. In night mode, use charcoal for both the page and header.
Keep table headers neutral and row dividers subtle. Follow the device
setting until the visitor uses the toggle beside the language switch.
Remember their choice across the public site, dashboard and API docs.

The directory lists jams and counts. Each jam's leaderboard offers optional
scoring help and a [registration link](01-registration.md) for that jam.
Signed-in owners see a link to manage their game instead. Align numeric
results for comparison and keep player and
game names recognizable as links. On narrow screens, keep each player's
progress, personal best and achievements together under the game title.
Show the unit as players see it, for example metres for distances stored
in centimetres. Keep the exact unlock counts beside rounded percentages.

Start by polling visible leaderboards about every three seconds. Refresh
without a page reload, preserve the current view and retry after temporary
failures. Report delayed updates and clear the message after recovery.
Successful refreshes are silent. Standings remain available and continue
changing after the jam.

## Acceptance checks

- [ ] A game can appear in separate jams with independent results under the same title.
- [ ] A new production result appears on the next successful refresh without manual navigation.
- [ ] The public site never displays test names, results or unlocks.
- [ ] Results for `alex`, `Alex` and `ALEX` appear under one uppercase name, `ALEX`, on both jam and game leaderboards.
- [ ] The unit and order on each game's page match the dashboard configuration.
- [ ] A failed refresh preserves the last good standings and indicates that updates are delayed.
- [ ] A jam without games and a game without results both have a clear empty state.
- [ ] Selecting a name from either board opens its page in the current jam. The same name in another jam has independent statistics.
- [ ] A player with only an achievement has a page showing the unlock without inventing a high score.
- [ ] Tied players share a rank and the next rank skips the tied positions.
- [ ] Both languages cover public and dashboard flows. Switching languages keeps the current jam, game or player.
- [ ] Switching modes keeps the current view and form entries. Reloading restores the selected mode when browser storage is available.
