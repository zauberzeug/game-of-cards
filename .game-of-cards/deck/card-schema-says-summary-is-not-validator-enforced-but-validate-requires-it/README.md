---
title: card-schema-says-summary-is-not-validator-enforced-but-validate-requires-it
summary: "The card-schema skill calls summary optional and says it is a convention, not validator-enforced. Since 2026-07-23, goc validate rejects every published card whose summary is missing, blank or not a string, and the same skill's draft section and reference say so. Agents load this skill for field semantics and get the wrong rule. UNVERIFIED: citation set re-read by the filing pass; no reproduce.py yet."
status: active
stage: null
contribution: high
created: "2026-12-07T00:57:51Z"
closed_at: null
human_gate: none
advances:
  - doc-accuracy-guards-are-opt-in-per-claim-and-new-doc-facts-keep-missing-them
advanced_by: []
tags: [bug, documentation, unverified]
definition_of_done: |
  - [ ] TDD: reproduce.py prints the `### summary` paragraph of `goc/templates/skills/card-schema/SKILL.md` and the `goc validate` result for a published scratch card without a `summary:` line (`summary: missing — required on published cards`, exit 1). It exits 1 while the paragraph still calls the field optional or unenforced (drop `unverified` then), or the recipe disproves it and the card flips to `disproved`.
  - [ ] MECHANICAL: the `### summary` paragraph states the rule `validate_card` applies: required on every published card (missing, blank or non-string is an error), exempt only while the card is a draft. It agrees with the skill's own `### draft` paragraph and `reference.md` § Draft contract.
  - [ ] TDD: a guard in `tests/` fails if the card-schema skill again calls `summary` optional or unenforced while `summary_problem` rejects a missing value on published cards.
  - [ ] MECHANICAL: this card's row in the instance list of `doc-accuracy-guards-are-opt-in-per-claim-and-new-doc-facts-keep-missing-them` names the guard test and the closure date.
  - [ ] PROCESS: plugin and dogfood mirrors re-synced (`python scripts/sync_plugin_assets.py --check`, OpenClaw re-ported); `uv run python -m unittest discover -s tests` and `uv run goc validate` pass.
worker: {who: "claude[bot]", where: main}
---

# card-schema skill says `summary` is optional and not validator-enforced; validate requires it

## Location

- `goc/templates/skills/card-schema/SKILL.md:78-82` — the `### summary`
  field reference, shipped to every consumer and mirrored byte-for-byte
  into `claude-plugin/`, `codex-plugin/`, `.claude/skills/`,
  `.codex/skills/` and the OpenClaw port.
- `goc/engine.py:3190-3204` (`summary_problem`) and
  `goc/engine.py:2353-2359` (`validate_card`'s summary rule) — the
  enforcement.

## Hypothesis (verbatim quote)

`card-schema/SKILL.md:78-82`:

```
### `summary`

Optional free-form, ≤ 3 sentences, what + why (not the fix path), so
triage views (`goc -v`) can prioritize without opening the body.
Plain prose; renders inline. Convention, not validator-enforced.
```

`goc/engine.py:2353-2359` and `:3197-3203`:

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

The same skill contradicts its own field reference twice.
`SKILL.md:144-146` (`### draft`): "clears on claim or close, or via
`goc publish <title>` — each refuses while `summary` is missing or blank".
`reference.md:64-66` (§ Draft contract): "All three verbs refuse to release
a draft without a valid `summary`, the rule `goc validate` applies to every
published card."

## Why it matters

`card-schema` is the skill agents load for field semantics: its description
says to AUTO-INVOKE "when other deck skills need schema context, or when
the user asks about field semantics". An agent hand-authoring or rewriting
a card from that paragraph leaves `summary` out. The card then fails
`goc validate`, and the draft-releasing verbs refuse it, by a rule the
field reference said did not exist.

The sentence was wrong from the start. `e4ec1e68` (2026-05-30) already
rejected blank and non-string summaries when `6e501d2f` (2026-07-07) wrote
"Convention, not validator-enforced". `738db00a` (2026-07-23, closing
`goc-new-scaffolds-no-summary-field-so-fresh-cards-pass-validate-without-one`)
then made a missing summary an error on published cards and updated the
create-card skill, but not this paragraph.

`tests/test_skill_documents_optional_fields.py` keeps `summary` documented,
because `schema.yaml` lists it under `optional_fields`. It checks only that
a heading exists, so it never noticed the paragraph's enforcement claim.

Instance of the doc-accuracy family, as its forty-second instance:
[doc-accuracy-guards-are-opt-in-per-claim-and-new-doc-facts-keep-missing-them](../doc-accuracy-guards-are-opt-in-per-claim-and-new-doc-facts-keep-missing-them/).
The false sentence shares a skill with two correct statements of the same
rule.

Related, not a duplicate:
[schema-yaml-omits-closed-at-conditional-requirement-for-terminal-status](../schema-yaml-omits-closed-at-conditional-requirement-for-terminal-status/)
(decision-gated) covers `schema.yaml` under-describing conditional
requirements for `closed_at`. `summary` is the same shape, required unless
the card is a draft. That card's Option C example writes
`summary: required: false`, which would encode this card's wrong rule into
the schema. Whoever decides it should know.

## Fix direction

Rewrite the paragraph to state the rule as the draft section and
`reference.md` already do: required on every published card, exempt while
`draft: true`, and must be a non-blank string. Keep the triage-purpose
sentence. Pin it with a test that reads `summary_problem`'s contract rather
than restating it.

## Why deferred (unverified)

Surfaced by this audit round's general-purpose hunter agent, which ran
`goc validate` on a published scratch card with no `summary:` line and got
`ERROR: no-summary-card: summary: missing — required on published cards`
(exit 1). The filing pass re-read every quoted line above and the commit
history. It had no budget for a committed reproduce.py this round. This is
a doc-drift card, so its evidence is the citation set above.

## Falsification recipe

1. A scratch git repo with `.game-of-cards/deck/`. `goc new probe-card
   --gate none --summary "x" --no-commit`, then delete the `summary:` line,
   drop `draft: true`, and write a real DoD item and body.
2. `goc validate`: `probe-card: summary: missing — required on published
   cards` with exit 1 confirms that the field is validator-enforced.
3. `grep -n "not validator-enforced" goc/templates/skills/card-schema/SKILL.md`:
   a hit confirms that the doc still says otherwise. If step 2 exits 0, or
   step 3 finds nothing, the card is disproved or already fixed.
