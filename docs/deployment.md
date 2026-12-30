# Deploy Score on one Linux server

For a fresh installation, follow [Set up Score](setup.md). This reference
covers manual configuration, access, backups and upgrades.

The [Compose project](../compose.yaml) runs PostgreSQL 19, a one-shot
schema setup job, Gunicorn and Caddy. Caddy serves the compiled Angular
site and forwards the website API, admin and game API to Django. Only
Caddy publishes ports. Both hosts use the same server.

**Existing PostgreSQL 17 installation?** Read the
[upgrade steps](#moving-from-postgresql-17) before starting this revision.
The new database starts empty unless you restore a backup.

## First start

1. [Check server capacity](setup.md#2-check-the-server) and install Docker
   Engine and the Docker Compose plugin. Use a fresh checkout
   of this repository. No host Python, Node.js or database installation is
   needed for the deployed services.
2. [Choose two unused names](setup.md#1-choose-the-website-and-api-hostnames) and
   [configure and check DNS](setup.md#3-add-the-dns-records).
   Make TCP ports 80 and 443 reachable for
   [Caddy's automatic HTTPS](https://caddyserver.com/docs/automatic-https).
3. [Register the itch.io OAuth application](setup.md#register-the-itchio-oauth-application)
   for developer sign-in. Use `https://<SITE_HOST>/` as the homepage and
   `https://<SITE_HOST>/auth/callback` as the callback. Copy the **Client ID**.
4. From the repository root, create a private `.env` file with a POSIX
   shell and OpenSSL. Replace the example hosts before running the block
   and paste the required Client ID at the prompt. If `.env` exists,
   check its `ITCH_CLIENT_ID` directly and keep the existing secrets.

```sh
(
  set -euC
  umask 077
  printf 'itch.io client ID: '
  IFS= read -r client
  case "$client" in
    ''|*[!a-zA-Z0-9._-]*) echo 'Enter the itch.io Client ID.' >&2; exit 1 ;;
  esac
  secret=$(openssl rand -hex 48)
  password=$(openssl rand -hex 32)
  {
    echo 'SITE_HOST=score.example.org'
    echo 'API_HOST=api.example.org'
    printf 'ITCH_CLIENT_ID=%s\n' "$client"
    printf 'DJANGO_SECRET_KEY=%s\n' "$secret"
    printf 'POSTGRES_PASSWORD=%s\n' "$password"
  } > .env
)
```

Keep the two random values private and stable between deployments.
Compose reads the file. Shell variables of the same name take precedence.
Run the following in a shell without stale overrides.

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
To delegate moderation, create a group with the `moderation.manage_results`
permission and give its members staff access. See
[moderation and export](specs/07-moderation.md).

Developer sign-in requires the OAuth application's Client ID. After
changing `ITCH_CLIENT_ID` in `.env`, run `docker compose up --wait` again
and [verify sign-in](setup.md#7-verify-the-installation).

For local development, register a separate OAuth application with the
callback `http://localhost:4200/auth/callback`. Set `ITCH_CLIENT_ID` in
the process environment before starting Django's development server.

Score uses the [authorization code flow](https://itch.io/docs/api/oauth)
with PKCE and requests only `profile:me`. The callback checks the session
state, exchanges the code and reads the
[public profile](https://itch.io/docs/api/serverside).
Score retains the numeric itch.io identity and username, then discards the
access token. Neither an itch.io API key nor a client secret is needed.

## Acceptance checks

- [Verify the installation](setup.md#7-verify-the-installation) from a
  computer outside the server. The website host should return 404 for
  `/v1/player` and `/health`.
- On the game host, `GET /health` returns `{"status":"ok"}`. The paths
  `/admin/` and `/api/session` return 404. An unauthenticated
  `GET /v1/player?name=Alex` returns 401 with code `invalid_key`.
- Follow the [Django deployment checklist](https://docs.djangoproject.com/en/6.1/howto/deployment/checklist/).
  Keep logs private. Reconsider HSTS subdomains and preloading only when
  the final domains are known.

## Proxy and sign-in limits

Caddy accepts HTTP/1.1 and HTTP/2. It [buffers requests](https://caddyserver.com/docs/caddyfile/directives/reverse_proxy#streaming)
before sending them to Gunicorn. The [upload limits](https://caddyserver.com/docs/caddyfile/directives/request_body)
are 4 KiB for the game API and 128 KiB for website forms and requests.
Headers have five seconds to arrive and bodies have ten. Score has no
file uploads. Caddy releases idle upstream connections after five seconds,
before Gunicorn closes them at ten. Keep [Caddy's timeout](https://caddyserver.com/docs/caddyfile/directives/reverse_proxy#the-http-transport)
shorter to avoid reusing a connection as the app closes it.

Gunicorn records paths without queries. [Caddy's logs](https://caddyserver.com/docs/caddyfile/directives/log#filter)
omit request headers and URLs, including on 502 responses. Each container
uses the [Docker local log driver](https://docs.docker.com/engine/logging/drivers/local/)
with up to three 10 MiB files. Check free disk space separately for
database growth and backups.

Keep Gunicorn private. Sign-in limits rely on Caddy
[overwriting forwarded addresses](https://caddyserver.com/docs/caddyfile/directives/reverse_proxy#defaults).
An address gets 10 admin login submissions and 120 itch.io sign-in starts
per minute. People on the same network may share an address. Unfinished
anonymous sign-ins expire after ten minutes. Sign-in traffic also clears
expired sessions. To clear them manually, run
`docker compose exec app python manage.py clearsessions`.

## Updates and recovery

**During 0.1.0, use a fresh database for a changed schema.** Redeploy
in place only when the schema matches. The same migration filenames can
describe different tables in two revisions. Check the actual model and
migration changes. If unsure, keep the old installation intact and test
the new revision in a separate Compose project with fresh volumes.

### Save a recovery point

Run these commands in Bash from the deployed checkout. Choose a quiet
time. Keep the proxy and app stopped until the dump and counts are saved
so both describe the same data. The site stays offline until you restart it.

```bash
set -eo pipefail
backup="$HOME/score-$(date -u +%Y%m%dT%H%M%SZ)"
(
  umask 077
  mkdir "$backup"
  git rev-parse HEAD > "$backup/revision"
  cp .env "$backup/.env"
  chmod 600 "$backup/.env"
  docker compose stop proxy app
  docker compose exec -T db pg_dump -U score -d score -Fc > "$backup/score.dump"
  docker compose exec -T db pg_restore --list < "$backup/score.dump" > /dev/null
  docker compose exec -T db psql -U score -d score -XAtc \
    'SELECT (SELECT count(*) FROM jams_game), count(*) FROM jams_participation' > "$backup/counts"
)
echo "$backup"
```

Store the directory securely off the server. It includes account data
and deployment secrets. Jam exports omit keys, accounts and audit data.
Keep the named volumes. Rehearse a restore on a separate server before
relying on a [database dump](https://www.postgresql.org/docs/19/app-pgdump.html).
If this was a scheduled backup and the same revision will continue
running, reopen the site with `docker compose up --wait --wait-timeout 180 proxy`.

### Redeploy the same schema

Check out the target revision in the same directory. Inspect the changes
to the models and migrations with the following command.

```bash
git diff "$(cat "$backup/revision")" HEAD -- jams gateway moderation
```

Continue only if the schema matches. Keep the same Compose project name
and PostgreSQL major version. Pull the latest database image within
that major version and rebuild with current base images.

```bash
docker compose pull db
docker compose build --pull app migrate proxy
docker compose up --wait --wait-timeout 180 app
docker compose exec -T app python manage.py check --deploy --fail-level WARNING
docker compose up --no-deps --force-recreate --wait proxy
```

Recreating the proxy reloads the mounted Caddyfile. Repeat the
[acceptance checks](#acceptance-checks). On failure inspect
`docker compose ps -a` and `docker compose logs --tail 100 migrate app proxy db`.

### Restore a backup or roll back a schema change

This works even if Score already created its tables. Restore into an
empty second database and keep the current one. Only restore trusted
backups. Allow space for both databases. If players submitted results
since the backup, save a new recovery point first. Those results will
remain in the old database and need separate reconciliation.

1. Set `backup` to the saved directory. Save your current configuration
   separately before replacing it. On a fresh checkout with no running
   services, skip the `docker compose stop` command. Use the saved
   revision and matching configuration **before** starting the app.

```bash
set -eo pipefail
backup="$HOME/score-20261230T120000Z"  # Replace with the saved directory
test -s "$backup/score.dump"
docker compose stop proxy app
git checkout --detach "$(cat "$backup/revision")"
install -m 600 "$backup/.env" .env
docker compose build app migrate proxy
docker compose up --wait --wait-timeout 120 db
```

2. Use a new database named `score_restore`. If that name or
   `score_before_restore` is already taken, stop and investigate the
   previous recovery. Use the same PostgreSQL account password that
   initialized this volume. Changing `.env` alone cannot reset it.

```bash
docker compose exec -T db createdb -U score -T template0 score_restore
docker compose exec -T db pg_restore -U score -d score_restore \
  --exit-on-error --single-transaction < "$backup/score.dump"
docker compose run --rm -T --no-deps -e POSTGRES_DB=score_restore \
  app python manage.py migrate --check
docker compose exec -T db psql -U score -d score_restore -XAtc \
  'SELECT (SELECT count(*) FROM jams_game), count(*) FROM jams_participation' \
  | diff -u "$backup/counts" -
```

3. Continue only if [the restore](https://www.postgresql.org/docs/19/app-pgrestore.html)
   and schema check succeeded and the game and participation counts
   match. Clear sessions in the restored copy so a backup cannot sign
   someone back in after logout. Everyone will need to sign in again.
   Switch the two names in one transaction. If a database is still in
   use, disconnect the other client and retry the switch.

```bash
docker compose exec -T db psql -U score -d score_restore -X -v ON_ERROR_STOP=1 \
  -c 'DELETE FROM django_session'
docker compose exec -T db psql -U score -d postgres -X -v ON_ERROR_STOP=1 <<'SQL'
BEGIN;
ALTER DATABASE score RENAME TO score_before_restore;
ALTER DATABASE score_restore RENAME TO score;
COMMIT;
SQL
docker compose up --wait --wait-timeout 180 app
docker compose exec -T app python manage.py check --deploy --fail-level WARNING
```

4. With the proxy still stopped, review changes to accounts, permissions
   and game keys made since the backup. Reapply any account suspensions,
   password changes or key revocations before reopening traffic. The
   restored database contains the access settings from the backup date.

```bash
docker compose up --no-deps --force-recreate --wait proxy
```

Repeat the [acceptance checks](#acceptance-checks) and compare known
scores. Keep `score_before_restore` and the backup until verification is
complete. If only application code changed, roll back by redeploying
the saved revision and configuration with the same database.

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
