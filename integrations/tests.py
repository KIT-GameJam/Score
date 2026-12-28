import asyncio
import os
import subprocess
import sys
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.test import LiveServerTestCase, SimpleTestCase, override_settings

from jams import services
from jams.models import Jam, User

from . import TARGETS, render_client


class DownloadTests(SimpleTestCase):
    def test_self_contained_files_use_the_configured_api_and_document_play(self):
        base = "https://api.example.org:8443/v1"
        for target, filename in TARGETS.items():
            with self.subTest(target=target):
                name, source = render_client(target, base)
                self.assertEqual(name, filename)
                self.assertNotIn("@API_BASE@", source)
                header = "\n".join(source.splitlines()[:10])
                self.assertIn("SCORE_API_KEY", header)
                if target.startswith("godot-"):
                    self.assertIn("res://score.key", header)
                if target == "unity-csharp":
                    self.assertIn("Assets/Resources/score-key.txt", header)
                if target == "unreal-cpp":
                    self.assertIn("Content/Score/score.key", header)
                    self.assertIn("PrivateDependencyModuleNames", header)
                    self.assertIn("Additional Non-Asset Directories to Package", header)
                self.assertIn("Web", header)
                if target in {"godot-gdscript", "unity-csharp"}:
                    self.assertIn("HTTPS", header)
                else:
                    self.assertIn("Not supported", header)
                self.assertIn("cancel", source.lower())
                for part in (
                    base,
                    "MIT-0",
                    "X-API-Key",
                    "played_this_game",
                    "different name",
                    "first_win",
                    "milliseconds",
                    "HTTP 429",
                    "Retry-After",
                    "/player?",
                    "/player/confirm",
                    "/progress",
                    "/highscore",
                    '"/achievement"',
                    '"/achievements"',
                    "/leaderboard?",
                ):
                    self.assertIn(part, source)

    def test_template_and_origin_are_constrained_before_rendering_source(self):
        with self.assertRaises(ValueError):
            render_client("../settings", "https://api.example.org/v1")
        for bad in (
            "http://api.example.org/v1",
            "https://api.example.org/v1?key=secret",
            "https://api.example.org:65536/v1",
            "https://user:pass@api.example.org/v1",
            "https://../v1",
            'https://api.example.org"\nprint(1)\n"/v1',
        ):
            with self.subTest(url=bad), self.assertRaises(ValueError):
                render_client("python", bad)


@override_settings(API_HOST="127.0.0.1", SECURE_SSL_REDIRECT=False)
class GameServer(LiveServerTestCase):
    """Local, disposable development game for actual HTTP client tests."""

    host = "127.0.0.1"

    def setUp(self):
        super().setUp()
        owner = User.objects.create_user(username="tester")
        jam = Jam.objects.create(name="Test jam")
        game = services.register_game(owner, jam, "Arcade")
        services.save_achievement(owner, game, "first_win", "First win")
        self.key = services.rotate_key(owner, game, "development")
        self.api_base = self.live_server_url + "/v1"


class PythonClientTests(GameServer):
    def setUp(self):
        super().setUp()
        filename, self.source = render_client("python", self.api_base)
        self.project = Path(self.enterContext(TemporaryDirectory()))
        path = self.project / filename
        path.write_text(self.source, encoding="utf-8")
        spec = spec_from_file_location("score_client", path)
        self.score = module_from_spec(spec)
        spec.loader.exec_module(self.score)
        self.enterContext(patch.dict(os.environ, SCORE_API_KEY=self.key))

    def test_commented_demo_runs_as_a_script_and_rechecks_a_replacement_name(self):
        # Copy the example verbatim, removing only the outer comment marks.
        start = self.source.index("# import asyncio")
        end = self.source.index("\n", self.source.index("# asyncio.run(example())"))
        demo = "\n".join(
            line.removeprefix("#").removeprefix(" ")
            for line in self.source[start:end].splitlines()
        )
        (self.project / "demo.py").write_text(demo, encoding="utf-8")

        def play(answers):
            run = subprocess.run(
                [sys.executable, "demo.py"],
                cwd=self.project,
                check=False,  # Report stderr on a nonzero exit.
                input=answers,
                capture_output=True,
                text=True,
                timeout=20,
            )
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertNotIn("Scoring unavailable", run.stdout)
            return run.stdout

        asyncio.run(self.score.confirm("Alex"))
        self.assertIn("different name", play("Alex\nn\nn\n\n"))
        self.assertIn("different name", play("Alex\nn\n\n"))
        cancelled = asyncio.run(self.score.player("Alex"))
        self.assertEqual(cancelled["progress"], 0)
        self.assertIsNone(cancelled["highscore"])
        self.assertIn("ASCII letters or digits", play("a!\n\n"))
        output = play("alex\nn\nn\nALEX\nn\nn\nSam\n")
        self.assertEqual(output.count("different name"), 2)
        accepted = asyncio.run(self.score.player("Sam"))
        self.assertEqual(accepted["progress"], 75)
        self.assertIsNone(accepted["highscore"])

    async def test_real_client_against_every_endpoint(self):
        score = self.score
        player = await score.player("Alex")
        self.assertFalse(player["played_this_game"])
        self.assertIsNone(player["highscore"])
        self.assertEqual((await score.confirm("alex"))["name"], "ALEX")
        self.assertTrue((await score.progress("Alex", 75))["updated"])
        self.assertFalse((await score.progress("alex", 75))["updated"])
        self.assertTrue((await score.highscore("Sam", 0))["updated"])
        self.assertEqual((await score.player("Sam"))["highscore"], 0)
        best = 9007199254740991
        self.assertEqual((await score.highscore("Alex", best))["highscore"], best)
        self.assertEqual(
            (await score.leaderboard(limit=1, offset=1))["entries"],
            [{"rank": 2, "name": "SAM", "value": 0}],
        )
        badge = (await score.achievements())["achievements"][0]["achievement"]
        self.assertEqual(badge, "first_win")
        self.assertTrue((await score.unlock("Mia", badge))["unlocked"])
        self.assertTrue((await score.player("Mia"))["played_this_game"])

    async def test_failed_lookups_are_errors_and_bounded_retries_are_safe(self):
        score = self.score
        with (
            patch.dict(os.environ, SCORE_API_KEY="invalid"),
            self.assertRaises(score.ScoreError) as invalid,
        ):
            await score.player("Alex")
        self.assertEqual(invalid.exception.code, "invalid_key")
        with (
            patch("gateway.game.services.lookup", return_value={"name": "ALEX"}),
            self.assertRaises(score.ScoreError) as malformed,
        ):
            await score.player("Alex")
        self.assertEqual(malformed.exception.code, "invalid_response")
        with (
            self.settings(GAME_REQUESTS_PER_MINUTE=0),
            self.assertRaises(score.ScoreError) as limited,
        ):
            await score.player("Alex")
        self.assertEqual(limited.exception.status, 429)
        self.assertIn(limited.exception.retry_after, range(1, 61))

        # Lose the first response after the server has committed the result.
        original = score._send

        def lose_response(*args):
            result = original(*args)
            if result["updated"]:
                raise TimeoutError
            return result

        with patch.object(score, "_send", side_effect=lose_response) as send:
            self.assertEqual(
                await score.progress("Alex", 45), {"progress": 45, "updated": False}
            )
            self.assertEqual(send.call_count, 2)
        with (
            patch.object(score, "_send", side_effect=OSError) as send,
            self.assertRaises(score.ScoreError) as offline,
        ):
            await score.player("Alex")
        self.assertEqual(send.call_count, 2)
        self.assertEqual(offline.exception.code, "network_error")
