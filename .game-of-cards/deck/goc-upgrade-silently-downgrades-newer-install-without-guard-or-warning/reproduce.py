#!/usr/bin/env python3
"""Prove that `goc upgrade` silently downgrades a repo stamped by a newer goc.

`upgrade()` compares versions only for equality (`existing == __version__`),
so an engine OLDER than the repo's `.goc-version` treats the repo as one more
upgrade target: it rewrites the sentinel to its own lower version, refreshes
the vendored skills from its own (older) templates, prints
`goc upgrade complete ... — 9.9.9 → <older>.` and exits 0, with no warning.

The probe stands in for "a repo a newer goc maintained" with two edits to a
fresh `goc install --local-skills` scaffold: the sentinel says `9.9.9`, and a
vendored skill carries a line the current templates do not (what a newer
release would have shipped). It then runs this source tree's engine — older
than 9.9.9 — as `goc upgrade` with stdin closed, so no prompt can answer.

Exits 1 while the defect is present (exit 0, the `9.9.9 → ` line, the
sentinel regressed, the newer skill content gone, and no downgrade warning),
and 0 once upgrade refuses, prompts, or warns before rewriting the sentinel.
The falsification recipe in the card body is the same run.

Run from the repo root:

    uv run python .game-of-cards/deck/goc-upgrade-silently-downgrades-newer-install-without-guard-or-warning/reproduce.py
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path


def _repo_root() -> Path:
    p = Path(__file__).resolve().parent
    while p != p.parent:
        if (p / "pyproject.toml").exists():
            return p
        p = p.parent
    raise RuntimeError("repo root (pyproject.toml) not found")


ROOT = _repo_root()
NEWER = "9.9.9"
MARKER = "<!-- shipped by a newer goc release; an older engine must not erase it -->"
# Wording that names the direction counts as the engine noticing it. A bare
# "warning" does not: upgrade prints unrelated warnings, and counting one would
# let this probe exit 0 while the downgrade still happens unannounced.
WARNING = re.compile(r"downgrad|older than|newer than|is newer|is older", re.IGNORECASE)

# Run git and goc isolated from the host's git config (signing, hooks,
# default branch), and import goc from this source tree.
ENV = {
    **os.environ,
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_NOSYSTEM": "1",
    "PYTHONPATH": str(ROOT),
}


def _goc(args: list[str], cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "goc.cli", *args],
        cwd=cwd, env=ENV, stdin=subprocess.DEVNULL,
        capture_output=True, text=True, timeout=300,
    )


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        for cmd in (
            ["git", "init", "-q", "."],
            ["git", "config", "user.email", "probe@example.com"],
            ["git", "config", "user.name", "probe"],
        ):
            subprocess.run(cmd, cwd=repo, env=ENV, check=True)

        res = _goc(["install", "--local-skills"], repo)
        if res.returncode != 0:
            print(f"SETUP FAILED: goc install --local-skills exited {res.returncode}")
            print(res.stdout[-2000:], res.stderr[-2000:], sep="\n")
            return 2

        sentinel = repo / ".game-of-cards" / "deck" / ".goc-version"
        skill = repo / ".claude" / "skills" / "deck" / "SKILL.md"
        if not sentinel.is_file() or not skill.is_file():
            print(f"SETUP FAILED: sentinel exists={sentinel.is_file()}, "
                  f"vendored deck skill exists={skill.is_file()}")
            return 2
        engine_version = sentinel.read_text(encoding="utf-8").strip()

        sentinel.write_text(NEWER + "\n", encoding="utf-8")
        skill.write_text(skill.read_text(encoding="utf-8") + "\n" + MARKER + "\n",
                         encoding="utf-8")

        res = _goc(["upgrade"], repo)
        output = res.stdout + res.stderr
        after = sentinel.read_text(encoding="utf-8").strip()
        marker_kept = MARKER in skill.read_text(encoding="utf-8")
        warned = sorted({m.group(0).lower() for m in WARNING.finditer(output)})
        summary = next((ln for ln in res.stdout.splitlines() if f"{NEWER} → " in ln), None)

        print(f"engine version (this source tree): {engine_version}")
        print(f"repo stamped as:                   {NEWER}")
        print(f"goc upgrade exit code:             {res.returncode}")
        print(f"summary line:                      {summary or '(none)'}")
        print(f".goc-version after upgrade:        {after}")
        print(f"newer vendored skill content kept: {marker_kept}")
        print(f"downgrade warning in output:       {warned or 'none'}")

        present = (
            res.returncode == 0
            and summary is not None
            and after == engine_version != NEWER
            and not marker_kept
            and not warned
        )
        if present:
            print(f"\nDEFECT PRESENT: goc upgrade rewrote {NEWER} → {after}, replaced the "
                  "newer vendored skill, exited 0, and warned about nothing.")
            return 1
        print("\nOK: upgrade refused, prompted, or warned before downgrading.")
        return 0


if __name__ == "__main__":
    sys.exit(main())
