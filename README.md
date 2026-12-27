# Score · 0.1.0

Score is the working title for an open-source game jam leaderboard service.
Each game contributes up to 100 points to the jam standings. Players share
arcade names across games and can see their progress, personal bests and
achievements without registering.

This repository currently contains the specifications and a Django service
skeleton. The product features and Angular interface are planned work.

- [Concept](CONCEPT.md)
- [Feature specifications and acceptance checks](docs/specs/README.md)
- [Architecture and deployment design](ARCHITECTURE.md)
- [Contributing and required bot attribution](CONTRIBUTING.md)
- [Implementation issues](https://github.com/KIT-GameJam/Score/issues)

## Development

Use Python 3.14 in a virtual environment. From the repository root run

```sh
python -m pip install -r requirements.txt ruff==0.14.10
python manage.py migrate
python manage.py test
python manage.py runserver
```

The development server uses SQLite. The website host serves Django admin
at `http://localhost:8000/admin/`. The API health check at
`http://api.localhost:8000/health` checks database connectivity.

During 0.1.0, breaking changes are expected. Start with a fresh development
database when schemas change. Django initializes its built-in tables with
`migrate`. No project upgrade migrations are required yet.

## Checks and releases

```sh
ruff check .
ruff format --check .
python scripts/check_docs.py
```

[CI](.github/workflows/ci.yml) runs these checks on pull requests and pushes
to main. It validates Compose and Caddy, builds the Docker images, starts
the app with a disposable PostgreSQL database and runs Django checks and
tests. It uses a standard Ubuntu runner without deployment credentials.

Keep specifications and their acceptance checks current as features change.
Track work in GitHub Issues, group it by milestone and publish versioned
releases. The final project name is still open.

## License

[MIT No Attribution (MIT-0)](LICENSE) covers all original project materials,
including the backend, frontend, documentation, templates and generated
game integrations. You may modify and distribute the generated files with
your game without including a Score credit or a copy of the license.
Third-party dependencies retain their own licenses.
