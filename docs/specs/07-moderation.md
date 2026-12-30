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
game, environment and scope before confirmation. If no results match,
leave the audit log unchanged and tell the administrator there is
nothing to reset.

## Operating the admin

Use the website's `/admin/` with a superuser or an active staff account
granted `moderation.manage_results`. One global Django group with that
permission can manage every jam. This permission does not grant account
management. The dashboard remains limited to the owner's own development
resets even if the same user has admin access.

Select one record in the relevant admin list, choose an action and review
the confirmation page. Remove a jam, game, player, participation,
achievement definition or individual unlock. Hiding a parent hides its
children without erasing them. For a reset, select one game, then choose
the environment and scope. To reverse a change, select the original row
in **Moderation → Actions** and choose **Undo an action**. Every reversal
adds its own audit entry. Direct edits and physical deletion are disabled.

### Undoing a high-score reset

**High scores only** clears personal bests for one game and environment.
**Undo** fills in missing scores on the original entries. It keeps any
newer score, even if the old one was better, and skips removed entries.
The administrator sees how many scores were restored and skipped.

For example, Alice has 90 and Bob has 70. After a reset, Alice scores
20 and Bob has yet to play again. Undo keeps Alice's 20, restores Bob's
70 and reports **1 restored, 1 skipped**. Both original scores remain
in the audit log. The reversal lists the participation IDs it skipped.
Each reset can be undone once, even if all scores were skipped.

## Rules for returning players in 0.1.0

- Removing a player reserves the uppercase name in its jam and environment
  until an administrator restores it. Keep the uniqueness constraint across
  removed rows. Respond to game lookups and writes with `name_unavailable`
  without disclosing the old record. Other jams remain independent.
- A full game reset clears active participation, progress, personal bests
  and unlocks for that game and environment. The name can play again.
  Until then `played_this_game` is false and the player is excluded from
  that game's rarity denominator. Participation elsewhere remains intact.
- A high-score-only reset leaves participation and rarity unchanged.
- A hidden player's personal best still blocks changes to the score
  unit or ranking direction. Both reset options include hidden players
  so that restoring a name cannot bring back an incompatible score.
- If the unit or ranking direction changed, block restoration of scores.
  Undo newer nonempty resets of that game and environment first.
- Undoing a high-score-only reset preserves progress and unlocks gained
  in the meantime. A full reset must still be undone as a whole. If an
  affected player has rejoined, block that undo. Never overwrite a
  replacement participation or re-awarded unlock when undoing a removal.
  Restore hidden parents before their children.

## Exports

Global administrators can export jam and game results in CSV and JSON.
Include the scope, player names, progress, integer personal bests with
their unit identifiers and achievement unlocks. Exclude credentials,
sessions and private account information. Keep test data separate.

Select one jam or game in admin and use **Export results as CSV or JSON**.
Choose an environment explicitly. JSON includes `scope` and `results`.
CSV repeats the scope per row, uses an empty cell for a missing personal
best and encodes achievement identifiers as a JSON array. Both filenames
identify the scope even for an empty export. One row represents one
visible participation, including a confirmed name with zero progress.

## Acceptance checks

- [ ] An administrator can manage any jam. A developer cannot moderate production records.
- [ ] Removing an entry excludes its effects from applicable standings and statistics. Restoring it includes them again.
- [ ] A game reset clears results for the selected game and environment without deleting game configuration or affecting other games.
- [ ] An administrator can undo a reset and inspect the action and reversal.
- [ ] Ending a jam does not freeze results or archive its games.
- [ ] Both export formats cover the same selected results and contain no keys or account secrets.
- [ ] A high-score-only reset preserves participation, progress, unlocks and other boards.
- [ ] Undo restores still-missing personal bests, keeps newer ones and reports both counts.

## Open decisions

- Consider a reversible manual closure for moderation only.
