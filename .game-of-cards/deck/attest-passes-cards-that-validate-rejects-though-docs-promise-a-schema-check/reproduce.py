"""`goc attest` passes a card that `goc validate` rejects, under the shipped config.

The card-schema and finish-card skills list schema validity among the GoC-wide
(layer-3) closure checks `goc attest` records. This script installs the shipped
`goc/templates/game_of_cards/config.yaml` into a scratch deck, writes one card
that is ready to close in every respect the skills name — DoD ticked, no
`advanced_by` edges, a `## <stamp> — Closure` entry in log.md — except that it
carries a tag the schema does not know, then runs the real CLI twice:

- `goc attest probe-card --non-interactive`
- `goc validate`

The defect fires when attest prints `Attestation OK.` and exits 0 while validate
exits 1 naming the same card's tag error: the closure record then says the card
was verified while the tool's own validator refuses it.

Exit codes (the reproducer contract): 0 = the defect no longer fires (attest
fails a check that names the schema error), 1 = the defect fires, 2 = the
harness or a precondition is broken (validate does not reject the probe card,
or attest fails for some other reason), so neither verdict can be read.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def _repo_root() -> Path:
    p = Path(__file__).resolve().parent
    while p != p.parent:
        if (p / "pyproject.toml").exists() and (p / "goc" / "_launch.py").exists():
            return p
        p = p.parent
    raise RuntimeError("goc source tree (pyproject.toml + goc/_launch.py) not found")


ROOT = _repo_root()
TITLE = "probe-card"
BAD_TAG = "not-a-canonical-tag"
CARD = f"""\
---
title: {TITLE}
summary: "A card that is ready to close except for one tag the schema does not know."
status: active
stage: null
contribution: low
created: "2026-12-01T00:00:00Z"
closed_at: null
human_gate: none
advances: []
advanced_by: []
tags: [{BAD_TAG}]
definition_of_done: |
  - [x] TDD: the work is done
---

# {TITLE}

The probe card's authored body.
"""
LOG = "## 2026-12-07T00:00:00Z — Closure\n\n- **What changed**: nothing; this is a probe.\n"


def _goc(cwd: Path, *argv: str) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    env.pop("GOC_WORKTREE_DECK", None)
    env.pop("GOC_WORKER", None)
    # The launcher runs the engine beside it, never one the scratch cwd offers.
    return subprocess.run(
        [sys.executable, str(ROOT / "goc" / "_launch.py"), *argv],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        cwd = Path(tmp)
        (cwd / ".game-of-cards").mkdir()
        shutil.copyfile(
            ROOT / "goc" / "templates" / "game_of_cards" / "config.yaml",
            cwd / ".game-of-cards" / "config.yaml",
        )
        card_dir = cwd / ".game-of-cards" / "deck" / TITLE
        card_dir.mkdir(parents=True)
        (card_dir / "README.md").write_text(CARD)
        (card_dir / "log.md").write_text(LOG)

        validate = _goc(cwd, "validate")
        attest = _goc(cwd, "attest", TITLE, "--non-interactive")

    tag_error = f"{TITLE}: tags: unknown tag '{BAD_TAG}'"
    print(f"goc validate: exit {validate.returncode}")
    print(validate.stderr.strip() or "(no stderr)")
    print(f"\ngoc attest {TITLE} --non-interactive: exit {attest.returncode}")
    print(attest.stdout.strip() or "(no stdout)")
    if attest.stderr.strip():
        print(attest.stderr.strip())
    print()

    if validate.returncode != 1 or tag_error not in validate.stderr:
        print("HARNESS: goc validate did not reject the probe card for its tag; no verdict.")
        return 2

    if attest.returncode == 0 and "Attestation OK." in attest.stdout:
        print(
            "DEFECT FIRES: goc attest recorded a clean closure verification for a card "
            "goc validate rejects (exit 0 beside exit 1)."
        )
        return 1

    fail_lines = [line for line in attest.stdout.splitlines() if line.lstrip().startswith("[ ]")]
    named = [line for line in fail_lines if f"unknown tag '{BAD_TAG}'" in line]
    if attest.returncode == 2 and named:
        print(f"FIXED: goc attest fails a check that names the schema error: {named[0].strip()}")
        return 0

    print("HARNESS: goc attest failed, but no failing check names the schema error; no verdict.")
    return 2


if __name__ == "__main__":
    sys.exit(main())
