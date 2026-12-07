"""The card-schema skill calls `summary` optional and unenforced; `goc validate` requires it.

This script prints the `### summary` field-reference paragraph of
`goc/templates/skills/card-schema/SKILL.md`, then runs the real CLI's
`goc validate` on a scratch deck holding one published card (no `draft:` flag,
an authored body and DoD) whose frontmatter has no `summary:` line.

The defect fires when validate rejects that card with
`summary: missing — required on published cards` (exit 1) while the paragraph
still calls the field optional or says it is not validator-enforced: the skill
agents load for field semantics then teaches a rule the validator refutes.

Exit codes (the reproducer contract): 0 = the defect no longer fires (validate
rejects the card and the paragraph states the requirement), 1 = the defect
fires, 2 = no verdict can be read — the paragraph is missing, validate fails
the probe for some other reason, or validate accepts the probe (then the
paragraph's claim is true and the card's premise is disproved).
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
        if (p / "pyproject.toml").exists() and (p / "goc" / "_launch.py").exists():
            return p
        p = p.parent
    raise RuntimeError("goc source tree (pyproject.toml + goc/_launch.py) not found")


ROOT = _repo_root()
SKILL = ROOT / "goc" / "templates" / "skills" / "card-schema" / "SKILL.md"
TITLE = "probe-card"
CARD = f"""\
---
title: {TITLE}
status: open
stage: null
contribution: low
created: "2026-12-07T00:00:00Z"
closed_at: null
human_gate: none
advances: []
advanced_by: []
tags: [bug]
definition_of_done: |
  - [ ] TDD: the probe's authored DoD item
---

# {TITLE}

The probe card's authored body. Its frontmatter carries no `summary:` line.
"""
# What the paragraph says when it tells a reader the field may be left out
# (the same words `tests/test_card_schema_summary_rule.py` forbids).
OPTIONAL_CLAIM = re.compile(
    r"\boptional\b|\bunenforced\b|\bnot\s+(?:validator[-\s]+)?enforced\b|\bnot\s+required\b",
    re.IGNORECASE,
)


def summary_paragraph(text: str) -> str | None:
    """The `### `summary`` section's prose, up to the next heading, or None."""
    match = re.search(r"^### `summary`\n(.*?)(?=^#{1,4} )", text, re.MULTILINE | re.DOTALL)
    return match.group(1).strip() if match else None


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
    paragraph = summary_paragraph(SKILL.read_text(encoding="utf-8"))
    print(f"{SKILL.relative_to(ROOT)} — ### `summary`:")
    print(paragraph if paragraph is not None else "(section not found)")

    with tempfile.TemporaryDirectory() as tmp:
        cwd = Path(tmp)
        card_dir = cwd / ".game-of-cards" / "deck" / TITLE
        card_dir.mkdir(parents=True)
        (card_dir / "README.md").write_text(CARD, encoding="utf-8")
        (card_dir / "log.md").write_text("", encoding="utf-8")
        validate = _goc(cwd, "validate")

    print(f"\ngoc validate (published card, no summary: line): exit {validate.returncode}")
    print(validate.stderr.strip() or "(no stderr)")
    if validate.stdout.strip():
        print(validate.stdout.strip())
    print()

    if paragraph is None:
        print("HARNESS: the ### `summary` section was not found; no verdict.")
        return 2
    expected = f"{TITLE}: summary: missing — required on published cards"
    errors = [line for line in validate.stderr.splitlines() if line.startswith("ERROR:")]
    if validate.returncode == 0:
        print(
            "PREMISE DISPROVED: goc validate accepts a published card without a summary, "
            "so the paragraph's 'not validator-enforced' is true."
        )
        return 2
    if validate.returncode != 1 or errors != [f"ERROR: {expected}"]:
        print(f"HARNESS: expected exactly one error ({expected!r}); no verdict.")
        return 2

    claim = OPTIONAL_CLAIM.search(paragraph)
    if claim is not None:
        print(
            f"DEFECT FIRES: the paragraph says {claim.group(0)!r} while goc validate "
            "rejects a published card for a missing summary."
        )
        return 1
    if not re.search(r"\brequired\b", paragraph, re.IGNORECASE):
        print("DEFECT FIRES: the paragraph no longer calls the field optional but never states the requirement.")
        return 1
    print("OK: the paragraph states the requirement goc validate enforces.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
