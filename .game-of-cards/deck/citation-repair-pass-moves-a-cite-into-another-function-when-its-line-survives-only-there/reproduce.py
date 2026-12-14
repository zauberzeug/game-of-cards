#!/usr/bin/env python3
"""Prove the citation recipe moves a cite into another function when the line
it cites was rewritten in place but an identical line survives in a sibling.

`Skill(refine-deck)` step 4 relocates a defunct cite on a UNIQUE exact match of
its anchor line in HEAD. It reads the anchor line's enclosing definition only
to break a tie between two or more matches, so a unique match is taken as it
stands. When a statement repeats in two functions, the card cites one copy, and
that function later rewrites its copy, the sibling's copy becomes the unique
match: the pass moves the cite into a function the card never named, past
every guard -- a substantial anchor, a unique match, a first-round proposal
the closing re-run accepts.

A line the anchor tree held more than once was identified by its definition
from the start, so the enclosing-definition rule belongs on it even when HEAD
holds one copy. This script builds a throwaway repo of that shape, replays the
documented step 4 on it, then replays the live deck instance pinned to its
anchor commit. A line unique at the anchor commit is out of scope: its unique
match in another function is usually the same statement, renamed or extracted.

Exits 1 while the documented step 4 moves the fixture cite out of the function
its anchor sat in; 0 once step 4 counts copies at the anchor commit as well as
in HEAD; 2 if step 4 cannot be found (update the replay first).
"""

from __future__ import annotations

import ast
import re
import subprocess
import sys
import tempfile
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
CARD = Path(".game-of-cards/deck/fixture-card/README.md")
GUARD = "    if pattern.search(text):"

# The live instance: append-marker-block-duplicates-content-when-file-has-two-complete-marker-blocks
# cites the sister call site in `_write_skills_source` as `goc/install.py:1091-1092`,
# a range written at its filing commit and never rewritten since.
LIVE_CARD = "append-marker-block-duplicates-content-when-file-has-two-complete-marker-blocks"
LIVE_ANCHOR, LIVE_PATH, LIVE_START, LIVE_END = "474df414", "goc/install.py", 1091, 1092


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=repo, check=True,
                          capture_output=True, text=True).stdout


def step4() -> str | None:
    text = SKILL.read_text(encoding="utf-8")
    match = re.search(r"^4\. Before relocating:.*?(?=^\S|\Z)", text, re.S | re.M)
    return " ".join(match.group(0).split()).lower() if match else None


def step4_counts_copies_at_the_anchor(flat: str) -> bool:
    """Does step 4 apply the enclosing rule to a line the anchor tree held twice?"""
    return "or at the anchor commit" in flat or "copies at the anchor commit" in flat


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


def relocate(anchored: list[str], head: list[str], n: int, *, at_anchor: bool):
    """Step 4 for one endpoint: (verdict, HEAD line or None).

    The enclosing rule as shipped on 2026-12-14 runs on two or more hits in
    HEAD. `at_anchor=True` also runs it when the anchor tree held the line two
    or more times, so a lone surviving copy must sit in the anchor's definition.
    """
    anchor = anchored[n - 1]
    if n <= len(head) and head[n - 1] == anchor:
        return "current", n
    hits = [i + 1 for i, line in enumerate(head) if line == anchor]
    if not hits:
        return "decline: anchor text absent", None
    copies_then = sum(1 for line in anchored if line == anchor)
    if len(hits) == 1 and not (at_anchor and copies_then > 1):
        return "relocate (unique match)", hits[0]
    own = chain(anchored, n)
    same = [h for h in hits if chain(head, h) == own] if own else []
    if len(same) == 1:
        return f"relocate (enclosing `{own}`)", same[0]
    return f"decline: no copy left inside `{own}`", None


SOURCE_V1 = '''"""Fixture module: two writers that both check a pattern first."""
import re


def append_block(target, text, block):
    """Replace the marker block, or append one."""
    pattern = re.compile(r"<!-- BEGIN -->.*?<!-- END -->", re.DOTALL)
    if pattern.search(text):
        return pattern.sub(lambda _: block, text)
    return text + block


def write_source(text, value):
    """Set the `source:` key, replacing the first match."""
    pattern = re.compile(r"^#?source:.*$", re.MULTILINE)
    if pattern.search(text):
        return pattern.sub(lambda _: f"source: {value}", text, count=1)
    return text + f"source: {value}\\n"
'''

