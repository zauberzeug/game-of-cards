---
title: citation-repair-passes-disagree-on-whether-indentation-is-part-of-a-line-match
summary: "Refine-deck's citation recipe identifies a cited line by its text but never says whether that text includes indentation, so passes re-deriving it from prose split two ways. The 2026-12-07 and 2026-12-14 passes left 12 drifted cites unrepaired whose one shared trait is a twin differing only in indentation, the mark of a stripped comparison; the recipe's executable reading in the test suite compares exact lines and places all 12 in the function each card names. Even with the enclosing-definition tie-break, the choice still decides 5 of the 56 relocations the 2026-12-21 pass proposed."
status: active
stage: null
contribution: low
created: "2026-12-21T02:11:32Z"
closed_at: null
human_gate: none
advances: []
advanced_by: []
tags: [bug, documentation]
definition_of_done: |
  - [ ] TDD: `reproduce.py` exits zero — `SKILL.md` steps 3-4 or `reference.md`'s **Deciding.** paragraph states how a line match treats indentation.
  - [ ] TDD: `tests/test_refine_deck_citation_anchor.py` gains a replay where the cited line has an indentation-only twin inside its own definition, which the documented recipe relocates and does not call `current`, and a prose classifier that fails when the clause is removed.
  - [ ] MECHANICAL: `python scripts/sync_plugin_assets.py --check` and `python3 scripts/port_skills_to_openclaw.py --check` pass after the skill edits, and `tests/test_skill_body_size.py` stays green or its cap raise is recorded.
  - [ ] PROCESS: `uv run goc validate` and `uv run python -m unittest discover -s tests` pass.
worker: {who: "claude[bot]", where: main}
---

# Citation repair passes disagree on whether indentation is part of a line match

## Location

- `goc/templates/skills/refine-deck/SKILL.md:188-212`: steps 3 and 4 of
  § "Defunct file:line citations". Step 3 says "Else anchor ≠ the line in HEAD
  → the cite is defunct", and step 4 says "relocate the anchor text in HEAD and
  rewrite the number **only** on a UNIQUE match". Neither says whether "the
  line" includes its indentation.
- `goc/templates/skills/refine-deck/reference.md:671-683`: the **Deciding.**
  paragraph of § Citation anchor check, "anchor text ≠ the text at that line
  in HEAD → defunct. Then look for the anchor text in HEAD and rewrite the
  number only when the match is UNIQUE". It is silent on indentation too.
- `goc/templates/skills/refine-deck/reference.md:845-851`: the only sentence
  about whitespace. It rejects "Whitespace normalization and similarity
  ratios" as a relaxation for cites whose exact text is gone. It says nothing
  about how the base comparison treats indentation.
- `tests/test_refine_deck_citation_anchor.py:1748-1788`: `relocate()`, the
  recipe's only executable form. It compares exact lines
  (`head[cited_line - 1] == anchor`, `line == anchor` over `splitlines()`).

## What's broken

The recipe identifies a cited line by its text, and two readings of "its text"
fit the prose:

- **exact**: the line as the file holds it, indentation included. The test
  suite's `relocate()` reads it this way.
- **stripped**: the line with its surrounding whitespace removed before every
  comparison.

They disagree wherever a statement repeats at different nesting depths, which
in Python is the common case. A function's closing `return False` repeats the
`return False` inside its guards, and `worker = fm.get("worker")` in one body
repeats the same read inside another's loop. Stripped, the copies merge into
one ambiguous match. Exact, the cited copy is usually unique. Each pass
re-derives the recipe from its prose, so each pass picks a reading without
knowing that a choice was made.

The stripped reading is also unsafe in step 3, not only in step 4. Once a
statement's deeper twin slides onto the cited number, the stripped comparison
calls the cite `current`. For a range end, that writes a half-moved range that
every later pass also verdicts `current`. The fixture below shows it.

## Empirical evidence

`reproduce.py` checks the documented steps for the clause, then replays step 4
under both readings on a fixture and on the live instance, pinned to commits:

