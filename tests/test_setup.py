"""Exercise the setup CLI with Docker Compose without starting any services."""

import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class SetupTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.path = self.root / ".env"
        (self.root / "scripts").mkdir()
        shutil.copy(ROOT / "scripts/setup.py", self.root / "scripts")
        shutil.copy(ROOT / "compose.yaml", self.root)
        self.keys = {
            line.split("=")[0]
            for line in (ROOT / ".env.example").read_text().splitlines()
            if "=" in line
        }

    def run_setup(self, answers="", *, success=True, **overrides):
        env = os.environ.copy()
        for key in self.keys | {
            "COMPOSE_FILE",
            "COMPOSE_ENV_FILES",
            "COMPOSE_DISABLE_ENV_FILE",
        }:
            env.pop(key, None)
        result = subprocess.run(
            [sys.executable, "scripts/setup.py"],
            cwd=self.root,
            input=answers,
            env=env | overrides,
            check=False,
            capture_output=True,
            text=True,
            timeout=100,
        )
        self.assertEqual(result.returncode == 0, success, result.stderr)
        return result.stdout + result.stderr

    def test_create_and_rerun(self):
        out = self.run_setup(" Score.Example.org \napi.example.org\n\n")
        original = self.path.read_bytes()
        settings = dict(line.split("=", 1) for line in original.decode().splitlines())
        self.assertEqual(settings.keys(), self.keys)
        self.assertEqual(settings["SITE_HOST"], "score.example.org")
        self.assertEqual(settings["API_HOST"], "api.example.org")
        self.assertEqual(settings["ITCH_CLIENT_ID"], "")
        self.assertLess(
            out.index("https://score.example.org/auth/callback"), out.index("client ID")
        )
        if os.name == "posix":
            self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o600)
        again = self.run_setup()
        self.assertTrue(original == self.path.read_bytes())
        for output in (out, again):
            self.assertIn("https://score.example.org/admin/", output)
            self.assertIn("https://api.example.org/health", output)
            for key, size in (("DJANGO_SECRET_KEY", 96), ("POSTGRES_PASSWORD", 64)):
                self.assertEqual(len(settings[key]), size)
                self.assertFalse(settings[key] in output)

    def test_retry_invalid_answers(self):
        self.run_setup(
            "https://demo.org\ndemo.org:443\n127.0.0.1\ntwo..dots\ndemo.org\n"
            "DEMO.ORG\napi.example.org\n${BAD}\nclient-123\n"
        )
        self.assertTrue(
            self.path.read_text().startswith(
                "SITE_HOST=demo.org\nAPI_HOST=api.example.org\nITCH_CLIENT_ID=client-123\n"
            )
        )

    def test_interrupted_setup(self):
        self.assertIn("cancelled", self.run_setup("score.example.org\n", success=False))
        self.assertFalse(list(self.root.glob(".env*")))

    def test_failed_validation_leaves_no_secrets(self):
        (self.root / "compose.yaml").write_text("services: []\n")
        out = self.run_setup("score.example.org\napi.example.org\n\n", success=False)
        self.assertIn("Compose could not validate", out)
        self.assertFalse(list(self.root.glob(".env*")))

    def test_existing_incomplete_file(self):
        original = "POSTGRES_PASSWORD=private-placeholder\n"
        self.path.write_text(original)
        out = self.run_setup(success=False)
        self.assertEqual(original, self.path.read_text())
        self.assertNotIn("private-placeholder", out)

    def test_shell_overrides(self):
        out = self.run_setup(
            success=False, COMPOSE_DISABLE_ENV_FILE="1", SITE_HOST="stale.example.org"
        )
        self.assertIn("unset SITE_HOST COMPOSE_DISABLE_ENV_FILE", out)
        self.assertNotIn("stale.example.org", out)
        self.assertFalse(self.path.exists())

    def test_missing_docker(self):
        out = self.run_setup(success=False, PATH="")
        self.assertIn("Install Docker", out)
        self.assertFalse(self.path.exists())

    @unittest.skipUnless(os.name == "posix", "Linux file permissions")
    def test_broken_symlink(self):
        target = self.root / "missing"
        self.path.symlink_to(target)
        self.run_setup(success=False)
        self.assertTrue(self.path.is_symlink())
        self.assertFalse(target.exists())


if __name__ == "__main__":
    unittest.main()
