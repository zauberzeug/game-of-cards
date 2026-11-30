"""Reproduce: refine-deck's unverified decay prescribes a flip the engine refuses.

Card: refine-deck-unverified-decay-prescribes-a-disproved-flip-the-engine-refuses-on-gated-cards

Three readings, all from this checkout:

1. The shipped skill text. Two categories of
   `goc/templates/skills/refine-deck/SKILL.md` prescribe a `disproved` flip:
   § "Stale unverified parks" (a refuted or thrice-unreproduced park) and
   § "Stale-open cards" (a card whose evidence rotted). Neither says what to
   do with a card whose `human_gate` is not `none`.
2. The engine. In a scratch deck, `goc status <card> disproved` on an
   unverified card at `human_gate: decision` exits 2, writes nothing, and
   tells the caller to run `goc decide` — the human's gate-lowering verb.
3. The population. How many live unverified parks in this deck are gated,
   i.e. how often (1) meets (2) in the decay category.

A section counts as fixed once it speaks of gated cards (`human_gate` or
"gated"); the bare word "gate" does not count, because the stale-open
section already uses it for escalating a gate.

Exit 1 while either section prescribes the flip without that branch and
the engine refuses; exit 0 once both sections carry it (the fix).
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path


def _repo_root() -> Path:
    p = Path(__file__).resolve().parent
    while p != p.parent:
        if (p / ".game-of-cards").is_dir():
            return p
        p = p.parent
    raise RuntimeError(".game-of-cards/ not found")


ROOT = _repo_root()
SKILL = ROOT / "goc" / "templates" / "skills" / "refine-deck" / "SKILL.md"
LAUNCH = ROOT / "goc" / "_launch.py"

CARD = """---
title: scratch-gated-park
summary: "A scratch unverified park at the CLI default gate."
status: open
stage: null
contribution: low
created: "2026-11-30T00:00:00Z"
closed_at: null
human_gate: decision
advances: []
advanced_by: []
tags: [bug, unverified]
definition_of_done: |
  - [ ] EMPIRICAL: confirm or refute the hypothesis
---

# scratch-gated-park

## Decision required

Whether the hypothesis holds.
"""


def goc(*args: str, cwd: Path) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GOC_")}
    return subprocess.run(
        [sys.executable, str(LAUNCH), *args],
        cwd=cwd, capture_output=True, text=True, env=env, timeout=120,
    )


SECTIONS = ("Stale unverified parks", "Stale-open cards")
GATED = re.compile(r"human_gate|\bgated\b")


def skill_section(heading: str) -> str:
    text = SKILL.read_text(encoding="utf-8")
    m = re.search(
        r"^### " + re.escape(heading) + r"[^\n]*\n.*?(?=^### |\Z)", text, re.M | re.S
    )
    if m is None:
        raise SystemExit(f"CRASH: no '### {heading}' section in {SKILL}")
    return m.group(0)


def main() -> int:
    unbranched = []
    for heading in SECTIONS:
        section = skill_section(heading)
        prescribes = bool(re.search(r"\bdisproved\b", section))
        branch = bool(GATED.search(section))
        print(f"[skill] {SKILL.relative_to(ROOT)} § {heading}")
        print(f"        prescribes a `disproved` flip: {prescribes}")
        print(f"        speaks of gated cards (human_gate / gated): {branch}")
        if prescribes and not branch:
            unbranched.append(heading)

    with tempfile.TemporaryDirectory() as tmp:
        scratch = Path(tmp)
        card_dir = scratch / ".game-of-cards" / "deck" / "scratch-gated-park"
        card_dir.mkdir(parents=True)
        (card_dir / "README.md").write_text(CARD, encoding="utf-8")
        (card_dir / "log.md").write_text("", encoding="utf-8")
        res = goc("status", "scratch-gated-park", "disproved", cwd=scratch)
        after = (card_dir / "README.md").read_text(encoding="utf-8")
    refused = res.returncode == 2 and after == CARD
    redirects = "goc decide" in res.stderr
    print("[engine] goc status scratch-gated-park disproved  (human_gate: decision)")
    print(f"        exit {res.returncode}; card unchanged: {after == CARD}")
    print(f"        stderr: {res.stderr.strip()}")

    live = goc("--tag", "unverified", "--json", cwd=ROOT)
    try:
        parks = [c for c in json.loads(live.stdout) if c["status"] in ("open", "active")]
    except (json.JSONDecodeError, KeyError, TypeError):
        print(f"CRASH: could not read the live unverified parks: {live.stderr.strip()}")
        return 2
    gates = Counter(c["human_gate"] for c in parks)
    gated = sum(n for g, n in gates.items() if g != "none")
    print(f"[deck]  live unverified parks: {len(parks)}; by gate: {dict(sorted(gates.items()))}")
    print(f"        gated (no executable disposition under the category): {gated}")

    if unbranched and refused and redirects:
        print(
            f"DEFECT PRESENT: {len(unbranched)} "
            f"{'category' if len(unbranched) == 1 else 'categories'} "
            f"({', '.join(unbranched)}) {'prescribes' if len(unbranched) == 1 else 'prescribe'} "
            "a `disproved` flip with no gated-card "
            "branch, and the engine refuses that flip on a gated card while pointing "
            "the caller at `goc decide`."
        )
        return 1
    if not refused:
        print("UNEXPECTED: the engine no longer refuses a terminal flip on a gated card.")
        return 2
    print("PASS: both categories speak of gated cards, so a gated card has a written disposition.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
