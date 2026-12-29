"""Run one workload against a new, private Compose project."""

import argparse
import os
import secrets
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", choices=["normal", "busy", "peak", "burst", "dense"])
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

    def compose(*args, **kwargs):
        return subprocess.run(
            [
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
            ],
            env=env,
            cwd=ROOT,
            check=True,
            text=True,
            **kwargs,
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
            input=(HERE / "workload.py").read_text(encoding="utf-8"),
        )
    finally:
        compose("down", "--volumes", "--remove-orphans", "--rmi", "local")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        raise SystemExit(error.returncode) from None
