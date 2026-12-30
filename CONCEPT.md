# Score

Score is the working title for an open-source project. [MIT-0](LICENSE)
covers the project and its generated integrations.

Score lets game jam developers add leaderboards and achievements to their
games. Players enter an arcade-style name, compete in individual games and
earn points toward a shared leaderboard for the jam. Score ranks players.
Judging or grading jam entries is outside its scope.

See the [specifications](docs/specs/README.md) for individual features,
acceptance criteria and open decisions. The [architecture](ARCHITECTURE.md)
describes the implementation.

## Game jams

Score supports multiple independent jams. Each jam has its own games, player
names and leaderboards. Physical sites have no bearing on the rankings.

Games often get the most play after the submission deadline. Score continues
accepting scores and updating leaderboards after the jam ends. There is no
archive or automatic closing date. Administrators might eventually be able
to close a jam manually for moderation.

## Participant dashboard

Developers sign in with itch.io single sign-on (SSO). Initially, anyone who
signs in can register one game per jam without administrator approval.
Each registration belongs to one jam. Developers can register the same game
or reuse its name in other jams without a cross-jam uniqueness check.

Each game starts with a single owner. From the dashboard, the owner configures
the game, manages separate development and production keys and downloads an
integration file. Development data is isolated and can be reset by the owner.
Only production data appears on public leaderboards.

Two possible extensions depend on what the itch.io API and its permissions
allow. A jam could be linked to its itch.io counterpart to restrict registration
to participants. The dashboard could also help developers find their submitted
game automatically.

## Players

Players need no account or PIN. Names contain 3 to 32 ASCII letters or digits.
Score automatically converts letters to uppercase. Within a jam, `alex`,
`Alex` and `ALEX` share one record displayed as `ALEX`, including progress,
personal bests and achievements. The same name in another jam starts with
an independent record.

If a player says this is their first time but the name has already played
this game, the game should suggest a different name. The player can still
choose to share the existing record. The game can explicitly confirm the
name, even at zero progress. Otherwise the first accepted result records
participation. Looking up a name never counts as playing.

## Scoring and leaderboards

### Jam leaderboard

Games submit **progress** as an absolute whole percentage from 0 to 100.
Each game contributes its highest reported progress per name to the jam
leaderboard. Lower or equal submissions leave it unchanged. The jam total
is the sum across games and can exceed 100.
Both jam and game leaderboards share ranks for ties, for example 1, 2, 2, 4.

For example, if `ALEX` reaches 60% in one game and 35% in another, the
jam total is 95. A later submission of 40 from the first game leaves the total
at 95. A submission of 80 raises it to 115.

### Achievements

An achievement has a stable, developer-defined identifier such as `first_win`,
a display name and a description. Awarding it again has no effect.

For each achievement, the server shows the percentage of that game's confirmed
players who earned it. If 5 of the game's 20 confirmed names earned it,
the unlock rate is 25%, regardless of how many people played other jam games.

Players can see their unlocks on their jam-specific player page. Achievements
award no points in the first release. Scoring and icons are deferred.

### Per-game high scores

Each game has one leaderboard in its own units, independent of the 100-point
jam contribution. Only the personal best for each name is stored. There are
no separate boards for levels or difficulty settings.

Games submit integers in the smallest supported unit, such as milliseconds.
Developers choose a display unit with a default ranking direction and can
override it. Initial units include points, time, survival time, distance
(longest or shortest), percentage, count and currency. The unit list is
designed to grow. Changing units or direction after submissions requires
resetting the affected high-score board first.

## Game API

Games use their API key to confirm participation, submit progress, award
achievements and report game scores. Score rate-limits requests and trusts
submissions associated with the game's key. The server does not simulate
or verify gameplay.

### Read operations

- Retrieve the game's own leaderboard.
- Check whether a player name exists in the jam.
- Check whether someone has played this game under that name.
- Retrieve the high score for that name in this game.

## Integration files

The dashboard should generate a single file that developers can drop into
their project. They choose the engine and language. The initial targets are
Godot (GDScript or C#), Unity (C#), Unreal Engine (C++) and Python.
The file should read the game key from `.env` or the engine's configuration
so developers can keep credentials out of the generated source. A comment
in the file should show how to check for previous play before confirming a name.

## Public website

Visitors can browse a jam's games, view standings and inspect achievement
rarity. Selecting a name opens its player page for that jam, with the total,
progress per game, personal bests and earned achievements. Leaderboards
refresh automatically about every three seconds.

The public site and developer dashboard support English and German. Use
itch.io as a reference for simple navigation, clear text and compact lists.
Presentation mode, external game links and screenshots are out of scope.

## Administration and moderation

One group of administrators manages all jams. Administrators can create jams,
audit all records, remove entries for moderation and reset a game's results.
Use soft deletion and an audit log so administrators can reverse removals
and resets. Undoing a high-score reset restores missing personal bests
and keeps newer scores. A full reset can only be undone as a whole.
Administrators can export data in CSV and JSON.

## Hosting and scale

Score will run on a public server with separate domains for the website
(including the dashboard) and the API. Domain names are still open. Linux
and Docker Compose are acceptable deployment options. The expected scale
is up to 40 games. Each game supports up to five achievements and 1,000
distinct player names per environment.
