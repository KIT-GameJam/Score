"""Run one workload against a new, private Compose project."""

import argparse
import os
import secrets
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]

CPU_SAMPLE = """
set -e
grep -qx '0::/' /proc/self/cgroup
sample() {
    read -r elapsed rest < /proc/uptime
    while read -r key value; do
        if [ "$key" = usage_usec ]; then
            echo "$elapsed $value"
            return
        fi
    done < /sys/fs/cgroup/cpu.stat
}
sample
sleep "$1"
sample
"""


def report_cpu(compose, seconds):
    # Read each service's own counters. The one-off load client runs in
    # another cgroup, even though it uses the same image as the app.
    interval = min(42, seconds - 6)
    if interval < 6:
        return

    def measure(service):
        readings = compose(
            "exec",
            "-T",
            service,
            "sh",
            "-c",
            CPU_SAMPLE,
            "sh",
            str(interval),
            capture_output=True,
            timeout=seconds,
        ).stdout
        t0, start, t1, end = map(float, readings.split())
        return (end - start) / ((t1 - t0) * 1_000_000)

    services = ("app", "db", "proxy")
    started = time.monotonic()
    try:
        with ThreadPoolExecutor(max_workers=3) as pool:
            usage = dict(zip(services, pool.map(measure, services), strict=True))
        if time.monotonic() - started >= seconds:
            print("CPU sample exceeded the timed interval.")
            return
        print(
            f"CPU ({interval}s average, logical CPUs):",
            *(f"{name}={value:.2f}" for name, value in usage.items()),
            f"total={sum(usage.values()):.2f}",
            flush=True,
        )
    except (subprocess.SubprocessError, ValueError, ZeroDivisionError):
        print("CPU sample unavailable. Requires private cgroup v2 counters.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "profile",
        choices=[
            "normal",
            "busy",
            "peak",
            "burst",
            "crowd",
            "dense",
            "growing",
            "growing-300",
        ],
    )
    parser.add_argument("--seconds", type=int, default=60, help="Multiple of 3")
    parser.add_argument(
        "--server-cpus",
        type=int,
        choices=[2, 4],
        help="Have the three server containers share the first N logical CPUs",
    )
    args = parser.parse_args()
    if not 3 <= args.seconds <= 600 or args.seconds % 3:
        parser.error("Use a multiple of 3 between 3 and 600 seconds.")

    project = "score-load-" + secrets.token_hex(6)
    env = dict(
        os.environ,
        SITE_HOST="score.localhost",
        API_HOST="api.localhost",
        DJANGO_SECRET_KEY=secrets.token_urlsafe(64),
        POSTGRES_PASSWORD=secrets.token_urlsafe(32),
        ITCH_CLIENT_ID="",
    )

    def compose(*args, stream=False, **kwargs):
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
            "tests/load/compose.yaml",
            *args,
        ]
        if stream:
            return subprocess.Popen(command, env=env, cwd=ROOT, text=True, **kwargs)
        return subprocess.run(
            command, env=env, cwd=ROOT, check=True, text=True, **kwargs
        )

    print(f"Disposable project {project}", flush=True)
    try:
        compose("up", "--build", "--wait", "--wait-timeout", "180", "proxy")
        if args.server_cpus:
            ids = compose(
                "ps", "-q", "app", "db", "proxy", stdout=subprocess.PIPE
            ).stdout.split()
            if len(ids) != 3:
                raise RuntimeError("Expected three running test services.")
            # Do this before creating the load generator, which uses the app
            # image but should stay outside the server's CPU restriction.
            cpus = f"0-{args.server_cpus - 1}"
            subprocess.run(
                ["docker", "update", "--cpuset-cpus", cpus, *ids],
                check=True,
                stdout=subprocess.DEVNULL,
            )
            print(f"Server services share logical CPUs {cpus}.", flush=True)
        # Trust only the CA of this project's Caddy instance in the test client.
        env["LOAD_CA"] = compose(
            "exec",
            "-T",
            "proxy",
            "cat",
            "/data/caddy/pki/authorities/local/root.crt",
            stdout=subprocess.PIPE,
        ).stdout
        with (
            (HERE / "workload.py").open("rb") as workload,
            compose(
                "run",
                "--rm",
                "-T",
                "--no-deps",
                "-e",
                "LOAD_CA",
                "app",
                "python",
                "-u",
                "manage.py",
                "shell",
                "--no-imports",
                "-c",
                f"import sys; exec(sys.stdin.read()); run('{args.profile}', {args.seconds})",
                stream=True,
                stdin=workload,
                stdout=subprocess.PIPE,
            ) as process,
        ):
            for line in process.stdout:
                print(line, end="", flush=True)
                if line.strip() == "Timed traffic started.":
                    report_cpu(compose, args.seconds)
            if status := process.wait():
                compose("logs", "--no-color", "--tail", "10", "proxy")
                raise SystemExit(status)
    finally:
        compose("down", "--volumes", "--remove-orphans", "--rmi", "local")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        raise SystemExit(error.returncode) from None
