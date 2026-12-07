---
title: citation-repair-pass-leaves-behind-line-numbers-written-without-a-file-path
summary: "Cards cite several lines of one file in one phrase, as continuations (`engine.py:N`, `:M`) or as a list (`engine.py:N, M, K`). refine-deck's citation recipe only extracts a cite with a path in front of its number, so each pass repairs the lead and leaves the path-less numbers beside it in older coordinates, and the phrase then mixes two trees with no pass reporting it. 30 of the 57 such numbers in open cards are stranded this way today, 6 of them by the 2026-12-07 pass; lists, which later passes count as records by an unwritten convention, are never repaired at all."
status: active
stage: null
contribution: medium
created: "2026-12-07T02:11:51Z"
closed_at: null
human_gate: none
advances: []
advanced_by: []
tags: [bug, documentation]
definition_of_done: |
  - [ ] TDD: `reproduce.py` exits zero — no path-less line number in an open or active card has drifted while a later commit moved the cite beside it.
  - [ ] MECHANICAL: `Skill(create-card)` Step 5 tells authors to write the path on every cite (`engine.py:N`, `engine.py:M`), never a bare `:M` continuation or a comma list of numbers.
  - [ ] MECHANICAL: refine-deck's scope rule (`SKILL.md` § Defunct file:line citations) and `reference.md` § Citation anchor check name the shape: a cite followed by path-less numbers is one group, never repaired by its lead alone — the pass rewrites every member in one commit, each mapped from the commit that last wrote that number, or declines the group and reports it. Number lists leave the records count; they are labels.
  - [ ] MECHANICAL: every path-less line number in open and active cards is rewritten as a full cite mapped to HEAD from the commit that last wrote it; a number that does not map uniquely is listed in `log.md`, not guessed.
  - [ ] MECHANICAL: `python scripts/sync_plugin_assets.py --check` and `python3 scripts/port_skills_to_openclaw.py --check` pass after the skill edits.
  - [ ] PROCESS: `uv run goc validate` and `uv run python -m unittest discover -s tests` pass.
worker: {who: "claude[bot]", where: main}
---

# Citation repair leaves behind line numbers written without a file path

## Location

- `goc/templates/skills/refine-deck/SKILL.md:150-160` — the scope rule. It
  sorts cites into labels, which a pass repairs, and records, which it leaves,
  and has no word for a number with no path in front of it.
- `goc/templates/skills/refine-deck/SKILL.md:164` — step 1, "Resolve the
  path": every per-cite step starts from the path the cite carries.
- `goc/templates/skills/refine-deck/reference.md:195` — the cite pattern of
  the shipped stale-parks script, which needs `<path>.<ext>` before the
  number.
- `goc/templates/skills/refine-deck/reference.md:470-472` — "Resolving the
  cite" accepts a bare basename, never a bare number.
- `goc/templates/skills/create-card/SKILL.md:156` — the Location bullet of
  the body template, which says nothing about writing the path every time.

## What's broken

Cards cite several lines of one file in one phrase, in two shapes:

```text
sites at `engine.py:N`, `:M`, `:K`     a continuation: `:M` borrows the lead's file
`engine.py:N, M, K`                    a list: one path, several numbers
```

The recipe finds cites with a pattern that needs a path in front of the
number — the shipped stale-parks script spells it out:

```python
CITE = re.compile(r"([A-Za-z0-9_./\-]+\.(?:py|md|ya?ml|json|ts|sh|toml|txt))[:#](\d+)")
```

So the lead is a cite and the numbers after it are not. A pass anchors the
lead, finds it drifted, and moves it; the numbers after it keep the
coordinates of whatever commit last wrote them. The scope rule names neither
shape, so no pass reports them either. Since 2026-11-09 the pass commits count
lists among the records they left alone, but the scope rule defines a record as
dated output — pasted `grep -n` lines, a `reproduce.py` transcript, a quoted
error. A list asserts where code lives now: calling it a record only means it
is never repaired. Continuations are not counted anywhere.

One line of
[auto-commit-publishes-dangling-edges-when-counterpart-endpoint-is-a-draft](../auto-commit-publishes-dangling-edges-when-counterpart-endpoint-is-a-draft/),
from `git log -p` on its README. A hand fix set both numbers on one tree, and
three weekly passes moved only the lead:

```text
2026-11-09  80268935  goc/engine.py:7429 / :7463   hand fix: both right on this tree
2026-11-16  4ca21b40  goc/engine.py:7447 / :7463   pass moves the lead; :7463 stays
2026-11-23  f592b1a4  goc/engine.py:7716 / :7463   pass moves the lead; :7463 stays
2026-12-07  efe401a9  goc/engine.py:7852 / :7463   pass moves the lead; :7463 stays
```

Lists took the same damage until the passes began skipping them. In
[deck-auto-commit-ignores-card-files-other-than-readme-and-log](../deck-auto-commit-ignores-card-files-other-than-readme-and-log/):

