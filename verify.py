"""Offline verification against the versioned retail snapshot."""

import re
import subprocess
import sys
from pathlib import Path

from web.build import render

ROOT = Path(__file__).resolve().parent
CHECKS = [
    ("-m", "unittest", "discover", "-s", "tests"),
    ("sql/check_weekly.py",),
    ("sql/check_ga4.py", "--fixtures-only"),
    ("excel/planner.py",),
    ("powerbi/verify.py",),
    ("ba/check_decision.py",),
    ("ba/price_chart.py", "--check"),
]


def inspect_package():
    checked = 0
    for doc in ROOT.rglob("*.md"):
        if doc.relative_to(ROOT).parts[0] in (".venv", ".git", "node_modules"):
            continue
        for target in re.findall(r"\]\(([^)]+)\)", doc.read_text(encoding="utf8")):
            if target.startswith(("http://", "https://", "#", "mailto:")):
                continue
            path = (doc.parent / target.split("#")[0]).resolve()
            if not path.exists() or not path.is_relative_to(ROOT):
                raise ValueError(f"Missing local resource in {doc.name} — {target}")
            checked += 1
    if (ROOT / "web/index.html").read_text(encoding="utf8") != render():
        raise ValueError("The simulator needs a rebuild. Run python web/build.py")
    for pdf in ("briefing/Management_Brief.pdf", "powerbi/Report-preview.pdf"):
        content = (ROOT / pdf).read_bytes()
        if not content.startswith(b"%PDF-") or not content.rstrip().endswith(b"%%EOF"):
            raise ValueError(f"Invalid PDF — {pdf}")
    print(
        f"Passed {checked} local links, briefing package and simulator freshness checks."
    )


if __name__ == "__main__":
    inspect_package()
    for command in CHECKS:
        subprocess.run([sys.executable, "-X", "utf8", *command], cwd=ROOT, check=True)
    print("All offline checks passed.")
