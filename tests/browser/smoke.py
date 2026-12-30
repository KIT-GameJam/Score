"""Run a real cross-origin game in a disposable local HTTPS Compose stack."""

import json
import os
import secrets
import subprocess
from pathlib import Path

from playwright.sync_api import expect, sync_playwright
from recovery import check_recovery

ROOT = Path(__file__).resolve().parents[2]

# Communication with manage.py stays on stdin/stdout pipes, never in the log.
SEED = """
import json
import secrets
from django.contrib.sessions.backends.db import SessionStore
from jams import services
from jams.models import Jam, User
# Recovery must clear a session that survived until backup.
session = SessionStore()
session["before_backup"] = True
session.save()
user = User.objects.create_user(username="tester")
password = secrets.token_urlsafe(32)
User.objects.create_superuser(username="organizer", password=password)
jam = Jam.objects.create(name="Winter Jam")
Jam.objects.create(name="Spring Jam")
game = services.register_game(user, jam, "Orbit")
services.save_achievement(user, game, "first", "First landing", "Touch down safely.")
for name, score in (("ADA", 97), ("SAM", 80), ("RIN", 80), ("LEO", 45)):
    services.submit_progress(game, "production", name, score)
    services.submit_highscore(game, "production", name, score * 100)
services.unlock(game, "production", "Ada", "first")
print(json.dumps({
    "key": services.rotate_key(user, game, "development"),
    "public": services.rotate_key(user, game, "production"),
    "password": password, "jam": jam.pk, "game": game.pk,
}))
"""

EXHAUST = """
from django.utils import timezone
from django.conf import settings
from jams.models import GameKey
GameKey.objects.filter(environment="development").update(
    window_start=timezone.now(), requests=settings.GAME_REQUESTS_PER_MINUTE
)
"""

