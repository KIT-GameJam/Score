# Deploy Score on one Linux server

The [Compose project](../compose.yaml) runs PostgreSQL 17, a one-shot
schema setup job, Gunicorn and Caddy. Caddy serves the compiled Angular
site and forwards the website API, admin and game API to Django. Only
Caddy publishes ports. Both hosts use the same server.

## First start

1. Install Docker Engine and the Docker Compose plugin. Use a fresh checkout
   of this repository. No host Python, Node.js or database installation is
   needed for the deployed services.
2. Point two distinct public DNS names at the server. Keep their IPv4 and
   any IPv6 records in sync. Make TCP ports 80 and 443 reachable for
   [Caddy's automatic HTTPS](https://caddyserver.com/docs/automatic-https).
3. From the repository root, create a private `.env` file. Skip this step if
   one already exists. This example uses a POSIX shell and OpenSSL.

```sh
umask 077
(
  set -euC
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

The migration service should exit successfully. On a fresh database Django
creates the initial schema for the custom user, scores, moderation, admin and
sessions. A database from the previous admin skeleton needs a separate fresh
volume. Preserve any previous data before making schema changes during 0.1.0.

## Organizer access and sign-in

Open `https://<SITE_HOST>/admin/`, sign in as the new administrator and
create a jam. Visit `/dashboard` on that host to try the developer workflow
using the same session. To delegate global administration, create a group
with the `moderation.manage_results` permission and give its members staff
access. See [moderation and export](specs/07-moderation.md).

For developer sign-in, register an
[itch.io OAuth application](https://itch.io/docs/api/oauth) with
`https://<SITE_HOST>/auth/callback` as its exact callback URL. Put the
application's client ID in `ITCH_CLIENT_ID` and run
`docker compose up --build --wait` again. Use a separate client for local
development with the callback `http://localhost:4200/auth/callback`.
Django's development server reads the client ID from the process environment.

Score uses the authorization code flow with PKCE and requests only
`profile:me`. The callback checks the session state, exchanges the code
and reads the [public profile](https://itch.io/docs/api/serverside).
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
- In a separate browser session, sign in through itch.io, register a test
  game and create a development key. Use the
  [browser fixture](../integrations/README.md#https-and-itchio-release-check).
  Check that development results never appear on public pages. Revoke
  temporary keys after testing.
- Follow the [Django deployment checklist](https://docs.djangoproject.com/en/6.1/howto/deployment/checklist/).
  Gunicorn logs paths without query strings. Keep logs private. Reconsider
  HSTS subdomains and preloading only when the final domains are known.

## Updates and recovery

Back up `.env` and database contents securely before replacing images.
For a [PostgreSQL custom-format backup](https://www.postgresql.org/docs/17/app-pgdump.html),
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
