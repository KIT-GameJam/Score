# Score architecture

Score is a Django monolith with an Angular website. The
[product concept](CONCEPT.md) and [specifications](docs/specs/README.md)
describe the expected behavior. See the [deployment guide](docs/deployment.md)
for the two hostnames, application configuration and first launch.

During **0.1.0**, breaking changes are allowed across the schema, API and
generated files. Target fresh databases without maintaining upgrade migrations.
Redeploy in place only when the schema is unchanged. For rollback, use
the [backup and its matching revision](docs/deployment.md#restore-a-backup-or-roll-back-a-schema-change).
Use Django's built-in schema setup for authentication, sessions and admin.

## Deployment and request routing

On a Linux server running Docker Compose, Caddy terminates HTTPS, serves
the Angular build and routes requests to one Django application running under
Gunicorn via WSGI. PostgreSQL holds the persistent data. Domain names are still open.

| Host and path | Consumer | Access |
| --- | --- | --- |
| Website host, public and dashboard pages | Visitors and developers | Angular, TypeScript, Material and SCSS |
| Website host, `/api/` | Angular | Public reads or Django sessions with CSRF protection for changes |
| Website host, `/admin/` | Global administrators | Django admin with staff permissions |
| Game API host, `/v1/` | Native and browser games | Game key scoped to one registration and environment |

Both APIs use Django Ninja. Each host exposes only its own routes. Account
management, the itch.io authorization code flow with PKCE and moderation
stay on the website host. The game API accepts cross-origin requests without cookies.
See [browser integration](docs/specs/05-integrations.md).

Caddy [buffers and limits uploads](docs/deployment.md#proxy-and-sign-in-limits)
before they occupy a Gunicorn thread. Missing assets return 404. Page
routes fall back to Angular. PostgreSQL shares sign-in counters between
workers. An anonymous itch.io session expires with the sign-in attempt.

WhiteNoise serves admin assets on the website host. The image build runs
`collectstatic` with production storage and temporary build settings to
generate its manifest without needing runtime credentials or a database.
Only `SCORE_ENV=development` enables debug settings. Production errors go
to the container logs.

## Shared application logic

Both APIs and the admin panel use the same Python services for registration,
progress, high scores, achievements and moderation. Keep API parsing and
presentation separate from these rules. A dashboard action can invoke the
same service directly without an HTTP call to the game API.

| Record | Scope and invariant |
| --- | --- |
| Developer | Identified by an itch.io account |
| Jam | Independent set of games, names and standings |
| Game registration | Unique owner and jam pair |
| Game key | Stored as a hash, resolves to one registration and development or production |
| Player | Unique uppercase name within a jam and environment |
| Participation | One record per player and game in the same jam and environment |
| Achievement | Stable identifier unique within a game, separate from display text |
| Unlock | Unique pair of participation and achievement from that game |
| Moderation action | Actor, scope and enough information to undo the change |

The shared player service validates [name input](docs/specs/02-players.md)
and converts ASCII letters to uppercase before every lookup or write.
PostgreSQL enforces the stored format and uniqueness within the jam and
environment.

`jams.User` extends Django's `AbstractUser` and is the project's
`AUTH_USER_MODEL`. Arcade names are separate from developer accounts.
Django uses an initial migration for the fresh schema, including the
swappable user dependency required by the admin.

Create participation explicitly or atomically with the first accepted result.
Store best progress and an optional integer personal best on the participation
record. Enforce uniqueness and the 0–100 progress range
in PostgreSQL. Apply updates atomically so concurrent requests cannot lower
progress, replace a better result or award an achievement twice.

Development and production may share game configuration. Their player
records, results, unlocks and aggregates must stay isolated. Derive the
environment from the key on every game request.
Recheck the key under the game lock before accepting a write. Carry the
request counter forward when the owner changes a key, including after
revocation. Disabling an owner suspends the owner's game keys.

## Read and update strategy

Use soft deletion with an audit log for reversible moderation. Share the
active-record filters across game reads, player pages, standings and exports.
Compute competition ranks from score values alone, then order tied names
for display. Calculate rarity from distinct participating names per game.
At the expected scale of up to 40 games, start with indexed PostgreSQL
queries and poll visible leaderboards about every three seconds. Rank
the full board before filtering by name and returning a page of at most
100 rows. Measure before adding caching or push notifications.
The public website uses only production data. Localize the public site
and dashboard in English and German. Keep API values and identifiers
independent of display language.

## Development and verification

The backend, Angular source, integration templates and deployment files
share the repository. CI uses pip, Ruff, Django's test runner, pnpm, Vitest
and Playwright. PostgreSQL exercises concurrent first writes, ranking,
key rotation, rate counting and reversible moderation. Local SQLite runs
the remaining backend tests without requiring Docker.

The [browser smoke test](tests/browser/smoke.py) runs the production images
and separate HTTPS origins for a sandboxed game and its parent page. It
checks successful writes, readable failures, language switching, live
updates, key display, resets and client downloads. Run the separate
[integration checks](integrations/testing.md) before release.
