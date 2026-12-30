"""Run via run.py inside a one-off app container on the private test network."""

import gzip
import json
import math
import os
import random
import ssl
import threading
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from http.client import HTTPException, HTTPSConnection

from django.conf import settings
from django.db import connection

from jams.models import (
    Achievement,
    Environment,
    Game,
    Jam,
    Participation,
    Player,
    Unlock,
    User,
)
from jams.services import rotate_key


@dataclass(frozen=True)
class Profile:
    tabs: int
    rate: int  # Game API calls per second across all games.
    games_per_player: int
    players: int = 500


PROFILES = {
    "normal": Profile(60, 10, 10),
    "busy": Profile(300, 30, 10),
    "peak": Profile(500, 50, 10),
    "burst": Profile(300, 30, 10),
    "crowd": Profile(300, 30, 10),
    "dense": Profile(500, 50, 40),
    # Same 20,000 starting records as dense, with room to join more games.
    "growing": Profile(500, 50, 20, players=1000),
    "growing-300": Profile(300, 50, 20, players=1000),
}
SITE = "score.localhost"
API = "api.localhost"
CLIENTS = threading.local()


@dataclass
class Call:
    kind: str
    path: str
    game: int | None = None
    body: dict | None = None


def seed(profile):
    if (settings.SITE_HOST, settings.API_HOST) != (SITE, API) or Jam.objects.exists():
        raise RuntimeError("Expected the fresh local test installation.")
    rng = random.Random(42)
    jam = Jam.objects.create(name="Local load test")
    keys = {}
    badges = {}
    for i in range(40):
        user = User.objects.create_user(username=f"dev{i}")
        game = Game.objects.create(jam=jam, owner=user, title=f"Game {i:02}")
        # Public reads only see the production namespace of this disposable DB.
        keys[game.pk] = rotate_key(user, game, Environment.PRODUCTION)
        badges[game.pk] = Achievement.objects.create(
            game=game, identifier="win", name="First win"
        )
    people = Player.objects.bulk_create(
        Player(jam=jam, environment=Environment.PRODUCTION, name=f"P{i:04}")
        for i in range(profile.players)
    )
    entries = Participation.objects.bulk_create(
        Participation(
            game_id=g,
            player=p,
            progress=rng.randrange(101),
            highscore=rng.randrange(1000),
        )
        for p in people
        for g in rng.sample(list(keys), profile.games_per_player)
    )
    wins = [entry for entry in entries if entry.progress >= 75]
    Unlock.objects.bulk_create(
        Unlock(participation=entry, achievement=badges[entry.game_id]) for entry in wins
    )
    best = {(e.game_id, e.player.name): (e.progress, e.highscore) for e in entries}
    earned = {(e.game_id, e.player.name) for e in wins}
    with connection.cursor() as c:
        c.execute("CREATE EXTENSION pg_stat_statements")
        c.execute("ANALYZE")
    return jam.pk, keys, [p.name for p in people], best, earned


def public(tab, jam, games, names):
    if tab % 10 < 7:
        return Call("jam", f"/api/jams/{jam}")
    if tab % 10 < 9:
        return Call(
            "game", f"/api/games/{games[(tab // 10 * 2 + tab % 2) % len(games)]}"
        )
    return Call("player", f"/api/jams/{jam}/players/{names[tab % len(names)]}")


def action(rng, index, games, names, peak):
    # At peak, one popular game receives 500 requests/min, below its quota of 600.
    game = (
        games[0]
        if peak and index % 6 == 0
        else rng.choice(games[1:] if peak else games)
    )
    name = rng.choice(names).lower()
    choice = rng.randrange(10)
    if choice < 2:
        return Call("lookup", f"/v1/player?name={name}", game)
    if choice == 2:
        return Call("leaderboard", "/v1/leaderboard", game)
    if choice == 3:
        return Call("confirm", "/v1/player/confirm", game, {"name": name})
    if choice == 4:
        return Call(
            "unlock", "/v1/achievement", game, {"name": name, "achievement": "win"}
        )
    if choice == 5:
        return Call(
            "highscore",
            "/v1/highscore",
            game,
            {"name": name, "value": rng.randrange(1000)},
        )
    return Call(
        "progress", "/v1/progress", game, {"name": name, "progress": rng.randrange(101)}
    )


