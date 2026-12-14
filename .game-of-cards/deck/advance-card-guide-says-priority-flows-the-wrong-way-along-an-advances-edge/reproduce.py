#!/usr/bin/env python3
"""Reproduce: advance-card's edge-vs-tag procedure states the value-flow
direction of an `advances` edge backwards.

`goc/templates/skills/advance-card/reference.md` § Edge vs tag, item 1, says
an `advances` edge means "The dependent inherits the source's priority". The
engine does the opposite: `compute_values` gives the *source* (the card that
carries `advances: [target]`) the target's value,
`value(source) = rank(source) + 0.7 * value(target)`, while the target keeps
its own rank. The same file's "Backwards aggregation" bullet, card-schema's
reference and the engine's BACKWARDS_EPIC_EDGE docstring all say children
(the sources) inherit the epic's (the target's) value.

The script builds a two-card scratch deck (`source-card` advances
`target-card`, both `contribution: medium`, gate `none`, authored), reads
each card's `value` from the engine's own `goc --json`, and checks the
shipped sentence. Exit 1 while the sentence still asserts the inverted
direction AND the engine still flows value target -> source; exit 0 once
the doc matches the engine.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path


def _repo_root() -> Path:
    p = Path(__file__).resolve().parent
    while p != p.parent:
        if (p / ".game-of-cards").is_dir() and (p / "goc" / "_launch.py").is_file():
            return p
        p = p.parent
    raise RuntimeError(".game-of-cards/ next to goc/_launch.py not found")


ROOT = _repo_root()
DOC = ROOT / "goc" / "templates" / "skills" / "advance-card" / "reference.md"
# The claim under test, whitespace-collapsed so a re-wrap does not hide it.
INVERTED = re.compile(r"dependent inherits the source's priority")
# The same file's correct statement of the direction, for contrast.
SIBLING = re.compile(r"children stop inheriting the epic's value")

CARD = """\
---
title: {title}
summary: Probe card for the value-flow direction.
status: open
stage: null
contribution: medium
created: "2026-12-14T00:00:00Z"
closed_at: null
human_gate: none
advances: {advances}
advanced_by: {advanced_by}
tags: [bug]
definition_of_done: |
  - [ ] MECHANICAL: probe
---

# {title}

Probe body.
"""


def build_deck(root: Path) -> None:
    deck = root / ".game-of-cards" / "deck"
    for title, advances, advanced_by in (
        ("source-card", "\n  - target-card", "[]"),
        ("target-card", "[]", "\n  - source-card"),
    ):
        card = deck / title
        card.mkdir(parents=True)
        (card / "README.md").write_text(
            CARD.format(title=title, advances=advances, advanced_by=advanced_by),
            encoding="utf-8",
        )
        (card / "log.md").write_text("", encoding="utf-8")


def engine_values(root: Path) -> dict[str, float]:
    """Each card's `value` as `goc --json` reports it, run from the scratch deck.

    The engine is started by its launcher file, as the plugin wrappers do, so
    the scratch directory cannot shadow the package under test.
    """
    env = dict(os.environ)
    env.pop("GOC_WORKER", None)
    proc = subprocess.run(
        [sys.executable, str(ROOT / "goc" / "_launch.py"), "--json", "--status", "all"],
        cwd=root, env=env, capture_output=True, text=True, check=False,
    )
    if proc.returncode != 0:
        sys.exit(f"goc --json failed (exit {proc.returncode}): {proc.stderr.strip()}")
    return {c["title"]: c["value"] for c in json.loads(proc.stdout)}


def main() -> int:
    text = " ".join(DOC.read_text(encoding="utf-8").split())
    inverted = bool(INVERTED.search(text))
    sibling = bool(SIBLING.search(text))
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        subprocess.run(["git", "init", "-q"], cwd=root, check=True)
        build_deck(root)
        values = engine_values(root)
    src, tgt = values["source-card"], values["target-card"]
    flows_to_source = src > tgt
    rel = DOC.relative_to(ROOT)
    print(f"engine: source-card (advances: [target-card])    value = {src}")
    print(f"engine: target-card (advanced_by: [source-card]) value = {tgt}")
    print(f"engine flows value target -> source: {flows_to_source}")
    print(f"{rel} says \"The dependent inherits the source's priority\": {inverted}")
    print(f"{rel} says \"children stop inheriting the epic's value\": {sibling}")
    if inverted and flows_to_source:
        print(
            "DEFECT: the edge-vs-tag procedure tells agents the target (the dependent) "
            "inherits the source's priority; the engine gives the source the target's value."
        )
        return 1
    if not flows_to_source:
        # The engine itself changed direction: the premise of this card is gone,
        # and whatever the doc now says has to be re-derived, not assumed right.
        print(
            "STALE: the engine no longer flows value target -> source; this reproducer's "
            "premise no longer holds — re-derive the expected wording from compute_values."
        )
        return 2
    print("OK: the shipped sentence no longer states the inverted direction.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
