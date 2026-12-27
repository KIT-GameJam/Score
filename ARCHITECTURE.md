# Score architecture

This is a proposed design for the [product concept](CONCEPT.md). It describes
the intended system. The [specifications](docs/specs/README.md) define the
behaviors to test as implementation proceeds.

During **0.1.0**, breaking changes are allowed across the schema, API and
generated files. Target fresh databases without maintaining upgrade migrations.
Use Django's built-in schema setup for authentication, sessions and admin.

## Deployment and request routing

Use one Linux server running Docker Compose. Caddy terminates HTTPS, serves
the Angular build and routes requests to one Django application running under
Gunicorn via WSGI. PostgreSQL holds the persistent data. Domain names are still open.

| Host and path | Consumer | Access |
| --- | --- | --- |
| Website host, public and dashboard pages | Visitors and developers | Angular, TypeScript, Material and SCSS |
| Website host, `/api/` | Angular | Public reads or Django sessions with CSRF protection for changes |
| Website host, `/admin/` | Global administrators | Django admin with staff permissions |
| Game API host, `/v1/` | Native and browser games | Game key scoped to one registration and environment |

Use Django Ninja for the two API surfaces. Each host exposes only its own
routes. Keep account management, OAuth callbacks and moderation on the
website host. The game API accepts cross-origin requests without cookies.
See [browser integration](docs/specs/05-integrations.md).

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

Before creating persistent developer records in S01, introduce a project
user model based on Django's `AbstractUser` and set `AUTH_USER_MODEL`.
Keep arcade names separate from developer accounts. The current admin
skeleton uses Django's built-in user on a disposable database.

Create participation explicitly or atomically with the first accepted result.
Store best progress and an optional integer personal best on the participation
record. Enforce uniqueness and the 0–100 progress range
in PostgreSQL. Apply updates atomically so concurrent requests cannot lower
progress, replace a better result or award an achievement twice.

Development and production may share game configuration. Their player
records, results, unlocks and aggregates must stay isolated. Derive the
environment from the key on every game request.

## Read and update strategy

Use soft deletion with an audit log for reversible moderation. Share the
active-record filters across game reads, player pages, standings and exports.
Compute competition ranks from score values alone, then order tied names
for display. Calculate rarity from distinct participating names per game.
At the expected scale of up to 40 games, start with indexed PostgreSQL
queries and poll visible leaderboards about every three seconds. Measure
before adding caching or push notifications. The public website uses only
production data. Localize the public site and dashboard in English and
German. Keep API values and identifiers independent of display language.

## Development and verification

Keep backend, frontend, integration templates and deployment configuration
in one repository. Proposed tools are uv and pytest for Python, pnpm and
Vitest for Angular, and Playwright for browser flows. Run integrity and
concurrency tests against PostgreSQL.

Before committing to the integration design, exercise a browser build from
a different origin over HTTPS. Include a real itch.io embed in release
testing. Verify both successful writes and readable error responses.
