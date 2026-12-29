# Host a jam

Set up Score on a fresh Linux server and send a test score. Your admin
account is enough to try it. Developers use itch.io to register their
own games. Players don't need accounts.

## Prepare the server

1. Point both DNS **A** records at the server's public IPv4 address.
   Add **AAAA** records if it also serves IPv6. This guide uses
   `score.example.org` for the website and `api.example.org` for games.
   Substitute your own names throughout.
2. Allow incoming TCP connections on ports **80** and **443**. Leave both
   ports free for [Caddy](https://caddyserver.com/docs/automatic-https),
   which gets and renews the HTTPS certificates.
3. Install [Docker Engine](https://docs.docker.com/engine/install/) and
   the [Compose plugin](https://docs.docker.com/compose/install/linux/).
   You'll also need Git, Python 3.10+, Bash and curl for this guide.

On the server, check that your account can reach the Docker daemon.

```bash
docker info
docker compose version
```

## Configure Score

```bash
git clone https://github.com/KIT-GameJam/Score.git
cd Score
python3 scripts/setup.py
```

Enter two different hostnames without `https://`, ports or paths.

| Prompt | Example |
| --- | --- |
| Website hostname | `score.example.org` |
| API hostname | `api.example.org` |
| itch.io client ID | Press Enter to skip |

To let developers sign in, register an app in
[itch.io OAuth settings](https://itch.io/user/settings/oauth-apps).
Copy the homepage and callback URLs from setup. The example callback is
`https://score.example.org/auth/callback`. Paste the **Client ID** into
the terminal. You can also
[enable sign-in later](deployment.md#organizer-access-and-sign-in).

Setup generates the Django secret and database password and writes a
private `.env`. Keep a secure backup. Running setup again checks the
existing file without changing it. For setup without Python, follow
[the manual steps](deployment.md#first-start).

## Start Score

```bash
docker compose up --build --wait --wait-timeout 180
docker compose exec app python manage.py check --deploy --fail-level WARNING
```

Open `https://score.example.org/`. Choose **EN** to follow the English
labels in this guide. You should see **No jams yet**.
Check the API in Bash, keeping this terminal open for the test below.

```bash
api=https://api.example.org
curl -fsS "$api/health"
```

Expect `{"status": "ok"}`. If HTTPS isn't ready yet, wait a moment and
retry. Compose can finish before Caddy has its certificates.

## Create a jam and register a game

Choose a username such as `organizer`, enter your email address and
set a password when prompted.

```bash
docker compose exec app python manage.py createsuperuser
```

1. Open `https://score.example.org/admin/` and **Log in**.
2. In the **Jams** row, select **Add**. Enter a name such as `Winter Jam`
   and select **Save**.
3. In the same browser, open `https://score.example.org/`. Select your
   jam, then **Register a game**. Your admin session works here too.
4. Enter a **Game title** such as `Skyline` and select **Register game**.
   The title is public. Each account can register one game per jam.
5. Under **Game keys → Development**, select **Create key**. Leave the
   dialog open for the next step. You only see the full key once.

## Send a test score

Run this block in the same Bash terminal. When it asks for the development
key, select **Copy key** in the dialog, paste the key into the terminal
and press Enter. The key stays hidden and out of shell history.

```bash
(
  set -eu
  read -rsp 'Development key: ' key
  echo
  curl -fsS -H @- -H 'Content-Type: application/json' \
    -d '{"name":"Alex","progress":75}' "$api/v1/progress" \
    <<< "X-API-Key: $key"
  echo
  curl -fsS -H @- "$api/v1/player?name=Alex" <<< "X-API-Key: $key"
  echo
)
```

The first request returns `{"updated": true, "progress": 75}` for a new
player. The second reads the score back.

```json
{
  "name": "ALEX",
  "exists_in_jam": true,
  "played_this_game": true,
  "progress": 75,
  "highscore": null
}
```

Select **Close** and open the jam again. The game is listed, but the
leaderboard still says **No players yet.** Only **Production** keys write
public results.

When you're ready to invite developers,
[enable itch.io sign-in](deployment.md#organizer-access-and-sign-in)
and share the jam URL and [game integration guide](../integrations/README.md).

## Troubleshooting

- **Wrong server or no connection?** Check both DNS A records and any
  AAAA records. They must point to this server.
- **HTTPS still failing?** Check ports 80 and 443 in the server and
  provider firewalls. Run `docker compose logs --tail 50 proxy`.
- **Can't sign in?** Use the website host for `/admin/`. To test
  **Sign in with itch.io**, open the dashboard in a private window.
  Check `ITCH_CLIENT_ID` in `.env` and run `docker compose up --wait` after
  any change. The callback must match exactly, with no trailing slash.

For backups and upgrades, see [Updates and recovery](deployment.md#updates-and-recovery).
