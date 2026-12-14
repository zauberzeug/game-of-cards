---
title: citation-repair-pass-declines-repeated-lines-that-their-enclosing-function-tells-apart
summary: "When a cite's anchor line occurs more than once in the file at HEAD, refine-deck's citation recipe declines it as an ambiguous match, though the anchor tree and HEAD both say which function the line sits in. On 2026-12-14 the 71 such declines sat in 50 cards, every one decision-gated, a median 144 days after their numbers were last written; matching the enclosing function as well as the line places 49 of them, 48 in the function their card's prose names. Nothing else repairs them: the stale-parks scan flags only anchors gone from the file, and an ambiguous anchor is still there."
status: done
stage: null
contribution: medium
created: "2026-12-14T02:08:57Z"
closed_at: "2026-12-14T04:54:09Z"
human_gate: none
advances: []
advanced_by: []
tags: [bug, documentation]
definition_of_done: |
  - [x] TDD: `reproduce.py` exits zero — `SKILL.md` step 4 words the enclosing-function rule, and the replay places the fixture cite on the copy inside `card_is_ready`, not the nearest copy or the one a line diff picks.
  - [x] MECHANICAL: `reference.md` § Citation anchor check states the rule and its identity claim (a statement is its text plus the definition it sits in), its limits (exact text still required; Python definitions only; two copies inside one definition, or none inside any, still decline), the two rejected tie-breaks with the live instance, and a narrowed `ambiguous match` decline row.
  - [x] TDD: `tests/test_refine_deck_citation_anchor.py` gains a contract test that classifies the shipped step 4 as carrying the rule and a replay test on a three-copy fixture, both failing against today's wording.
  - [x] MECHANICAL: `python scripts/sync_plugin_assets.py --check` and `python3 scripts/port_skills_to_openclaw.py --check` pass after the skill edits, and `tests/test_skill_body_size.py` stays green (trim or raise the refine-deck cap, recorded in its comment block).
  - [x] PROCESS: `uv run goc validate` and `uv run python -m unittest discover -s tests` pass.
worker: {who: "claude[bot]", where: main}
---

# Citation repair declines a repeated line that its enclosing function tells apart

## Location

- `goc/templates/skills/refine-deck/SKILL.md:198-200` — step 4: relocate
  "**only** on a UNIQUE match"; the one retry it allows, a unique
  `def <name>(` / `class <name>(`, covers definition lines only.
- `goc/templates/skills/refine-deck/reference.md:676-681` — § Citation anchor
  check, "Deciding": rewrite the number only when the match is UNIQUE.
- `goc/templates/skills/refine-deck/reference.md:728` — "The relaxation stops
  at the definition line."
- `goc/templates/skills/refine-deck/reference.md:744` — the `ambiguous match`
  decline row.
- `goc/templates/skills/refine-deck/reference.md:277` — the stale-parks scan's
  test, `anchor not in now.read_text(...)`. An anchor still present anywhere
  in the file is not a candidate, so that scan never reaches these cites
  either.

## What's broken

The recipe identifies a cited line by its text. When that text occurs more
than once in the file at HEAD, step 4 refuses to choose:

> Then relocate the anchor text in HEAD and rewrite the number **only** on a
> UNIQUE match — step 3 already refused the lines that match everywhere.
> Never guess.

The decline row gives the reason as "the card's surrounding text
disambiguates, the matcher cannot". But a statement that repeats in a file
usually repeats in different functions: a guard shared by two sibling
predicates, the `now = _utc_now_iso()` stamp in every verb that writes a
timestamp, the `write_text(emit_frontmatter(fm, body=body))` round trip in
each command that rewrites a card. The anchor tree says which function the
cited copy sat in. HEAD says which function each copy sits in now. Both are
names read off the code, not a guess. Step 4 already trusts that kind of
identity for a definition line ("a definition is identified by its NAME")
and stops there, so the copies stay undecidable.

The decline then has nowhere to go. The pass reports it in its commit
message, the card keeps the old number, and the next pass anchors on the same
commit, finds the same copies and declines again. The stale-parks scan cannot
see the cite either: it flags only an as-filed anchor whose text has gone
from the file, and an ambiguous anchor is still in the file by definition.

## Empirical evidence

Measured by the 2026-12-14 refine-deck pass over the 194 open and active
cards, after its own repairs were committed:

```text
ambiguous-match declines:              71 cites in 50 cards (44 ranges, 27 single lines)
  gate of those 50 cards:              decision, all 50
  days since each number was written:  median 144, max 201; 56 of 71 at 90 or more
placed by the enclosing-function rule: 49 cites in 35 cards (27 ranges, 22 single lines)
  agree with a git diff --histogram line mapping:   48 of 49
  land in the function the card's prose names:      48 of 49
still ambiguous (copies inside one function, or at module level): 19
not Python:                                                       3
```

The one disagreement with the line diff is the live instance below, where the
diff is wrong. The one placement outside the named function is a number that
was miscounted when its card was filed: the prose of
emit-frontmatter-silently-strips-unknown-worker-sub-keys says `goc move`, but
the line its number pointed at that day sat in `_cmd_new`. Every anchor rule
follows the number rather than the prose, so only a reader catches that
shape.

