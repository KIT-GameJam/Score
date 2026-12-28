"""Render self-contained game clients. Only the public API origin varies."""

import re
from pathlib import Path
from urllib.parse import urlsplit

TEMPLATES = Path(__file__).with_name("templates")
TARGETS = {
    "godot-gdscript": "Score.gd",
    "godot-csharp": "Score.cs",
    "unity-csharp": "Score.cs",
    "unreal-cpp": "JamScore.h",
    "python": "score.py",
}


def render_client(target: str, api_base_url: str) -> tuple[str, str]:
    """Return a download filename and UTF-8 source, never a game credential."""
    if target not in TARGETS:
        raise ValueError("Unknown integration target.")
    # This URL becomes a quoted literal in source code. Accept only simple DNS
    # names, an optional numeric port and the fixed API version path.
    if not re.fullmatch(r"https?://[A-Za-z0-9.-]+(?::[0-9]{1,5})?/v1", api_base_url):
        raise ValueError("Expected an API origin followed by /v1.")
    url = urlsplit(api_base_url)
    if (
        not url.hostname
        or url.port == 0
        or len(url.hostname) > 253
        or any(
            not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
            for label in url.hostname.split(".")
        )
    ):
        raise ValueError("Invalid API host or port.")
    if (
        url.scheme != "https"
        and url.hostname not in ("localhost", "127.0.0.1")
        and not url.hostname.endswith(".localhost")
    ):
        raise ValueError("Only local development supports HTTP.")
    filename = TARGETS[target]
    template = (TEMPLATES / target / filename).read_text(encoding="utf-8")
    return filename, template.replace("@API_BASE@", api_base_url)
