"""Regression guard: the `goc` walkthroughs on the published pages run as written.

Card: published-manual-card-walkthroughs-fail-when-run-as-written.

The pages a person reads to work the deck by hand restate the CLI's contract
as examples, and nothing ran them. Two engine fixes made `goc status <t>
active` refuse a draft with no summary and `goc done` refuse any gate but
`none`. Neither swept the new → claim → close blocks in CONTRIBUTING.md,
goc.md and site/llms.txt, so each block stalled at two of its three steps.
And a README redesign had moved an invalid `goc new "card title"` example
into ABOUT.md, off the hand-kept file list of the guard written to keep it
out.

So this test reads the commands off the pages and runs them in a scratch deck:

- every inline `goc new <title> ...` example, on its own;
- every code block that files a card, as a walkthrough: each `goc` line in
  page order, a `<title>` placeholder bound to the card the block filed. In
  between, the reader does only what the pages and the scaffold hint ask:
  fill the body and the DoD after `goc new`, tick every box before `goc done`.

Each scratch deck starts empty, so an example that needs an existing card
must show the step that files it.

Nothing here restates a page. The page set is globbed (root-level markdown,
which GitHub renders, plus the site/ sources), and the commands are parsed
from it, so a page that is added, renamed or rewritten is swept as it stands.
A fixture of the pre-fix pages pins that the harness still reports the seven
refusals the card found.
"""
from __future__ import annotations

import argparse
import functools
import html
import itertools
import os
import re
import shlex
import subprocess
import sys
import tempfile
import unittest
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from goc import engine  # noqa: E402

LAUNCHER = ROOT / "goc" / "_launch.py"
SITE_SUFFIXES = {".html", ".md", ".txt"}

_FENCE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
_SPAN = re.compile(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)", re.S)
_PRE = re.compile(r"<pre\b[^>]*>(.*?)</pre>", re.S | re.I)
_CODE = re.compile(r"<code\b[^>]*>(.*?)</code>", re.S | re.I)
_TAG = re.compile(r"<[^>]+>")
_PLACEHOLDER = re.compile(r"^<[^<>]+>$")
_OPEN_BOX = re.compile(r"^(\s*- )\[ \]", re.M)
_TRAILING_COMMENT = re.compile(r"\s+#\s.*$")

Block = list[tuple[int, str]]
Span = tuple[int, str]


def published_pages() -> dict[str, str]:
    """Every page a reader is sent to, by repo-relative path.

    Root-level markdown is what GitHub renders; CONTRIBUTING.md is its
    contributor on-ramp. README.md, goc.md and ABOUT.md are also what the Pages
    workflow serves, beside the site/ sources. The set is globbed, not listed:
    the guard this one replaces kept a file list, and lost ABOUT.md the day a
    redesign moved the example there.
    """
    paths = sorted(ROOT.glob("*.md"))
    paths += sorted(
        p for p in (ROOT / "site").rglob("*") if p.is_file() and p.suffix in SITE_SUFFIXES
    )
    return {p.relative_to(ROOT).as_posix(): p.read_text(encoding="utf-8") for p in paths}


def markdown_snippets(text: str) -> tuple[list[Block], list[Span]]:
    """The fenced code blocks and the inline code spans of a markdown page.

    Spans are matched within one paragraph at a time, as markdown does, so a
    span that wraps a line is read whole and a stray backtick cannot pair with
    one in the next paragraph.
    """
    blocks: list[Block] = []
    paragraphs: list[Block] = [[]]
    fence: str | None = None
    for lineno, line in enumerate(text.splitlines(), start=1):
        m = _FENCE.match(line)
        if fence is not None:
            closes = (
                m is not None
                and m.group(1)[0] == fence[0]
                and len(m.group(1)) >= len(fence)
                and not m.group(2).strip()
            )
            if closes:
                fence = None
            else:
                blocks[-1].append((lineno, line))
        elif m is not None:
            fence = m.group(1)
            blocks.append([])
            paragraphs.append([])
        elif line.strip():
            paragraphs[-1].append((lineno, line))
        else:
            paragraphs.append([])
    spans: list[Span] = []
    for para in filter(None, paragraphs):
        joined = "\n".join(line for _, line in para)
        for m in _SPAN.finditer(joined):
            spans.append((para[0][0] + joined.count("\n", 0, m.start()), " ".join(m.group(2).split())))
    return blocks, spans


