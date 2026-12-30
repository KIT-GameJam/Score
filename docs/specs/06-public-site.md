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
Signed-in owners see a link to manage their game instead. List games
alphabetically on jam and player pages, ignoring case and accents.
Align numeric results for comparison and keep player and game names
recognizable as links. On narrow screens, keep each player's
progress, personal best and achievements together under the game title.
Show the unit as players see it, for example metres for distances stored
in centimetres. Keep the exact unlock counts beside rounded percentages.
Preserve line breaks in achievement descriptions.

## Leaderboards

Jam and game leaderboards show up to 100 names per page. Search across
the whole board by any part of a name, ignoring case. Count matching
names and keep each player's rank on the full board, including ties
across page boundaries. Keep the search field available when nothing
matches. If a page no longer has entries, offer a link to the first page.

Keep the page and search in the URL, for example
`/jams/8?page=2&q=alex`. Changing the search returns to page one without
adding a history entry for each edit. Back from a player page restores the
board's page, search and scroll position once the rows load.

Load visible leaderboards immediately. Schedule the first refresh after
three to four and a half seconds so visitors who open a link together
spread their requests out. Refresh every three seconds after that.
Pause in hidden tabs and refresh immediately on return. Preserve the
current view and retry after temporary failures. Report delayed updates
and clear the message after recovery.
Successful refreshes are silent. Keep keyboard focus on a player's link
when their rank changes. Standings remain available and continue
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
- [ ] On both boards, the 101st name is reachable by paging and by searching on the first page.
- [ ] Searching keeps keyboard focus and the global rank. Back from a player restores the same results and scroll position.
- [ ] Both languages cover public and dashboard flows. Switching languages keeps the current jam, game or player.
- [ ] Switching modes keeps the current view and form entries. Reloading restores the selected mode when browser storage is available.
