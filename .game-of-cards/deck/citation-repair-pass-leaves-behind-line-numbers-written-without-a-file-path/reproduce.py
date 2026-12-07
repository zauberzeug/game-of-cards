#!/usr/bin/env python3
"""Line numbers written without a file path are never repaired, while the cite beside them is.

Cards often cite several lines of one file in a single phrase:

    sites at `engine.py:7266`, `:7429`, `:7463`.          (continuations)
    (`engine.py:6018, 5763, 5959, 6216`)                  (a number list)
    `install.py:815` + `736`, engine.py:4767/4776         (joined)

refine-deck's citation recipe extracts cites with a pattern that needs a file
path in front of the number (`<path>.<ext>:N`), so only the LEAD number is ever
a candidate. Each hygiene pass anchors the lead, finds it drifted, and moves it;
the path-less numbers after it keep the coordinates of whatever commit last
wrote them. The phrase then mixes two trees, and nothing reports it.

This probe reads the deck's own history. For every path-less number in an
open or active card (fenced lines count only when the lead is a `#` / `//`
comment label, the recipe's own scope rule) it finds the commit that last wrote that number (same
line, same position, numbers masked), reads the lead's file at that commit,
and compares the cited line with HEAD. A number is STRANDED when that line is
no longer at its number in HEAD AND the lead beside it was rewritten by a later
commit -- a pass touched the phrase and left this number behind.

Exits 1 while any stranded number exists, 0 when none does.

    uv run python .game-of-cards/deck/<this-card>/reproduce.py
"""

from __future__ import annotations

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
DECK = ".game-of-cards/deck"
EXT = r"(?:py|md|ya?ml|json|ts|sh|toml|txt|js|html)"
FULL = re.compile(r"([A-Za-z0-9_./\-]+\." + EXT + r"):(\d+)(?:[-–](\d+))?")
CONT = re.compile(r"`:(\d+)(?:[-–]\d+)?`")              # `:N` after a full cite
TAIL = re.compile(r"\s*,\s*:?(\d+)(?:[-–]\d+)?")         # `, N` members of a list
JOINED = re.compile(r"/(\d+)(?:[-–]\d+)?|`\s*\+\s*`(\d+)(?:[-–]\d+)?`")  # `N/M`, `N` + `M`
NUMBER = re.compile(r"(?<=:)\d+(?:[-–]\d+)?|(?<=, )\d+(?:[-–]\d+)?|(?<=,)\d+(?:[-–]\d+)?"
                    r"|(?<=/)\d+(?:[-–]\d+)?|(?<=\+ `)\d+(?:[-–]\d+)?")
MIRROR = (".claude/", ".codex/", "claude-plugin/", "codex-plugin/", "openclaw-plugin/")
SHA = re.compile(r"[0-9a-f]{40}")
MIN_ANCHOR = 12  # shorter lines match everywhere; such a number is undecidable


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True,
                          text=True, errors="replace").stdout


def show(rev: str, path: str) -> list[str] | None:
    r = subprocess.run(["git", "show", f"{rev}:{path}"], cwd=ROOT,
                       capture_output=True, text=True, errors="replace")
    return r.stdout.split("\n") if r.returncode == 0 else None


def masked(line: str) -> str:
    return NUMBER.sub("#", line)


def slot_index(line: str, pos: int) -> int | None:
    """Index, among every number NUMBER finds on the line, of the one at `pos`."""
    starts = [m.start() for m in NUMBER.finditer(line)]
    return starts.index(pos) if pos in starts else None


def members(line: str):
    """(lead_path, lead_number, lead_index, member_number, member_index, kind).

    Indexes count every number on the line, left to right, so a number keeps
    its identity when other numbers on the line change.
    """
    out = []
    for lead in FULL.finditer(line):
        lead_index = slot_index(line, lead.start(2))
        pos = lead.end()
        while (t := TAIL.match(line, pos)) is not None:  # list members
            index = slot_index(line, t.start(1))
            if lead_index is not None and index is not None:
                out.append((lead.group(1), int(lead.group(2)), lead_index,
                            int(t.group(1)), index, "list", lead.start()))
            pos = t.end()
        if (j := JOINED.match(line, lead.end())) is not None:  # `N/M`, `N` + `M`
            g = 1 if j.group(1) is not None else 2
            index = slot_index(line, j.start(g))
            if lead_index is not None and index is not None:
                out.append((lead.group(1), int(lead.group(2)), lead_index,
                            int(j.group(g)), index, "joined", lead.start()))
    for c in CONT.finditer(line):  # continuation: nearest full cite before it
        leads = list(FULL.finditer(line[: c.start()]))
        if leads:
            lead = leads[-1]
            lead_index, index = slot_index(line, lead.start(2)), slot_index(line, c.start(1))
            if lead_index is not None and index is not None:
                out.append((lead.group(1), int(lead.group(2)), lead_index,
                            int(c.group(1)), index, "continuation", lead.start()))
    return out


