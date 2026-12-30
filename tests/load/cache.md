# When would Score benefit from a standings cache?

[Issue #36](https://github.com/KIT-GameJam/Score/issues/36) · 30 December 2026

**Start without a cache for a jam expecting around 300 live viewers.**
With 20,000 starting player-game records, four logical CPUs sustained
300 tabs and 50 game calls per second for three minutes. The driver
skipped no refreshes. Game API p95 was 22 ms.

**Cache the first page if a large jam must sustain 500 viewers.**
With 500 tabs, the same server missed refreshes in both three-minute
runs without the cache. Neither cached run missed a refresh, although
one still had high latency. Standings and per-game counts took
about 97% of uncached SQL execution time. Only the experimental build
reused those results. The application on this branch is unchanged.

## Results

Game API p95 is the time in milliseconds by which 95% of requests
finished, including waits in the load generator. CPU is the average
number of logical CPUs used out of four. Slashes separate successive
runs of the same build. A dash marks an untested configuration.

| Profile | Seconds | API p95, uncached | API p95, cached | CPU, uncached | CPU, cached |
| --- | ---: | ---: | ---: | ---: | ---: |
| `normal` | 60 | 22.7 | — | 0.34 | — |
| `busy` | 60 | 23.2 / 19.5 | 32.9 / 19.3 | 1.61 / 1.37 | 1.17 / 0.99 |
| `peak` | 60 | 2912.2 / 21.7 / 24.4 | 22.4 / 22.1 | 2.95 / 2.20 / 2.30 | 1.79 / 1.73 |
| `crowd` | 60 | 59.7 / 32.1 | 1309.7 / 23.0 | 1.38 / 1.32 | 2.40 / 0.97 |
| `burst` | 60 | 860.6 | 514.8 | 1.34 | 1.00 |
| `dense` | 60 | 218.6 / 229.6 | 25.6 / 30.2 | 3.58 / 3.64 | 1.81 / 2.01 |
| `growing` | 60 | 104.7 | 35.1 | 3.72 | 2.59 |
| `growing` | 180 | 2957.3 / 2817.4 | 102.7 / 2076.4 | 3.90 / 3.76 | 2.89 / 2.87 |
| `growing-300` | 180 | 21.9 | — | 2.42 | — |

## What changed for players

- **Five thousand starting records.** Two uncached `peak` runs handled
  500 tabs and 50 game calls per second at 21.7–24.4 ms game API p95.
  An earlier attempt missed 428 polls and reached 2,912 ms p95,
  including substantial dispatch delay. Its cause is still unclear.
- **Twenty thousand starting records.** In `dense`, 500 players had
  already played all 40 games. Each of the two expensive queries ran
  7,000 times per minute without the cache and 1,827–1,866 times with
  it. Game API p95 dropped from 219–230 ms to 26–30 ms.
- **Simultaneous arrivals.** Both versions of `crowd` completed all
  refreshes. The cached game API p95 varied from 23 to 1,310 ms.
  No cause was established for that spike. Fully synchronized
  `burst` missed 13 polls uncached and one cached. Keep the website's
  existing refresh timing.

## Three minutes with 1,000 names

All five runs started with 1,000 names and 20 games per name. The
driver sent the same 9,000 game requests every time. Each run ended
with 22,732 player-game records and 5,993 unlocks. The 300-tab profile
scheduled 18,000 polls. The 500-tab profile scheduled 30,000. The
second pair of 500-tab tests reversed the order of the builds.

| Build | Tabs | Missed polls | Dispatch lag p95 (ms) | API p95 after dispatch (ms) | API p99 from schedule (ms) | SQL ms/s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Cached | 500 | 0 | 0.5 | 102.4 | 564.5 | 1352.7 |
| Uncached | 500 | 1000 | 2511.0 | 443.9 | 3701.5 | 3251.8 |
| Uncached | 300 | 0 | 0.5 | 21.6 | 28.6 | 1192.7 |
| Uncached | 500 | 491 | 2484.1 | 349.5 | 3083.8 | 3115.8 |
| Cached | 500 | 0 | 1726.7 | 384.0 | 2729.3 | 1789.3 |

At 500 tabs the cache cut SQL execution time by 43–58% and saved about
one logical CPU. Game request latency still varied. API p95 after
dispatch was 384 ms in the last cached run, up from 350 ms in the
preceding uncached run. The first cached run had a much lower p95 but
still reached 565 ms at p99, with 210 ms of dispatch lag at p99.

Queueing in the load generator accounts for much of the long delay
from scheduled time. The 300-tab run sent the same game traffic
without building up a queue. Retest on the intended host before
relying on a four-CPU server for 500 viewers.

## Method and limitations

The baseline was [Score at 9c019cf](https://github.com/KIT-GameJam/Score/tree/9c019cf659e4570a1744aa81d4822ecd26d457b4).
Each run used an isolated Docker Compose project with a fresh
PostgreSQL 19 database. Caddy, two Gunicorn workers with four threads
each and PostgreSQL shared four logical CPUs. The client could also
use the other CPUs. The host
was Docker Desktop 29.7.2 on Windows/WSL2 with 20 logical CPUs and
15.5 GiB. The machine was shared.

The [profiles](README.md#profiles) use the same seed in each pair.
Seventy percent of tabs repeatedly read one jam's first page, which
favors caching. The driver excludes internet latency and browser
rendering. The [per-run CSV](cache-runs.csv) includes p95 and p99 for
both APIs, dispatch delay, skipped polls, total SQL execution time per
second and the 42-second CPU samples, in run order. The after-dispatch
columns exclude waiting for a client thread. Concurrent SQL statements
can add up to more than 1,000 ms of execution per elapsed second.

All 403,867 requests sent across 27 runs returned HTTP 200, including
96,600 game API requests. Five runs failed the timing check because
the driver skipped 1,933 polls in total. Skipped polls sent no request.

After each run, the driver independently replayed acknowledged game
writes. It checked the database for every player's progress, personal
best and unlocks, then verified totals, ranks and per-game counts
on the public API. The timed phase measured performance. Full result
checks ran before traffic started and after it drained.

## Freshness and cost

Each worker kept one entry per jam for up to one second. It held
the first 100 production standings, total number of names and per-game
player counts. Searches and later pages still queried PostgreSQL.
Jam visibility, game titles and registration were read on every request.

The worker compared a cached UUID with the version in the jam row.
A first production participation or progress increase changed that
version in the same transaction. Removals, full production resets and
undo also changed it. A request fetching the jam after commit could
no longer reuse the old entry. A request already in flight could
still overlap a write.

In a separate check, expiry was extended to one hour so that it could
not hide missing invalidation. After service-layer writes, HTTPS reads
from both workers matched expectations in 25 states. These included
separate jams, development data, owner and guest views, rollback,
removals, resets and undo.

The cost is a schema change and an extra write to the same jam row
across games. New write paths must maintain the version. Direct database
edits bypass it. Workers can duplicate work on simultaneous misses.
No external cache service was used.