def html_snippets(text: str) -> tuple[list[Block], list[Span]]:
    """The `<pre>` blocks and the `<code>` spans outside them of an HTML page."""

    def lineno(pos: int) -> int:
        return text.count("\n", 0, pos) + 1

    def plain(fragment: str) -> str:
        return html.unescape(_TAG.sub("", fragment))

    blocks: list[Block] = []
    pre_ranges: list[tuple[int, int]] = []
    for m in _PRE.finditer(text):
        pre_ranges.append(m.span())
        first = lineno(m.start(1))
        blocks.append([(first + i, line) for i, line in enumerate(plain(m.group(1)).split("\n"))])
    spans = [
        (lineno(m.start()), " ".join(plain(m.group(1)).split()))
        for m in _CODE.finditer(text)
        if not any(start <= m.start() < end for start, end in pre_ranges)
    ]
    return blocks, spans


def snippets(page: str, text: str) -> tuple[list[Block], list[Span]]:
    return html_snippets(text) if page.endswith(".html") else markdown_snippets(text)


def goc_argv(line: str) -> list[str] | None:
    """The words after `goc` when `line` is a goc command as a page writes it."""
    try:
        words = shlex.split(line, comments=True)
    except ValueError:  # an unbalanced quote: prose, not a command
        return None
    if words[:1] == ["$"]:
        words = words[1:]
    if words[:2] == ["uv", "run"]:
        words = words[2:]
    if not words or words[0] != "goc":
        return None
    return words[1:]


@functools.lru_cache(maxsize=None)
def _new_options_taking_a_value() -> frozenset[str]:
    """The options of `goc new` that consume the next word, read off the engine's parser."""
    for action in engine._build_parser()._actions:
        if isinstance(action, argparse._SubParsersAction):
            new = action.choices["new"]
            return frozenset(s for a in new._actions if a.nargs != 0 for s in a.option_strings)
    raise AssertionError("the engine parser registers no subcommands")


def new_title_index(argv: list[str]) -> int | None:
    """Where the card title sits in a `goc new` argv.

    None for any other verb, and for a mention of the verb that names no card
    (`goc new --commit`): that is a reference, not an example.
    """
    if not argv or argv[0] != "new":
        return None
    i = 1
    while i < len(argv):
        word = argv[i]
        if word == "--":
            return i + 1 if i + 1 < len(argv) else None
        if word.startswith("-"):
            i += 2 if word in _new_options_taking_a_value() else 1
            continue
        return i
    return None


def _goc_env() -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GOC_", "CLAUDE"))}
    env["PYTHONPATH"] = str(ROOT)
    return env


def run_goc(cwd: Path, argv: list[str]) -> subprocess.CompletedProcess[str]:
    """Run the checked-out engine through its launcher file, not `-m`, so
    nothing in the scratch dir can stand in for it."""
    env = _goc_env()
    # The verbs auto-commit; keep git from finding a repository above the scratch dir.
    env["GIT_CEILING_DIRECTORIES"] = str(cwd.parent)
    return subprocess.run(
        [sys.executable, str(LAUNCHER), *argv],
        cwd=cwd, env=env, text=True, capture_output=True, check=False, timeout=120,
    )


def scratch_deck(root: Path) -> Path:
    (root / ".game-of-cards" / "deck").mkdir(parents=True)
    return root


def readme(deck_root: Path, title: str) -> Path:
    return deck_root / ".game-of-cards" / "deck" / title / "README.md"


def fill_scaffold(path: Path) -> None:
    """What the `goc new` hint asks for: write the body and the Definition of Done."""
    text = path.read_text(encoding="utf-8")
    text = text.replace(engine.SCAFFOLD_DOD_PLACEHOLDER, "- [ ] MECHANICAL: the example change is made")
    text = text.replace(engine.SCAFFOLD_BODY_PLACEHOLDER, "Why the example card exists.")
    path.write_text(text, encoding="utf-8")


