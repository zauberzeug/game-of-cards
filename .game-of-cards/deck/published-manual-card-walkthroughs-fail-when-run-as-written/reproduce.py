#!/usr/bin/env python3
"""Reproduce: the published manual walkthroughs hand out `goc` commands the CLI
refuses.

Four pages tell a human how to work the deck by hand. This script runs what
they say in a scratch deck and counts the refusals:

1. Every `goc new "<text with whitespace>"` example on a published page (ABOUT.md
   § Contributing says `uv run goc new "card title"`). The scratch dir HAS a
   deck, so a refusal can only come from the title rule, not from a missing deck.
2. Each lifecycle block (CONTRIBUTING.md § Working with the deck, goc.md § Daily
   commands, site/llms.txt § Daily commands): the `goc new` / `publish` /
   `status` / `decide` / `done` lines are extracted from the page itself,
   `<title>` placeholders are bound to the slug the block's `goc new` line uses
   (or to `example-card` when that line is a placeholder too), and the lines run
   in page order. Between them the reader does what the pages and
   the scaffold hint ask: after `goc new`, fill the body and the DoD; before
   `goc done`, tick every box ("close after all DoD boxes are ticked"). Nothing
   else is edited — no page mentions a summary, `--gate` or `goc decide`.
   Other verbs in a block (`goc`, `--board`, `validate`, `wait`) are skipped:
   they are listed as daily commands, not as steps of the lifecycle. A page
   that no longer carries a block is reported and skipped.

Because the commands are read from the pages, fixing a page (adding the flags
or the step it omits) makes its block pass with no change here.

Exit-code contract: 0 once no documented command is refused; 1 while any is;
2 when the harness itself is broken (the control lifecycle, filed with
`--gate none --summary`, fails).

Run: uv run python .game-of-cards/deck/published-manual-card-walkthroughs-fail-when-run-as-written/reproduce.py
"""
from __future__ import annotations

import os
import re
import shlex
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


REPO = _repo_root()
LAUNCHER = REPO / "goc" / "_launch.py"

# Pages GitHub Pages serves (README.md, goc.md, ABOUT.md, site/) plus the
# contributor-facing root docs.
SWEPT_PAGES = ["README.md", "goc.md", "ABOUT.md", "CONTRIBUTING.md", "DECK_LOCATION.md",
               "PERSONAS.md", "site/index.html", "site/llms.txt"]
LIFECYCLE_PAGES = ["CONTRIBUTING.md", "goc.md", "site/llms.txt"]
QUOTED_NEW = re.compile(r'goc new "([^"]*\s[^"]*)"')
LIFECYCLE_VERBS = {"new", "publish", "status", "decide", "done"}

DOD_PLACEHOLDER = "- [ ] (replace with real criteria)"
BODY_PLACEHOLDER = "(write the design doc here)"


def goc(cwd: Path, argv: list[str]) -> subprocess.CompletedProcess[str]:
    # The launcher file, not `-m`, so the scratch cwd cannot shadow the engine.
    env = {k: v for k, v in os.environ.items() if k != "GOC_WORKER"}
    env["PYTHONPATH"] = str(REPO)
    return subprocess.run([sys.executable, str(LAUNCHER), *argv], cwd=cwd, env=env,
                          text=True, capture_output=True, check=False)


def scratch_deck(root: Path) -> Path:
    root.mkdir(parents=True)
    (root / ".game-of-cards" / "deck").mkdir(parents=True)
    return root


def first_line(r: subprocess.CompletedProcess[str]) -> str:
    text = (r.stderr.strip() or r.stdout.strip()).splitlines()
    return text[0] if text else ""


def lifecycle_block(page: str) -> list[tuple[int, list[str]]] | None:
    """The `goc new|status|done` lines of the fenced block holding `goc new`."""
    lines = (REPO / page).read_text(encoding="utf-8").splitlines()
    in_fence, block, found = False, [], None
    for lineno, raw in enumerate(lines, start=1):
        if raw.strip().startswith("```"):
            if in_fence and any(" new " in f" {' '.join(a)} " for _, a in block):
                found = block
                break
            in_fence, block = not in_fence, []
            continue
        if not in_fence:
            continue
        cmd = raw.split(" #", 1)[0].strip()
        if cmd.startswith("uv run goc "):
            cmd = cmd[len("uv run "):]
        if not cmd.startswith("goc "):
            continue
        argv = shlex.split(cmd)[1:]
        if argv and argv[0] in LIFECYCLE_VERBS:
            block.append((lineno, argv))
    return found


