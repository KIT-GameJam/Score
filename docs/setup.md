# Set up Score on Linux

This guide covers a fresh installation on one Linux server. You'll need
its public IPv4 address, SSH access, permission to run Docker and access
to the domain's DNS settings. You'll also need an itch.io account to
register the OAuth application for developer sign-in.

For an existing installation, see [Updates and recovery](deployment.md#updates-and-recovery).

## 1. Choose the website and API hostnames

Open the domain's DNS control panel and pick two unused hostnames.
If `api.example.org` already serves another app, try `api.score.example.org`.
**Leave DNS unchanged until step 3.**

| What to write down | Example |
| --- | --- |
| Domain | `example.org` |
| Website and dashboard | `score.example.org` |
| Game API | `api.example.org` |
| Server's public IPv4 address | `192.0.2.42` |

Find the public IPv4 address on the server provider's networking page.
Replace the example names and IP address throughout this guide.

## 2. Check the server

Choose a Linux server with **at least 2 logical CPUs and 2 GiB of RAM**.
Leave at least 1 GiB free for the Angular build. For an event with up to
500 simultaneous viewers, start with **4 logical CPUs and 4 GiB of RAM**
and [test the expected traffic](../tests/load/README.md) before the jam.
Allow disk space for the database, a second copy during recovery and
Docker's build cache.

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
nproc
free -h
df -h .
docker info
docker compose version
sudo ss -ltnp '( sport = :80 or sport = :443 )'
```

- Use Python 3.10 or newer.
- Check the CPU count and the **available** memory column. If memory
  is tight, stop other builds before starting Score.
- Both Docker commands should succeed with your setup account. For permission
  errors, check [Docker access](https://docs.docker.com/engine/install/linux-postinstall/).
- The last command should print only a header. If you see a service,
  check with its owner before continuing.

Score's web server, [Caddy](https://caddyserver.com/docs/automatic-https),
needs **TCP 80 (HTTP)** and **TCP 443 (HTTPS)**. Allow inbound connections
on both ports in the provider's firewall and the server's firewall. Keep
SSH access. Leave the database port closed to the public.

## 3. Add the DNS records

Back in the DNS control panel, add one **A record** for each hostname
from step 1. Both point to the same server. Caddy uses the hostname to
route requests to the website or the API.

Leave the domain root (`@`), `www` and mail records alone. Keep the
default TTL (cache time), or enter `300` seconds if a number is required.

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
must be the only record for `api`. If you use IPv6, add the AAAA record
only for `score`. Some forms supply the final dot in the CNAME target.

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

## 4. Generate the configuration

On the server, clone the repository and run the setup script. It uses
the Python standard library. If you prefer to write `.env` yourself,
follow the [manual setup](deployment.md#first-start).

```bash
git clone https://github.com/KIT-GameJam/Score.git
cd Score
python3 scripts/setup.py
```

Setup checks Docker and Compose, then asks for the two hostnames. Enter
the names you checked in DNS, without `https://`, ports or paths.

| Prompt | Example | Used for |
| --- | --- | --- |
| Website hostname | `score.example.org` | Website, dashboard, admin and sign-in |
| API hostname | `api.example.org` | Game requests and the database health check |

The script prints the homepage and callback URLs. Leave the terminal
open at the **itch.io client ID** prompt while you register the application.

### Register the itch.io OAuth application

Score requires an **itch.io OAuth Client ID** so developers can sign in
to the dashboard. Register one application for this Score installation.

1. Sign in to itch.io with the account that will manage the application.
2. Open [Settings → OAuth applications](https://itch.io/user/settings/oauth-apps).
   Create a new application, or open the existing Score application to
   check its settings.
3. Use the **website hostname** for both URLs. The setup script prints
   them for you. The callback must end in `/auth/callback` without a
   trailing slash.

   | itch.io field | Example |
   | --- | --- |
   | Application name | `Score` |
   | Homepage URL | `https://score.example.org/` |
   | Application description | Sign in to Score to manage your game and its leaderboards. |
   | Authorization callback URL | `https://score.example.org/auth/callback` |

4. Save the application. On its details page, copy the value labeled
   **Client ID** above **Login URL**.
5. Paste just the ID at the **itch.io client ID** prompt and press Enter.

Score requests access only to the developer's
[public profile](https://itch.io/docs/api/oauth) (`profile:me`). You don't
need an API key or client secret.

### What the script saves

Docker Compose reads `Score/.env` each time you start Score. Setup saves
your answers as `SITE_HOST`, `API_HOST` and `ITCH_CLIENT_ID`. It also
generates two secrets.

- `DJANGO_SECRET_KEY` lets Django sign application data.
- `POSTGRES_PASSWORD` sets the database password on first startup.

Keep a private backup of `.env` with your database backup. Running setup
again validates the file without changing it or starting any services.

## 5. Start Score

Run all Compose commands from the `Score` directory. The first build
downloads dependencies and compiles the website. It can take several
minutes.

```bash
docker compose up --build --wait --wait-timeout 180
docker compose ps -a
docker compose exec app python manage.py check --deploy --fail-level WARNING
```

[Compose](../compose.yaml) starts the services in dependency order.
Check the **Status** column in `docker compose ps -a`.

| Service | Expected state | What it does |
| --- | --- | --- |
| `db` | Up (healthy) | Stores PostgreSQL data in a persistent volume |
| `migrate` | Exited (0) | Creates or updates the database tables, then exits |
| `app` | Up (healthy) | Runs Django, including the API and admin |
| `proxy` | Up | Caddy serves the website, forwards requests to Django and manages HTTPS |

The last command checks Django's production settings. Resolve any errors
or warnings before continuing.

## 6. Create the first administrator

Run this once on a new installation. Choose a username, enter an email
address and set a password when prompted.

```bash
docker compose exec app python manage.py createsuperuser
```

## 7. Verify the installation

Open these addresses from your computer using the hostnames you chose.
Caddy may still be obtaining certificates when Compose finishes. If HTTPS
isn't ready, wait a moment and retry.

| Example URL | Expected result |
| --- | --- |
| `https://score.example.org/` | The public site loads over HTTPS. |
| `https://api.example.org/health` | `{"status": "ok"}` confirms the API can query PostgreSQL. |
| `https://score.example.org/admin/` | You can sign in with the administrator account you just created. |
| `https://score.example.org/api/session` | `api_base_url` is `https://api.example.org/v1` and `login_available` is `true`. |

Setup checks the ID's format. To verify it with itch.io, open
`https://score.example.org/dashboard` in a private browser window so
your admin session doesn't bypass sign-in.
Choose **Sign in with itch.io**, authorize Score and check that the
dashboard shows your itch.io username.

## Changing the configuration

If an existing `.env` has a missing or incorrect client ID, setup leaves
the file untouched. [Check the OAuth application](#register-the-itchio-oauth-application)
and edit `ITCH_CLIENT_ID` in `.env`. If you change the website hostname,
update both URLs on itch.io too. Check the file and apply the changes
from the `Score` directory.

```bash
python3 scripts/setup.py
docker compose up --wait
```

Keep the generated secrets stable. Editing `POSTGRES_PASSWORD` in `.env`
alone leaves the existing database account with its original password.

## Troubleshooting

- **Empty or old DNS answers?** Check for a duplicated domain suffix
  and allow cached answers to expire. Repeat [the lookups](#check-dns).
- **A service failed to start?** Run `docker compose ps -a`, then
  `docker compose logs --tail 50 db migrate app proxy`. Check the first
  service that failed. Keep the logs private.
- **HTTPS still failing?** Check ports 80 and 443 and the `proxy` logs.
  A [stale IPv6 address](https://letsencrypt.org/docs/ipv6-support/) can
  prevent certificate issuance even when IPv4 works.
- **itch.io sign-in failing?** Check `ITCH_CLIENT_ID` and compare the
  registered callback with the URL printed by setup. It must end in
  `/auth/callback` without a trailing slash.

For backups and upgrades, see [Updates and recovery](deployment.md#updates-and-recovery).
