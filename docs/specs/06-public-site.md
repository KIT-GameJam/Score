# S06 · Public website and live standings

[Specifications](README.md) · [Scoring](03-scoring.md)

Visitors select a jam, browse its games and see the combined progress
leaderboard. A game's page shows its own high scores in the selected unit
and its achievements with unlock rates. Public reads require no account.
Player profiles, screenshots, external game links and presentation mode are
outside the initial scope.

Start by polling visible leaderboards about every three seconds. Refresh
without a page reload, preserve the current view and retry after temporary
failures. Standings remain available and continue changing after the jam.

## Acceptance checks

- [ ] A game can appear in separate jams with independent results under the same title.
- [ ] A new production result appears on the next successful refresh without manual navigation.
- [ ] The public site never displays test names, results or unlocks.
- [ ] Results for `alex`, `Alex` and `ALEX` appear under one uppercase name, `ALEX`, on both jam and game leaderboards.
- [ ] The unit and order on each game's page match the dashboard configuration.
- [ ] A failed refresh preserves the last good standings and indicates that updates are delayed.
- [ ] A jam without games and a game without results both have a clear empty state.
