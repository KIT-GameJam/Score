# Deploy Score on one Linux server

For a new server, follow [Host a jam](host-a-jam.md) to generate `.env`,
create a jam and test a score. The steps below cover manual setup and
maintenance.

The [Compose project](../compose.yaml) runs PostgreSQL 19, a one-shot
schema setup job, Gunicorn and Caddy. Caddy serves the compiled Angular
site and forwards the website API, admin and game API to Django. Only
Caddy publishes ports. Both hosts use the same server.

**Existing PostgreSQL 17 installation?** Read the
[upgrade steps](#moving-from-postgresql-17) before starting this revision.
The new database starts empty unless you restore a backup.

## First start

1. Install Docker Engine and the Docker Compose plugin. Use a fresh checkout
   of this repository. No host Python, Node.js or database installation is
   needed for the deployed services.
2. [Choose two unused names](host-a-jam.md#1-choose-the-website-and-api-hostnames) and
   [configure and check DNS](host-a-jam.md#3-add-the-dns-records).
   Make TCP ports 80 and 443 reachable for
   [Caddy's automatic HTTPS](https://caddyserver.com/docs/automatic-https).
3. From the repository root, create a private `.env` file. Skip this step if
   one already exists. This example uses a POSIX shell and OpenSSL.

```sh
(
  set -euC
  umask 077
  secret=$(openssl rand -hex 48)
  password=$(openssl rand -hex 32)
  {
    echo 'SITE_HOST=score.example.org'
    echo 'API_HOST=api.example.org'
    echo 'ITCH_CLIENT_ID='
    printf 'DJANGO_SECRET_KEY=%s\n' "$secret"
    printf 'POSTGRES_PASSWORD=%s\n' "$password"
  } > .env
)
```

Replace the example hosts with your DNS names. Use bare hostnames without
schemes, ports or paths. Keep the two random values private and stable
between deployments. Compose reads the file. Shell variables of the same
name take precedence. Run the following in a shell without stale overrides.

```sh
docker compose config --quiet
docker compose up --build --wait --wait-timeout 180
docker compose exec app python manage.py check --deploy --fail-level WARNING
docker compose exec app python manage.py createsuperuser
```

The migration service should exit successfully. Caddy may need a little
longer to obtain certificates after Compose reports a healthy stack.
On a fresh database Django creates the initial schema for the custom user,
scores, moderation, admin and sessions. A database from the previous admin
skeleton needs a separate fresh volume. Preserve any previous data before
making schema changes during 0.1.0.

## Organizer access and sign-in

Sign in at `https://<SITE_HOST>/admin/` with the administrator you created.
Follow the browser instructions in [Create a practice jam](host-a-jam.md#6-create-a-practice-jam)
to register a game. To delegate global administration, create a group
with the `moderation.manage_results` permission and give its members staff
access. See [moderation and export](specs/07-moderation.md).

To enable developer sign-in now or later, register an application in
[itch.io OAuth settings](https://itch.io/user/settings/oauth-apps) with
`https://<SITE_HOST>/auth/callback` as its exact callback URL. In `.env`,
set `ITCH_CLIENT_ID` to the application's client ID and run
`docker compose up --wait` again. Use a separate client for local
development with the callback `http://localhost:4200/auth/callback`.
Django's development server reads the client ID from the process environment.

Score uses the [authorization code flow](https://itch.io/docs/api/oauth)
with PKCE and requests only `profile:me`. The callback checks the session
state, exchanges the code and reads the
[public profile](https://itch.io/docs/api/serverside).
Score retains the numeric itch.io identity and username, then discards the
access token. Neither an itch.io API key nor a client secret is needed.
Leaving the client ID blank disables the sign-in link. Public standings,
admin and key-authenticated games continue to work.

## Acceptance checks

- The website root lists the new jam. A direct load of a jam URL also works.
  The website host returns 404 for `/v1/player` and `/health`.
- On the game host, `GET /health` returns `{"status":"ok"}`. The paths
  `/admin/` and `/api/session` return 404. An unauthenticated
  `GET /v1/player?name=Alex` returns 401 with code `invalid_key`.
- If itch.io sign-in is enabled, try it in a separate browser session.
  Register a game and create a development key.
- Use a development key with the
  [browser fixture](../integrations/testing.md#https-and-itchio-release-check).
  Check that development results never appear on public pages. Revoke
  temporary keys after testing.
- Follow the [Django deployment checklist](https://docs.djangoproject.com/en/6.1/howto/deployment/checklist/).
  Gunicorn logs paths without query strings. Keep logs private. Reconsider
  HSTS subdomains and preloading only when the final domains are known.

## Updates and recovery

Back up `.env` and database contents securely before replacing images.
For a [PostgreSQL custom-format backup](https://www.postgresql.org/docs/19/app-pgdump.html),
use a private directory outside the checkout. For example, on the host run

```sh
umask 077
docker compose exec -T db pg_dump -U score -d score -Fc > "$HOME/score-$(date -u +%Y%m%dT%H%M%SZ).dump"
```

Keep a copy off the server and test restoring into an empty, isolated
database before relying on it. Jam exports intentionally omit account,
key and audit data. They cannot restore a deployment. Preserve the named
PostgreSQL and Caddy volumes. Changing the password in `.env` alone does
not change an initialized PostgreSQL account.

After reviewing version-specific changes, check out the desired revision
and run `docker compose up --build --wait --wait-timeout 180`. If
`Caddyfile` changed, also run
`docker compose up --no-deps --force-recreate --wait proxy`. This reloads
the bind-mounted configuration even when the image is unchanged and keeps
the certificate volumes. Repeat the checks above.

If startup fails, inspect `docker compose ps -a` and
`docker compose logs --tail 100 migrate app proxy db`. Avoid publishing
raw logs. Keep the previous revision and its matching backup until the
new version has been verified.

## Moving from PostgreSQL 17

The [PostgreSQL image](https://hub.docker.com/_/postgres) now uses a
versioned data directory under `/var/lib/postgresql`. Compose mounts
`postgres19_data` there and leaves the previous `postgres_data` volume
untouched. Never point PostgreSQL 19 at the old data directory.

For a fresh 0.1.0 installation, follow [First start](#first-start). To
keep results from the same Score schema, use a
[logical backup and restore](https://www.postgresql.org/docs/19/upgrading.html).
Test with a copy first. Stop if any command fails.

1. With the **old checkout** and PostgreSQL 17 running, stop writes and
   make a private backup. Save the old revision and `.env` separately.
   Record the two counts printed below for comparison after the restore.

```sh
dump="$HOME/score-pg17-$(date -u +%Y%m%dT%H%M%SZ).dump"
(
  set -euC
  umask 077
  docker compose stop proxy
  docker compose exec -T app python manage.py shell -c 'from jams.models import Game, Participation; print(Game.objects.count(), Participation.objects.count())'
  docker compose stop app
  docker compose exec -T db pg_dump -U score -d score -Fc > "$dump"
  docker compose exec -T db pg_restore --list < "$dump" > /dev/null
  docker compose stop db
)
```

2. Check out the new revision. Keep the same Compose project and `.env`.
   In the same shell, start **only the database**. The empty database
   check below stops the restore if there are already tables. Investigate
   any failure before proceeding.

```sh
(
  set -eu
  docker compose up --wait --wait-timeout 120 db
  tables=$(docker compose exec -T db psql -U score -d score -Atc "SELECT count(*) FROM pg_tables WHERE schemaname = 'public'")
  test "$tables" = 0
  docker compose exec -T db pg_restore -U score -d score --exit-on-error --single-transaction < "$dump"
  docker compose up --build --wait --wait-timeout 180 app
  docker compose exec -T app python manage.py check --deploy --fail-level WARNING
  docker compose exec -T app python manage.py shell -c 'from jams.models import Game, Participation; print(Game.objects.count(), Participation.objects.count())'
)
```

3. Check that the restore and deployment check succeeded. Compare both
   counts with step 1. Only reopen traffic once both counts match.

```sh
docker compose up --build --wait --wait-timeout 180 proxy
```

Keep both volumes and the backup until verification is complete. For
rollback before any new writes, stop the new services, restore the previous
checkout and `.env`, and start the previous stack with the same project
name. PostgreSQL 17 will use its original volume. Never use `down -v`
on data you want to retain.
