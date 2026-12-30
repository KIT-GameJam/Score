# S02 · Player names and participation

[Specifications](README.md) · [Game API](04-game-api.md)

A player is an arcade name shared across games within one jam and data
environment. Anyone can reuse that name. Confirmation records that the name
has played a particular game. It proves neither identity nor ownership.

## Name rules

Validate the original input against the full pattern `[A-Za-z0-9]{3,32}`.
Reject spaces, punctuation and non-ASCII characters before conversion.
Automatically convert ASCII lowercase letters to uppercase and preserve
digits. Use the uppercase name for lookups, confirmation, storage, scoring
and display. For example, `alex7` and `Alex7` both become `ALEX7`.

## Lookup and confirmation

Lookup is read-only. Report both whether the name exists in this jam and
whether it has confirmed participation in this game.

| Example state for `ALEX` | Known in jam | Played this game |
| --- | --- | --- |
| No participation anywhere in this jam | No | No |
| Confirmed in a different game only | Yes | No |
| Confirmed in this game, even at 0% | Yes | Yes |

If the player reports a first visit but the uppercase name has already
played this game, recommend choosing a different name. Explain that reusing
the name shares the existing record. Let the player enter another name,
continue with the shared record or cancel. Repeat the lookup for a new name.
Changing only the capitalization still matches the same record.

Games may confirm explicitly to record play before the player earns anything.
Otherwise the first accepted progress value, high score or unlock records
participation in the same transaction. Both paths count the name once in
that game's achievement statistics. Failed writes leave no new player or
participation record.

Each game accepts **1,000 distinct names per environment**. The first
confirmation or result uses one slot. Lookups are free. A player can keep
playing when the game is full. Moderation and resets preserve the name's
slot so that returning players and restored results cannot exceed the limit.
Other games in the same jam have their own slots.

## Acceptance checks

- [ ] `A01` and 32 ASCII digits pass. `AB`, `A_B`, `A B`, `ÉVA` and a 33-character name fail.
- [ ] Confirming `alex7` and looking up `AlEx7` in the same game returns `ALEX7` with previous play recorded.
- [ ] A first-time player entering an existing name gets a suggestion to choose another name before confirmation. Changing case alone triggers the same warning.
- [ ] Looking up an unused name twice leaves it unused and does not change rarity.
- [ ] Confirming twice creates one participation and preserves any existing results.
- [ ] A first result without prior confirmation sets both lookup flags. Explicit confirmation afterwards preserves that result.
- [ ] An invalid first submission leaves an unused name unknown and does not change rarity.
- [ ] Confirmation in another game changes only the jam-wide existence flag for this game.
- [ ] Reusing a name shares its results within the same jam and environment. Other jams and development data remain independent.
- [ ] Once a game has 1,000 names, the next new name gets `player_limit`. Existing names can still play. No unused jam name is created by a rejected write.
