---
title: card-schema-says-summary-is-not-validator-enforced-but-validate-requires-it
summary: "The card-schema skill's summary field reference called the field optional and 'Convention, not validator-enforced', while goc validate rejects every published card whose summary is missing, blank or not a string, and the same skill's draft section and reference.md already said so. Agents load this skill for field semantics and got the wrong rule. Fixed: the paragraph states the enforced rule, pinned by a guard that probes the engine for it rather than restating it."
status: done
stage: null
contribution: high
created: "2026-12-07T00:57:51Z"
closed_at: "2026-12-07T04:50:06Z"
human_gate: none
advances:
  - doc-accuracy-guards-are-opt-in-per-claim-and-new-doc-facts-keep-missing-them
advanced_by: []
tags: [bug, documentation]
definition_of_done: |
  - [x] TDD: reproduce.py prints the `### summary` paragraph of `goc/templates/skills/card-schema/SKILL.md` and the `goc validate` result for a published scratch card without a `summary:` line (`summary: missing — required on published cards`, exit 1). It exits 1 while the paragraph still calls the field optional or unenforced (drop `unverified` then), or the recipe disproves it and the card flips to `disproved`.
  - [x] MECHANICAL: the `### summary` paragraph states the rule `validate_card` applies: required on every published card (missing, blank or non-string is an error), exempt only while the card is a draft. It agrees with the skill's own `### draft` paragraph and `reference.md` § Draft contract.
  - [x] TDD: a guard in `tests/` fails if the card-schema skill again calls `summary` optional or unenforced while `summary_problem` rejects a missing value on published cards.
  - [x] MECHANICAL: this card's row in the instance list of `doc-accuracy-guards-are-opt-in-per-claim-and-new-doc-facts-keep-missing-them` names the guard test and the closure date.
  - [x] PROCESS: plugin and dogfood mirrors re-synced (`python scripts/sync_plugin_assets.py --check`, OpenClaw re-ported); `uv run python -m unittest discover -s tests` and `uv run goc validate` pass.
worker: {who: "claude[bot]", where: main}
---

# card-schema skill said `summary` is optional and not validator-enforced; validate requires it

## Location

- `goc/templates/skills/card-schema/SKILL.md:78-84` — the `### summary`
  field reference, shipped to every consumer and mirrored byte-for-byte
  into `claude-plugin/`, `codex-plugin/`, `.claude/skills/`,
  `.codex/skills/` and the OpenClaw port.
