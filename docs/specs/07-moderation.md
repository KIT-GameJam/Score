# S07 · Administration and moderation

[Specifications](README.md) · [Registration and permissions](01-registration.md)

One group of administrators manages all jams. Administrators create jams,
inspect records, remove inappropriate entries and reset individual games.
Keep the interface simple. Owners can reset their own development data.
Production resets and moderation are reserved for global administrators.

Use soft deletion for removals and resets. Record the actor, time, scope
and affected records in an audit log, including each reversal. Preserve
enough state to undo an action without storing every score submission.
Exclude removed data from public pages, game reads, rankings and rarity.

Offer a high-score-only reset for unit or direction changes as well as a
full game reset. Enforce the same permissions on both. Show the affected
game, environment and scope before confirmation.

## Proposed rules for returning players

- Removing a player reserves the uppercase name in its jam and environment
  until an administrator restores it. Keep the uniqueness constraint across
  removed rows. Respond to game lookups and writes with `name_unavailable`
  without disclosing the old record. Other jams remain independent.
- A full game reset clears active participation, progress, personal bests
  and unlocks for that game and environment. The name can play again.
  Until then `played_this_game` is false and the player is excluded from
  that game's rarity denominator. Participation elsewhere remains intact.
- A high-score-only reset leaves participation and rarity unchanged.
- If an undo conflicts with new results or a unit change, block automatic
  restoration and show the conflict for administrator review.

## Exports

Global administrators can export jam and game results in CSV and JSON.
Include the scope, player names, progress, integer personal bests with
their unit identifiers and achievement unlocks. Exclude credentials,
sessions and private account information. Keep test data separate.

## Acceptance checks

- [ ] An administrator can manage any jam. A developer cannot moderate production records.
- [ ] Removing an entry excludes its effects from applicable standings and statistics. Restoring it includes them again.
- [ ] A game reset clears results for the selected game and environment without deleting game configuration or affecting other games.
- [ ] An administrator can undo a reset and inspect the action and reversal.
- [ ] Ending a jam does not freeze results or archive its games.
- [ ] Both export formats cover the same selected results and contain no keys or account secrets.
- [ ] A high-score-only reset preserves participation, progress, unlocks and other boards.

## Open decisions

- Define how undoing a reset reconciles results received since the reset.
  Avoid silently overwriting newer results or mixing incompatible units.
- Consider a reversible manual closure for moderation only.
