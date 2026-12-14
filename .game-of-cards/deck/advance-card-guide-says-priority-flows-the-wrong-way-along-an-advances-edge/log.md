## 2026-12-14T01:06:26Z — Filed by audit-deck

Found while checking the shipped skill references' claims about edge
semantics against the engine. Item 1 of advance-card's § Edge vs tag is the
only passage that says, for edges in general, which end gains priority, and it
names the dependent. `compute_values` gives the priority to the source.

- Evidence: `reproduce.py` exits 1 on `4876a85c`. In a two-card scratch deck,
  `source-card` (advances `target-card`) scores 5.1 and `target-card` 3.0.
  Against a scratch copy of `goc/` whose item 1 says the source inherits the
  dependent's priority, the script exits 0.
- History: the sentence was written in `175058ff` (2026-05-26), when
  advance-card became the front door for relationship modeling. `6e501d2f`
  (2026-07-07) moved it into `reference.md` unchanged. The engine already
  scored `value(c)` from `advances(c)` in `175058ff`, so the sentence was
  wrong the day it was written.
- Gate `none`: the engine's formula, card-schema's reference and the same
  section's backwards-aggregation bullet all state the direction, so the fix
  is a one-clause rewrite plus a derive-from-engine guard.
- Wired: advances
  [doc-accuracy-guards-are-opt-in-per-claim-and-new-doc-facts-keep-missing-them](../doc-accuracy-guards-are-opt-in-per-claim-and-new-doc-facts-keep-missing-them/)
  as its forty-fifth instance, with its row added.
- Dedup: no open, done or disproved card names the sentence or the
  inheritance direction.
  [shipped-epic-recipe-builds-the-backwards-edge-its-own-next-bullet-forbids](../shipped-epic-recipe-builds-the-backwards-edge-its-own-next-bullet-forbids/)
  repaired the epic verb nine lines below, and its guard
  (`tests/test_skill_advance_example_direction.py`) matches only verb examples
  and backticked encodings, so this clause was never in its scope.
- Sibling sweep: every other shipped statement of the direction
  (`advance-card/reference.md:118`, `card-schema/reference.md:277`,
  `goc/engine.py:2718`) agrees with the engine. The only other copies of the
  sentence are the five generated from the template.
