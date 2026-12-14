#!/usr/bin/env python3
"""Prove the citation recipe declines a moved line its file holds more than once,
though the function the line sat in tells the copies apart.

`Skill(refine-deck)` step 4 relocates a defunct cite "only on a UNIQUE match"
of its anchor line in HEAD, and retries a `def`/`class` anchor on its name. A
statement that occurs more than once in the file at HEAD -- a guard shared by
two sibling predicates, a `now = _utc_now_iso()` stamp -- is therefore declined
as an ambiguous match, however far the code moved, and the decline is reported
only in the pass's commit message. Nothing re-reads it: the stale-parks scan
flags a gated card only when an as-filed anchor is GONE from the file, and an
ambiguous anchor is by definition still there.

The anchor tree and HEAD both know which function the cited line sat in. This
script builds a throwaway repo whose cited guard ends up in three functions,
replays the documented relocation (declined) and the enclosing-function rule
(placed on the copy inside the function the card names), and shows that the
two tie-breaks a reader might reach for instead -- the copy nearest the old
number, and a `git diff --histogram` line mapping -- pick other copies. It then
replays one live deck instance pinned to its anchor commit.

Exits 1 while SKILL.md step 4 words no enclosing-function rule, so the
documented recipe declines the fixture's cite; 0 once step 4 words the rule
and the replay places the cite inside the function its anchor sat in; 2 if
step 4 cannot be found (the replay below then needs updating first).
"""

from __future__ import annotations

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
DEF = re.compile(r"^(\s*)(?:async\s+)?(?:def|class)\s+([A-Za-z_]\w*)")
GUARD = "if waiting_impedes(card):"

# The live instance: board-marks-pullable-and-impeded-cards-with-the-same-hourglass-glyph
# cites `card_is_ready` as `goc/engine.py:1694`, a number written at 637f40be.
LIVE_CARD = "board-marks-pullable-and-impeded-cards-with-the-same-hourglass-glyph"
LIVE_ANCHOR, LIVE_PATH, LIVE_LINE = "637f40be", "goc/engine.py", 1694


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=repo, check=True,
                          capture_output=True, text=True).stdout


def step4_words_enclosing_rule() -> bool | None:
    """True/False: does SKILL.md step 4 word an enclosing-function rule? None: no step 4."""
    text = SKILL.read_text(encoding="utf-8")
    match = re.search(r"^4\. Before relocating:.*?(?=^\S|\Z)", text, re.S | re.M)
    if match is None:
        return None
    flat = " ".join(match.group(0).split()).lower()
    return "enclosing" in flat


def enclosing(lines: list[str], n: int) -> str | None:
    """Dotted name of the def/class chain that encloses line n (1-based)."""
    indent = len(lines[n - 1]) - len(lines[n - 1].lstrip())
    chain = []
    for i in range(n - 1, 0, -1):
        m = DEF.match(lines[i - 1])
        if m and len(m.group(1)) < indent:
            chain.append(m.group(2))
            indent = len(m.group(1))
            if indent == 0:
                break
    return ".".join(reversed(chain)) or None


def source_v1() -> str:
    return '''"""Fixture module: two predicates over a card."""


def card_is_ready(card):
    """True iff the card can be pulled."""
    if card.status != "open":
        return False
    if card.human_gate != "none":
        return False
    if waiting_impedes(card):
        return False
    return True


def waiting_impedes(card):
    """True iff an impediment hides the card."""
    return bool(card.waiting_on)
'''


def source_v2() -> str:
    filler = "".join(f"SETTING_{i:02d} = {i}  # configuration constant {i}\n" for i in range(30))
    return f'''"""Fixture module: three predicates over a card."""

{filler}

def card_is_listed(card):
    """True iff a listing shows the card."""
    if waiting_impedes(card):
        return False
    return card.status != "done"


def card_is_ready(card):
    """True iff the card can be pulled."""
    if card.status != "open":
        return False
    if card.draft:
        return False
    if card.human_gate != "none":
        return False
    if waiting_impedes(card):
        return False
    return True


def card_is_workable_for_scheduler(card):
    """Mirror of card_is_ready for the scheduler axis."""
    if card.status == "done":
        return False
    if card.draft:
        return False
    if card.human_gate != "none":
        return False
    if waiting_impedes(card):
        return False
    return True


def waiting_impedes(card):
    """True iff an impediment hides the card."""
    return bool(card.waiting_on)
'''


