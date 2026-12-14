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

## 2026-12-14T04:35:20Z — Closure

- **What changed**: `goc/templates/skills/advance-card/reference.md:97-102`
  — item 1 of § Edge vs tag now writes the edge on the source
  (`source.advances: [target]`) and says the source inherits the target's
  priority, while the target, the dependent, cannot close until the source
  closes. The five generated copies were regenerated (the sync script for the
  four claude/codex copies, the porter for OpenClaw).
  `tests/test_skill_advance_example_direction.py` gains
  `SkillValueInheritanceDirectionTest`: it reads the direction off
  `compute_values` on a two-card scratch deck (each card's value with and
  without the edge), maps every inheritance sentence's role words onto the
  edge's ends (block encoding first, then `_DEFAULT_ROLE_ENDS`), and fails on
  a sentence naming the other end or on an `inherit…`/priority sentence no
  pattern parses. The umbrella row now names the class.
- **Verification**: `reproduce.py` exits 0 (source 5.1, target 3.0; the
  inverted sentence is gone). The new guard parses 18 shipped claims (three
  sentences in six trees), all agreeing, with 0 unparsed candidates. Run
  before the copies were regenerated, it failed on exactly the five stale
  copies and passed the fixed template. It also fires on the pre-fix
  sentence fed verbatim.
- **Audit**: no rubric configured (`.game-of-cards/hooks/finish-card.md` is
  empty); mechanical fix. The closure follows this repo's doc-accuracy
  convention that a shipped claim is derived from, or run against, the
  engine rather than restated beside it.
- **Project impact**: the only shipped sentence that gives the general
  direction of an `advances` edge now agrees with the engine and with the
  two epic bullets beside it, in all six skill trees. An agent that wants a
  small card to rise because a high-value card depends on it is now told to
  put the edge on the small card.
- **Tests**: 1612 passed / 0 failed / 0 xfailed. `uv run goc validate`,
  `scripts/sync_plugin_assets.py --check`,
  `scripts/port_skills_to_openclaw.py --check`,
  `scripts/check_card_language.py` and
  `scripts/check_card_frontmatter_yaml.py` are green.
- **Bundled with**: none.

## Closure verification (2026-12-14T04:35:29Z)

### Layer-3 (GoC DoD)

- [x] schema-validates — passes goc validate's per-card rules
- [x] advanced-by-closed — no advanced_by edges
- [x] dod-100-percent — 5/5 ticked
- [x] log-md-closure-entry — '## 2026-12-14T04:35:20Z — Closure' present
