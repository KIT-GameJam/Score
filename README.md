# Score · 0.1.0

Score is the working title for an open-source game jam leaderboard service.
Players use the same arcade name across games in a jam. They can earn up
to 100 points per game and see their progress, personal bests and
achievements without registering. Developers sign in with itch.io.
Organizers create jams and moderate results in Django admin.
Each game can define five achievements and accept up to 1,000 player
names in each of its development and production environments.

- **[Set up Score](docs/setup.md)** — Configure DNS, deploy on Linux and verify the installation.
- **[Add scores to a game](integrations/README.md)** — Use Godot, Unity, Unreal, Python or the [HTTP API](docs/specs/04-game-api.md).
- **[Develop locally](#development)** — Run Django and Angular on your computer.

## Project resources

- [Concept](CONCEPT.md)
- [Feature specifications and acceptance checks](docs/specs/README.md)
- [Architecture](ARCHITECTURE.md)
- [Manual deployment, itch.io setup and backups](docs/deployment.md)
- [Contributing and required bot attribution](CONTRIBUTING.md)
- [Implementation issues](https://github.com/KIT-GameJam/Score/issues)

**Upgrading an existing Compose installation?** PostgreSQL 19 starts on a
new volume. Follow the [PostgreSQL 17 upgrade steps](docs/deployment.md#moving-from-postgresql-17)
before starting the new stack if you want to keep existing results.

## Development

Use Python 3.15 in a virtual environment to match Docker and CI. Python
3.14 also works for local development. Opt in to local settings with
`$env:SCORE_ENV = "development"` in PowerShell or
`export SCORE_ENV=development` in a POSIX shell. Without that setting,
Django requires production configuration. From the repository root run

```sh
python -m pip install -r requirements.txt -r requirements-dev.txt
python manage.py migrate
python manage.py test
python manage.py runserver
```

The development server uses SQLite 3.37 or newer. The website host serves
Django admin at `http://localhost:8000/admin/`. The API health check at
`http://api.localhost:8000/health` checks database connectivity.

During 0.1.0, use a fresh database when the schema changes. Keep any
existing database you need separately. See [updates and recovery](docs/deployment.md#updates-and-recovery)
for same-schema redeployments and restoring a backup with its matching code.

### Start the website

Use Node.js 26.x to match the Docker build. Node.js 24.x from 24.15
onward also works for local development. In a separate terminal run

```sh
cd frontend
npx --yes pnpm@12.31.0 install --frozen-lockfile
npx --yes pnpm@12.31.0 start
```

Open [localhost:4200](http://localhost:4200). The Angular development
server forwards website API, admin and sign-in requests to Django. See
the [frontend guide](frontend/README.md) for type checks and tests.

For local admin access, run `python manage.py createsuperuser` and sign
in at [admin](http://localhost:4200/admin/). The [dashboard](http://localhost:4200/dashboard)
uses the same session. To enable itch.io sign-in locally, see
[Organizer access and sign-in](docs/deployment.md#organizer-access-and-sign-in).

### Try the API

Open the [API reference](http://localhost:4200/docs/api) and choose cURL,
Godot, Unity, Unreal or Python to send a test result. Each endpoint shows the
request and the JSON you should get back.

Use a development key from the dashboard. For backend-only development,
you can also run `python manage.py issue_game_key GAME_ID development`
in a private terminal with an existing game's numeric ID. Save the key
when it is shown. Pass `--replace` to revoke the current key and issue
another without losing results.

With the development server running, try the following Python example.
It prompts for the key without storing it in shell history.

```python
import getpass
import json
from urllib.request import Request, urlopen

headers = {
    "X-API-Key": getpass.getpass("Development key? "),
    "Content-Type": "application/json",
}
base = "http://api.localhost:8000/v1/"
for path, body in [
    ("player?name=Alex", None),
    ("progress", b'{"name":"Alex","progress":75}'),
]:
    with urlopen(Request(base + path, data=body, headers=headers), timeout=5) as reply:
        print(json.load(reply))
```

For a new name, the first response has `played_this_game` set to `false`.
The second shows `progress` at `75`. Run it again and the first response
shows `played_this_game` set to `true`.

If your operating system does not resolve `api.localhost`, map it to
`127.0.0.1` for local development. Use HTTPS for deployed games.

## Moderation

The [admin guide](docs/specs/07-moderation.md#operating-the-admin) covers
the global staff permission, removal, development and production resets,
conflicting results, undo and scoped CSV or JSON exports. A full reset
also clears participation in the selected game and environment.

## Checks and releases

```sh
ruff check .
ruff format --check .
python scripts/check_docs.py
python tests/test_setup.py
python manage.py makemigrations --check --dry-run
python manage.py test
docker build --target checks ./frontend
```

The setup tests need Docker and Compose. They run in temporary directories
and leave the project's `.env` untouched.

[CI](.github/workflows/ci.yml) runs these checks on pull requests and pushes
to main. It [checks the generated clients](integrations/testing.md#automated-checks)
with headless Godot, the .NET SDK and a C++ compiler. It generates a
disposable `.env` with the setup script, validates
Compose and Caddy, builds the Docker images, starts
the app with a disposable PostgreSQL database and runs Django checks and
tests, including the admin login page and its collected stylesheet. It
type-checks and tests Angular, builds the website for Caddy and runs
[Chromium checks](docs/specs/05-integrations.md#browser-checks) over local
HTTPS with separate origins. It also checks proxy failure logs and
[restores a database backup](tests/browser/recovery.py) after a simulated
schema change. It uses a standard Ubuntu runner without
deployment credentials. Real itch.io and engine exports need the separate
[release checks](integrations/testing.md#https-and-itchio-release-check).

Run the [local load test](tests/load/README.md) manually to simulate 40
games and 500 players. See the [results](tests/load/results.md) for
leaderboard and game API timings on two and four logical CPUs.

The deployment check fails on warnings. HSTS applies to the configured
hosts only. Revisit subdomain coverage and preload when the deployment
domains are known. Django sends production errors and tracebacks to stderr.

Keep specifications and their acceptance checks current as features change.
Track work in GitHub Issues, group it by milestone and publish versioned
releases. The final project name is still open.

## License

[MIT No Attribution (MIT-0)](LICENSE) covers all original project materials,
including the backend, frontend, documentation, templates and generated
game integrations. You may modify and distribute the generated files with
your game without including a Score credit or a copy of the license.
Third-party dependencies retain their own licenses.
