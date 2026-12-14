---
title: advance-card-guide-says-priority-flows-the-wrong-way-along-an-advances-edge
summary: "advance-card's reference tells agents that an advances edge means \"the dependent inherits the source's priority\", but compute_values flows value the other way — the source (the card carrying advances: [target]) scores its rank plus 0.7 × the target's value, and the target keeps its own rank. The same section's backwards-aggregation bullet, card-schema's reference and the engine's BACKWARDS_EPIC_EDGE docstring all say children inherit the epic's value, so the general rule an agent reads first contradicts the special case it reads twenty lines later."
status: done
stage: null
contribution: high
created: "2026-12-14T01:03:33Z"
closed_at: "2026-12-14T04:35:31Z"
human_gate: none
advances:
  - doc-accuracy-guards-are-opt-in-per-claim-and-new-doc-facts-keep-missing-them
advanced_by: []
tags: [bug, documentation, api-contract]
definition_of_done: |
  - [x] TDD: `reproduce.py` exits zero — the shipped sentence no longer says the dependent inherits the source's priority while the engine still gives the source the target's value (it exits 1 today).
  - [x] MECHANICAL: item 1 of § Edge vs tag in `goc/templates/skills/advance-card/reference.md` states the direction `compute_values` computes (the source inherits the dependent's priority; the dependent cannot close until the source closes), and the five generated copies are regenerated (the `sync-plugin-assets` pre-commit hook covers the four claude/codex copies; `python3 scripts/port_skills_to_openclaw.py` re-ports `openclaw-plugin/skills/`).
  - [x] TDD: a guard derives the direction from `compute_values` on a two-card scratch deck and holds every shipped-skill sentence that names which end of an `advances` edge inherits priority or value to it, and is shown to fire on the pre-fix sentence.
  - [x] PROCESS: this card's row on the doc-accuracy-guards umbrella names the guard class at closure.
  - [x] PROCESS: `uv run goc validate`, `python scripts/sync_plugin_assets.py --check`, `python3 scripts/port_skills_to_openclaw.py --check` and `uv run python -m unittest discover -s tests` are green.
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

## Empirical evidence (as filed)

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

## Fix (applied)

One clause in the template, then the five generated copies:

```diff
 1. **Same value chain — does the source's closure deliver a piece of
-   the target's value?** → `advances` edge. The dependent inherits
-   the source's priority and cannot close until the source closes
-   (see `Skill(card-schema)` "Value-flow axis").
+   the target's value?** → `advances` edge, written on the source:
+   `source.advances: [target]`. The source inherits the target's
+   priority (a discounted share of its value), and the target, the
+   dependent, cannot close until the source closes (see
+   `Skill(card-schema)` "Value-flow axis").
```

The item now says which card carries the field before it says which end
gains, so "source" and "target" are tied to the edge's ends rather than left
for the reader to map. "The dependent" stays, as an appositive on the target.
The four claude/codex copies came from `scripts/sync_plugin_assets.py`, the
OpenClaw copy from `python3 scripts/port_skills_to_openclaw.py`.

`reproduce.py` exits 0:

```
engine: source-card (advances: [target-card])    value = 5.1
engine: target-card (advanced_by: [source-card]) value = 3.0
engine flows value target -> source: True
goc/templates/skills/advance-card/reference.md says "The dependent inherits the source's priority": False
goc/templates/skills/advance-card/reference.md says "children stop inheriting the epic's value": True
OK: the shipped sentence no longer states the inverted direction.
```

The guard is `SkillValueInheritanceDirectionTest`, added beside the verb
guard in `tests/test_skill_advance_example_direction.py`:

- **The direction comes from the engine.** `_engine_heir_end` writes a
  two-card scratch deck (`probe-source` advancing `probe-target`, one
  contribution for both), loads it through `engine.load_card`, and compares
  each card's `compute_values` value with and without the edge. Exactly one
  end must gain, and the docs are held to that end; no formula is restated.
- **Every inheritance sentence in every skill tree is read.** Two claim
  shapes parse: "<heir> [negation] inherits [a discounted share of] the
  <donor>'s priority|value" and "<heir> inherits priority from the <donor>".
  Role words map to the edge's ends through the block's own
  `x.advances: [y]` encoding when it states one, else through
  `_DEFAULT_ROLE_ENDS` (source and child name the `advances` end; target,
  dependent and epic the `advanced_by` end). The block's encoding wins
  because both backwards-aggregation bullets say children *stop* inheriting
  the epic's value under `epic.advances: [children]`, where the children are
  the targets; read through the default words, the same sentence is false
  (`test_a_block_encoding_decides_which_end_its_roles_name`).
- **It is fail-closed on phrasing.** An `inherit…` with `priority` or `value`
  a few words away in the same clause that no pattern parses fails the build
  (`test_every_inheritance_sentence_is_parsed`). A reworded claim therefore
  cannot drop out of scope the way this one sat outside the verb guard's
  patterns.
- **It is shown to fire.** `test_the_guard_fires_on_the_sentence_the_card_found`
  feeds the pre-fix item 1 verbatim and requires a contradiction. Before the
  copies were regenerated, the live scan also failed on exactly the five
  stale copies and passed the fixed template.

At closure the scan reads 18 claims (three sentences in six trees), every
one agreeing with the engine, and no unparsed candidate.