def number_at(line: str, index: int) -> str | None:
    """The line number (a range's start) held at slot `index`, or None."""
    found = [re.match(r"\d+", m.group(0)).group(0) for m in NUMBER.finditer(line)]
    return found[index] if index < len(found) else None


def resolve(cited: str, index: list[str]) -> str | None:
    pool = [p for p in index if p == cited or p.endswith("/" + cited)]
    pool = [p for p in pool if not p.startswith(DECK + "/")]
    pick = [p for p in pool if not p.startswith(MIRROR)] or pool
    return pick[0] if len(pick) == 1 else None


def live_cards() -> list[str]:
    titles = []
    for readme in sorted((ROOT / DECK).glob("*/README.md")):
        head = readme.read_text(encoding="utf-8").split("\n---", 1)[0]
        if re.search(r"^status: (open|active)\s*$", head, re.M):
            titles.append(readme.parent.name)
    return titles


def history(title: str) -> list[tuple[str, list[str]]]:
    """[(sha, README lines)] newest -> oldest, following renames."""
    out, sha = [], None
    for tok in git("log", "--follow", "--name-only", "--format=%H", "--",
                   f"{DECK}/{title}/README.md").split():
        if SHA.fullmatch(tok):
            sha = tok
        elif sha:
            out.append((sha, show(sha, tok) or []))
            sha = None
    return out


def written_at(versions, mline: str, index: int, value: str) -> int:
    """Index into `versions` of the commit that last wrote `value` at this slot."""
    at = 0
    for i, (_, lines) in enumerate(versions):
        row = next((l for l in lines if masked(l) == mline), None)
        if row is None or number_at(row, index) != value:
            break
        at = i
    return at


def main() -> int:
    tree = git("ls-tree", "-r", "--name-only", "HEAD").split("\n")
    found = {"list": 0, "continuation": 0, "joined": 0}
    undecidable = current = defunct = 0
    stranded = []
    for title in live_cards():  # status read from the working tree; text from HEAD
        readme = "\n".join(show("HEAD", f"{DECK}/{title}/README.md") or [])
        rows, fence = [], None
        for l in readme.split("\n"):
            opener = re.match(r"\s*(`{3,}|~{3,})", l)
            if opener and (fence is None or l.strip().startswith(fence)):
                fence = None if fence else opener.group(1)
                continue
            ms = members(l)
            if fence:  # the recipe's marker test: only comment labels are cites
                ms = [m for m in ms if "#" in l[: m[6]] or "//" in l[: m[6]]]
            if ms:
                rows.append((l, ms))
        if not rows:
            continue
        versions = history(title)
        for line, ms in rows:
            mline = masked(line)
            for lead_path, lead_num, lead_index, num, index, kind, _ in ms:
                found[kind] += 1
                path = resolve(lead_path, tree)
                if path is None:
                    undecidable += 1
                    continue
                at = written_at(versions, mline, index, str(num))
                lead_at = written_at(versions, mline, lead_index, str(lead_num))
                then = show(versions[at][0], path)
                now = (ROOT / path).read_text(encoding="utf-8", errors="replace").split("\n")
                if not then or not 1 <= num <= len(then) or len(then[num - 1].strip()) < MIN_ANCHOR:
                    undecidable += 1
                    continue
                anchor = then[num - 1].strip()
                if num <= len(now) and now[num - 1].strip() == anchor:
                    current += 1
                    continue
                defunct += 1
                if lead_at < at:  # lead rewritten by a newer commit than this number
                    stranded.append((title, kind, f"{lead_path}:{lead_num}", num,
                                     versions[at][0][:8], versions[lead_at][0][:8], anchor))

    total = sum(found.values())
    print(f"path-less line numbers in open/active cards: {total} "
          f"({found['continuation']} `:N` continuations, {found['list']} list members, "
          f"{found['joined']} `N/M` or `N` + `M`)")
    print(f"  undecidable (file unresolved, or anchor line under {MIN_ANCHOR} chars): {undecidable}")
    print(f"  still at their number in HEAD:                     {current}")
    print(f"  drifted off their number in HEAD:                  {defunct}")
    print(f"  ...of which the lead beside them was rewritten later (STRANDED): {len(stranded)}")
    for title, kind, lead, num, at, lead_at, anchor in stranded[:12]:
        print(f"\n  {title}\n    {kind} `:{num}` beside `{lead}`: number written at {at}, "
              f"lead rewritten at {lead_at}\n    line {num} at {at}: {anchor[:90]}")
    if len(stranded) > 12:
        print(f"\n  ... and {len(stranded) - 12} more")
    if stranded:
        print(f"\nDEFECT PRESENT: {len(stranded)} path-less line numbers drifted while a "
              "later commit moved the cite beside them.")
        return 1
    print("\nOK: no path-less line number was left behind by a repair of its lead.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