MORE_PLAYERS = """
from jams.models import Game, Participation, Player
game = Game.objects.get(title="Orbit")
people = Player.objects.bulk_create(
    Player(jam=game.jam, name=f"P{i:03}", environment="production") for i in range(100)
)
Participation.objects.bulk_create(Participation(game=game, player=p) for p in people)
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
    # UnityWebRequest can add X-Unity-Version. A successful OPTIONS alone
    # is insufficient, Chromium must approve the actual requested headers.
    status = page.evaluate(
        """async ([base, key]) => {
            const result = await fetch(base + '/player/confirm', {
                method: 'POST', credentials: 'omit',
                headers: {
                    'X-API-Key': key, 'X-Unity-Version': '6000.0',
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({name:'WebGame'}),
            });
            return result.status;
        }""",
        [base, key],
    )
    assert status == 200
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


def screenshot(page, name, *, full_page=True):
    if directory := os.getenv("SCORE_TEST_SCREENSHOTS"):
        page.screenshot(path=Path(directory) / f"{name}.png", full_page=full_page)


def check_saved_theme(page, theme):
    # A saved choice overrides the device for both page and toolbar before Angular loads.
    shell = page.context.new_page()
    shell.emulate_media(color_scheme="dark" if theme == "light" else "light")
    shell.route("**/*.js", lambda route: route.abort())
    shell.goto(page.url)
    expect(shell.locator("app-root")).to_be_empty()
    expect(shell.locator("html")).to_have_css("color-scheme", theme)
    background = shell.locator("html").evaluate(
        "root => getComputedStyle(root).getPropertyValue('--page').trim()"
    )
    expect(shell.locator('meta[name="theme-color"]')).to_have_attribute(
        "content", background
    )
    shell.close()


def check_night_mode(page):
    toggle = page.get_by_role("button", name="Night mode", exact=True)
    root = page.locator("html")
    header = page.get_by_role("banner")
    expect(toggle).to_have_attribute("aria-pressed", "false")
    expect(root).to_have_css("color-scheme", "light")
    expect(root).to_have_css("background-color", "rgb(245, 246, 247)")
    expect(header).to_have_css("background-color", "rgb(255, 255, 255)")
    page.emulate_media(color_scheme="dark")
    expect(toggle).to_have_attribute("aria-pressed", "true")
    expect(root).to_have_css("color-scheme", "dark")
    expect(header).to_have_css("background-color", "rgb(25, 25, 29)")
    screenshot(page, "jam-night")
    toggle.press("Space")
    expect(root).to_have_css("color-scheme", "light")
    check_saved_theme(page, "light")
    page.emulate_media(color_scheme="light")
    toggle.click()
    expect(toggle).to_have_attribute("aria-pressed", "true")
    expect(root).to_have_css("color-scheme", "dark")
    check_saved_theme(page, "dark")


def check_test_reset(page, api, credential):
    headers = {"X-API-Key": credential}
    for path, data in [("progress", {"progress": 25}), ("highscore", {"value": 500})]:
        reply = page.request.post(
            f"{api}/v1/{path}", headers=headers, data={"name": "Tester", **data}
        )
        assert reply.ok

    def player():
        return page.request.get(api + "/v1/player?name=tester", headers=headers).json()

    page.reload()
    reset = page.get_by_role("button", name="Reset test results", exact=True)
    expect(reset).to_have_count(1)
    expect(page.locator('select[name="direction"] option:checked')).to_have_text(
        "Lower is better"
    )
    expect(page.locator('select[name="direction"]')).to_be_disabled()
    screenshot(page, "dashboard-development")

    page.set_viewport_size({"width": 320, "height": 720})
    page.get_by_role("button", name="Deutsch").click()
    open_de = page.get_by_role("button", name="Testergebnisse zurücksetzen")
    expect(open_de).to_be_visible()
    heading = page.get_by_role("heading", name="Entwicklung", exact=True).bounding_box()
    button = open_de.bounding_box()
    assert heading and button
    assert (
        button["y"]
        <= heading["y"] + heading["height"] / 2
        <= button["y"] + button["height"]
    )
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    screenshot(page, "dashboard-development-de")
    open_de.click()
    dialog = page.get_by_role("dialog")
    high_scores = dialog.get_by_role("radio", name="Nur Rekorde")
    expect(high_scores).to_be_checked()
    expect(high_scores).to_be_focused()
    expect(dialog.get_by_role("status")).to_have_count(0)
    page.keyboard.press("ArrowDown")
    expect(dialog.get_by_role("radio", name="Alle Testergebnisse")).to_be_checked()
    expect(dialog.get_by_role("status")).to_contain_text("Fortschritt")
    assert dialog.evaluate("d => d.scrollWidth <= d.clientWidth")
    screenshot(page, "reset-de", full_page=False)
    page.keyboard.press("Escape")
    expect(open_de).to_be_focused()
    assert player()["highscore"] == 500

    page.set_viewport_size({"width": 1280, "height": 900})
    page.get_by_role("button", name="English").click()
    reset.click()
    expect(dialog).to_have_accessible_name("Reset test results")
    expect(dialog).to_have_accessible_description("Skyline · Winter Jam")
    expect(dialog.get_by_role("status")).to_have_count(0)
    expect(dialog.get_by_role("radio", name="High scores only")).to_be_checked()
    screenshot(page, "reset", full_page=False)
    confirm = dialog.get_by_role("button", name="Reset", exact=True)
    confirm.click()
    expect(page.get_by_text("Test results reset.")).to_be_visible()
    expect(reset).to_be_focused()
    result = player()
    assert result["highscore"] is None and result["progress"] == 25
    assert result["played_this_game"] is True
    expect(page.locator('select[name="direction"]')).to_be_enabled()
    reset.click()
    dialog.get_by_role("radio", name="All test results").check()
    expect(dialog.get_by_role("status")).to_contain_text(
        "progress, unlocks and participation"
    )
    screenshot(page, "reset-full", full_page=False)
    with page.expect_response("**/reset") as response:
        confirm.click()
    assert response.value.ok
    assert player()["played_this_game"] is False


def check_integrations(page, api, credential):
    integration = page.locator("app-integration")
    expect(integration.locator("select")).to_have_count(0)
    expect(integration).not_to_contain_text(api)
    expect(integration.locator("img")).to_have_count(4)
    expect(integration.get_by_role("radio", name="Godot")).to_be_checked()

    def download(filename, setup, marker):
        expect(integration).to_contain_text(setup)
        with page.expect_download() as downloading:
            integration.get_by_role("link", name=f"Download {filename}").click()
        item = downloading.value
        assert item.suggested_filename == filename
        source = item.path().read_text(encoding="utf-8")
        assert api + "/v1" in source and credential not in source
        assert marker in source

    download("Score.gd", "res://score.key", "extends Node")
    expect(integration.locator("dl")).to_contain_text("Supported")
    expect(integration.locator("details p").first).not_to_be_visible()
    integration.locator("summary").press("Enter")
    expect(integration.locator("details p").first).to_be_visible()
    expect(integration.locator("details")).to_contain_text("SCORE_API_KEY")
    screenshot(page, "dashboard-exports")
    integration.locator("summary").press("Enter")
    integration.get_by_role("radio", name="C#").check()
    download("Score.cs", "Godot .NET", "Godot")
    expect(integration.locator("dl")).to_contain_text("Unavailable in Godot 4 with C#")
    screenshot(page, "dashboard-godot-csharp")
    integration.locator(".platforms label").filter(has_text="Unity").click()
    expect(integration.get_by_role("radio", name="GDScript")).to_have_count(0)
    download("Score.cs", "Assets/Resources/score-key.txt", "UnityEngine")
    screenshot(page, "dashboard-unity")
    integration.get_by_role("radio", name="Unity").press("ArrowRight")
    unreal = integration.get_by_role("radio", name="Unreal")
    expect(unreal).to_be_checked()
    download("JamScore.h", "Content/Score/score.key", "struct FJamScore")
    expect(integration).to_contain_text("uses localhost")
    expect(integration.locator("dl")).to_contain_text("Not supported")
    integration.locator("summary").press("Enter")
    expect(integration.locator("details")).to_contain_text(
        "Additional Non-Asset Directories to Package"
    )
    screenshot(page, "dashboard-unreal")
    page.set_viewport_size({"width": 320, "height": 720})
    page.get_by_role("button", name="Deutsch").click()
    expect(integration.locator("dl")).to_contain_text("Web-Export")
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    screenshot(page, "dashboard-unreal-de")
    page.get_by_role("button", name="English").click()
    page.set_viewport_size({"width": 1280, "height": 900})
    dashboard = page.url
    integration.get_by_role("link", name="API documentation").click()
    expect(page.locator(".languages [aria-current]")).to_have_text("Unreal C++")
    expect(page.locator(".start")).to_contain_text("PrivateDependencyModuleNames")
    expect(page.locator(".start")).to_contain_text("uses localhost")
    expect(page.locator(".source pre")).to_contain_text(
        'FJamScore::Progress(TEXT("Alex"), 75'
    )
    screenshot(page, "docs-unreal")
    page.locator("app-api-reference a.back").click()
    expect(page).to_have_url(dashboard)
    expect(unreal).to_be_checked()
    unreal.press("ArrowRight")
    expect(integration.get_by_role("radio", name="Python")).to_be_checked()
    download("score.py", "SCORE_API_KEY", "import asyncio")
    expect(integration.locator("dl")).to_contain_text("Not supported")
    screenshot(page, "dashboard-python")
    integration.get_by_role("link", name="API documentation").click()
    expect(page.get_by_role("heading", name="Game API")).to_be_visible()
    expect(page.locator("#api-base")).to_have_text(api + "/v1")
    expect(page.locator(".source pre")).to_contain_text("async def main():")
    expect(page.locator(".source pre")).to_contain_text("await score.progress(")
    expect(page.locator(".source strong")).to_have_text("test_score.py")
    assert credential not in page.content()
    screenshot(page, "docs-python")
    mode = page.get_by_role("button", name="Night mode", exact=True)
    mode.click()
    expect(page.locator("html")).to_have_css("color-scheme", "light")
    expect(page.locator(".source")).to_have_css(
        "background-color", "rgb(233, 235, 238)"
    )
    screenshot(page, "docs-python-light")
    mode.click()
    topics = page.locator("#api-topics")
    topics.get_by_role("link", name="Limits and errors").click()
    expect(page.locator("#errors")).to_contain_text("error.retry_after")
    screenshot(page, "docs-errors")
    topics.get_by_role("link", name="Save progress").click()
    expect(page.locator("#progress .request-url")).to_have_text(
        f"POST {api}/v1/progress"
    )
    expect(page.locator("#progress .examples pre").first).to_contain_text(
        '"progress": 75'
    )
    expect(page.locator("article")).to_be_focused()
    screenshot(page, "docs-progress")
    page.set_viewport_size({"width": 860, "height": 850})
    topics.get_by_role("link", name="Look up a player").click()
    expect(page.locator("#player .call")).to_contain_text(
        'result = await score.player("Alex")'
    )
    screenshot(page, "docs-player-tablet")
    page.go_back()
    expect(page.locator("#progress .call")).to_be_visible()
    page.set_viewport_size({"width": 320, "height": 720})
    page.get_by_role("button", name="Deutsch").click()
    expect(page.get_by_role("heading", name="Spiel-API")).to_be_visible()
    expect(page.locator("#progress .call")).to_contain_text(
        'await score.progress("Alex", 75)'
    )
    screenshot(page, "docs-progress-de")
    for label, call in (
        ("Godot GDScript", "await Score.progress("),
        ("Godot C#", "await Score.Progress("),
        ("Unity C#", "StartCoroutine(Score.Progress("),
        ("Unreal C++", "FJamScore::Progress("),
        ("cURL", "curl -sS"),
    ):
        page.get_by_role("link", name=label, exact=True).click()
        expect(page.locator("#progress .call")).to_contain_text(call)
        expect(page.locator(".call pre")).to_have_css("white-space", "pre")
        expect(page.locator(".call pre")).to_have_css("overflow-x", "auto")
        if label == "Unreal C++":
            page.locator(".call button").press("Tab")
            expect(page.locator(".call pre")).to_be_focused()
            page.keyboard.press("ArrowRight")
            page.wait_for_function("document.querySelector('.call pre').scrollLeft > 0")
        assert page.evaluate(
            "document.documentElement.scrollWidth <= window.innerWidth"
        )
    expect(page.locator("#progress .call")).to_contain_text(api + "/v1/progress")
    page.get_by_role("link", name="Python", exact=True).click()
    contents = page.get_by_role("button", name="Inhalt")
    expect(topics).not_to_be_visible()
    contents.click()
    expect(topics).to_be_visible()
    screenshot(page, "docs-menu-de", full_page=False)
    topics.get_by_role("link", name="Einheiten für Rekorde").press("Escape")
    expect(contents).to_be_focused()
    contents.press("Enter")
    topics.get_by_role("link", name="Einheiten für Rekorde").press("Enter")
    expect(topics).not_to_be_visible()
    expect(page.locator("#units")).to_contain_text("01:23,456")
    expect(page.locator("#units tbody th small").first).to_be_visible()
    screenshot(page, "docs-units-de")
    contents.click()
    topics.get_by_role("link", name="Einrichtung").click()
    source = page.locator(".source pre")
    expect(source).to_contain_text('await score.progress( "Alex", 75 )')
    assert source.evaluate("el => el.scrollWidth <= el.clientWidth")
    # Windows prefers the narrower Consolas. Exercise the Linux fallback too.
    fallback = page.add_style_tag(
        content=".source pre code {font-family: 'Liberation Mono', monospace}"
    )
    assert source.evaluate("el => el.scrollWidth <= el.clientWidth")
    fallback.evaluate("el => el.remove()")
    screenshot(page, "docs-python-de")
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    page.get_by_role("button", name="English").click()
    page.set_viewport_size({"width": 1280, "height": 900})
    page.locator("app-api-reference a.back").click()
    expect(page).to_have_url(dashboard)
    expect(page.get_by_role("heading", name="Skyline")).to_be_visible()
    expect(integration.get_by_role("radio", name="Python")).to_be_checked()


def check_key_dialog(page):
    dialog = page.get_by_role("dialog")
    key = dialog.locator("code").inner_text()
    assert len(key) == 43
    dashboard = page.url
    page.keyboard.press("Escape")
    page.mouse.click(5, 5)
    expect(dialog).to_be_visible()
    page.evaluate("""() => new Promise(resolve => {
        addEventListener('popstate', () => resolve(), {once: true});
        history.back();
    })""")
    expect(page).to_have_url(dashboard)
    expect(dialog).to_be_visible()
    with page.expect_event("dialog") as prompt:
        page.evaluate("() => { setTimeout(() => location.reload(), 0) }")
    prompt.value.dismiss()
    assert prompt.value.type == "beforeunload"
    assert dialog.locator("code").inner_text() == key
    dialog.get_by_role("button", name="Close").click()
    expect(page.get_by_role("button", name="Replace key · Development")).to_be_focused()
    return key


def check_pages(page, port, seed):
    page.goto(f"https://score.localhost:{port}/jams/{seed['jam']}")
    board = page.locator("app-board")
    expect(board.locator("tbody tr")).to_have_count(100)
    board.locator('a[rel="next"]').first.click()
    expect(board.locator("tbody tr")).to_have_count(5)
    assert "?page=2" in page.url
    field = board.get_by_role("searchbox")
    field.fill("p099")
    expect(board.locator("tbody tr")).to_have_count(1)
    expect(board.locator("[data-rank]")).to_have_text("6")
    expect(field).to_be_focused()
    field.clear()
    expect(board.locator("tbody tr")).to_have_count(100)
    player = board.get_by_role("link", name="P075", exact=True)
    player.scroll_into_view_if_needed()
    scroll = page.evaluate("scrollY")
    assert scroll > 1000
    player.click()
    expect(page.get_by_role("heading", name="P075")).to_be_visible()
    page.go_back()
    expect(player).to_be_in_viewport()
    print(
        "Pagination, search across pages, global ranks and scroll restoration passed."
    )


def check_old_tab(context, port):
    page = context.new_page()
    site = f"https://score.localhost:{port}"
    page.goto(site)
    dashboard = page.get_by_role("link", name="Dashboard", exact=True)
    expect(dashboard).to_be_visible()
    # A previous build's chunk disappears while an already-open tab is idle.
    page.route("**/chunk-*.js", lambda route: route.fulfill(status=404), times=1)
    with page.expect_request(lambda request: request.is_navigation_request()):
        dashboard.click()
    expect(page).to_have_url(site + "/dashboard")
    expect(page.locator("main")).to_contain_text("Sign-in is currently unavailable")
    page.close()
    print("Dashboard recovered from a missing route bundle after redeploy.")


def check_site(page, port, seed):
    site = f"https://score.localhost:{port}"
    api = f"https://api.localhost:{port}"
    for path in ("/v1/player", "/health"):
        assert page.request.get(site + path).status == 404
    for path in ("/", "/admin/", "/api/session", "/auth/login"):
        assert page.request.get(api + path).status == 404
    for path in ("/missing.js", "/old.css", "/icons/missing.svg"):
        assert page.request.get(site + path).status == 404, path
    assert page.request.get(site + "/docs/api?client=python").status == 200
    assert page.request.get(site + "/admin", max_redirects=0).status == 301
    assert "alt-svc" not in page.request.get(site).headers
    assert page.request.post(site + "/admin/login/", data="a" * 131073).status == 413
    rejected = page.request.post(
        api + "/v1/progress",
        headers={"Content-Type": "application/json", "Origin": site},
        data=" " * 4097,
    )
    assert rejected.status == 413
    assert rejected.headers["access-control-allow-origin"] == "*"
    assert rejected.json()["error"]["code"] == "body_too_large"

    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.set_default_timeout(10000)
    page.goto(site)
    winter = page.get_by_role("link", name="Winter Jam")
    expect(winter).to_be_visible()
    register = page.get_by_role("link", name="Register a game", exact=True)
    expect(register).to_have_count(0)
    screenshot(page, "jams")
    winter.click()
    expect(page.get_by_role("heading", name="Winter Jam")).to_be_visible()
    board = page.locator("app-board")
    expect(board.locator("tbody tr")).to_have_count(4)
    expect(board.locator("td [data-rank]")).to_have_text(["1", "2", "2", "4"])
    jam_route = f"/dashboard/jams/{seed['jam']}"
    expect(register).to_have_attribute("href", jam_route)
    screenshot(page, "jam")
    check_night_mode(page)

    # A real production write in this disposable database should be visible
    # on the existing page after the next poll. Development never appears.
    page.get_by_role("searchbox").fill("nova")
    # Wait for the search request so it cannot make the poll check pass.
    expect(board).to_contain_text("No matching names")
    reply = page.request.post(
        api + "/v1/progress",
        headers={"X-API-Key": seed["public"]},
        data={"name": "Nova", "progress": 100},
    )
    assert reply.ok
    expect(page.get_by_role("link", name="NOVA")).to_be_visible(timeout=9000)
    expect(page.get_by_role("searchbox")).to_have_value("nova")
    page.get_by_role("searchbox").clear()
    expect(board.locator("tbody tr")).to_have_count(5)
    expect(board.locator("tbody")).not_to_contain_text("ALEX")
    page.get_by_role("link", name="ADA").click()
    expect(page.get_by_role("heading", name="ADA")).to_be_visible()
    expect(page.locator("main")).to_contain_text("Everyone playing as ADA")
    expect(page.locator("main")).to_contain_text("First landing")
    expect(page.locator("main")).to_contain_text("9,700 pts")
    page.get_by_role("button", name="Deutsch").click()
    page.reload()
    expect(page.get_by_role("button", name="Nachtmodus")).to_have_attribute(
        "aria-pressed", "true"
    )
    expect(page.locator("html")).to_have_css("color-scheme", "dark")
    expect(page.locator("main")).to_contain_text("9.700 Pkt.")
    page.set_viewport_size({"width": 360, "height": 780})
    screenshot(page, "player-de")
    page.get_by_role("link", name="Orbit").click()
    expect(page.locator("main")).to_contain_text("First landing")
    badge = page.get_by_role("listitem").filter(has_text="First landing")
    expect(badge).to_contain_text("20 %")
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    screenshot(page, "game-de")
    page.get_by_role("button", name="English").click()
    page.set_viewport_size({"width": 1280, "height": 900})
    page.goto(site + jam_route)
    expect(
        page.get_by_role("heading", name="Register a game for Winter Jam")
    ).to_be_visible()
    expect(page.locator("main")).to_contain_text("Sign-in is currently unavailable")
    page.get_by_role("link", name="Cancel").click()
    expect(register).to_be_visible()
    page.goto(site + "/admin/login/")
    page.locator("#id_username").fill("organizer")
    page.locator("#id_password").fill(seed["password"])
    page.locator('input[type="submit"]').click()
    page.wait_for_url(site + "/admin/")
    page.goto(site + "/dashboard")
    expect(page.get_by_role("heading", name="Choose a jam")).to_be_visible()
    page.goto(site + f"/jams/{seed['jam']}")
    register.click()
    page.wait_for_url(site + jam_route)
    expect(
        page.get_by_role("heading", name="Register a game for Winter Jam")
    ).to_be_visible()
    expect(page.locator("select")).to_have_count(0)
    page.locator('input[name="title"]').fill("Skyline")
    mode = page.get_by_role("button", name="Night mode", exact=True)
    expect(mode).to_have_attribute("aria-pressed", "true")
    mode.click()
    expect(page.locator('input[name="title"]')).to_have_value("Skyline")
    expect(page.locator("html")).to_have_css("color-scheme", "light")
    page.get_by_role("button", name="Register game").click()
    expect(page.get_by_role("heading", name="Skyline")).to_be_visible()
    page.get_by_role("link", name="Winter Jam", exact=True).click()
    page.get_by_role("link", name="Manage game").click()
    expect(page.get_by_role("heading", name="Skyline")).to_be_visible()
    page.locator('select[name="unit"]').select_option("time_ms")
    expect(page.locator('select[name="direction"]')).to_have_value("lower")
    page.get_by_role("button", name="Save changes").click()
    expect(page.get_by_text("Changes saved.")).to_be_visible()
    expect(page.get_by_role("button", name="Save changes")).to_be_focused()
    expect(page.locator('select[name="unit"]')).to_have_value("time_ms")
    expect(page.locator('select[name="direction"]')).to_have_value("lower")
    add = page.get_by_role("button", name="Add achievement")
    add.click()
    editor = page.locator("#achievement-editor")
    expect(editor.locator('input[name="identifier"]')).to_be_focused()
    editor.locator('input[name="identifier"]').fill("first_win")
    page.locator('input[name="name"]').fill("First win")
    editor.get_by_role("button", name="Save achievement").click()
    expect(page.get_by_role("heading", name="First win")).to_be_visible()
    expect(page.locator("app-settings h2 .count")).to_have_text("(1/5)")
    expect(add).to_be_focused()
    screenshot(page, "dashboard")
    mode.click()
    expect(page.locator("html")).to_have_css("color-scheme", "dark")
    screenshot(page, "dashboard-night")
    edit = page.get_by_role("button", name="Edit · First win")
    edit.click()
    expect(editor.locator('input[name="name"]')).to_be_focused()
    expect(editor.locator('input[name="identifier"]')).not_to_be_editable()
    page.set_viewport_size({"width": 320, "height": 720})
    page.get_by_role("button", name="Deutsch").click()
    expect(editor.get_by_role("button", name="Abbrechen")).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    editor.get_by_role("button", name="Abbrechen").click()
    page.get_by_role("button", name="English").click()
    page.set_viewport_size({"width": 1280, "height": 900})
    # Keep a second tab on the pre-creation dashboard. Its stale button must
    # never rotate the key that the first tab is about to receive.
    stale = page.context.new_page()
    stale.goto(page.url)
    stale_create = stale.get_by_role("button", name="Create key · Development")
    expect(stale_create).to_be_visible()
    page.get_by_role("button", name="Create key · Development").click()
    credential = check_key_dialog(page)
    stale_create.click()
    expect(stale.get_by_role("alert")).to_contain_text("A key already exists")
    expect(stale.get_by_role("dialog")).to_have_count(0)
    stale.close()
    page.reload()
    expect(page.get_by_role("button", name="Replace key · Development")).to_be_visible()
    expect(page.locator('select[name="unit"]')).to_have_value("time_ms")
    expect(page.locator('select[name="direction"]')).to_have_value("lower")
    assert credential not in page.content()
    check_test_reset(page, api, credential)
    check_integrations(page, api, credential)
    page.get_by_role("button", name="Sign out").click()
    expect(page.locator("main")).to_contain_text("Sign-in is currently unavailable")
    expect(page.locator("app-access")).to_have_count(0)
    assert not errors, errors
    print(
        "Both hosts, live ranks, localized player pages and dashboard actions passed."
    )


def check_proxy_limits(compose):
    # Validate the adapted handlers. A body cap alone still streams the
    # first bytes to a worker while the client is sending the rest.
    config = json.loads(
        compose(
            "exec",
            "-T",
            "proxy",
            "caddy",
            "adapt",
            "--config",
            "/etc/caddy/Caddyfile",
            capture=True,
        )
    )

    def handlers(node):
        if isinstance(node, dict):
            if "handler" in node:
                yield node
            for value in node.values():
                yield from handlers(value)
        elif isinstance(node, list):
            for item in node:
                yield from handlers(item)

    (server,) = config["apps"]["http"]["servers"].values()
    assert 0 < server["read_header_timeout"] <= 5_000_000_000
    assert 0 < server["read_timeout"] <= 10_000_000_000
    assert len(server["routes"]) == 2
    for route in server["routes"]:
        items = list(handlers(route))
        (limit,) = [h["max_size"] for h in items if h["handler"] == "request_body"]
        (proxy,) = [h for h in items if h["handler"] == "reverse_proxy"]
        assert 0 < limit < proxy["request_buffers"] <= 256 * 1024
        # Gunicorn closes an idle connection after ten seconds.
        assert 0 < proxy["transport"]["keep_alive"]["idle_timeout"] < 10_000_000_000


def check_proxy_errors(compose, page, port):
    # Check both reverse proxies while the backend is offline.
    compose("stop", "app")
    marker = "private" + secrets.token_hex(8)
    for host, path in (
        ("score", "/auth/callback?code=" + marker + "&state=" + marker),
        ("api", "/v1/player?name=" + marker),
    ):
        response = page.request.get(
            f"https://{host}.localhost:{port}{path}",
            headers={"X-API-Key": marker, "Referer": "https://example.org/?" + marker},
        )
        assert response.status == 502
    logs = compose("logs", "--no-color", "proxy", capture=True)
    for host in ("score.localhost", "api.localhost"):
        assert any(
            host in line and '"status":502' in line for line in logs.splitlines()
        )
    assert marker not in logs, "Private request data in proxy error logs"
    print("Proxy failure logs omit headers and request URLs.")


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

    def compose(*args, capture=False, script=None, check=True, binary=False):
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
            check=check,
            cwd=ROOT,
            env=env,
            input=script,
            text=not binary,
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
        check_proxy_limits(compose)
        port = int(
            compose("port", "proxy", "443", capture=True).strip().rsplit(":", 1)[1]
        )
        seed = json.loads(django(SEED))
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            # Caddy uses a private, ephemeral CA for *.localhost.
            context = browser.new_context(
                ignore_https_errors=True, locale="en-US", color_scheme="light"
            )
            page = context.new_page()
            check_game(page, port, seed["key"], lambda: django(EXHAUST))
            check_site(page, port, seed)
            django(MORE_PLAYERS)
            check_pages(page, port, seed)
            check_old_tab(context, port)
            page.goto("about:blank")
            check_proxy_errors(compose, page, port)
            context.close()
            browser.close()
        check_recovery(compose, django)
    except Exception:
        # CI's other stack uses a different project and has no browser traffic.
        compose("ps", "-a", check=False)
        compose(
            "logs", "--no-color", "--tail", "40", "migrate", "app", "proxy", check=False
        )
        raise
    finally:
        compose("down", "--volumes", "--remove-orphans", "--rmi", "local")


if __name__ == "__main__":
    main()
