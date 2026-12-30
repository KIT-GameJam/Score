# Local load test · 29 December 2026

The [follow-up cache comparison](cache.md) uses 100-row pages and
includes a jam where 1,000 players are still joining games.

**Four logical CPUs handled the 500-tab test at 217 requests per
second.** With two CPUs, the same workload exceeded capacity and missed
894 of 10,000 scheduled refreshes. The 300-tab test passed on both
configurations when refreshes were staggered.

## Results

Each row is one minute of scheduled traffic against the same initial
data for that [profile](README.md#profiles). All 63,271 requests sent
returned HTTP 200, including 10,409 POSTs. Some POSTs confirmed existing
players or repeated scores and unlocks. All final score and ranking
checks passed. The two runs with missed refreshes failed the timing
check. A missed poll means the tab was still waiting for the last refresh.

| Profile | CPUs | Tabs | Game calls/s | HTTP 200 | Missed polls | Public p95 | Game API p95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| normal | 2 | 60 | 10 | 1,800 | 0 | 15.1 ms | 20.6 ms |
| busy | 2 | 300 | 30 | 7,800 | 0 | 17.9 ms | 23 ms |
| peak | 2 | 500 | 50 | 12,106 | 894 | 3,123.2 ms | 3,119.9 ms |
| busy | 4 | 300 | 30 | 7,800 | 0 | 14.9 ms | 17.5 ms |
| burst | 4 | 300 | 30 | 7,765 | 35 | 1,032.2 ms | 879.9 ms |
| peak | 4 | 500 | 50 | 13,000 | 0 | 16.1 ms | 19.6 ms |
| dense | 4 | 500 | 50 | 13,000 | 0 | 870.4 ms | 863.8 ms |

The p95 is the time by which 95% of responses had arrived and been
decoded, measured from the scheduled start. The client queues work when
its threads are occupied. At two CPUs in `peak`, the game API p95 was
445 ms **after dispatch**, compared with 3.12 s including that queue.
In `dense` the corresponding figures were 337 ms and 864 ms.

In a separate **three-minute run** of `peak --server-cpus 4 --seconds 180`,
all 39,000 requests succeeded with no missed polls. Public p95 was
26.1 ms and game API p95 was 32.0 ms. The number of player-game records
grew from 5,000 to 8,762. All 500 totals, 40 game boards and 2,146
unlocks matched the submitted results.

## Where the time went

| Profile | CPUs | Completed/s | API POST p95 | SQL calls/s | PostgreSQL CPU | Total server CPU |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| normal | 2 | 30.0 | 22.4 ms | 213 | 0.14 | 0.33 |
| busy | 2 | 130.0 | 25 ms | 826 | 0.60 | 1.32 |
| peak | 2 | 196.8 | 3,121.5 ms | 1,274 | 0.93 | 1.98 |
| busy | 4 | 130.0 | 18.3 ms | 826 | 0.63 | 1.41 |
| burst | 4 | 129.3 | 849.3 ms | 822 | 0.61 | 1.35 |
| peak | 4 | 216.6 | 20.3 ms | 1,376 | 1.04 | 2.25 |
| dense | 4 | 216.3 | 872.2 ms | 1,286 | 2.42 | 3.74 |

CPU values are average logical CPUs used. Server CPU includes the app,
PostgreSQL and Caddy. Each sample covers about 42 seconds of traffic
using the containers' cgroup CPU counters. The [runner](README.md#read-the-output)
now collects equivalent samples alongside SQL statistics. The original
measurements used full leaderboards, before 100-row pages were introduced.
Completed requests per second include
the time to finish outstanding requests.

- **Repeated refreshes.** With four CPUs and 300 tabs, public p95 was
  1,032 ms for simultaneous refreshes and 15 ms for staggered ones.
  The client used 332 threads for the burst and 64 for staggered traffic.
  The [follow-up](#simultaneous-page-loads--30-december-2026) tested
  spreading refreshes while keeping the first page load immediate.
- **Long-lived jams.** Moving from 5,000 to 20,000 initial player-game
  records raised PostgreSQL usage from 1.04 to 2.42 CPUs in the 500-tab
  test. The [jam standings](../../jams/queries.py) and [player counts](../../gateway/public.py)
  accounted for 96.9% of SQL execution time in `dense`. Both are recalculated
  on every jam poll. These are the first queries to revisit if large jams
  slow down. Keep session-specific registration and moderation changes
  in mind before sharing results between requests.
- **Competing writes.** Outside the timed `burst` run, 40 simultaneous
  progress updates used two spellings of the same new name in two games.
  Each retained 97 points. The player page showed 194 in total.

## Scope and repeatability

The [runner](README.md#run-locally) used Score `9c05002` with Caddy,
two Gunicorn workers with four threads each and PostgreSQL 19.0.
Docker Desktop 29.7.2 on Windows/WSL2 had 20 logical CPUs and 15.5 GiB
of memory available. Each row used `--server-cpus` with the listed count.
CPU affinity on a shared machine only approximates a server of that size.

Three preliminary 300-tab runs without CPU affinity stalled intermittently,
skipping 300, 300 and 550 refreshes. A two-minute repeat with separate
static-file, health and database probes completed 15,600 requests without
a missed refresh. The cause of the earlier stalls remains uncertain.
Repeat the profiles on the intended host before deciding how much capacity
to reserve.

## Simultaneous page loads · 30 December 2026

The website now spreads the first refresh over 1.5 seconds and keeps
three seconds between later refreshes. To measure this change, the
[two profiles](README.md#profiles) started 300 tabs together and sent
the same 30 game requests per second. Each ran for one minute with four
logical CPUs, 332 client threads, 100-row pages and 5,000 initial
player-game records. Unlike the tests above, both runs include the
changes to pagination and proxy timeouts made after `dad4a40`.

| Refresh timing | HTTP 200 | Missed polls | Public p95 | Game API p95 | Server CPU |
| --- | ---: | ---: | ---: | ---: | ---: |
| `burst`, fully synchronized | 7,778 | 22 | 1,198.5 ms | 1,287.0 ms | 1.49 |
| `crowd`, website timing | 7,800 | 0 | 166.6 ms | 79.1 ms | 1.56 |

Both runs verified 500 totals and ranks, 40 game boards, 5,900
participations and 1,506 unlocks. The separate concurrent write check
passed in both runs. The synchronized run failed its timing check.
Spreading refreshes still leaves the initial rush. In `crowd`, the
slowest public request took 1.66 seconds.

An earlier synchronized run returned one HTTP 502 for a game request.
It did not recur in this comparison after shortening Caddy's upstream
idle timeout relative to Gunicorn's. The original cause is unconfirmed.

The final one-minute `peak --server-cpus 4` run staggered 500 tabs and
sent 50 game requests per second. All 13,000 requests returned HTTP 200
with no missed polls. Public p95 was 16.7 ms and game API p95 was
23.5 ms. The server averaged 2.32 logical CPUs over 42 seconds. All
500 totals, 40 boards, 6,458 participations and 1,618 unlocks matched.