def tick_every_box(path: Path) -> None:
    """What the pages ask for before `goc done`: every DoD box ticked."""
    path.write_text(_OPEN_BOX.sub(r"\1[x]", path.read_text(encoding="utf-8")), encoding="utf-8")


def _first_line(result: subprocess.CompletedProcess[str]) -> str:
    lines = (result.stderr.strip() or result.stdout.strip()).splitlines()
    return lines[0] if lines else ""


@dataclass(frozen=True)
class Refusal:
    page: str
    lineno: int
    written: str  # the command as the page writes it, less a trailing shell comment
    exit_code: int
    error: str

    def __str__(self) -> str:
        return f"{self.page}:{self.lineno}: `{self.written}` -> exit {self.exit_code}: {self.error}"


@dataclass
class Report:
    refusals: list[Refusal] = field(default_factory=list)
    commands_run: int = 0
    walkthroughs: int = 0


def _bind_new_title(argv: list[str], i: int, deck_root: Path) -> tuple[list[str], str]:
    """Give a placeholder title a real slug, one not yet filed in this deck."""
    slug = argv[i]
    if _PLACEHOLDER.match(slug):
        slug, n = "example-card", 1
        while readme(deck_root, slug).parent.exists():
            n += 1
            slug = f"example-card-{n}"
    return [*argv[:i], slug, *argv[i + 1:]], slug


def run_walkthrough(page: str, block: Block, deck_root: Path, report: Report) -> None:
    """Run every goc line of one code block, in order, as a reader would."""
    bound: dict[str, str] = {}  # a title as written -> the slug it filed in the scratch deck
    current: str | None = None
    for lineno, line in block:
        argv = goc_argv(line)
        if argv is None:
            continue
        i = new_title_index(argv)
        if i is not None:
            written_title = argv[i]
            argv, current = _bind_new_title(argv, i, deck_root)
            bound[written_title] = bound["<title>"] = current
        else:
            argv = [bound.get(word, word) for word in argv]
            if current and len(argv) > 1 and _PLACEHOLDER.match(argv[1]):
                argv[1] = current
        if argv and argv[0] == "done" and len(argv) > 1 and readme(deck_root, argv[1]).exists():
            tick_every_box(readme(deck_root, argv[1]))
        result = run_goc(deck_root, argv)
        report.commands_run += 1
        if result.returncode != 0:
            written = _TRAILING_COMMENT.sub("", line.strip())
            report.refusals.append(Refusal(page, lineno, written, result.returncode, _first_line(result)))
        elif i is not None:
            fill_scaffold(readme(deck_root, current))


def check_pages(pages: dict[str, str]) -> Report:
    """Run every `goc new` example and every card-filing code block on `pages`."""
    report = Report()
    with tempfile.TemporaryDirectory() as tmp:
        scratch = (Path(tmp) / f"deck-{n}" for n in itertools.count())
        for page, text in pages.items():
            blocks, spans = snippets(page, text)
            for lineno, span in spans:
                argv = goc_argv(span)
                i = new_title_index(argv) if argv else None
                if i is None:
                    continue
                deck_root = scratch_deck(next(scratch))
                argv, _ = _bind_new_title(argv, i, deck_root)
                result = run_goc(deck_root, argv)
                report.commands_run += 1
                if result.returncode != 0:
                    report.refusals.append(Refusal(page, lineno, span, result.returncode, _first_line(result)))
            for block in blocks:
                files_a_card = any(
                    (argv := goc_argv(line)) is not None and new_title_index(argv) is not None
                    for _, line in block
                )
                if files_a_card:
                    report.walkthroughs += 1
                    run_walkthrough(page, block, scratch_deck(next(scratch)), report)
    return report