`uv run python .game-of-cards/deck/citation-repair-pass-declines-repeated-lines-that-their-enclosing-function-tells-apart/reproduce.py`
on the filing commit (exit 1):

```text
SKILL.md step 4 does not word an enclosing-function rule.

Card cites `src.py:10` as `card_is_ready`; the anchor line is 'if waiting_impedes(card):'.
After the second commit HEAD holds that line 3 times:
  src.py:37  inside `card_is_listed`
  src.py:50  inside `card_is_ready`
  src.py:63  inside `card_is_workable_for_scheduler`

  documented step 4: decline: ambiguous match (3 hits)
  enclosing rule:    relocate (enclosing `card_is_ready`) -> src.py:50
  nearest copy:      src.py:37 inside `card_is_listed`
  git diff mapping:  src.py:63 inside `card_is_workable_for_scheduler`
  the card means:    src.py:50

Live instance: board-marks-pullable-and-impeded-cards-with-the-same-hourglass-glyph
  `goc/engine.py:1694` written at 637f40be, where the line is 'if waiting_impedes(card):'
  inside `card_is_ready`; HEAD holds it 2 time(s):
    goc/engine.py:3354 inside `card_is_ready`
    goc/engine.py:3381 inside `card_is_workable_for_scheduler`
  documented step 4: decline: ambiguous match (2 hits)
  enclosing rule:    relocate (enclosing `card_is_ready`) -> goc/engine.py:3354
  git diff mapping:  goc/engine.py:3381 inside `card_is_workable_for_scheduler`

DEFECT: the documented recipe declines a cite whose enclosing function names
exactly one copy of its anchor line; the cite stays on the wrong line and only
the pass's commit message says so.
```

## Why it matters

- The residue sits where a human reads the cite. All 50 cards are
  decision-gated: gated cards stay open long enough for their numbers to
  drift, and they are the cards someone reads to make a decision.
- Nobody reads the commit message where the decline is reported. The live
  instance,
  [board-marks-pullable-and-impeded-cards-with-the-same-hourglass-glyph](../board-marks-pullable-and-impeded-cards-with-the-same-hourglass-glyph/),
  still cites the `card_is_ready` guard at the number written on 2026-05-27.
  No pass has rewritten it since, and it now points 1,660 lines above the
  guard it names.
- Neither cheaper tie-break is safe. The copy nearest the old number is the
  wrong one in the fixture, and a line diff carries the live instance's
  `card_is_ready` guard into `card_is_workable_for_scheduler`, a sibling added
  later with the same tail.
- The umbrella
  [file-line-citations-drift-again-within-days-of-every-repair-pass](../file-line-citations-drift-again-within-days-of-every-repair-pass/)
  may retire line numbers or make their rot visible, which would make this
  rule moot. Until then the recipe runs every week, the reasoning
  [citation-repair-pass-leaves-behind-line-numbers-written-without-a-file-path](../citation-repair-pass-leaves-behind-line-numbers-written-without-a-file-path/)
  was filed on. The definition-name retry this extends came from
  [citation-repair-pass-declines-a-moved-function-whose-definition-line-gained-a-parameter](../citation-repair-pass-declines-a-moved-function-whose-definition-line-gained-a-parameter/).

## Fix

Applied 2026-12-14: an ambiguous match is broken by the enclosing definition.

1. `SKILL.md` step 4: when the anchor text matches two or more lines of a
   `.py` file in HEAD, keep the hits whose enclosing `def`/`class` chain
   (`Cls.method`, read with `ast`) equals the anchor line's at the anchor
   commit. Exactly one left relocates there; none, several, or no enclosing
   definition declines as before. The rule only chooses among exact matches,
   and both relocation rules feed the endpoint mapper only, so a range still
   goes through step 1's pair check.
2. `reference.md` § Citation anchor check: a section beside "A definition is
   identified by its name" states the identity claim, the three shapes that
   still decline, the `ast` reader, the limits (exact text only, Python only,
   the name rule's two-definitions decline stands, no veto on a unique
   match), the measurement above, and the two rejected tie-breaks with the
   live instance. The Deciding paragraph names the tie-break, the boundary
   sentence reads "stops at the enclosing definition", and the
   `ambiguous match` row names what still declines.
3. Python definitions only, like the name retry. TypeScript and shell forms
   stay out until a measurement asks for them.

The chain is read with `ast` rather than from indentation because a scan
that takes any less-indented line as a block opener is fooled by multi-line
strings at column 0: replayed over the same declines, it lost 8 placements,
while a scan that takes only `def`/`class` lines named the same chain as
`ast` for every Python anchor.

Guarded by `DocumentedEnclosingRuleTest` and `RepeatedLineRelocateTest` in
`tests/test_refine_deck_citation_anchor.py`. The refine-deck size cap rose
from 16,900 to 17,200 bytes, its fifteenth raise, recorded in
`tests/test_skill_body_size.py`. This card changed the recipe, not the cards:
the 49 placeable cites, the live instance among them, are repaired by the
next refine-deck pass, which runs the amended recipe with its neighbour
window and slot comparison.