def client_for(host, tls):
    if not hasattr(CLIENTS, host):
        setattr(
            CLIENTS,
            host,
            HTTPSConnection(host, timeout=8 if host == SITE else 5, context=tls),
        )
    return getattr(CLIENTS, host)


def fetch(call, keys, tls):
    client = client_for(SITE if call.game is None else API, tls)
    headers = {"Accept-Encoding": "gzip"}
    if call.game is not None:
        headers["X-API-Key"] = keys[call.game]
    if call.body:
        headers["Content-Type"] = "application/json"
    try:
        client.request(
            "POST" if call.body else "GET",
            call.path,
            json.dumps(call.body) if call.body else None,
            headers,
        )
        response = client.getresponse()
        raw = response.read()
        if response.getheader("Content-Encoding") == "gzip":
            raw = gzip.decompress(raw)
        return response.status, json.loads(raw) if response.status == 200 else {}
    except (OSError, HTTPException, ValueError) as exc:
        client.close()
        return type(exc).__name__, {}


def send(due, call, keys, tls):
    start = time.monotonic()
    status, data = fetch(call, keys, tls)
    end = time.monotonic()
    # Do not keep full standings in memory between polls.
    return status, (start - due) * 1000, (end - due) * 1000, data.get("updated", False)


def drive(profile, seconds, jam, keys, names, tls):
    tabs, rate = PROFILES[profile].tabs, PROFILES[profile].rate
    games = list(keys)
    rng = random.Random(123)
    pages = [public(i, jam, games, names) for i in range(tabs)]
    # Schedule against a clock, independently of response times. Angular skips
    # a poll if the last request from that tab is still outstanding.
    simultaneous = profile in ("burst", "crowd")
    events = [(0 if simultaneous else i * 3 / tabs, i) for i in range(tabs)]
    events.extend((i / rate, -1) for i in range(rate * 3))
    events.sort()
    refreshes = events
    if profile == "crowd":
        # Match the browser's one-time offset. Use a separate seed to keep
        # game requests identical to the synchronized burst control.
        spread = random.Random(456)
        refreshes = sorted(
            (spread.randrange(1500) / 1000 if tab >= 0 else offset, tab)
            for offset, tab in events
        )
    active = {}
    sent = []
    skipped = 0
    # Establish connections before timing. A slow response must not trigger
    # hundreds of new threads and TLS handshakes in the generator.
    workers = tabs + 32 if simultaneous else 64
    ready = threading.Barrier(workers, timeout=20)

    def warm(_):
        # Complete a real request on each connection. An unused TLS socket
        # is still on Caddy's short header deadline, not its keepalive timer.
        for host, path in ((SITE, "/favicon.svg"), (API, "/health")):
            client = client_for(host, tls)
            client.request("GET", path)
            response = client.getresponse()
            response.read()
            assert response.status == 200 and not response.will_close
        ready.wait()

    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(warm, range(workers)))
        before = sql_stats()
        print("Timed traffic started.", flush=True)
        start = time.monotonic()
        for cycle in range(seconds // 3):
            schedule = events if cycle == 0 else refreshes
            for offset, tab in schedule:
                due = start + cycle * 3 + offset
                if (delay := due - time.monotonic()) > 0:
                    time.sleep(delay)
                if tab == -1:
                    call = action(
                        rng,
                        cycle * 3 * rate + round(offset * rate),
                        games,
                        names,
                        rate == 50,
                    )
                else:
                    if tab in active and not active[tab].done():
                        skipped += 1
                        continue
                    call = pages[tab]
                job = pool.submit(send, due, call, keys, tls)
                if tab >= 0:
                    active[tab] = job
                sent.append((cycle, call, job))
        time.sleep(max(0, start + seconds - time.monotonic()))
    return sent, skipped, time.monotonic() - start, before


def sql_stats():
    with connection.cursor() as c:
        c.execute("""
            SELECT queryid, calls, total_exec_time, query
            FROM pg_stat_statements
            WHERE dbid = (SELECT oid FROM pg_database WHERE datname=current_database())
              AND query NOT LIKE '%pg_stat_%'
        """)
        return {ident: (calls, ms, query) for ident, calls, ms, query in c}


def sql_report(before, after, duration):
    sql = []
    for ident, (calls, ms, query) in after.items():
        prev_calls, prev_ms, _ = before.get(ident, (0, 0, ""))
        if calls > prev_calls:
            sql.append((ms - prev_ms, calls - prev_calls, query))
    total = sum(ms for ms, _, _ in sql)
    print(
        f"SQL: {sum(count for _, count, _ in sql) / duration:.1f} calls/s, {total / duration:.1f} ms execution/s"
    )
    for ms, count, query in sorted(sql, reverse=True)[:3]:
        print(
            f"  {ms / total:.1%} SQL time, {count} calls at {ms / count:.2f} ms: {query[:112]}"
        )


def percentiles(values):
    values = sorted(values)
    return [
        round(values[math.ceil(p * len(values)) - 1], 1) for p in (0.50, 0.95, 0.99, 1)
    ]


def report(sent, skipped, duration, best, earned):
    status_counts = Counter()
    failures = Counter()
    latency = defaultdict(list)
    windows = defaultdict(list)
    lag = []
    updated = 0
    late = 0
    for cycle, call, job in sent:
        status, delay, elapsed, changed = job.result()
        status_counts[str(status)] += 1
        lag.append(delay)
        windows[cycle].append((delay, elapsed - delay))
        if status != 200:
            failures[f"{call.kind} {status}"] += 1
            continue
        latency[call.kind].append(elapsed)
        group = "public" if call.game is None else "api"
        latency[group].append(elapsed)
        latency[f"{group} after dispatch"].append(elapsed - delay)
        late += elapsed > (8000 if call.game is None else 5000)
        if call.body:
            latency["posts"].append(elapsed)
            updated += changed
            # Replay only acknowledged writes. Maxima and sets ignore completion order.
            pair = call.game, call.body["name"].upper()
            progress, highscore = best.get(pair, (0, None))
            if call.kind == "highscore":
                value = call.body["value"]
                highscore = value if highscore is None else max(highscore, value)
            if call.kind == "unlock":
                earned.add(pair)
            best[pair] = max(progress, call.body.get("progress", 0)), highscore
    print(
        f"HTTP: {dict(status_counts)}, {len(sent) / duration:.2f} finished/s over {duration:.2f}s, "
        f"{skipped} skipped polls, {late} late successes, {updated} responses with updated=true"
    )
    print(
        "HTTP 200 latency in ms, including queue unless marked: p50 / p95 / p99 / max"
    )
    print("  dispatch lag", percentiles(lag))
    for label, values in sorted(latency.items()):
        print(f"  {label} ({len(values)})", percentiles(values))
    for cycle, sample in windows.items():
        delays, response = zip(*sample, strict=True)
        if max(delays) > 100 or max(response) > 500:
            print(
                f"  First slow window at {cycle * 3}s: dispatch max {max(delays):.1f} ms, "
                f"response after dispatch {percentiles(response)} ms"
            )
            break
    if failures:
        print("Failures by endpoint:", dict(failures))
        # A timed-out POST may have committed even if the caller got no reply.
        raise SystemExit(
            "Failed requests. Exact replay of acknowledged results is inconclusive."
        )
    return not (late or skipped)


def ranked(scores, field):
    rank = 0
    previous = None
    for i, (name, value) in enumerate(
        sorted(scores.items(), key=lambda row: (-row[1], row[0])), 1
    ):
        if value != previous:
            rank = i
        previous = value
        yield {"name": name, field: value, "rank": rank}


def verify(jam, keys, tls, best, earned):
    def check_pages(kind, path, field, expected, player_counts=None):
        size = 100
        for offset in range(0, max(1, len(expected)), size):
            page = offset // size + 1
            # Verify the same bare first-page URL that the timed tabs used.
            url = path if page == 1 else f"{path}?page={page}"
            status, body = fetch(Call(kind, url), keys, tls)
            assert status == 200, f"Could not read {path} page {page}: {status}"
            assert body["total"] == len(expected), f"Incorrect count for {path}"
            assert body[field] == expected[offset : offset + size], (
                f"Incorrect rankings for {path} page {page}"
            )
            if player_counts is not None:
                assert {
                    g["id"]: g["player_count"] for g in body["games"]
                } == player_counts, f"Incorrect player counts for {path} page {page}"

    rows = Participation.objects.values_list(
        "game_id", "player__name", "progress", "highscore"
    )
    assert {(g, n): (p, h) for g, n, p, h in rows} == best, "Score readback differs"
    wins = Unlock.objects.values_list(
        "participation__game_id", "participation__player__name"
    )
    assert set(wins) == earned, "Unlocks differ"
    totals = Counter()
    counts = Counter()
    boards = defaultdict(dict)
    for (game, name), (progress, highscore) in best.items():
        totals[name] += progress
        counts[game] += 1
        if highscore is not None:
            boards[game][name] = highscore
    check_pages(
        "jam", f"/api/jams/{jam}", "standings", list(ranked(totals, "total")), counts
    )
    for game in keys:
        check_pages(
            "game", f"/api/games/{game}", "entries", list(ranked(boards[game], "value"))
        )
    print(
        f"Verified {len(totals)} totals and ranks, {len(keys)} game boards, {len(best)} participations, {len(earned)} unlocks."
    )


def race(jam, keys, tls):
    # Force two games to create the same jam player and compete on each score.
    games = list(keys)[:2]
    barrier = threading.Barrier(40, timeout=10)

    def submit(i):
        body = {
            "name": "Racer" if i % 4 < 2 else "RACER",
            "progress": (i // 2 * 37) % 101,
        }
        call = Call("progress", "/v1/progress", games[i % 2], body)
        barrier.wait()
        return fetch(call, keys, tls)[0]

    with ThreadPoolExecutor(max_workers=barrier.parties) as pool:
        statuses = list(pool.map(submit, range(barrier.parties)))
    assert statuses == [200] * barrier.parties, Counter(statuses)
    status, player = fetch(Call("player", f"/api/jams/{jam}/players/RACER"), keys, tls)
    expected = max((i * 37) % 101 for i in range(20))
    assert status == 200 and player["total"] == 2 * expected
    assert {g["id"]: g["progress"] for g in player["games"]} == dict.fromkeys(
        games, expected
    )
    print(
        f"Verified 40 concurrent writes to one new name in two games, {2 * expected} total."
    )


def run(profile, seconds):
    tls = ssl.create_default_context(cadata=os.environ["LOAD_CA"])
    config = PROFILES[profile]
    jam, keys, names, best, earned = seed(config)
    print(
        f"{profile}: {config.tabs} tabs, {config.rate} API calls/s, "
        f"{len(best)} initial participations, {seconds}s"
    )
    verify(jam, keys, tls, best, earned)
    # The worker threads use their own connections. Reconnect for the final
    # checks instead of leaving the verifier's socket idle for up to 10 minutes.
    client_for(SITE, tls).close()
    sent, skipped, duration, before = drive(profile, seconds, jam, keys, names, tls)
    sql_report(before, sql_stats(), duration)
    ok = report(sent, skipped, duration, best, earned)
    verify(jam, keys, tls, best, earned)
    if profile in ("burst", "crowd"):
        race(jam, keys, tls)
    if not ok:
        raise SystemExit("Missed deadlines or skipped polls. Inspect results above.")
