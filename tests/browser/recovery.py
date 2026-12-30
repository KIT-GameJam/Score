"""Rehearse the deployment guide's restore after the disposable browser run."""


def check_recovery(compose, django):
    compose("stop", "proxy", "app")

    def sql(database, statement):
        return compose(
            "exec",
            "-T",
            "db",
            "psql",
            "-U",
            "score",
            "-d",
            database,
            "-XAt",
            "-v",
            "ON_ERROR_STOP=1",
            "-c",
            statement,
            capture=True,
        ).strip()

    # Keep the binary backup in a pipe, never in the checkout or CI output.
    counts = "SELECT (SELECT count(*) FROM jams_game), count(*) FROM jams_participation"
    expected = sql("score", counts)
    assert int(expected.split("|")[1]) > 100
    archive = compose(
        "exec",
        "-T",
        "db",
        "pg_dump",
        "-U",
        "score",
        "-d",
        "score",
        "-Fc",
        capture=True,
        binary=True,
    )
    compose(
        "exec",
        "-T",
        "db",
        "pg_restore",
        "--list",
        capture=True,
        binary=True,
        script=archive,
    )
    # Simulate a later migration and a write after the recovery point.
    sql(
        "score",
        "CREATE TABLE after_backup (id int); UPDATE jams_participation SET progress = 0",
    )
    compose(
        "exec",
        "-T",
        "db",
        "createdb",
        "-U",
        "score",
        "-T",
        "template0",
        "score_restore",
    )
    compose(
        "exec",
        "-T",
        "db",
        "pg_restore",
        "-U",
        "score",
        "-d",
        "score_restore",
        "--exit-on-error",
        "--single-transaction",
        binary=True,
        script=archive,
    )
    assert sql("score_restore", counts) == expected
    compose(
        "run",
        "--rm",
        "-T",
        "--no-deps",
        "-e",
        "POSTGRES_DB=score_restore",
        "app",
        "python",
        "manage.py",
        "migrate",
        "--check",
    )
    sessions = "SELECT count(*) FROM django_session"
    assert int(sql("score_restore", sessions)) > 0
    sql("score_restore", "DELETE FROM django_session")
    sql(
        "postgres",
        "BEGIN; ALTER DATABASE score RENAME TO score_before_restore; "
        "ALTER DATABASE score_restore RENAME TO score; COMMIT;",
    )
    assert sql("score", sessions) == "0"
    assert int(sql("score_before_restore", sessions)) > 0
    assert sql("score_before_restore", "SELECT count(*) FROM after_backup") == "0"
    assert sql("score", "SELECT to_regclass('public.after_backup')") == ""
    compose("up", "--wait", "--wait-timeout", "120", "app")
    django("""
from jams.models import Participation
assert Participation.objects.active().get(player__name="NOVA").progress == 100
""")
    print("Restored an initialized database and rolled back schema and score changes.")