# The four pages as they stood when the card was filed (3edc7e7e), each
# section that holds a `goc new` example verbatim.
_PRE_FIX_PAGES = {
    "ABOUT.md": '''## Contributing

When working from a checkout of this repo, use the repo-local form so you run the checked-out code instead of any globally installed `goc`:

```bash
uv run goc install --agents codex
```

This repo uses Game of Cards to track its own work. The `deck/` directory is the backlog; each card is a directory under that with a frontmatter-validated `README.md` and an append-only `log.md`. If you want to contribute to existing work, pick an open card and update that card as part of your change. If you want to propose new work, run `uv run goc new "card title"` to scaffold the card directory.

We are open to contributions of all sizes, from fixing typos to implementing new features. If you're not sure where to start, ask your LLM to check the open cards in `deck/` and see if anything catches your eye. If you want to propose a new feature or improvement, feel free to file an issue or PR; we will convert issues into cards quickly.
''',
    "CONTRIBUTING.md": '''## Working with the deck (Game of Cards)

Persistent work — bug fixes, features, refactors, docs — flows
through the deck under `.game-of-cards/deck/`. Each task is a
directory with frontmatter, a body, and a Definition of Done. The
agent (or you) files a card, claims it, implements, and closes it.

```bash
uv run goc                            # show open queue
uv run goc --board                    # kanban view
uv run goc new "my-card-title"        # file a new card
uv run goc status my-card-title active  # claim it
uv run goc done my-card-title         # close (after DoD ticks)
```

More on the workflow lives in [`AGENTS.md`](AGENTS.md); the verb-level
CLI reference is in [`goc.md`](goc.md).
''',
    "goc.md": '''## First cards

Once `goc install` has scaffolded the substrate, the deck is empty. Two ways to seed it:

- **Ask your coding agent.** Say "audit the deck" (or "find issues to file as cards"). This triggers the `audit-deck` skill, which audits the repo for previously-undocumented defects, doc drift, missing tests, or architectural smells, and files each finding as a card via `goc new`. Re-invoke until the queue is the size you want.
- **By hand.** `goc new rename-the-export-button` scaffolds a single card with valid frontmatter and a placeholder Definition of Done that `goc done` will refuse to close until you fill it in. You may run it from any nested directory: GoC walks upward to the nearest existing `.game-of-cards/` root. If none exists, it refuses and points back to `goc install` instead of creating a stray deck. Every other verb treats that same root as the project root, so from a subdirectory `goc attest` runs the closure checks at the root, `goc validate` checks the whole install, `goc upgrade` upgrades the enclosing install, and `goc install` refuses as already installed. Under shared-deck worktree mode the project root is the linked worktree's own checkout, while the deck stays in the primary tree.

## Daily commands

```bash
goc
goc --board
goc -v --status all
goc new rename-the-button-to-export
goc status rename-the-button-to-export active
goc wait rename-the-button-to-export --reason external
goc done rename-the-button-to-export
goc validate
```

Common verbs:

| Command | Purpose |
|---|---|
| `goc` | Show the open queue, sorted by leverage. |
| `goc --board` | Show a kanban board by status. |
| `goc new <title>` | Create a card under the nearest ancestor's `.game-of-cards/deck/<title>/`; requires a prior `goc install`. |
| `goc status <title> <state>` | Move a card through `open`, `active`, `disproved`, or `superseded`. The enum still accepts the deprecated `blocked`; use `goc wait` instead. |
| `goc wait <title> --reason <r>` | Set the impediment overlay — the card stays `open` and visible, and is withheld only from `--ready`. `--clear` removes it. |
| `goc decide <title> --decision X --because Y` | Record a human decision and lower the card gate. |
| `goc done <title>` | Close a card after every Definition-of-Done checkbox is ticked. |
| `goc validate` | Validate card frontmatter and schema constraints. |
| `goc install` | Install the methodology into the current repo. |
| `goc upgrade` | Re-sync generated templates in an existing install. |
| `goc migrate` | Merge legacy `deck/` into `.game-of-cards/deck/` and remove the stale tree. |
''',
    "site/llms.txt": '''## Daily commands

```bash
goc                        # open queue sorted by leverage
goc --board                # kanban board by status
goc new rename-the-button  # scaffold a new card
goc status <title> active  # claim a card
goc done <title>           # close after all DoD boxes are ticked
goc validate               # check frontmatter
```
''',
}

