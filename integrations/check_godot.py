"""Opt-in engine tests. See integrations/testing.md for prerequisites."""

import os
import shutil
import subprocess
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest.mock import patch

from django.test import override_settings
from ninja.errors import HttpError

from jams import services

from . import render_client
from .tests import GameServer


@override_settings(GAME_REQUESTS_PER_MINUTE=9)
class GodotTests(GameServer):
    def setUp(self):
        super().setUp()
        self.engine = os.environ.get("SCORE_GODOT", "godot")
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.project = self.root / "project"
        self.project.mkdir()
        # Fail after committing once. A paused game must still receive the
        # failure, wait in real time, then retry and get updated=false.
        submit = services.submit_progress

        def interrupt_first_result(*args, **kwargs):
            result = submit(*args, **kwargs)
            if result["updated"]:
                raise HttpError(503, "Interrupted response")
            return result

        self.enterContext(
            patch.object(services, "submit_progress", interrupt_first_result)
        )

    def command(self, *args):
        env = os.environ.copy()
        env.pop("SCORE_API_KEY", None)
        run = subprocess.run(
            args,
            check=False,  # Include the engine's output in the assertion below.
            cwd=self.project,
            env=env,
            timeout=90,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            encoding="utf-8",
            errors="replace",
        )
        self.assertEqual(run.returncode, 0, run.stdout)
        return run.stdout

    def scene(self, target):
        name, source = render_client(target, self.api_base)
        (self.project / name).write_text(source, encoding="utf-8")
        (self.project / "score.key").write_text(self.key, encoding="utf-8")
        main = "Main.cs" if target == "godot-csharp" else "Main.gd"
        shutil.copy(Path(__file__).with_name("godot") / main, self.project)
        (self.project / "project.godot").write_text(
            """config_version=5
[application]
config/name="ScoreTest"
run/main_scene="res://Main.tscn"
[dotnet]
project/assembly_name="ScoreTest"
[rendering]
renderer/rendering_method="gl_compatibility"
"""
        )
        (self.project / "Main.tscn").write_text(
            f"""[gd_scene load_steps=2 format=3]
[ext_resource type="Script" path="res://{main}" id="1"]
[node name="Test" type="Node"]
script = ExtResource("1")
"""
        )

    def test_native(self):
        self.scene("godot-gdscript")
        log = self.command(self.engine, "--headless", "--quit-after", "1000")
        self.assertIn("SCORE_TEST_OK", log)

    def test_csharp(self):
        mono = os.environ.get("SCORE_GODOT_DOTNET", self.engine)
        self.scene("godot-csharp")
        (self.project / "ScoreTest.csproj").write_text(
            """<Project Sdk="Godot.NET.Sdk/4.8.0">
  <PropertyGroup>
    <TargetFramework>net10.0</TargetFramework>
    <EnableDynamicLoading>true</EnableDynamicLoading>
  </PropertyGroup>
</Project>"""
        )
        self.command("dotnet", "build")
        log = self.command(mono, "--headless", "--quit-after", "1000")
        self.assertIn("SCORE_TEST_OK", log)

    def test_web(self):
        from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
        from playwright.sync_api import sync_playwright

        self.scene("godot-gdscript")
        (self.project / "export_presets.cfg").write_text(
            """[preset.0]
name="Web"
platform="Web"
runnable=true
export_filter="all_resources"
include_filter="score.key"
exclude_filter=""
[preset.0.options]
variant/extensions_support=false
variant/thread_support=false
"""
        )
        site = self.root / "site"
        site.mkdir()
        self.command(self.engine, "--headless", "--import")
        self.command(
            self.engine,
            "--headless",
            "--export-release",
            "Web",
            str(site / "index.html"),
        )
        handler = partial(SimpleHTTPRequestHandler, directory=site)
        with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
            Thread(target=server.serve_forever, daemon=True).start()
            try:
                with sync_playwright() as runtime:
                    browser = runtime.chromium.launch()
                    page = browser.new_page()
                    logs = []
                    page.on("console", lambda message: logs.append(message.text))
                    try:
                        with page.expect_console_message(
                            lambda message: "SCORE_TEST_" in message.text
                        ) as outcome:
                            page.set_content(
                                '<iframe sandbox="allow-scripts allow-same-origin" '
                                f'src="http://127.0.0.1:{server.server_port}/" '
                                'width="800" height="600"></iframe>'
                            )
                        self.assertIn("SCORE_TEST_OK", outcome.value.text)
                    except PlaywrightTimeoutError:
                        self.fail("\n".join(logs))
                    finally:
                        browser.close()
            finally:
                server.shutdown()
