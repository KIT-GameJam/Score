"""Render self-contained game clients. Only the public API origin varies."""

import re
from pathlib import Path
from urllib.parse import urlsplit

TEMPLATES = Path(__file__).with_name("templates")
TARGETS = {
    "godot-gdscript": "Score.gd",
    "godot-csharp": "Score.cs",
    "unity-csharp": "Score.cs",
    "python": "score.py",
}

# Keep the gameplay guidance identical in all four languages.
GUIDE = """Players can inspect shipped keys. Use a development key while testing.
Never commit a key. Replace it in configuration to switch environments.

Optional shared-name prompt (pseudocode)
  Loop until the player accepts a name
    Ask for a name and whether they have played before. Cancel leaves without writing.
    Require 3–32 ASCII letters or digits, then uppercase and look up the name.
    On failure, retry later or play offline. A failed lookup is not an unused name.
    On a first visit with played_this_game true, suggest a different name.
    Explain that continuing shares all results. Cancel, continue or repeat the
    lookup with a new name. Changing case alone still shares the same record.
    Optionally confirm the accepted name. The first valid result also confirms it.
    Leave the loop.

Progress is an absolute integer from 0 to 100. Unlock by stable ID, e.g. first_win.
Personal bests use integers from -9007199254740991 to 9007199254740991.
Use whole points or counts, milliseconds for time and survival, centimetres
for either distance, and hundredths for percentage or currency.
Wait at least Retry-After seconds on HTTP 429. Keep gameplay running offline."""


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
    marker = "//" if filename.endswith(".cs") else "#"
    guide = "\n".join(f"{marker} {line}".rstrip() for line in GUIDE.splitlines())
    return filename, template.replace(f"{marker} @GUIDE@", guide).replace(
        "@API_BASE@", api_base_url
    )