- `goc/engine.py:3190-3204` (`summary_problem`) and
  `goc/engine.py:2353-2359` (`validate_card`'s summary rule) — the
  enforcement.
- `tests/test_card_schema_summary_rule.py` — the guard.

## What was broken (pre-fix text, verbatim)

`card-schema/SKILL.md:78-82` before the fix:

```
### `summary`

Optional free-form, ≤ 3 sentences, what + why (not the fix path), so
triage views (`goc -v`) can prioritize without opening the body.
Plain prose; renders inline. Convention, not validator-enforced.
```

`goc/engine.py:2353-2359` and `:3197-3203`, unchanged by the fix:

```python
    summary_error = summary_problem(fm)
    if summary_error is not None and (fm.get("summary") is not None or not t.draft):
        ...
        errors.append(f"{t.title}: summary: {summary_error}")
```

```python
    value = frontmatter.get("summary")
    if value is None:
        return "missing — required on published cards"
    if not isinstance(value, str):
        return "must be a string"
    if not value.strip():
        return "must not be empty or whitespace-only"
```

The same skill contradicted its own field reference twice, and both of
those passages were right. `SKILL.md` § `draft`: "clears on claim or
close, or via `goc publish <title>` — each refuses while `summary` is
missing or blank". `reference.md` § Draft contract: "All three verbs
refuse to release a draft without a valid `summary`, the rule
`goc validate` applies to every published card."

## The rule, as the engine applies it

Probed through `validate_card` on one otherwise valid card:

| summary | published card | draft (`draft: true`) |
|---|---|---|
| absent or `null` | error: missing — required on published cards | accepted |
| blank / whitespace-only | error | error |
| not a string | error | error |
| non-blank string | accepted | accepted |

So a draft is exempt from the *missing* check only: a summary it does
carry must already be a non-blank string. Releasing a draft (`goc status
<title> active`, `goc done`, `goc publish`) refuses while the summary
fails `summary_problem` (`summary_release_error`).

## Fix

`card-schema/SKILL.md` § `summary` now reads:

```
Free-form, ≤ 3 sentences, what + why (not the fix path), so triage
views (`goc -v`) can prioritize without opening the body. Plain
prose; renders inline. Required: `goc validate` rejects one that is
missing, blank or not a string. Only a draft may leave it out (see
`draft`).
```

"Only a draft may leave it out" carries the table's asymmetry: leaving
the field out is the one thing a draft may do that a published card may
not. The skill stays under its `tests/test_skill_body_size.py` cap
(12,725 of 12,800 bytes). Mirrors re-synced; OpenClaw re-ported.

`tests/test_card_schema_summary_rule.py` pins it without restating the
rule. It probes the engine — `summary_problem` for which values fail,
`validate_card` for whether a published card and a draft may omit the
field, `summary_release_error` for whether releasing a draft refuses —
and turns each observation into an obligation on the prose: a failure
mode the engine rejects must be named and one it accepts must not be, a
draft exemption must be mentioned exactly when it exists, and an
enforced requirement forbids the words that call the field optional
(`optional`, `unenforced`, `not (validator-)enforced`, `not required`).
The same probes hold the `### draft` paragraph and `reference.md`
§ Draft contract to the release refusal, so all three passages answer
to one engine. `PreFixTextFiresTest` shows the guard red on the verbatim
pre-fix paragraph and on each neighbouring drift (a dropped failure
mode, a mode the engine accepts, a draft exemption the engine lacks, a
renamed heading, a release passage that drops the refusal).

## Empirical evidence

`reproduce.py` against the pre-fix tree (exit 1):

```
goc validate (published card, no summary: line): exit 1
ERROR: probe-card: summary: missing — required on published cards

DEFECT FIRES: the paragraph says 'Optional' while goc validate rejects a published card for a missing summary.
```

After the fix (exit 0):

```
goc validate (published card, no summary: line): exit 1
ERROR: probe-card: summary: missing — required on published cards

OK: the paragraph states the requirement goc validate enforces.
```

The guard against the pre-fix `SKILL.md` (from `git show HEAD`) reports
seven problems: the `'Optional'` claim, no "required", no `goc validate`,
none of the three failure modes named, and no draft exemption.

## Why it matters

`card-schema` is the skill agents load for field semantics: its
description says to AUTO-INVOKE "when other deck skills need schema
context, or when the user asks about field semantics". An agent
hand-authoring or rewriting a card from the old paragraph left `summary`
out. The card then failed `goc validate`, and the draft-releasing verbs
refused it, by a rule the field reference said did not exist.

The sentence was wrong from the start. `e4ec1e68` (2026-05-30) already
rejected blank and non-string summaries when `6e501d2f` (2026-07-07)
wrote "Convention, not validator-enforced". `738db00a` (2026-07-23,
closing `goc-new-scaffolds-no-summary-field-so-fresh-cards-pass-validate-without-one`)
then made a missing summary an error on published cards and updated the
create-card skill, but not this paragraph.

`tests/test_skill_documents_optional_fields.py` keeps `summary`
documented, because `schema.yaml` lists it under `optional_fields`. It
checks only that a heading exists, so it never noticed the paragraph's
enforcement claim.

Instance of the doc-accuracy family, as its forty-second instance:
[doc-accuracy-guards-are-opt-in-per-claim-and-new-doc-facts-keep-missing-them](../doc-accuracy-guards-are-opt-in-per-claim-and-new-doc-facts-keep-missing-them/).
The false sentence shared a skill with two correct statements of the
same rule.

Related, not a duplicate:
[schema-yaml-omits-closed-at-conditional-requirement-for-terminal-status](../schema-yaml-omits-closed-at-conditional-requirement-for-terminal-status/)
(decision-gated) covers `schema.yaml` under-describing conditional
requirements for `closed_at`. `summary` is the same shape, required
unless the card is a draft, and `schema.yaml` still lists it under
`optional_fields` — this card fixed the prose, not the schema. That
card's Option C example writes `summary: required: false`, which would
encode the wrong rule this card removed from the prose. Whoever decides
it should know.

## Falsification recipe

Automated by `reproduce.py`:

1. A scratch deck holding one published card (no `draft:` flag, an
   authored body and DoD) whose frontmatter has no `summary:` line.
2. `goc validate`: `probe-card: summary: missing — required on published
   cards` with exit 1 confirms that the field is validator-enforced.
   Exit 0 would have disproved the card.
3. The `### summary` paragraph of the card-schema skill: an
   optional/unenforced claim, or no statement of the requirement, means
   the defect fires.
