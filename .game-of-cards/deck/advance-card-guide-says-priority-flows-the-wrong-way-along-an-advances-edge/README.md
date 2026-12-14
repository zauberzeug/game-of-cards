---
title: advance-card-guide-says-priority-flows-the-wrong-way-along-an-advances-edge
summary: "advance-card's reference tells agents that an advances edge means \"the dependent inherits the source's priority\", but compute_values flows value the other way — the source (the card carrying advances: [target]) scores its rank plus 0.7 × the target's value, and the target keeps its own rank. The same section's backwards-aggregation bullet, card-schema's reference and the engine's BACKWARDS_EPIC_EDGE docstring all say children inherit the epic's value, so the general rule an agent reads first contradicts the special case it reads twenty lines later."
status: active
stage: null
contribution: high
created: "2026-12-14T01:03:33Z"
closed_at: null
human_gate: none
advances:
  - doc-accuracy-guards-are-opt-in-per-claim-and-new-doc-facts-keep-missing-them
advanced_by: []
tags: [bug, documentation, api-contract]
definition_of_done: |
  - [ ] TDD: `reproduce.py` exits zero — the shipped sentence no longer says the dependent inherits the source's priority while the engine still gives the source the target's value (it exits 1 today).
  - [ ] MECHANICAL: item 1 of § Edge vs tag in `goc/templates/skills/advance-card/reference.md` states the direction `compute_values` computes (the source inherits the dependent's priority; the dependent cannot close until the source closes), and the five generated copies are regenerated (the `sync-plugin-assets` pre-commit hook covers the four claude/codex copies; `python3 scripts/port_skills_to_openclaw.py` re-ports `openclaw-plugin/skills/`).
  - [ ] TDD: a guard derives the direction from `compute_values` on a two-card scratch deck and holds every shipped-skill sentence that names which end of an `advances` edge inherits priority or value to it, and is shown to fire on the pre-fix sentence.
  - [ ] PROCESS: this card's row on the doc-accuracy-guards umbrella names the guard class at closure.
  - [ ] PROCESS: `uv run goc validate`, `python scripts/sync_plugin_assets.py --check`, `python3 scripts/port_skills_to_openclaw.py --check` and `uv run python -m unittest discover -s tests` are green.
worker: {who: "claude[bot]", where: main}
---

# advance-card's guide says priority flows the wrong way along an `advances` edge

## Location

- `goc/templates/skills/advance-card/reference.md:97-100` — § Edge vs tag,
  item 1, the general rule for when a relationship is an `advances` edge.
  The same text sits at line 98 of all five copies generated from the
  template: `.claude/skills/`, `.codex/skills/`, `claude-plugin/skills/`,
  `codex-plugin/skills/` and `openclaw-plugin/skills/`
  `advance-card/reference.md`.
- Ground truth: `goc/engine.py:3531` (the `compute_values` formula) and
  `goc/engine.py:3606-3642` (the walk that implements it).

## What's broken

`Skill(advance-card)` routes "should this be an edge or a tag?" to
§ Edge vs tag of its reference. Item 1 of that procedure says what an
`advances` edge does:

> 1. **Same value chain — does the source's closure deliver a piece of
>    the target's value?** → `advances` edge. The dependent inherits
>    the source's priority and cannot close until the source closes
>    (see `Skill(card-schema)` "Value-flow axis").
>
> — `goc/templates/skills/advance-card/reference.md:97-100`

The *dependent* is the target: the card that "cannot close until the source
closes" (`target.advanced_by: [source]`). So the sentence says priority flows
from source to target. The engine flows it the other way. `compute_values`
scores each card from the cards it advances:

```python
    `value(c) = rank(c) + γ · max(value(d) for d in advances(c))`
```

— `goc/engine.py:3531`

The walk does exactly that. For a card `c` it iterates `c`'s own `advances`
list (`for dest in advances:`, `goc/engine.py:3606`), keeps the best
descendant value and adds `GAMMA` times it to `c`'s own rank
(`result = (own + GAMMA * best[0], best[1])`, `goc/engine.py:3642`). The
source, the card that *carries* `advances: [target]`, inherits the target's
priority. A card's value never reads its `advanced_by` side at all.

The sentence's closure clause is right; only its priority clause is
inverted. Three other passages state the engine's direction, all of them in
the epic special case:

> - **Backwards aggregation** — `epic.advances: [children]`. **Never.**
>   Defeats the value law (children stop inheriting the epic's value,
>
> — `goc/templates/skills/advance-card/reference.md:117-118`, the same
> section, twenty lines further down

> 3. **Backwards aggregation** — `epic.advances: [children]`. **The
>    bug.** Two silent costs: (a) the value law is defeated — children
>    no longer inherit the epic's value, so the priority sort can't see
>
> — `goc/templates/skills/card-schema/reference.md:275-277`

> shape is `epic.advances: [children]`, which (1) defeats the value
> law (children don't inherit the epic's value) and (2) trips a
>
> — `goc/engine.py:2717-2718` (`validate_epic_edge_direction`)

In the canonical encoding `child.advances: [epic]` the child is the source
and the epic the dependent. "Children inherit the epic's value" is the
engine's direction; item 1 states the reverse.

## Empirical evidence

`reproduce.py` builds a scratch deck holding two authored,
`contribution: medium`, gate-`none` cards, `source-card` with
`advances: [target-card]`. It reads each card's `value` from the engine's
own `goc --json` and checks the shipped sentence:

```
engine: source-card (advances: [target-card])    value = 5.1
engine: target-card (advanced_by: [source-card]) value = 3.0
engine flows value target -> source: True
goc/templates/skills/advance-card/reference.md says "The dependent inherits the source's priority": True
goc/templates/skills/advance-card/reference.md says "children stop inheriting the epic's value": True
DEFECT: the edge-vs-tag procedure tells agents the target (the dependent) inherits the source's priority; the engine gives the source the target's value.
```

Exit 1. `medium` ranks 3.0 (`CONTRIBUTION_RANK`, `goc/engine.py:3519`), so
the source scores 3.0 + 0.7 × 3.0 = 5.1 and the target keeps its bare 3.0.
Against a scratch copy of `goc/` whose item 1 reads "The source inherits the
dependent's priority", the same script prints `OK` and exits 0.

## Why it matters

- **It is the general rule, and it is read first.** Item 1 is the
  procedure's answer to "when is this an `advances` edge?". It is also the
  only passage in the shipped skills that says, for edges in general, which
  end gains priority. The others are direction-neutral ("priority bias +
  closure gate", `goc/templates/skills/card-schema/reference.md:256`;
  "Bellman-discounts the `advances` chain", `:197-198`) or confined to the epic
  special case, so an agent wiring any other relationship has only item 1
  to go on.
- **Following it builds the backwards edge.** Take an agent that wants a
  small fix to rise in the queue because a high-value card depends on it.
  Reading "the dependent inherits the source's priority", it makes the fix
  the *dependent*: `high-card.advances: [fix]`. The engine then raises the
  already-high card and leaves the fix where it was, and the closure gate
  now holds the fix open until the high card closes. That is the
  `BACKWARDS_EPIC_EDGE` shape, reached through the rule meant to prevent
  it.
  [no-guardrail-for-canonical-epic-edge-direction](../no-guardrail-for-canonical-epic-edge-direction/)
  recorded that authors already reach for the inverted shape unprompted;
  this sentence argues for it.
- **It survived the last repair of this section.**
  [shipped-epic-recipe-builds-the-backwards-edge-its-own-next-bullet-forbids](../shipped-epic-recipe-builds-the-backwards-edge-its-own-next-bullet-forbids/)
  (closed 2026-09-21) fixed the epic verb's argument order nine lines below
  and added `tests/test_skill_advance_example_direction.py`. That guard's
  patterns match only `goc advance A --by B` examples and
  `` `x.advances: [y]` `` encodings
  (`tests/test_skill_advance_example_direction.py:53`, `:56`). A sentence
  that states the direction in words is outside both, so the section was
  repaired and guarded with this clause still wrong. That is the lesson the
  umbrella
  [doc-accuracy-guards-are-opt-in-per-claim-and-new-doc-facts-keep-missing-them](../doc-accuracy-guards-are-opt-in-per-claim-and-new-doc-facts-keep-missing-them/)
  records for its thirteenth instance: a guard keyed to one claim misses the
  claims beside it. This card is wired into that umbrella as an instance.
- **It ships six times.** The template plus its five generated copies (two
  dogfood mirrors, three plugin payloads), so every consumer of every
  plugin reads the inverted rule.

## Fix

Not applied here; this card documents the defect.

1. Rewrite the priority clause of item 1
   (`goc/templates/skills/advance-card/reference.md:98-99`) in the engine's
   direction, e.g. "→ `advances` edge. The source inherits the dependent's
   priority, and the dependent cannot close until the source closes".
   Regenerate the copies: the `sync-plugin-assets` pre-commit hook covers
   the four claude/codex copies, and
   `python3 scripts/port_skills_to_openclaw.py` re-ports
   `openclaw-plugin/skills/`.
2. Derive the direction from the engine instead of restating it. Build a
   two-card scratch deck, read `compute_values`, and hold every
   shipped-skill sentence that says which end of an `advances` edge
   inherits priority or value to the computed direction. The role words map
   to the edge's ends (`source` / `child` / `children` vs `target` /
   `dependent` / `epic`), the way `_IRREGULAR_SINGULARS`
   (`tests/test_skill_advance_example_direction.py:63`) already maps roles
   for the verb guard. Prove the guard fires on the pre-fix sentence.
   Extending `tests/test_skill_advance_example_direction.py` keeps both
   direction guards for this section in one file.

No decision is needed: the engine's formula, card-schema's reference and the
same section's epic bullet already fix the direction, and only this one clause
disagrees with them.
