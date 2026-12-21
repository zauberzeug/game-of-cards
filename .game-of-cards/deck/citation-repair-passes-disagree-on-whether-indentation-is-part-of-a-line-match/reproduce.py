#!/usr/bin/env python3
"""Prove the citation recipe leaves open whether a line match compares indentation.

`Skill(refine-deck)` identifies a cited line by its text: step 3 calls a cite
defunct when "anchor != the line in HEAD", and step 4 relocates it "only on a
UNIQUE match". Neither step, nor the reference's **Deciding.** paragraph, says
whether that text includes the line's indentation. Both readings fit the prose,
and they disagree wherever a statement repeats at different nesting depths:
stripped, the copies merge into one ambiguous match; exact, the cited copy is
unique. The test suite's `relocate()` compares exact lines; the 2026-12-07
and 2026-12-14 passes evidently compared stripped ones.

This script checks the documented steps for the missing clause, replays step 4
under both readings on a fixture, then replays the live instance pinned to its
anchor commit.

Exits 1 while steps 3-4 and the Deciding paragraph leave indentation unstated;
0 once either says how a line match treats it; 2 if a block cannot be found
(update the replay first).
"""

from __future__ import annotations

import ast
import re
import subprocess
import sys
from pathlib import Path


def _repo_root() -> Path:
    p = Path(__file__).resolve().parent
    while p != p.parent:
        if (p / ".game-of-cards").is_dir():
            return p
        p = p.parent
    raise RuntimeError(".game-of-cards/ not found")


ROOT = _repo_root()
TEMPLATES = ROOT / "goc" / "templates" / "skills" / "refine-deck"
SKILL = TEMPLATES / "SKILL.md"
REFERENCE = TEMPLATES / "reference.md"

# The live instance: three open cards cite `_is_broad_git_mutation` as the
# range `goc/templates/hooks/pattern_generalization_check.py:49-79`, from its
# `def` line to its closing `return False`, written by the 2026-08-31 pass.
LIVE_ANCHOR = "9bad98815f"
LIVE_PATH = "goc/templates/hooks/pattern_generalization_check.py"
LIVE_RANGE = (49, 79)
LIVE_PINNED_HEAD = "0e2835ba"  # the deck before the 2026-12-21 pass applied it

STATES = re.compile(r"\bindentation\b|\bleading whitespace\b|\bwhitespace\b", re.I)


def steps_three_and_four() -> str | None:
    text = SKILL.read_text(encoding="utf-8")
    match = re.search(r"^3\. Refuse a trivial anchor.*?(?=^\S|\Z)", text, re.S | re.M)
    return " ".join(match.group(0).split()) if match else None


def deciding_paragraph() -> str | None:
    text = REFERENCE.read_text(encoding="utf-8")
    match = re.search(r"^\*\*Deciding\.\*\*.*?(?=\n\n)", text, re.S | re.M)
    return " ".join(match.group(0).split()) if match else None


def chain(lines: list[str], n: int) -> str | None:
    """Dotted def/class chain whose span holds line n, read with `ast`."""
    try:
        tree = ast.parse("\n".join(lines))
    except SyntaxError:
        return None
    holders = sorted(
        (node for node in ast.walk(tree)
         if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
         and node.lineno < n <= node.end_lineno),
        key=lambda node: node.lineno,
    )
    return ".".join(node.name for node in holders) or None


def relocate(anchored: list[str], head: list[str], n: int, *, strip: bool):
    """Steps 3-4 as shipped on 2026-12-14, for one endpoint: (verdict, line)."""
    same = (lambda a, b: a.strip() == b.strip()) if strip else (lambda a, b: a == b)
    anchor = anchored[n - 1]
    if n <= len(head) and same(head[n - 1], anchor):
        return "current", n
    hits = [i + 1 for i, line in enumerate(head) if same(line, anchor)]
    copies_then = sum(1 for line in anchored if same(line, anchor))
    if not hits:
        return "decline: anchor text absent", None
    if len(hits) == 1 and copies_then == 1:
        return "relocate (unique match)", hits[0]
    own = chain(anchored, n)
    kept = [h for h in hits if chain(head, h) == own] if own else []
    if len(kept) == 1:
        return f"relocate (only copy inside `{own}`)", kept[0]
    return f"decline: ambiguous match ({len(kept)} copies inside `{own}`)", None


FIXTURE_V1 = '''def is_broad(tokens):
    """True for a broad staging command."""
    if len(tokens) < 2:
        return False
    for tok in tokens[1:]:
        if tok == "--":
            return False
        if tok == "-A":
            return True
    return False
'''.split("\n")

FIXTURE_V2 = ['"""Module docstring added above."""', "", ""] + FIXTURE_V1


def show(rev: str, path: str) -> list[str] | None:
    res = subprocess.run(["git", "show", f"{rev}:{path}"], cwd=ROOT,
                         capture_output=True, text=True)
    return res.stdout.split("\n") if res.returncode == 0 else None


def replay(label: str, anchored: list[str], head: list[str], span: tuple[int, int]) -> None:
    end = anchored[span[1] - 1]
    owner = chain(anchored, span[1])
    print(f"{label}: cite {span[0]}-{span[1]}, the def line to the closing "
          f"`{end.strip()}` of `{owner}`")
    indents = [len(line) - len(line.lstrip()) for i, line in enumerate(anchored)
               if line.strip() == end.strip() and chain(anchored, i + 1) == owner]
    print(f"  copies of `{end.strip()}` inside `{owner}` sit at indents {indents}")
    for strip in (False, True):
        out = [relocate(anchored, head, n, strip=strip) for n in span]
        verdicts = "; ".join(f"{n} -> {v}" + (f" at {at}" if at and at != n else "")
                             for n, (v, at) in zip(span, out))
        name = "stripped lines" if strip else "exact lines   "
        print(f"  step 4 on {name}: {verdicts}")


def main() -> int:
    steps = steps_three_and_four()
    deciding = deciding_paragraph()
    if steps is None or deciding is None:
        print("Could not find SKILL.md step 3 or reference.md's Deciding paragraph.")
        return 2

    replay("Fixture", FIXTURE_V1, FIXTURE_V2, (1, 10))
    old, head = show(LIVE_ANCHOR, LIVE_PATH), show(LIVE_PINNED_HEAD, LIVE_PATH)
    if old is None or head is None:
        print("Live instance: a pinned commit is not reachable; skipped.")
    else:
        replay(f"Live, {LIVE_PATH} at {LIVE_ANCHOR} -> {LIVE_PINNED_HEAD}", old, head, LIVE_RANGE)

    stated = [name for name, text in (("SKILL.md steps 3-4", steps),
                                      ("reference.md Deciding paragraph", deciding))
              if STATES.search(text)]
    print()
    if stated:
        print(f"Indentation is stated in: {', '.join(stated)}. Fixed.")
        return 0
    print("Neither SKILL.md steps 3-4 nor reference.md's Deciding paragraph says "
          "whether a line match compares indentation.")
    print("DEFECT PRESENT: both readings fit the recipe, and they disagree above.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
