# S03 · Progress, high scores and achievements

[Specifications](README.md) · [Player participation](02-players.md)

Each game has three independent ways to record results. All calculations
use the game and environment selected by the key.

## Progress

A game sends an absolute integer percentage from 0 to 100. Keep the highest
accepted value per player and game. Sum those values across the jam to rank
players, highest total first. Each game contributes at most 100 points.
A player with 100% in each of 40 games has 4,000 points.

## Personal best

Each game has one high-score board. Store only the best value per name.
A missing best is distinct from a submitted zero. The first valid submission
sets the best. Later submissions replace it only if strictly better.

Use an extensible catalogue of units. Each entry supplies a stable identifier,
display format, numeric scale and default direction. The owner can override
the direction independently. Use the effective direction for both accepting
a new best and sorting the leaderboard.

| Unit or preset | Example display | Proposed default |
| --- | --- | --- |
| Points | 12,500 pts | Higher |
| Time | 01:23.456 | Lower |
| Survival time | 04:32.100 | Higher |
| Distance, longest | 125.50 m | Higher |
| Distance, shortest | 3.20 m | Lower |
| Percentage | 98.50% | Higher |
| Count | 42 | Higher |
| Currency | 12.50 | Higher |

These examples describe display only. Decide the numeric precision, wire
format and currency label before finalizing clients. Changing direction
after play cannot recover discarded results. A proposed safeguard is to
require an explicit reset before changing how existing values are compared.

## Achievements

Each game defines achievements with a name and description. An unlock is
boolean and permanent under normal play. Rarity is shown as the percentage
of distinct confirmed names in this game that unlocked the achievement.
With no confirmed players, display an unavailable value rather than divide
by zero.

Keep unlocks independent of progress. A separate achievement score may later
contribute up to 100 additional points per game. Its formula and cap remain
open. Do not mix it into the progress leaderboard.

## Acceptance checks

- [ ] Progress submissions of 20, 30, 30 and 10 leave progress at 30%. A second game at 80% brings the jam total to 110.
- [ ] Reject negative progress, fractions and values above 100 without changing the existing value.
- [ ] Concurrent updates of 45 and 70 from an initial 20 leave progress at 70%.
- [ ] For submitted values 23, 17 and 21, the higher-wins board retains 23 and the lower-wins board retains 17.
- [ ] A direction override changes both comparison and display order. Adding a display unit requires no change to the comparison logic.
- [ ] A repeated unlock counts once. Five unlocks among 20 confirmed names show 25%, independent of other games and environments.
