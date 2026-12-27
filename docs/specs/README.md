# Score specifications

[Concept](../../CONCEPT.md) · [Proposed architecture](../../ARCHITECTURE.md)

Each file covers a feature that can be tracked independently on GitHub.
Use its stable ID and title in issues, link back to the file, and copy the
relevant acceptance checks into smaller tasks. The checkboxes describe
expected behavior. Implementation status will live in GitHub.

| ID | Specification | Depends on |
| --- | --- | --- |
| S01 | [Jams, registration and keys](01-registration.md) | — |
| S02 | [Player names and participation](02-players.md) | S01 |
| S03 | [Progress, high scores and achievements](03-scoring.md) | S02 |
| S04 | [Game API](04-game-api.md) | S01–S03 |
| S05 | [Generated integrations and web exports](05-integrations.md) | S04 |
| S06 | [Public website and live standings](06-public-site.md) | S01–S03 |
| S07 | [Administration and moderation](07-moderation.md) | S01–S03 |

Start with the deployment skeleton and one end-to-end path through S01–S05.
Use a development key to look up a name, confirm participation and submit
progress from an embedded game. This tests browser compatibility early.

## Decisions to settle before the affected features ship

| Topic | Current position |
| --- | --- |
| [Unconfirmed submissions](04-game-api.md) | Proposed default is to require confirmation before recording results. |
| [Units](03-scoring.md) | Set wire precision and currency display. Decide how configuration changes affect existing bests. |
| [Achievement points](03-scoring.md) | Keep separate from progress. Formula and possible second 100-point cap remain open. |
| [Operations](07-moderation.md) | Decide export format and how to reconcile activity after a reset. |

Possible later additions include itch.io jam membership checks, game discovery,
team access, achievement icons and a moderation-only jam closure. None is a
prerequisite for the first playable integration.
