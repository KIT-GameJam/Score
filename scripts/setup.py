"""Create a private .env for Score with two hostnames and an itch.io OAuth client ID.

See docs/setup.md for the installation guide.
"""

import argparse
import json
import os
import re
import secrets
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OVERRIDES = (
    "SITE_HOST",
    "API_HOST",
    "ITCH_CLIENT_ID",
    "DJANGO_SECRET_KEY",
    "POSTGRES_PASSWORD",
    "COMPOSE_FILE",
    "COMPOSE_ENV_FILES",
)
LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
CLIENT_ID = re.compile(r"[a-zA-Z0-9._-]+")


def docker(*args, error):
    # Compose diagnostics can quote lines from .env. Keep both streams private.
    try:
        return subprocess.run(
            ["docker", *args],
            cwd=ROOT,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            check=True,
            timeout=30,
        ).stdout
    except FileNotFoundError:
        raise SystemExit(
            "Install Docker Engine and the Compose plugin first."
        ) from None
    except subprocess.SubprocessError:
        raise SystemExit(error) from None


def valid_host(host):
    labels = host.split(".")
    return (
        len(host) <= 253
        and len(labels) >= 2
        and not labels[-1].isdigit()
        and all(LABEL.fullmatch(label) for label in labels)
    )


def ask_host(prompt, example, other=None):
    while True:
        host = input(f"{prompt} (e.g. {example}): ").strip().lower()
        if not valid_host(host):
            print("Enter a DNS name without a scheme, port or path.")
        elif host == other:
            print("Use a different hostname for the API.")
        else:
            return host


def show_itch_settings(site):
    print(
        "\nCreate or open the Score application at https://itch.io/user/settings/oauth-apps"
    )
    print("  Application name: Score")
    print(f"  Homepage URL: https://{site}/")
    print(f"  Authorization callback URL: https://{site}/auth/callback")
    print("Save the application and copy its Client ID.")


def ask_settings():
    site = ask_host("Website hostname", "score.example.org")
    api = ask_host("API hostname", "api.example.org", site)
    show_itch_settings(site)
    while True:
        client = input("itch.io client ID (required): ").strip()
        if CLIENT_ID.fullmatch(client):
            break
        if not client:
            print("Developer sign-in requires an itch.io client ID.")
        else:
            print("Copy only the value labeled Client ID on itch.io.")

    return (
        f"SITE_HOST={site}\n"
        f"API_HOST={api}\n"
        f"ITCH_CLIENT_ID={client}\n"
        f"DJANGO_SECRET_KEY={secrets.token_hex(48)}\n"
        f"POSTGRES_PASSWORD={secrets.token_hex(32)}\n"
    )


def check_config(path):
    config = docker(
        "compose",
        "--env-file",
        path,
        "-f",
        "compose.yaml",
        "config",
        "--format",
        "json",
        error="Compose could not validate the settings. Check .env.example and docs/deployment.md.",
    )
    try:
        env = json.loads(config)["services"]["app"]["environment"]
        site, api = env["SITE_HOST"].lower(), env["API_HOST"].lower()
        secret = env["DJANGO_SECRET_KEY"]
    except (ValueError, KeyError, TypeError, AttributeError):
        raise SystemExit("Check your Compose version and compose.yaml.") from None
    if not valid_host(site) or not valid_host(api) or site == api:
        raise SystemExit(
            "Set two different DNS names for SITE_HOST and API_HOST in .env."
        )
    if not CLIENT_ID.fullmatch((env.get("ITCH_CLIENT_ID") or "").strip()):
        show_itch_settings(site)
        raise SystemExit(
            "Set ITCH_CLIENT_ID in .env to the application's Client ID and rerun setup."
        )
    if len(secret) < 50 or secret.startswith("django-insecure-"):
        raise SystemExit("Check DJANGO_SECRET_KEY in .env. See docs/deployment.md.")
    return site, api


def create_env(path):
    contents = ask_settings()
    with tempfile.TemporaryDirectory(dir=ROOT, prefix=".env.") as directory:
        temp = Path(directory) / ".env"
        temp.write_text(contents, encoding="ascii", newline="\n")
        temp.chmod(0o600)
        hosts = check_config(temp)
        # Publish the complete, owner-only file without replacing a concurrent setup.
        os.link(temp, path)
        return hosts


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    path = ROOT / ".env"
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise SystemExit(
            "Expected a regular .env file. Left the existing path untouched."
        )
    overrides = [key for key in OVERRIDES if key in os.environ]
    if os.getenv("COMPOSE_DISABLE_ENV_FILE", "").lower() in {"1", "true"}:
        overrides.append("COMPOSE_DISABLE_ENV_FILE")
    if overrides:
        raise SystemExit(
            "Shell variables override the setup files. Before retrying, run\n  unset "
            + " ".join(overrides)
        )
    docker("compose", "version", error="Install the Docker Compose plugin first.")
    docker(
        "info",
        error="Check that Docker is running and your account can run docker info.",
    )
    if path.exists():
        print("Keeping the existing .env. Edit it directly to change settings.")
        if os.name == "posix" and path.stat().st_mode & 0o077:
            print("Restrict access to your .env with chmod 600 .env.")
        site, api = check_config(path)
        print(f"itch.io callback: https://{site}/auth/callback")
    else:
        site, api = create_env(path)
        print("\nCreated .env. Keep a private backup with your database.")

    print("\nStart Score from the repository root")
    print("  docker compose up --build --wait --wait-timeout 180")
    print(
        "  docker compose exec app python manage.py check --deploy --fail-level WARNING"
    )
    print("\nFor a new installation, create the first administrator")
    print("  docker compose exec app python manage.py createsuperuser")
    print(f"\nWebsite:    https://{site}/")
    print(f"Admin:      https://{site}/admin/")
    print(f"API health: https://{api}/health")


if __name__ == "__main__":
    try:
        main()
    except (EOFError, KeyboardInterrupt):
        sys.exit("\nSetup cancelled.")
    except FileExistsError:
        sys.exit("Another setup created .env. Run setup again to check it.")
    except OSError as exc:
        sys.exit(f"Setup failed: {exc.strerror}. Check file and Docker permissions.")
