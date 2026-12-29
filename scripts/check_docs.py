"""Check repository links and JSON examples in the Markdown specifications."""

import json
import re
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]


def main():
    errors = []
    for path in [
        *ROOT.glob("*.md"),
        *(ROOT / "docs").rglob("*.md"),
        *(ROOT / "integrations").rglob("*.md"),
        *(ROOT / "tests").rglob("*.md"),
        *(ROOT / "frontend").glob("*.md"),
    ]:
        source = path.read_text(encoding="utf-8")
        for link in re.findall(r"\]\(([^)\s]+)\)", source):
            target = urlsplit(link)
            if target.scheme or target.netloc or not target.path:
                continue
            file = (path.parent / unquote(target.path)).resolve()
            if not file.is_relative_to(ROOT) or not file.exists():
                errors.append(f"{path.name} has a broken link to {link}")
        examples = re.findall(r"^```json\n(.*?)^```", source, re.MULTILINE | re.DOTALL)
        for example in examples:
            try:
                json.loads(example)
            except json.JSONDecodeError as error:
                errors.append(f"{path.name} contains invalid JSON ({error})")
    if errors:
        raise SystemExit("\n".join(errors))


if __name__ == "__main__":
    main()
