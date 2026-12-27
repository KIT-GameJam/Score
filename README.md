# Score · 0.1.0

Score is the working title for an open-source game jam leaderboard service.
Each game contributes up to 100 points to the jam standings. Players share
arcade names across games and can see their progress, personal bests and
achievements without registering.

The Django service includes registration, keys, progress, high scores,
achievements and a [game API](docs/specs/04-game-api.md). The web dashboard
and public standings are still in development.

- [Concept](CONCEPT.md)
- [Feature specifications and acceptance checks](docs/specs/README.md)
- [Architecture and deployment design](ARCHITECTURE.md)
- [Godot, Unity and Python integration guide](integrations/README.md)
- [Contributing and required bot attribution](CONTRIBUTING.md)
- [Implementation issues](https://github.com/KIT-GameJam/Score/issues)

## Development

Use Python 3.14 in a virtual environment. Opt in to local settings with
`$env:SCORE_ENV = "development"` in PowerShell or
`export SCORE_ENV=development` in a POSIX shell. Without that setting,
Django requires production configuration. From the repository root run

```sh
python -m pip install -r requirements.txt -r requirements-dev.txt
python manage.py migrate
python manage.py test
python manage.py runserver
```

The development server uses SQLite. The website host serves Django admin
at `http://localhost:8000/admin/`. The API health check at
`http://api.localhost:8000/health` checks database connectivity.

During 0.1.0, breaking changes are expected. Use a fresh database for the
custom user model and initial schema. Keep any existing database you need
separately. There is no upgrade path from the previous admin skeleton.

### Try the API

1. Run `python manage.py createsuperuser` and sign in to the website admin.
2. Add a jam and a game. Select the jam and an owner, then note the game's ID.
3. Use `python manage.py issue_game_key GAME_ID development` in a private
   terminal. Replace `GAME_ID` with that number. Save the key securely when
   it is shown. Only its prefix and hash are retained. Pass `--replace` to
   revoke the current key and issue another without losing results.
4. With the development server running, try this in a second terminal.
   The example prompts for the key without storing it in shell history.

```python
import getpass
import json
from urllib.request import Request, urlopen

headers = {"X-API-Key": getpass.getpass("Development key? "),
           "Content-Type": "application/json"}
base = "http://api.localhost:8000/v1/"
for path, body in [("player?name=Alex", None),
                   ("progress", b'{"name":"Alex","progress":35}')]:
    with urlopen(Request(base + path, data=body, headers=headers), timeout=5) as reply:
        print(json.load(reply))
```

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
```

[CI](.github/workflows/ci.yml) runs these checks on pull requests and pushes
to main. It validates Compose and Caddy, builds the Docker images, starts
the app with a disposable PostgreSQL database and runs Django checks and
tests, including the admin login page and its collected stylesheet. It uses
a standard Ubuntu runner without deployment credentials.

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