```text
as filed:                        goc/engine.py:5451, 5489, 5660, 5917, 5939, 5954, 6283
after seven passes to 2026-09-21: goc/engine.py:6070, 5489, 5660, 5917, 5939, 5954, 6283
```

It is unchanged since: the first number in the coordinates of 2026-09-21, the
other six in those of the day the card was filed.

## Empirical evidence

`reproduce.py` walks each open or active card's README history. For every
path-less number on a line that carries a full cite, it finds the commit that
last wrote that number, reads the lead's file there, and compares that line
with HEAD. Fenced lines count only when the lead is a `#` / `//` comment label,
the recipe's own scope rule. Run on 2026-12-07 after this pass's citation
repair, excerpted: it prints the first twelve of the thirty, and three are
kept here:

```text
path-less line numbers in open/active cards: 57 (21 `:N` continuations, 36 list members)
  undecidable (file unresolved, or anchor line under 12 chars): 5
  still at their number in HEAD:                     13
  drifted off their number in HEAD:                  39
  ...of which the lead beside them was rewritten later (STRANDED): 30

  advances-graph-readers-each-trust-one-field-and-disagree-on-half-edged-decks
    continuation `:2598` beside `goc/engine.py:2830`: number written at 250dfd98, lead rewritten at efe401a9
    line 2598 at 250dfd98: blockers = c.frontmatter.get("advanced_by") or []

  agent-manifest-guidance-block-is-built-but-silently-ignored
    list `:136` beside `goc/install.py:140`: number written at 3a188df0, lead rewritten at 9d5bd88f
    line 136 at 3a188df0: agents_body = (templates / AGENTS_GUIDANCE.template).read_text().rstrip()

  auto-commit-publishes-dangling-edges-when-counterpart-endpoint-is-a-draft
    continuation `:7463` beside `goc/engine.py:7852`: number written at 80268935, lead rewritten at efe401a9
    line 7463 at 80268935: if _git_auto_commit([resolve_card_dir(title), resolve_card_dir(advancer)], f"deck: {advanc

  [nine more examples elided]

  ... and 18 more

DEFECT PRESENT: 30 path-less line numbers drifted while a later commit moved the cite beside them.
```

By the commit that last moved the lead: 9 by the 2026-09-14 pass, 8 by
2026-09-21, 6 by 2026-12-07, 4 by 2026-11-09, and one each by 2026-08-10,
2026-08-31 and 2026-09-07. The probe is conservative: it skips
continuations whose lead sits on an earlier line (40 more bare `:N` tokens
in open cards), and a number whose line was reworded since it was written
anchors on the reword.

## Why it matters

- No single tree resolves the phrase. Against HEAD the lead is right and the
  rest are wrong; against the commit that wrote the rest, the lead is wrong.
  A uniformly stale phrase could at least be read with `git show
  <commit>:<path>`.
- It recurs on every pass and nothing sees it. The 2026-12-07 pass stranded
  six numbers. Its fixed-point re-run cannot catch them, because the extractor
  misses them in both rounds.
- The cards it damages are the ones that enumerate. The DoD of
  [failed-auto-commit-leaves-card-files-staged-in-the-shared-git-index](../failed-auto-commit-leaves-card-files-staged-in-the-shared-git-index/)
  lists the seven auto-commit call sites by number, and six of them still
  carry their 2026-08-13 coordinates. Sixteen open cards hold a stranded
  number.
- Same principle as the closed
  [citation-repair-pass-maps-range-endpoints-independently-and-corrupts-the-range](../citation-repair-pass-maps-range-endpoints-independently-and-corrupts-the-range/):
  numbers that address one thing together are one cite, and repairing part of
  one is worse than repairing none. If
  [file-line-citations-drift-again-within-days-of-every-repair-pass](../file-line-citations-drift-again-within-days-of-every-repair-pass/)
  settles on symbol-relative cites, the shorthand goes away with the numbers.
  The recipe that runs every week still needs this rule until then.

## Fix

Recommended — one cite, one path:

1. `Skill(create-card)` Step 5, the Location bullet cited above: write the
   path on every cite, `engine.py:N` then `engine.py:M`, never a bare `:M` or
   a comma list.
2. refine-deck's scope rule, cited above, and `reference.md` § Citation anchor
   check: a cite followed by path-less numbers is one group. A pass never
   rewrites the lead alone. It either maps every member, each from the commit
   that last wrote that number (the slot walk the recipe already uses, with
   every number on the line masked), and rewrites them in one commit, or
   declines the group and reports it. Number lists leave the records count.
3. One-time migration: rewrite each path-less number in open and active cards
   as a full cite, mapped to HEAD from the commit that last wrote it. The
   reproducer's walk finds that commit. List any that do not map uniquely in
   `log.md`.

The alternative keeps the shorthand: teach the extractor to carry the lead's
path onto each member and repair groups as units. That adds surface to a recipe
an agent re-derives every pass, where the recommendation keeps the per-cite
rules unchanged and removes the shape.
