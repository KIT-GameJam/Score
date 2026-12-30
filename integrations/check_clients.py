"""Compile the engine downloads and run offline regression checks. See testing.md."""

import os
import shutil
import subprocess
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread

from . import render_client

CHECKS = Path(__file__).with_name("checks")


def write_client(directory, target, base):
    directory.mkdir()
    filename, source = render_client(target, base)
    (directory / filename).write_text(source, encoding="utf-8")


@contextmanager
def stalled_player(client):
    # Accept both attempts but never answer. Count complete HTTP requests,
    # not just TCP connections, before the next client starts.
    requests = []
    release = Event()

    class Handler(BaseHTTPRequestHandler):
        timeout = 30

        def do_GET(self):
            requests.append(self.path)
            release.wait(timeout=30)

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        server.daemon_threads = False  # Join the handlers on server_close().
        worker = Thread(target=server.serve_forever)
        worker.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}/v1"
        finally:
            release.set()
            server.shutdown()
            worker.join()
    if requests != ["/v1/player?name=Alex"] * 2:
        raise AssertionError(
            f"{client}: expected two GET /v1/player?name=Alex requests, got {requests!r}"
        )


def check_godot(directory, base):
    write_client(directory, "godot-gdscript", base)
    (directory / "project.godot").write_text("config_version=5\n")
    shutil.copy(CHECKS / "timeout.gd", directory)
    subprocess.run(
        [
            os.environ.get("SCORE_GODOT", "godot"),
            "--headless",
            "--script",
            "timeout.gd",
        ],
        cwd=directory,
        check=True,
        timeout=30,
    )


def check_csharp(directory, base, engine):
    write_client(directory, engine.lower() + "-csharp", base)
    shutil.copy(CHECKS / f"{engine}.cs", directory)
    (directory / "Check.csproj").write_text(
        """<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <OutputType>Exe</OutputType>
    <TargetFramework>net$(NETCoreSdkVersion.Split('.')[0]).0</TargetFramework>
    <LangVersion>9.0</LangVersion>
    <RestoreSources>$(MSBuildProjectDirectory)</RestoreSources>
    <NuGetAudit>false</NuGetAudit>
    <UseSharedCompilation>false</UseSharedCompilation>
  </PropertyGroup>
</Project>"""
    )
    env = dict(os.environ, DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_NOLOGO="1")
    variants = ["UNITY_EDITOR", "UNITY_WEBGL"] if engine == "Unity" else ["GODOT"]
    for symbol in variants:
        subprocess.run(
            ["dotnet", "run", f"--property:DefineConstants={symbol}"],
            cwd=directory,
            env=env,
            check=True,
            timeout=60,
        )


def check_unreal(directory, base):
    write_client(directory, "unreal-cpp", base)
    shutil.copy(CHECKS / "Unreal.h", directory / "CoreMinimal.h")
    for header in (
        "Containers/Ticker.h",
        "Dom/JsonObject.h",
        "GenericPlatform/GenericPlatformHttp.h",
        "HAL/PlatformMisc.h",
        "HttpModule.h",
        "Interfaces/IHttpRequest.h",
        "Interfaces/IHttpResponse.h",
        "Misc/FileHelper.h",
        "Misc/Paths.h",
        "Serialization/JsonSerializer.h",
        "Serialization/JsonWriter.h",
    ):
        (directory / header).parent.mkdir(exist_ok=True)
        (directory / header).touch()
    (directory / "Check.cpp").write_text('#include "JamScore.h"\n')
    if os.name == "nt" and shutil.which("cl"):
        compiler = ["cl", "/nologo", "/std:c++20", "/utf-8", "/permissive-", "/Zs"]
    else:
        compiler = ["c++", "-std=c++20", "-fsyntax-only"]
    subprocess.run([*compiler, "Check.cpp"], cwd=directory, check=True, timeout=30)


def main():
    with TemporaryDirectory() as work:
        root = Path(work)
        check_unreal(root / "unreal", "https://api.example.invalid/v1")
        check_csharp(root / "unity", "https://api.example.invalid/v1", "Unity")
        with stalled_player("Godot C#") as base:
            check_csharp(root / "godot-csharp", base, "Godot")
        with stalled_player("Godot GDScript") as base:
            check_godot(root / "gdscript", base)


if __name__ == "__main__":
    main()
