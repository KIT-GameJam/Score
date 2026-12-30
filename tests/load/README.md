# Load testing Score

Simulate a 40-game jam with 500 or 1,000 arcade names. See the
[server sizing results](results.md) and the [standings cache comparison](cache.md).

## Run locally

Use Python 3.10+ and Docker Compose 2.24.4+ with Linux containers.
Check `docker context show` and `docker info` first. The load runs on
the selected Docker host, which may be remote. From the repository
root, run one profile at a time on an idle machine.

```sh
python tests/load/run.py busy
python tests/load/run.py peak --server-cpus 4 --seconds 180
python tests/load/run.py growing --server-cpus 4
```

The runner builds the deployment images and creates a private Compose
project. No ports are published. It generates throwaway credentials and
uses the production scoring environment in a fresh PostgreSQL volume so
the public site can see the results. It removes the project and volumes
on exit. There is no option to target an existing server.

- `--seconds` defaults to 60. Use a multiple of three from 3 to 600.
- `--server-cpus 2` or `--server-cpus 4` pins Caddy, Django and PostgreSQL
  to the same set of logical CPUs. This requires Docker CPU affinity
  support. The test client can still use the other CPUs. Omit the option
  to use Docker's normal scheduling.

## Profiles

| Profile | Visible tabs | Game API calls/s | Names | Games per name at start | Polling |
| --- | ---: | ---: | ---: | ---: | --- |
| `normal` | 60 | 10 | 500 | 10 | Staggered |
| `busy` | 300 | 30 | 500 | 10 | Staggered |
| `peak` | 500 | 50 | 500 | 10 | Staggered |
| `burst` | 300 | 30 | 500 | 10 | Simultaneous |
| `crowd` | 300 | 30 | 500 | 10 | Simultaneous first load, spread refreshes |
| `dense` | 500 | 50 | 500 | 40 | Staggered |
| `growing` | 500 | 50 | 1,000 | 20 | Staggered |
| `growing-300` | 300 | 50 | 1,000 | 20 | Staggered |

Compare `peak`, `dense` and `growing` at the same request rate. The
first starts with 5,000 player-game records. The other two start with
20,000 each. In `dense` every player has already played every game.
In `growing` players can still join new games, changing both standings
and per-game counts. The larger pool of names also doubles the number
of rows to rank. Use `growing-300` to change only the number of viewers,
keeping the same starting data and game requests as `growing`.

Compare `burst` and `crowd` to see what happens when everyone opens the
same link together. In `burst`, all refreshes stay synchronized. In
`crowd`, each tab waits an extra 0–1,499 ms before its first refresh,
as on the website. Both use the same game requests and thread count.

Each tab then polls every three seconds. 70% follow jam standings,
20% a game and 10% a player. Like the [website](../../frontend/src/app/public/feed.ts),
a tab skips a poll if the previous one is still outstanding.

Game calls mix progress updates (40%), player lookups (20%),
confirmations, high scores, achievement unlocks and leaderboard reads
(10% each). At 50 game calls per second, one popular game gets 500 requests
per minute, below the limit of 600. Other games share the remaining
calls. Every game has one achievement. The random seeds are fixed.

## Read the output

- The driver sends HTTPS requests through Caddy over reusable connections.
  It uses 64 client threads for staggered traffic and 332 for `burst` and `crowd`.
  Timing excludes startup, TLS warmup and verification. The workload
  omits network travel outside Docker, browser rendering, CORS preflights,
  automatic retries, sign-in and game downloads.
- Latency runs from the scheduled time until the client decodes the JSON.
  The rows marked **after dispatch** exclude time waiting for a client
  thread. The four figures are the median, p95, p99 and maximum in
  milliseconds. Endpoint percentiles cover HTTP 200 responses. Dispatch
  lag and the first slow window include failed attempts too. The `posts`
  row counts all successful POSTs, including unchanged scores.
- PostgreSQL reports SQL calls, cumulative execution time per second and
  the three statements with the highest total execution time via
  `pg_stat_statements`. Concurrent statements can exceed 1,000 ms per second.
- For runs of at least 12 seconds the runner samples the app, database
  and proxy in parallel. On a Linux Docker host with private cgroup v2
  namespaces it reads each container's `usage_usec` from
  `/sys/fs/cgroup/cpu.stat` twice, dividing the change in CPU seconds by
  elapsed seconds from `/proc/uptime`. A value of 1.0 means one busy logical
  CPU. Sampling starts after warmup and lasts 42 seconds or the run length
  minus six seconds, whichever is shorter. The client has a separate cgroup.
- After traffic stops, an independent calculation checks every player's
  progress, personal bests, unlocks, jam total and rank, plus all game
  boards and player counts. Timed tabs request the first page. Verification
  uses the same first-page URL, reads all pages and checks each jam
  page's game counts as well as ties across page boundaries. After
  `burst` and `crowd`, a separate check sends 40 simultaneous updates
  for a new name split across two games.
- The command exits with an error on failed requests, skipped polls,
  missed deadlines (5 s for games, 8 s for public reads) or inconsistent
  results. If a request fails, exact replay is inconclusive because a
  timed-out write may have reached PostgreSQL.