def author(readme: Path, *, ticked: bool) -> None:
    text = readme.read_text(encoding="utf-8")
    box = "- [x]" if ticked else "- [ ]"
    text = text.replace(DOD_PLACEHOLDER, f"{box} TDD: the button is renamed")
    text = text.replace("- [ ] TDD: the button is renamed", f"{box} TDD: the button is renamed")
    text = text.replace(BODY_PLACEHOLDER, "Rename the export button; the label is ambiguous.")
    readme.write_text(text, encoding="utf-8")


def run_block(page: str, block: list[tuple[int, list[str]]], deck_root: Path) -> int:
    named = next(a[1] for _, a in block if a[0] == "new" and len(a) > 1)
    slug = "example-card" if named.startswith("<") else named
    readme = deck_root / ".game-of-cards" / "deck" / slug / "README.md"
    refused = 0
    for lineno, argv in block:
        argv = [slug if a in ("<title>", named) else a for a in argv]
        if argv[0] == "done" and readme.exists():
            author(readme, ticked=True)  # "close after all DoD boxes are ticked"
        r = goc(deck_root, argv)
        mark = "ok" if r.returncode == 0 else "REFUSED"
        if r.returncode != 0:
            refused += 1
        print(f"  {page}:{lineno}: goc {' '.join(argv)} -> exit {r.returncode} {mark}")
        if r.returncode != 0:
            print(f"      {first_line(r)}")
        if argv[0] == "new" and r.returncode == 0:
            author(readme, ticked=False)  # the scaffold hint: fill the body and the DoD
    return refused


def main() -> int:
    refused = 0
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)

        # Control: the same lifecycle with the two flags no page shows completes.
        ctl = scratch_deck(tmp_path / "control")
        steps = [["new", "control-card", "--gate", "none", "--summary", "control"],
                 ["status", "control-card", "active"], ["done", "control-card"]]
        for argv in steps:
            if argv[0] == "done":
                author(ctl / ".game-of-cards/deck/control-card/README.md", ticked=True)
            r = goc(ctl, argv)
            if r.returncode != 0:
                print(f"HARNESS BROKEN: control `goc {' '.join(argv)}` failed: {first_line(r)}")
                return 2
            if argv[0] == "new":
                author(ctl / ".game-of-cards/deck/control-card/README.md", ticked=False)
        print("control: goc new --gate none --summary ... -> status active -> done completes")

        print("\n1. quoted goc new examples")
        sweep = scratch_deck(tmp_path / "sweep")
        for page in SWEPT_PAGES:
            if not (REPO / page).exists():
                continue
            text = (REPO / page).read_text(encoding="utf-8")
            for lineno, line in enumerate(text.splitlines(), start=1):
                for m in QUOTED_NEW.finditer(line):
                    r = goc(sweep, ["new", m.group(1), "--no-commit"])
                    print(f"  {page}:{lineno}: goc new {m.group(1)!r} -> exit {r.returncode}"
                          f" {'ok' if r.returncode == 0 else 'REFUSED'}")
                    if r.returncode != 0:
                        refused += 1
                        print(f"      {first_line(r)}")

        print("\n2. documented lifecycles, run as written")
        for i, page in enumerate(LIFECYCLE_PAGES):
            block = lifecycle_block(page) if (REPO / page).exists() else None
            if not block:
                print(f"  {page}: no fenced block with a `goc new` line; skipped")
                continue
            refused += run_block(page, block, scratch_deck(tmp_path / f"page{i}"))

    if refused:
        print(f"\nDEFECT: {refused} documented goc command(s) refused")
        return 1
    print("\nok: every documented goc command runs as written")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
