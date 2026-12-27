"""Run a real cross-origin game in a disposable local HTTPS Compose stack."""

import json
import os
import secrets
import subprocess
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[2]

# Communication with manage.py stays on stdin/stdout pipes, never in the log.
SEED = """
import json
from jams import services
from jams.models import Jam, User
user = User.objects.create_user(username="tester")
jam = Jam.objects.create(name="Winter")
game = services.register_game(user, jam, "Orbit")
print(json.dumps({"key": services.rotate_key(user, game, "development")}))
"""

EXHAUST = """
from django.utils import timezone
from django.conf import settings
from jams.models import GameKey
GameKey.objects.filter(environment="development").update(
    window_start=timezone.now(), requests=settings.GAME_REQUESTS_PER_MINUTE
)
"""


def check_game(page, port, key, exhaust):
    base = f"https://api.localhost:{port}/v1"
    page.goto(f"https://embed.localhost:{port}/")
    fixture = page.frame_locator("iframe")
    fixture.locator("#base").fill(base)
    fixture.locator("#key").fill(key)

    def send(action, status, code=None):
        fixture.locator("#" + action).click()
        result = fixture.locator("#result")
        expect(result).to_have_attribute("data-state", "done", timeout=10000)
        data = json.loads(result.text_content())
        assert data["status"] == status, (action, data)
        if code:
            assert data["body"]["error"]["code"] == code, data
        return data

    assert not send("lookup", 200)["body"]["exists_in_jam"]
    assert send("confirm", 200)["body"]["played_this_game"]
    assert send("submit", 200)["body"] == {"updated": True, "progress": 35}
    assert send("lookup", 200)["body"]["name"] == "ALEX"
    fixture.locator("#name").fill("First")
    assert send("submit", 200)["body"]["updated"]
    assert send("lookup", 200)["body"]["played_this_game"]

    fixture.locator("#key").fill("bad")
    send("lookup", 401, "invalid_key")
    fixture.locator("#key").fill(key)
    fixture.locator("#name").fill("ab")
    send("submit", 400, "invalid_input")
    page.context.set_offline(True)
    send("lookup", 0, "network_error")
    page.context.set_offline(False)

    # Deliver the write to Django but withhold the response until the game
    # times out. The retry must find the result already stored.
    accepted = []

    def withhold(route):
        reply = route.fetch()
        accepted.append(reply.json())
        # The fixture cancels this intercepted request via AbortController.

    fixture.locator("#timeout").fill("500")
    fixture.locator("#name").fill("Repeat")
    page.route(base + "/progress", withhold, times=1)
    send("submit", 0, "timeout")
    assert accepted == [{"updated": True, "progress": 35}], accepted
    fixture.locator("#timeout").fill("5000")
    assert send("submit", 200)["body"] == {"updated": False, "progress": 35}
    exhaust()
    limited = send("lookup", 429, "rate_limited")
    assert 1 <= int(limited["retry_after"]) <= 60
    print("Cross-origin lookup, confirmation, progress, errors and retries passed.")


def main():
    project = "score-browser-" + secrets.token_hex(6)
    env = dict(
        os.environ,
        SITE_HOST="score.localhost",
        API_HOST="api.localhost",
        DJANGO_SECRET_KEY=secrets.token_urlsafe(64),
        POSTGRES_PASSWORD=secrets.token_urlsafe(32),
        ITCH_CLIENT_ID="",
    )

    def compose(*args, capture=False, script=None):
        command = [
            "docker",
            "compose",
            "-p",
            project,
            "--env-file",
            ".env.example",
            "-f",
            "compose.yaml",
            "-f",
            "tests/browser/compose.yaml",
            *args,
        ]
        return subprocess.run(
            command,
            check=True,
            cwd=ROOT,
            env=env,
            input=script,
            text=True,
            stdout=subprocess.PIPE if capture else None,
        ).stdout

    def django(script):
        return compose(
            "exec",
            "-T",
            "app",
            "python",
            "manage.py",
            "shell",
            "--no-imports",
            "-c",
            "import sys; exec(sys.stdin.read())",
            capture=True,
            script=script,
        )

    try:
        compose("up", "--build", "--wait", "--wait-timeout", "180", "proxy")
        port = int(
            compose("port", "proxy", "443", capture=True).strip().rsplit(":", 1)[1]
        )
        seed = json.loads(django(SEED))
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            # Caddy uses a private, ephemeral CA for *.localhost.
            page = browser.new_page(ignore_https_errors=True)
            check_game(page, port, seed["key"], lambda: django(EXHAUST))
            browser.close()
    finally:
        compose("down", "--volumes", "--remove-orphans", "--rmi", "local")


if __name__ == "__main__":
    main()
