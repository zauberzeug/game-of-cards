## 2026-12-14T05:02:00Z — Filed while closing the repeated-line card

Found by the cross-check census run while closing
[citation-repair-pass-declines-repeated-lines-that-their-enclosing-function-tells-apart](../citation-repair-pass-declines-repeated-lines-that-their-enclosing-function-tells-apart/),
which taught step 4 to break an ambiguous match by the enclosing definition.
The census replayed the recipe over the open and active cards with an `ast`
chain reader. It recorded every unique exact match whose chain differs from
its anchor line's, and it found one: the sister call site above. That card
wrote the gap into the reference as a stated limit, "Nor is the definition a
veto on a UNIQUE match", rather than widen its own scope.

Not fixed through. It is one more rule in the citation recipe, a family the
umbrella
[file-line-citations-drift-again-within-days-of-every-repair-pass](../file-line-citations-drift-again-within-days-of-every-repair-pass/)
already tracks, and the one live instance is held back by its range's other
endpoint, so nothing is damaged before a fresh session picks this up.
Filed at `human_gate: none` with the recommended fix and the alternative
named. The recommended fix can only turn a relocation into a reported
decline. Raise the gate if the alternative is preferred.

## 2026-12-14T05:23:49Z — Closure

- **What changed**: `goc/templates/skills/refine-deck/SKILL.md` step 4 — two
  or more copies in HEAD or at the anchor commit is no unique match, so a
  lone HEAD copy of a line the anchor tree held twice goes to the
  enclosing-definition tie-break and declines unless it sits in the anchor
  line's definition. `reference.md` § Citation anchor check — new section
  "Copies count at the anchor commit too" (trigger, reason, scope boundary,
  cost, live instance, census) in place of the "Nor is the definition a veto"
  sentence, plus the Deciding paragraph, the tie-break paragraph, its "None
  left" bullet and the `ambiguous match` row. Mirrors regenerated and the
  OpenClaw port re-run.
- **Verification**: `reproduce.py` exit 1 → 0. The fixture cite declines as
  `no copy left inside write_source` instead of moving to `src.py:10` in
  `append_block`; the live range's start (`goc/install.py:1091`) declines
  instead of mapping to 1613 inside `_append_marker_block`. 11 new tests;
  against the 2026-12-14 wording 5 of them fail, the replay with
  `9 is not None`, while the scope and fixture-proof tests pass under both
  wordings as designed. refine-deck `SKILL.md` is 17,181 bytes against its
  17,200 cap, so no raise.
- **Audit**: no rubric configured; mechanical fix
- **Project impact**: n/a
- **Tests**: 1634 passed / 0 failed (`uv run python -m unittest discover -s tests`)
- **Bundled with**: none

The closure census replayed the decision phase over the open and active cards
with a simplified walk: token-exact presence, no slot hand-off, no neighbour
window, single-occurrence cites only. Of 159 defunct endpoints with a unique
exact match in HEAD, one had an anchor tree that held its line twice or more,
the live instance, so the trigger declines exactly the one wrong relocation
and no right one on this deck. It agrees with the filing census, which found
that cite as the only unique match crossing into another definition.

Non-Python files and module-level lines fall under the same trigger: a line
the anchor tree held twice declines there whatever HEAD holds, because no
chain can tell the copies apart. The card's Fix named the `.py` tie-break
only. The SKILL.md wording makes the decline follow from "no unique match",
and the residue row already listed module level and non-Python files among
the shapes the definition cannot single out. The census found no such cite
on the deck, so this costs nothing measured today.

Not done here: the name rule (a `def`/`class` line whose exact text is gone,
retried on a unique `def <name>(`) still counts definitions in HEAD alone, so
the same shape could move a definition cite onto a namesake when the anchor
tree held two definitions of that name. The reference states it as an
unmeasured limit. On 2026-12-14 the name rule reached one endpoint on this
deck (`goc/templates/hooks/pattern_generalization_check.py:33-43`, a
`def _opted_out(` that is gone from HEAD), and its anchor tree held the name
once. Counting there too would be a one-clause decline in step 4 and would
need the refine-deck cap raised (19 bytes of headroom left). No card filed,
since nothing on the deck exercises it.

The reproducer's live-instance trailer now prints its "start endpoint alone
would move" line only while an endpoint still crosses into another
definition. The PASS transcript would otherwise repeat a claim the fix made
false. Its exit-code contract is unchanged.

## Closure verification (2026-12-14T05:24:05Z)

### Layer-3 (GoC DoD)

- [x] schema-validates — passes goc validate's per-card rules
- [x] advanced-by-closed — no advanced_by edges
- [x] dod-100-percent — 5/5 ticked
- [x] log-md-closure-entry — '## 2026-12-14T05:23:49Z — Closure' present
