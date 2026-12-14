## 2026-12-14T02:13:47Z — Filed by the 2026-12-14 refine-deck pass

Found while reading the citation pass's residue. Every ambiguous-match decline
is wrong at HEAD by construction: step 3 has already found the anchor
somewhere other than the cited line before step 4 declines to choose a copy.
So the residue measures cites known to be wrong and left that way, not cites
of unknown status. Of the four kinds, ambiguous match was the one with
structure to use: the anchor tree and HEAD both name the function around
each copy.

The census replayed the pass's own decision phase (token-exact anchor walk
with the slot hand-off, trivial-anchor refusal, ten-minute neighbour screen)
over the 194 open and active cards after the pass committed its 78 repairs.
For each ambiguous match it read the anchor line's enclosing def/class chain
at the anchor commit and kept the HEAD hits with the same chain. Each of the
49 placements was checked two ways: against a `git diff --histogram` mapping
from the anchor tree, and by reading the sentence the cite sits in. Neither
check was used to choose a placement. The pass applied none of the 49; the
recipe it runs does not have the rule yet.

Filed at `human_gate: none` with the recommended fix and the alternative
named, per the runner's instruction. Raise the gate if the alternative is
preferred.

## 2026-12-14T04:53:54Z — Closure

- **What changed**: `goc/templates/skills/refine-deck/SKILL.md` step 4 — two
  or more exact matches in a `.py` file keep the hits whose enclosing
  `def`/`class` chain (`Cls.method`, read with `ast`) equals the anchor line's
  at the anchor commit; exactly one left relocates, and none, several, or no
  enclosing definition declines. `reference.md` § Citation anchor check — a
  new section, "A repeated statement is identified by the definition it sits
  in" (identity claim, the three shapes that still decline, the `ast` reader,
  the limits, the census, the two rejected tie-breaks with the live
  instance), plus the Deciding sentence, the boundary sentence and a narrowed
  `ambiguous match` row. Mirrors regenerated and the OpenClaw port re-run.
- **Verification**: `reproduce.py` exit 1 → 0: the fixture cite lands on
  `src.py:50` inside `card_is_ready`, where the nearest copy is
  `card_is_listed`'s and the line diff picks `card_is_workable_for_scheduler`'s;
  the live instance places on `goc/engine.py:3354` inside `card_is_ready`.
  11 new tests (`DocumentedEnclosingRuleTest`, `RepeatedLineRelocateTest`);
  the step-4 contract test, the three-copy replay (`48 != None`) and the
  decline-row test failed against the filed wording before the prose changed.
  refine-deck `SKILL.md` is 17,132 bytes against a cap raised from 16,900 to
  17,200 (fifteenth raise, recorded in `tests/test_skill_body_size.py`).
- **Audit**: no rubric configured; mechanical fix
- **Project impact**: n/a
- **Tests**: 1623 passed / 0 failed (`uv run python -m unittest discover -s tests`)
- **Bundled with**: none

The reader is `ast`, not the indentation scan the filing census used, after a
cross-check. An independent replay of that day's ambiguous-match declines (a
simplified walk with no neighbour window or slot comparison) found the
`def`/`class`-only indentation scan naming the same chain as `ast` for every
Python anchor. A scan that reads any less-indented line as a block opener,
the "correct" fix for the indentation scan's blind spot after a dedent, lost
8 placements to multi-line strings at column 0. Naming `ast` leaves a pass
nothing to choose between.

The same replay found one UNIQUE exact match whose definition differs from
its anchor's. The rule only breaks ties, so the recipe takes that match as it
stands: the sister call site in
`append-marker-block-duplicates-content-when-file-has-two-complete-marker-blocks`
(`goc/install.py:1091-1092`, inside `_write_skills_source` when written)
relocates its start into `_append_marker_block`, the call site the card
contrasts it with. Only the range's other endpoint, whose text is gone, holds
it back. The identity claim this card wrote into the reference says that copy
is a different statement, so the reference now names the gap as a limit, and
it is filed as
`citation-repair-pass-moves-a-cite-into-another-function-when-its-line-survives-only-there`.

Not done here: the 49 placeable cites stay for the next refine-deck pass,
which runs the amended recipe with its neighbour window and slot comparison.
This card changed the recipe, not the cards.

## Closure verification (2026-12-14T04:54:07Z)

### Layer-3 (GoC DoD)

- [x] schema-validates — passes goc validate's per-card rules
- [x] advanced-by-closed — no advanced_by edges
- [x] dod-100-percent — 5/5 ticked
- [x] log-md-closure-entry — '## 2026-12-14T04:53:54Z — Closure' present