SOURCE_V2 = '''"""Fixture module: two writers that both check a pattern first."""
import re

LIMIT = 3


def append_block(target, text, block):
    """Replace the marker block, or append one."""
    pattern = re.compile(r"<!-- BEGIN -->.*?<!-- END -->", re.DOTALL)
    if pattern.search(text):
        return pattern.sub(lambda _: block, text)
    return text + block


def write_source(text, value):
    """Set the `source:` key, preferring the active line to a commented one."""
    active = re.compile(r"^source:.*$", re.MULTILINE)
    commented = re.compile(r"^#source:.*$", re.MULTILINE)
    if active.search(text):
        return active.sub(lambda _: f"source: {value}", text, count=1)
    if commented.search(text):
        return commented.sub(lambda _: f"source: {value}", text, count=1)
    return text + f"source: {value}\\n"
'''


def fixture(at_anchor: bool) -> bool:
    """True iff the documented step 4 keeps the cite out of `append_block`."""
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        git(repo, "init", "-q")
        git(repo, "config", "user.email", "probe@example.invalid")
        git(repo, "config", "user.name", "probe")
        git(repo, "config", "commit.gpgsign", "false")
        (repo / "src.py").write_text(SOURCE_V1)
        v1 = SOURCE_V1.split("\n")
        num = [i + 1 for i, line in enumerate(v1) if line == GUARD][1]
        (repo / CARD).parent.mkdir(parents=True)
        (repo / CARD).write_text(
            "---\ntitle: fixture-card\n---\n\n# Fixture\n\n"
            f"`append_block` does not pass `count=1`; the sister call site in "
            f"`write_source` (`src.py:{num}`) does.\n"
        )
        git(repo, "add", "-A")
        git(repo, "commit", "-qm", "file the card")
        (repo / "src.py").write_text(SOURCE_V2)
        git(repo, "commit", "-qam", "write_source prefers the active key")

        v2 = SOURCE_V2.split("\n")
        verdict, at = relocate(v1, v2, num, at_anchor=at_anchor)
        copies = ", ".join(f"src.py:{i + 1} in `{chain(v1, i + 1)}`"
                           for i, line in enumerate(v1) if line == GUARD)
        print(f"At the anchor commit the guard sits twice: {copies}.")
        print(f"Card cites `src.py:{num}`, the guard inside `{chain(v1, num)}`.")
        only = ", ".join(f"src.py:{i + 1}" for i, line in enumerate(v2) if line == GUARD)
        print(f"HEAD holds that line once, at {only} inside `append_block`,")
        print("because `write_source` rewrote its own copy.")
        print(f"  documented step 4: {verdict}" + (f" -> src.py:{at} inside `{chain(v2, at)}`" if at else ""))
        print("  the card means:    `write_source`, whose guard is gone\n")
        return at is None or chain(v2, at) == chain(v1, num)


def live_instance(at_anchor: bool) -> None:
    try:
        old = git(ROOT, "show", f"{LIVE_ANCHOR}:{LIVE_PATH}").split("\n")
    except subprocess.CalledProcessError:
        print(f"Live instance: anchor commit {LIVE_ANCHOR} not reachable; skipped.")
        return
    head = (ROOT / LIVE_PATH).read_text(encoding="utf-8").split("\n")
    print(f"Live instance: {LIVE_CARD}")
    print(f"  `{LIVE_PATH}:{LIVE_START}-{LIVE_END}` written at {LIVE_ANCHOR}, the sister call site")
    print(f"  inside `{chain(old, LIVE_START)}`. The anchor tree holds its first line at "
          + ", ".join(f"{i + 1} (`{chain(old, i + 1)}`)"
                      for i, line in enumerate(old) if line == old[LIVE_START - 1]) + ":")
    moved = False
    for n in (LIVE_START, LIVE_END):
        verdict, at = relocate(old, head, n, at_anchor=at_anchor)
        where = f" -> {LIVE_PATH}:{at} inside `{chain(head, at)}`" if at else ""
        print(f"    {n}: {old[n - 1].strip()!r}")
        print(f"        documented step 4: {verdict}{where}")
        moved = moved or (at is not None and chain(head, at) != chain(old, n))
    if moved:
        print("  The range declines only because its end endpoint's text is gone; the start")
        print("  endpoint alone would move into the call site the card contrasts it with.\n")
    else:
        print("  Neither endpoint moves into another definition; the range declines.\n")


def main() -> int:
    flat = step4()
    if flat is None:
        print("SKILL.md has no step `4. Before relocating:`; update this replay first.")
        return 2
    at_anchor = step4_counts_copies_at_the_anchor(flat)
    print(f"SKILL.md step 4 {'counts' if at_anchor else 'does not count'} copies at the "
          "anchor commit before taking a unique match.\n")
    kept = fixture(at_anchor)
    live_instance(at_anchor)
    if kept:
        print("PASS: the documented recipe keeps the cite out of a function it never named.")
        return 0
    print("DEFECT: the documented recipe moves a cite into another function when the line")
    print("it cited survives only there, and every guard in the recipe passes on the move.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
