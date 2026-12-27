# S07 · Administration and moderation

[Specifications](README.md) · [Registration and permissions](01-registration.md)

One group of administrators manages all jams. Administrators create jams,
inspect records, remove inappropriate entries and reset individual games.
Keep the interface simple. Owners can reset their own development data.
Production resets and moderation are reserved for global administrators.

Moderation must be reversible. Record who acted, when, the affected records
and enough information to undo the change. Preserve only personal bests in
normal play. Undoing moderation requires the affected previous state, not
a history of every score submission.

## Acceptance checks

- [ ] An administrator can manage any jam. A developer cannot moderate production records.
- [ ] Removing an entry excludes its effects from applicable standings and statistics. Restoring it includes them again.
- [ ] A game reset clears results for the selected game and environment without deleting game configuration or affecting other games.
- [ ] An administrator can undo a reset and inspect the action and reversal.
- [ ] Ending a jam does not freeze results or archive its games.

## Open decisions

- Choose an export format and which records to include. Exclude credentials.
- Define how undoing a reset reconciles results received since the reset.
  Avoid silently overwriting newer results.
- Consider a reversible manual closure for moderation only.