def diff_map(repo: Path, old: str, path: str, num: int) -> int | None:
    """Where `git diff --histogram` carries line `num` of old:path to HEAD (None: changed)."""
    out = git(repo, "diff", "--histogram", "-U0", old, "HEAD", "--", path)
    offset = 0
    for m in re.finditer(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", out, re.M):
        a, b, d = int(m.group(1)), int(m.group(2) or 1), int(m.group(4) or 1)
        if b == 0:
            if num <= a:
                return num + offset
            offset += d
            continue
        if num < a:
            return num + offset
        if a <= num < a + b:
            return None
        offset += d - b
    return num + offset


def replay(anchor_lines: list[str], head_lines: list[str], num: int, *, enclosing_rule: bool):
    """Steps 3-4 for one single-line cite: (verdict, HEAD line or None)."""
    anchor = anchor_lines[num - 1].strip()
    if len(anchor) < 12:
        return "decline: trivial anchor", None
    if num <= len(head_lines) and head_lines[num - 1].strip() == anchor:
        return "current", num
    hits = [i + 1 for i, ln in enumerate(head_lines) if ln.strip() == anchor]
    if len(hits) == 1:
        return "relocate", hits[0]
    if not hits:
        return "decline: anchor text absent", None
    if enclosing_rule:
        owner = enclosing(anchor_lines, num)
        same = [h for h in hits if enclosing(head_lines, h) == owner]
        if owner and len(same) == 1:
            return f"relocate (enclosing `{owner}`)", same[0]
    return f"decline: ambiguous match ({len(hits)} hits)", None


def fixture(documented_rule: bool) -> bool:
    """True iff the documented recipe places the fixture cite correctly."""
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        git(repo, "init", "-q")
        git(repo, "config", "user.email", "probe@example.invalid")
        git(repo, "config", "user.name", "probe")
        git(repo, "config", "commit.gpgsign", "false")
        (repo / "src.py").write_text(source_v1())
        num = source_v1().split("\n").index("    " + GUARD) + 1
        (repo / CARD).parent.mkdir(parents=True)
        (repo / CARD).write_text(
            "---\ntitle: fixture-card\n---\n\n# Fixture\n\n"
            f"`card_is_ready` (`src.py:{num}`) hides an impeded card from the queue.\n"
        )
        git(repo, "add", "-A")
        git(repo, "commit", "-qm", "file the card")
        filing = git(repo, "rev-parse", "HEAD").strip()
        (repo / "src.py").write_text(source_v2())
        git(repo, "commit", "-qam", "grow src.py; add two predicates that share the guard")

        anchor_lines = source_v1().split("\n")
        head_lines = source_v2().split("\n")
        hits = [i + 1 for i, ln in enumerate(head_lines) if ln.strip() == GUARD]
        right = next(h for h in hits if enclosing(head_lines, h) == "card_is_ready")
        print(f"Card cites `src.py:{num}` as `card_is_ready`; the anchor line is {GUARD!r}.")
        print(f"After the second commit HEAD holds that line {len(hits)} times:")
        for h in hits:
            print(f"  src.py:{h:<3} inside `{enclosing(head_lines, h)}`")
        documented, at = replay(anchor_lines, head_lines, num, enclosing_rule=documented_rule)
        amended, at2 = replay(anchor_lines, head_lines, num, enclosing_rule=True)
        nearest = min(hits, key=lambda h: abs(h - num))
        mapped = diff_map(repo, filing, "src.py", num)
        print(f"\n  documented step 4: {documented}" + (f" -> src.py:{at}" if at else ""))
        print(f"  enclosing rule:    {amended} -> src.py:{at2}")
        print(f"  nearest copy:      src.py:{nearest} inside `{enclosing(head_lines, nearest)}`")
        where = f"src.py:{mapped} inside `{enclosing(head_lines, mapped)}`" if mapped else "line called changed"
        print(f"  git diff mapping:  {where}")
        print(f"  the card means:    src.py:{right}\n")
        return at == right


def live_instance(documented_rule: bool) -> None:
    try:
        old = git(ROOT, "show", f"{LIVE_ANCHOR}:{LIVE_PATH}").split("\n")
    except subprocess.CalledProcessError:
        print(f"Live instance: anchor commit {LIVE_ANCHOR} not reachable; skipped.")
        return
    head = (ROOT / LIVE_PATH).read_text(encoding="utf-8").split("\n")
    anchor = old[LIVE_LINE - 1].strip()
    hits = [i + 1 for i, ln in enumerate(head) if ln.strip() == anchor]
    print(f"Live instance: {LIVE_CARD}")
    print(f"  `{LIVE_PATH}:{LIVE_LINE}` written at {LIVE_ANCHOR}, where the line is {anchor!r}")
    print(f"  inside `{enclosing(old, LIVE_LINE)}`; HEAD holds it {len(hits)} time(s):")
    for h in hits:
        print(f"    {LIVE_PATH}:{h} inside `{enclosing(head, h)}`")
    verdict, at = replay(old, head, LIVE_LINE, enclosing_rule=documented_rule)
    print(f"  documented step 4: {verdict}" + (f" -> {LIVE_PATH}:{at}" if at else ""))
    verdict, at = replay(old, head, LIVE_LINE, enclosing_rule=True)
    print(f"  enclosing rule:    {verdict}" + (f" -> {LIVE_PATH}:{at}" if at else ""))
    mapped = diff_map(ROOT, LIVE_ANCHOR, LIVE_PATH, LIVE_LINE)
    if mapped:
        print(f"  git diff mapping:  {LIVE_PATH}:{mapped} inside `{enclosing(head, mapped)}`")
    print()


def main() -> int:
    worded = step4_words_enclosing_rule()
    if worded is None:
        print("SKILL.md has no step `4. Before relocating:`; update this replay to the")
        print("amended recipe before reading a verdict here.")
        return 2
    print(f"SKILL.md step 4 {'words' if worded else 'does not word'} an enclosing-function rule.\n")
    placed = fixture(documented_rule=worded)
    live_instance(documented_rule=worded)
    if placed:
        print("PASS: the documented recipe places the cite on the copy inside the")
        print("function its anchor sat in.")
        return 0
    print("DEFECT: the documented recipe declines a cite whose enclosing function names")
    print("exactly one copy of its anchor line; the cite stays on the wrong line and only")
    print("the pass's commit message says so.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