```text
Fixture: cite 1-10, the def line to the closing `return False` of `is_broad`
  copies of `return False` inside `is_broad` sit at indents [8, 12, 4]
  step 4 on exact lines   : 1 -> relocate (unique match) at 4; 10 -> relocate (unique match) at 13
  step 4 on stripped lines: 1 -> relocate (unique match) at 4; 10 -> current
Live, goc/templates/hooks/pattern_generalization_check.py at 9bad98815f -> 0e2835ba: cite 49-79, the def line to the closing `return False` of `_is_broad_git_mutation`
  copies of `return False` inside `_is_broad_git_mutation` sit at indents [8, 8, 8, 12, 4]
  step 4 on exact lines   : 49 -> relocate (unique match) at 50; 79 -> relocate (only copy inside `_is_broad_git_mutation`) at 80
  step 4 on stripped lines: 49 -> relocate (unique match) at 50; 79 -> decline: ambiguous match (5 copies inside `_is_broad_git_mutation`)

Neither SKILL.md steps 3-4 nor reference.md's Deciding paragraph says whether a line match compares indentation.
DEFECT PRESENT: both readings fit the recipe, and they disagree above.
```

On the fixture, the stripped reading emits `4-10` for a function that now
spans `4-13`. Line 10 holds the nested `return False`, so the pair check passes
it.

On the deck, measured by the 2026-12-21 hygiene pass:

- **12 cites held back for two passes.** The cites sit in 10 open cards, with
  14 endpoints between them. The 2026-11-23 pass (f592b1a4) wrote them all,
  and the 2026-11-30 and 2026-12-01 engine fixes left them defunct. The
  2026-12-07 and 2026-12-14 passes left them in place without a repair; they
  kept no script, so their reading has to be inferred. Each anchor line has a
  twin that differs only in indentation. Nothing else sets these 12 apart from
  the 237 cites by the same commit that the 2026-12-07 pass did repair, which
  marks a stripped comparison declining them as ambiguous matches. Compared
  exactly, each endpoint has one copy in HEAD and one at the anchor commit,
  inside the function its card's prose names.
  One example is `_enforce_closure_on_integration_or_exit(title)`, indented 4
  spaces in `_cmd_done` and 8 in `_cmd_done_bundle`. The 2026-12-21 pass
  applied all 12 (9c7f4f71). Every one also agrees with a `git diff
  --histogram` mapping from the anchor tree.
- **5 of 56 proposals still turn on it.** Replayed on the deck before that
  pass (0e2835ba), with the enclosing-definition tie-break shipped, exact
  matching proposed 56 relocations and stripped matching proposed 51. The
  five differences are the `pattern_generalization_check.py:49-79` range above,
  cited by three cards; its `:176-201`, which ends on `_had_code_mutation`'s
  closing `return False`; and `goc/engine.py:115-281`, whose end `return
  canonical` has deeper copies inside `_resolve_deck_dir`. The tie-break
  cannot separate copies inside one definition, so only the indentation does.

## Why it matters

- **The same deck gets different repairs.** A reading the prose leaves open is
  a choice every pass makes on its own, so whether a cite is repaired depends
  on which pass ran. The reference's censuses are also taken under one reading
  and read under the other. "71 ambiguous-match declines", of which "the
  enclosing definition places 49", was evidently counted on stripped lines.
  Replayed on exact lines, that pass's deck holds the 12 above as unique
  matches.
- **The cost is cites left on the wrong code.** A cite that stays defunct for
  weeks is reported as a decline that a reader must place by hand. The 12
  above pointed into unrelated functions in decision-gated cards, the cards a
  human reads before choosing a fix.
- **Stripped `current` verdicts cannot be seen.** The half-moved range in the
  fixture draws no decline, so nothing reports it. This repeats the failure
  `citation-repair-pass-maps-range-endpoints-independently-and-corrupts-the-range`
  closed, reached through the comparison rather than the mapper.
- This is another recipe instance of
  [file-line-citations-drift-again-within-days-of-every-repair-pass](../file-line-citations-drift-again-within-days-of-every-repair-pass/).
  A symbol-anchored cite would not depend on a line's exact text at all.

## Fix

State the exact reading where the comparison is made. Add one clause to
`SKILL.md` step 3, or a pointer from step 3 to the reference: a line matches
another only as a whole, indentation included. Add the same sentence, with its
reason, to the reference's **Deciding.** paragraph. Stripping merges a
statement's copies at different depths into one ambiguous match. It also
certifies a deeper twin that lands on the cited number as `current`. Whitespace
normalization stays the relaxation the reference already rejects for anchors
whose exact text is gone.

`SKILL.md` has 19 bytes of headroom under its 17,200-byte cap, so the clause
probably lives in the reference behind a short pointer, unless the cap is
raised and the raise recorded.

Add a replay to `tests/test_refine_deck_citation_anchor.py` on the fixture
shape above. It must assert that the documented recipe relocates the closing
`return False` and does not call it `current`. Add a prose classifier beside
the other `documented_*` helpers so that removing the clause fails the build.
