"""A relative --closed-since window drops a date-only closure from its first day.

Builds a scratch deck with three done cards, then asks the real CLI
`goc --closed-since 24h --json --slim` which of them closed in the window:

- `date-only-on-window-first-day`: `closed_at` is the bare UTC date of now
  minus 24h, the calendar day the window's threshold falls on. Most of that
  day lies inside the window. This is the card the defect drops.
- `datetime-inside-window`: `closed_at` is a datetime one hour ago. It must
  be listed, or the window measured nothing and the run proves nothing.
- `date-only-before-window`: `closed_at` is the bare date of the day before
  the window's first day. It must stay out. A filter that lists it has
  stopped filtering, which is not a fix.

`_is_date_only` (goc/engine.py) states the rule the window breaks: a value
that names a calendar day must be compared with a datetime at day
granularity, not promoted to midnight UTC. The absolute form
(`--closed-since <that day>`) and `--done --since <that day>` already list
the card; they are printed for contrast.

Exit codes follow the reproducer contract: 0 = the defect no longer fires
(the date-only card is listed), 1 = the defect fires (it is omitted),
2 = a precondition is broken (the scratch deck fails `goc validate`, a
control card lands on the wrong side of the window, or goc errors).
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory


def _repo_root() -> Path:
    p = Path(__file__).resolve().parent
    while p != p.parent:
        if (p / "pyproject.toml").exists():
            return p
        p = p.parent
    raise RuntimeError("repo root (pyproject.toml) not found")


ROOT = _repo_root()
# The launcher runs the engine beside it, never one the cwd offers.
LAUNCHER = ROOT / "goc" / "_launch.py"

DEFECT = "date-only-on-window-first-day"
INSIDE = "datetime-inside-window"
BEFORE = "date-only-before-window"


def _card(title: str, closed_at: str) -> str:
    return (
        "---\n"
        f"title: {title}\n"
        f'summary: "Fixture {title}."\n'
        "status: done\n"
        "stage: null\n"
        "contribution: low\n"
        'created: "2020-01-01T00:00:00Z"\n'
        f'closed_at: "{closed_at}"\n'
        "human_gate: none\n"
        "advances: []\n"
        "advanced_by: []\n"
        "tags: [bug]\n"
        "definition_of_done: |\n"
        "  - [x] TDD: fixture\n"
        "---\n\n"
        f"# {title}\n"
    )


def _goc(cwd: Path, *args: str) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    env.pop("GOC_WORKER", None)
    return subprocess.run(
        [sys.executable, str(LAUNCHER), *args],
        cwd=cwd, env=env, text=True, capture_output=True, check=False,
    )


def _titles(cwd: Path, *args: str) -> list[str] | None:
    result = _goc(cwd, *args, "--json", "--slim")
    if result.returncode != 0:
        print(f"goc {' '.join(args)} exited {result.returncode}: {result.stderr.strip()}")
        return None
    return [c["title"] for c in json.loads(result.stdout)]


def _run_once(root: Path) -> tuple[int, bool]:
    """Build the deck from the clock, query it. Returns (exit code, clock stable)."""
    now = datetime.now(tz=timezone.utc)
    first_day = (now - timedelta(hours=24)).date()
    stamps = {
        DEFECT: first_day.isoformat(),
        INSIDE: (now - timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ"),
        BEFORE: (first_day - timedelta(days=1)).isoformat(),
    }
    deck = root / ".game-of-cards" / "deck"
    for title, closed_at in stamps.items():
        card_dir = deck / title
        card_dir.mkdir(parents=True, exist_ok=True)
        (card_dir / "README.md").write_text(_card(title, closed_at))

    validate = _goc(root, "validate")
    window = _titles(root, "--closed-since", "24h")
    # goc read the clock after we did; if UTC midnight passed in between, its
    # window starts a day later than the stamps assume. Re-run in that case.
    stable = (datetime.now(tz=timezone.utc) - timedelta(hours=24)).date() == first_day
    if not stable:
        return 2, False

    print(f"now (UTC)              : {now.strftime('%Y-%m-%dT%H:%M:%SZ')}")
    print(f"window threshold       : now - 24h, on {first_day.isoformat()}")
    for title, closed_at in stamps.items():
        print(f"  {title:<30} closed_at {closed_at}")
    print()
    if validate.returncode != 0:
        print("[PRECONDITION] the scratch deck fails goc validate:")
        print(validate.stdout + validate.stderr)
        return 2, True
    if window is None:
        return 2, True

    absolute = _titles(root, "--closed-since", first_day.isoformat())
    since = _titles(root, "--done", "--since", first_day.isoformat())
    for label, titles in (
        ("goc --closed-since 24h", window),
        (f"goc --closed-since {first_day.isoformat()}", absolute),
        (f"goc --done --since {first_day.isoformat()}", since),
    ):
        print(f"{label:<31} -> {titles}")
    print()

    if INSIDE not in window:
        print(f"[PRECONDITION] {INSIDE} is missing: the window measured nothing")
        return 2, True
    if BEFORE in window:
        print(f"[PRECONDITION] {BEFORE} is listed: the window stopped filtering")
        return 2, True
    if DEFECT in window:
        print("[FIXED] a date-only closure on the window's first day is listed")
        return 0, True
    print(
        f"[DEFECT] {DEFECT} is omitted: its bare date was promoted to midnight "
        "UTC, which falls before a threshold later that same day"
    )
    return 1, True


def main() -> int:
    for _ in range(2):
        with TemporaryDirectory() as tmp:
            code, stable = _run_once(Path(tmp))
        if stable:
            return code
    print("[PRECONDITION] UTC midnight passed during both runs")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
