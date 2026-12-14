---
title: citation-repair-pass-moves-a-cite-into-another-function-when-its-line-survives-only-there
summary: "Refine-deck's citation recipe takes a unique exact match as it stands, so when the cited copy of a repeated line is rewritten in its own function while an identical copy survives in a sibling, the pass moves the cite into the sibling past every guard. One live instance: the sister call site cited by append-marker-block-duplicates-content-when-file-has-two-complete-marker-blocks would land on the very call site the card contrasts it with, held back only because its range's other endpoint is gone. A line the anchor tree held twice was identified by its definition from the start, so the enclosing-definition rule should run on it even when HEAD holds one copy."
status: active
stage: null
contribution: low
created: "2026-12-14T04:56:00Z"
closed_at: null
human_gate: none
advances: []
advanced_by: []
tags: [bug, documentation]
definition_of_done: |
  - [ ] TDD: `reproduce.py` exits zero — `SKILL.md` step 4 counts copies at the anchor commit as well as in HEAD, and the replay declines the fixture cite instead of moving it into `append_block`.
  - [ ] TDD: `tests/test_refine_deck_citation_anchor.py` gains a replay where the cited copy is rewritten and a sibling's copy survives, which the documented recipe declines, and a scope test where a line unique at the anchor commit still relocates into a renamed function; the first fails against the 2026-12-14 wording.
  - [ ] MECHANICAL: `reference.md` § Citation anchor check states the anchor-tree trigger, its reason, the live instance and its cost, and the `ambiguous match` row counts copies at the anchor commit as well as in HEAD.
  - [ ] MECHANICAL: `python scripts/sync_plugin_assets.py --check` and `python3 scripts/port_skills_to_openclaw.py --check` pass after the skill edits, and `tests/test_skill_body_size.py` stays green (trim or raise the refine-deck cap, recorded in its comment block).
  - [ ] PROCESS: `uv run goc validate` and `uv run python -m unittest discover -s tests` pass.
worker: {who: "claude[bot]", where: main}
---

# Citation repair moves a cite into another function when its line survives only there

## Location

- `goc/templates/skills/refine-deck/SKILL.md` § Defunct file:line citations,
  step 4 — the unique-match relocation, and the enclosing-definition
  tie-break, whose trigger counts copies in HEAD only.
- `goc/templates/skills/refine-deck/reference.md` § Citation anchor check —
  the paragraph opening "The rule chooses among exact matches and relaxes
  nothing else", which states this gap as a limit.

## What's broken

Step 4 identifies a cited line by its text and takes a unique match in HEAD
as it stands. Since 2026-12-14 it reads the enclosing definition, but only to
choose among two or more hits in HEAD:

> Two or more exact matches in a `.py` file: a statement is its text plus the
> definition it sits in, so keep the hits whose enclosing `def`/`class` chain
> (`Cls.method`, read with `ast`) equals the anchor line's at the anchor
> commit.

The trigger counts copies in HEAD only. A line that sat in two functions at
the anchor commit was identified by its definition from the start: its text
never said which copy the card meant. When the cited function rewrites its
own copy and a sibling's copy survives, HEAD holds one copy, the tie-break
never runs, and step 4 moves the cite into the sibling. Every guard passes on
the move: the anchor is substantial, the match is unique, and the closing
re-run sees a first-round proposal like any other.

The reference names the gap as a limit, not a rule:

> Nor is the definition a veto on a UNIQUE match, which relocates without its
> chain being read.

## Empirical evidence

`uv run python .game-of-cards/deck/citation-repair-pass-moves-a-cite-into-another-function-when-its-line-survives-only-there/reproduce.py`
on the filing commit (exit 1):

```text
SKILL.md step 4 does not count copies at the anchor commit before taking a unique match.

At the anchor commit the guard sits twice: src.py:8 in `append_block`, src.py:16 in `write_source`.
Card cites `src.py:16`, the guard inside `write_source`.
HEAD holds that line once, at src.py:10 inside `append_block`,
because `write_source` rewrote its own copy.
  documented step 4: relocate (unique match) -> src.py:10 inside `append_block`
  the card means:    `write_source`, whose guard is gone

Live instance: append-marker-block-duplicates-content-when-file-has-two-complete-marker-blocks
  `goc/install.py:1091-1092` written at 474df414, the sister call site
  inside `_write_skills_source`. The anchor tree holds its first line at 935 (`_append_marker_block`), 1091 (`_write_skills_source`):
    1091: 'if pattern.search(text):'
        documented step 4: relocate (unique match) -> goc/install.py:1613 inside `_append_marker_block`
    1092: 'new_text = pattern.sub(lambda _: replacement, text, count=1)'
        documented step 4: decline: anchor text absent
  The range declines only because its end endpoint's text is gone; the start
  endpoint alone would move into the call site the card contrasts it with.

DEFECT: the documented recipe moves a cite into another function when the line
it cited survives only there, and every guard in the recipe passes on the move.
```

An `ast` replay over the open and active cards on 2026-12-14 found one unique
exact match whose enclosing chain differs from its anchor line's, and it is
this live instance.

## Why it matters

- The cite lands on the call site its card contrasts it with.
  [append-marker-block-duplicates-content-when-file-has-two-complete-marker-blocks](../append-marker-block-duplicates-content-when-file-has-two-complete-marker-blocks/)
  says the sister call site in `_write_skills_source` passes `count=1` and
  `_append_marker_block` does not. Moved, the sister cite names
  `_append_marker_block`'s guard, the call site that lacks the argument.
- The range declines today only because its other endpoint's text is gone. A
  single-line cite of the same line, or a range whose other endpoint
  survived, would be rewritten, and no later pass could notice: from then on
  the pass's own commit is the anchor, and anchor and HEAD agree.
- Every other limit of the 2026-12-14 tie-break declines. This is the one
  shape the recipe writes.
- The card is decision-gated, so its cites are read by whoever makes the
  decision.

## Fix

Recommended — count copies at the anchor commit too:

1. `SKILL.md` step 4: run the enclosing-definition tie-break when the anchor
   text matches two or more lines in HEAD, or when the anchor tree held it two
   or more times. A lone HEAD copy outside the anchor line's definition then
   leaves no hit and declines. A line unique at the anchor commit keeps
   today's behavior, so a renamed function or an extracted helper still
   carries its cites.
2. `reference.md` § Citation anchor check: replace the "Nor is the definition
   a veto" sentence with the trigger, its reason (a line the anchor tree held
   twice never had an identity apart from its definition), the live instance,
   and its cost (a renamed definition whose sibling copy also went away now
   declines rather than relocates). The `ambiguous match` row counts copies
   at the anchor commit as well as in HEAD.
3. Tests: a replay where the cited copy is rewritten and a sibling's copy
   survives, and a scope test where a line unique at the anchor commit
   relocates into a renamed function as before.

The rule only turns a relocation into a decline, so when it is wrong the
result is a reported decline, never a wrong rewrite.

Alternative: refuse every unique match whose chain differs from the anchor
line's. That also declines a statement moved into an extracted helper or a
renamed function, where the surviving copy is the cited statement, and the
anchor tree can tell the two cases apart.
