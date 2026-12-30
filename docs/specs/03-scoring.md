# S03 · Progress, high scores and achievements

[Specifications](README.md) · [Player participation](02-players.md)

Each game has three independent ways to record results. All calculations
use the game and environment selected by the key.

## Progress

A game sends an absolute integer percentage from 0 to 100. Keep the highest
accepted value per player and game. Sum those values across the jam to rank
players, highest total first. Each game contributes at most 100 points.
A player with 100% in each of 40 games has 4,000 points.

## Ranking

Use competition ranking on both jam and game leaderboards. Rank equals one
plus the number of players with a strictly better value. Sort tied names
alphabetically for stable display without changing their rank.

## Personal best

Each game has one high-score board. Store only the best value per name.
A missing best is distinct from a submitted zero. The first valid submission
sets the best. Later submissions replace it only if strictly better.

Use an extensible catalogue of units. Each entry supplies a stable identifier,
display format, numeric scale and default direction. The owner can override
the direction independently. Use the effective direction for both accepting
a new best and sorting the leaderboard.

Submit, store and compare integers. The 0.1.0 inclusive range is
`-9007199254740991` through `9007199254740991` so browser clients can
represent every allowed value exactly. Convert to localized display values
only when rendering. The following scales apply to the first clients.

| Unit | Integer unit | Input | English display | Default |
| --- | --- | ---: | --- | --- |
| Points (`points`) | Point | 12500 | 12,500 pts | Higher |
| Time (`time_ms`) | Millisecond | 83456 | 01:23.456 | Lower |
| Survival time (`survival_ms`) | Millisecond | 272100 | 04:32.100 | Higher |
| Longest distance (`distance_cm`) | Centimetre | 12550 | 125.50 m | Higher |
| Shortest distance (`shortest_cm`) | Centimetre | 320 | 3.20 m | Lower |
| Percentage (`percentage`) | Hundredth of a percent | 9850 | 98.50% | Higher |
| Count (`count`) | Item | 42 | 42 | Higher |
| Currency (`currency`) | Hundredth of a currency unit | 1250 | 12.50 | Higher |

The percentage preset is independent of whole-number jam progress.
Once a best exists, block changes to the unit or direction until the
affected high-score board is explicitly reset. Check both environments
when the setting is shared. Keep participation, progress and unlocks intact.

## Achievements

Each game can define **five achievements** with a stable developer-supplied identifier
such as `first_win`, a display name and a description. An unlock is
boolean and permanent under normal play. A removed definition still occupies
a slot so an administrator can restore it. Rarity is shown as the percentage
of distinct confirmed names in this game that unlocked the achievement.
With no confirmed players, display an unavailable value rather than divide
by zero.

Show unlocks on [player pages](06-public-site.md) and rarity on game pages.
Defer achievement points. Unlocks have no effect on standings.

## Acceptance checks

- [ ] Progress submissions of 20, 30, 30 and 10 leave progress at 30%. A second game at 80% brings the jam total to 110.
- [ ] Reject negative progress, fractions and values above 100 without changing the existing value.
- [ ] Concurrent updates of 45 and 70 from an initial 20 leave progress at 70%.
- [ ] For submitted values 23, 17 and 21, **Higher is better** retains 23 and **Lower is better** retains 17.
- [ ] A direction override changes both comparison and display order. Adding a display unit requires no change to the comparison logic.
- [ ] A repeated unlock counts once. Five unlocks among 20 confirmed names show 25%, independent of other games and environments.
- [ ] With **Higher is better**, scores of 100, 90, 90 and 80 rank 1, 2, 2 and 4. With **Lower is better**, times of 10, 20, 20 and 30 receive those same ranks.
- [ ] A fractional high score fails validation. An integer zero is distinct from a missing result.
- [ ] Both integer endpoints are accepted. Values one unit outside the range fail before any results or participation are written.
- [ ] Changing a populated board's unit or direction fails until reset. The reset preserves progress and unlocks.