# What the card found, and why each command was refused.
_PRE_FIX_REFUSALS = [
    ("ABOUT.md", 'uv run goc new "card title"', "does not match"),
    ("CONTRIBUTING.md", "uv run goc status my-card-title active", "summary"),
    ("CONTRIBUTING.md", "uv run goc done my-card-title", "human_gate"),
    ("goc.md", "goc status rename-the-button-to-export active", "summary"),
    ("goc.md", "goc done rename-the-button-to-export", "human_gate"),
    ("site/llms.txt", "goc status <title> active", "summary"),
    ("site/llms.txt", "goc done <title>", "human_gate"),
]


class PublishedWalkthroughsRunAsWrittenTest(unittest.TestCase):
    def test_every_documented_goc_new_example_and_walkthrough_runs(self) -> None:
        report = check_pages(published_pages())
        self.assertEqual(
            [],
            [str(r) for r in report.refusals],
            msg=(
                f"ran {report.commands_run} goc command(s) from the published pages "
                f"({report.walkthroughs} walkthrough block(s)) in a scratch deck, and the CLI "
                "refused the ones listed. Fix the page: show the flag or the step the "
                "refusal names. If an engine change made the refusal, the page now teaches "
                "a sequence that fails. Each example runs in an empty deck, so one that "
                "needs an existing card must show the step that files it."
            ),
        )

    def test_fed_the_pre_fix_pages_it_reports_all_seven_refusals(self) -> None:
        report = check_pages(_PRE_FIX_PAGES)
        found = [(r.page, r.written) for r in report.refusals]
        self.assertEqual(
            [(page, written) for page, written, _why in _PRE_FIX_REFUSALS],
            found,
            msg=(
                "fed the pre-fix pages verbatim, the harness no longer reports the seven "
                "refusals the card found. A guard that stays quiet on the wording it was "
                "written for pins nothing; re-derive the extraction rather than editing "
                "this fixture.\n" + "\n".join(str(r) for r in report.refusals)
            ),
        )
        for refusal, (_page, _written, why) in zip(report.refusals, _PRE_FIX_REFUSALS):
            self.assertIn(why, refusal.error, msg=str(refusal))


class GocNewSummaryHintTest(unittest.TestCase):
    """Between filing and claiming, the `goc new` hint is all a reader is told.
    Filed without `--summary`, the scaffold has no `summary:` key and every verb
    that releases the draft refuses it, so the hint has to say so."""

    def test_hint_names_the_summary_line_the_verbs_it_names_refuse_without(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            deck_root = scratch_deck(Path(tmp) / "deck")
            result = run_goc(deck_root, ["new", "hint-card", "--gate", "none"])
            self.assertEqual(0, result.returncode, msg=result.stderr)
            hint = result.stdout.strip().splitlines()[-1]
            self.assertIn("`summary:`", hint)
            named = [argv for _, span in markdown_snippets(hint)[1] if (argv := goc_argv(span))]
            self.assertIn(["status", "hint-card", "active"], named, msg=hint)
            self.assertIn("publish", [argv[0] for argv in named], msg=hint)

            # Do everything else the card needs, so only the summary is missing.
            path = readme(deck_root, "hint-card")
            fill_scaffold(path)
            tick_every_box(path)
            for argv in named:
                argv = argv if len(argv) > 1 else [*argv, "hint-card"]
                refused = run_goc(deck_root, argv)
                self.assertNotEqual(0, refused.returncode, msg=f"goc {' '.join(argv)} released the draft")
                self.assertIn("summary", refused.stderr, msg=f"goc {' '.join(argv)}: {refused.stderr}")

            # And doing what the hint says is enough for the claim.
            text = path.read_text(encoding="utf-8")
            path.write_text(
                text.replace("title: hint-card\n", 'title: hint-card\nsummary: "Why the card exists."\n', 1),
                encoding="utf-8",
            )
            claimed = run_goc(deck_root, ["status", "hint-card", "active"])
            self.assertEqual(0, claimed.returncode, msg=claimed.stderr)

    def test_hint_asks_for_no_summary_when_one_was_given(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            deck_root = scratch_deck(Path(tmp) / "deck")
            result = run_goc(deck_root, ["new", "hint-card", "--summary", "Why the card exists."])
            self.assertEqual(0, result.returncode, msg=result.stderr)
            self.assertNotIn("summary", result.stdout.strip().splitlines()[-1])


if __name__ == "__main__":
    unittest.main()
