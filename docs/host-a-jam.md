# Host a jam

One Linux server and one domain are enough to host Score. You'll need
the server's public IPv4 address, SSH access and permission to run Docker.

## 1. Choose the website and API hostnames

Pick two unused names under a domain you control, or ask your club or
university for two subdomains. **Leave DNS unchanged until step 3.**
Write down your own values for the examples below.

| What you need | Example | Where to find it |
| --- | --- | --- |
| Domain you can use | `example.org` | Your DNS provider or your organization's IT team |
| Website and dashboard | `score.example.org` | Choose a name people can share |
| Game API | `api.example.org` | Choose a separate address for score submissions |
| Server's public IPv4 address | `192.0.2.42` | Your server provider's networking page |

Check the existing records in the DNS control panel or ask IT. If
`api.example.org` already serves another app, try `api.score.example.org`.
Use your own names and public IP throughout. The examples are reserved
for documentation.

## 2. Check the server

From your computer, connect using the SSH details from your provider,
for example `ssh organizer@192.0.2.42`. Run the remaining commands in
**Bash on the server**.

Install [Docker Engine and the Compose plugin](https://docs.docker.com/engine/install/)
for your distribution. On [Ubuntu](https://docs.docker.com/engine/install/ubuntu/),
install the other tools with these commands.

```bash
sudo apt update
sudo apt install git python3 curl dnsutils iproute2
```

Check the setup and whether the web ports are free.

```bash
python3 --version
docker info
docker compose version
sudo ss -ltnp '( sport = :80 or sport = :443 )'
```

- Use Python 3.10 or newer.
- Both Docker commands should succeed with your setup account. For permission
  errors, check [Docker access](https://docs.docker.com/engine/install/linux-postinstall/).
- The last command should print only a header. If you see a service,
  check with its owner before continuing.

Score's web server, [Caddy](https://caddyserver.com/docs/automatic-https),
needs **TCP 80 (HTTP)** and **TCP 443 (HTTPS)**. Allow inbound connections
on both ports in the provider's firewall and the server's firewall. Keep
SSH access. Leave the database port closed to the public.

## 3. Add the DNS records

Now connect both names to the server. An **A record** tells browsers
and games which IPv4 address to reach. Caddy uses the requested hostname
to tell the website and the API apart.

**If someone else manages DNS**, send them this request with your values,
then skip to [Check DNS](#check-dns) once they confirm.

> Could you check whether `score.example.org` and `api.example.org` are
> available? If either is taken, please leave both unchanged and let me
> know. Otherwise, please create public A records for both names pointing
> to `192.0.2.42`. The server needs to receive traffic directly on TCP
> ports 80 and 443.

**If you manage DNS**, open the records for `example.org` at its DNS
provider. Add two new records. Leave the domain root (`@`), `www` and
mail records alone. Keep the default TTL (cache time), or enter `300`
seconds if a number is required.

| Type | Name / Host | Value / IPv4 address | Resulting hostname |
| --- | --- | --- | --- |
| A | `score` | `192.0.2.42` | `score.example.org` |
| A | `api` | `192.0.2.42` | `api.example.org` |

If the form appends `.example.org`, use the **Name** column.
For `api.score.example.org` that would be `api.score`. If the form asks
for a full hostname, use the last column. Check the final names before
saving.

| Provider | Where to enter the two rows |
| --- | --- |
| [Cloudflare](https://developers.cloudflare.com/dns/manage-dns-records/how-to/create-subdomain/) | **DNS → Records → Add record**. Choose [DNS only](https://developers.cloudflare.com/dns/proxy-status/) so requests go directly to Caddy. Leave TTL on **Auto**. |
| [Hetzner](https://docs.hetzner.com/networking/dns/getting-started/adding-records/) | Open your project, then **DNS → example.org**. Fill in **Type**, **Name** and **Value**. Select **Add**. |
| [Namecheap](https://www.namecheap.com/support/knowledgebase/article.aspx/319/2237/how-can-i-set-up-an-a-address-record-for-my-domain/) | **Domain List → Manage → Advanced DNS → Host Records → Add New Record**. Choose **A Record**. |

<details>
<summary>Optional configurations for IPv6, a DNS alias or a BIND zone file</summary>

**IPv6.** If the server also accepts public traffic over IPv6 on both
ports, add these records alongside the IPv4 records. Replace
`2001:db8::42` with the server's public IPv6 address.

| Type | Name | Value |
| --- | --- | --- |
| AAAA | `score` | `2001:db8::42` |
| AAAA | `api` | `2001:db8::42` |

**One address to maintain.** To have `api` follow the address of
`score`, use this pair in place of the two A records.

| Type | Name | Value / Target |
| --- | --- | --- |
| A | `score` | `192.0.2.42` |
| CNAME | `api` | `score.example.org.` |

The [CNAME](https://docs.hetzner.com/networking/dns/record-types/cname-record/)
must be the only record for `api`. Some forms supply the final dot.
Games still connect to `api.example.org`.

**BIND.** In an existing static [zone file](https://bind9.readthedocs.io/en/stable/chapter3.html)
for `example.org`, the two IPv4 rows look like this.

```text
score.example.org.  300  IN  A  192.0.2.42
api.example.org.    300  IN  A  192.0.2.42
```

Increment the SOA serial, validate the file with `named-checkzone`
and reload the zone.

</details>

### Check DNS

Run these lookups with your own hostnames before starting Score.

```bash
dig +short score.example.org A
dig +short api.example.org A
dig +short score.example.org AAAA
dig +short api.example.org AAAA
```

For the IPv4-only example, the first two commands each print `192.0.2.42`
and the last two print nothing. If you added IPv6, the last two should
each print your server's IPv6 address. An alias may also print its target
name. If an address is wrong or missing, [check DNS](#troubleshooting)
before continuing.

## 4. Configure Score

```bash
git clone https://github.com/KIT-GameJam/Score.git
cd Score
python3 scripts/setup.py
```

Enter the full names you just checked. Omit `https://`, ports and paths.
You can test with an admin account before enabling developer sign-in.

| Prompt | Example |
| --- | --- |
| Website hostname | `score.example.org` |
| API hostname | `api.example.org` |
| itch.io client ID | Press Enter to skip |

Setup generates the Django secret and database password and writes a
private `.env`. Keep a secure backup. Running setup again checks the
existing file without changing it. [Manual setup](deployment.md#first-start)
is also available.

## 5. Start Score and check HTTPS

Stay in the `Score` directory. The first build can take several minutes
while Docker downloads dependencies. Caddy requests certificates for
both names on startup.

```bash
docker compose up --build --wait --wait-timeout 180
docker compose exec app python manage.py check --deploy --fail-level WARNING
```

On **your computer**, open the website and API health links printed by setup.

| Example URL | What you should see |
| --- | --- |
| `https://score.example.org/` | **No jams yet** (choose **EN** for English) |
| `https://api.example.org/health` | `{"status": "ok"}` |

If HTTPS isn't ready yet, wait a moment and retry. Compose can finish
before Caddy has its certificates. [Check both hosts](#troubleshooting)
if either still fails.

## 6. Create a practice jam

On the server, create the first Score administrator. Choose a username
such as `organizer`, enter your email address and set a password.

```bash
docker compose exec app python manage.py createsuperuser
```

In your browser, use a separate jam for the test. Jam and game titles
are public, and each account can register one game per jam.

1. Open `https://score.example.org/admin/` and **Log in** with the
   account you just created.
2. In the **Jams** row, select **Add**. Enter `Practice Jam` and select **Save**.
3. In the same browser, open `https://score.example.org/`. Select your
   jam, then **Register a game**. Your admin session works here too.
4. Enter `Skyline` as the **Game title** and select **Register game**.
5. Under **Game keys → Development**, select **Create key**. Leave the
   dialog open for the next step. You only see the full key once.

## 7. Send a test score

In the server terminal, replace `api.example.org` with your API hostname
and run the block below. At the prompt, select **Copy key** in the
dialog, paste the development key and press Enter. The key stays hidden
and out of shell history.

```bash
(
  set -eu
  api=https://api.example.org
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

## 8. Open your jam to developers

1. Return to `https://score.example.org/admin/` and open **Jams**. Tick
   only **Practice Jam**. Choose **Remove an entry…** and select **Go**.
   Check the jam name and select **Remove entry**. This hides the jam
   and its game. You can [undo it](specs/07-moderation.md#operating-the-admin).
2. Add your actual jam, for example `Winter Jam`. Open it on the website
   and copy its URL.

### Enable developer sign-in

If you already set the client ID, [check the invitation](#check-the-invitation).
Otherwise, register an application in
[itch.io OAuth settings](https://itch.io/user/settings/oauth-apps).
Use the **website** host for both URLs. Setup prints the exact values.

| Field | Example |
| --- | --- |
| Application name | `Winter Jam Scores` |
| Homepage URL | `https://score.example.org/` |
| Authorization callback URL | `https://score.example.org/auth/callback` |

On the server, open `.env` in the `Score` directory with a text editor,
for example `nano .env`. Paste the **Client ID** after `ITCH_CLIENT_ID=`,
save and run `docker compose up --wait`.

### Check the invitation

Open your jam URL in a private browser window. Choose **Register a game**
and **Sign in with itch.io**. After sign-in, check that the form names
the correct jam. You can stop before registering.

Share the jam URL and [game integration guide](../integrations/README.md).
Anyone with an itch.io account can register a game without prior approval.
Players don't need accounts.

## Troubleshooting

- **Empty or old DNS answers?** Check which provider manages the domain
  and whether it appended the domain twice. Cached answers can take time
  to expire. Repeat [the lookups](#check-dns) before starting Score.
- **HTTPS still failing?** Check ports 80 and 443 and run
  `docker compose logs --tail 50 proxy`. A [stale IPv6 address](https://letsencrypt.org/docs/ipv6-support/)
  can prevent certificate issuance even when IPv4 works.
- **Can't sign in?** Use your local Score account for `/admin/`. For
  itch.io, check `ITCH_CLIENT_ID`, rerun `docker compose up --wait` and
  compare the callback URL exactly. There's no trailing slash after
  `/auth/callback`.

For backups and upgrades, see [Updates and recovery](deployment.md#updates-and-recovery).
