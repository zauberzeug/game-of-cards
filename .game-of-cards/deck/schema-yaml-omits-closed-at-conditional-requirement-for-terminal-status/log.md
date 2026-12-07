## 2026-11-09T01:58:14Z — Staleness re-check

As-filed anchor gone from HEAD: `goc/templates/skills/card-schema/SKILL.md:123`
(`` ## Timestamps (`created`, `closed_at`) ``), moved by `6e501d2f`.
Reproducer: none.
Verdict: not verified (no reproducer) — needs a human re-read. Not
re-anchored: `goc/templates/skills/card-schema/SKILL.md:123-128` — the section
was split into a condensed `SKILL.md:71-76` and `reference.md:34-50`, and the
quoted "Validator rule is symmetric" sentence now lives only in
`reference.md`, so the cited file has no single home for it. Seen in HEAD,
not verified: `goc/schema.yaml` still lists `closed_at` flat under
`optional_fields`.
Gate unchanged.

## 2026-12-07T04:49:49Z — Cross-reference: `summary` is conditionally required too

`card-schema-says-summary-is-not-validator-enforced-but-validate-requires-it`
(closed 2026-12-07) corrected the card-schema skill, which had called
`summary` optional. `validate_card` requires it on every card except a
draft (`draft: true`), and even a draft's summary must be a non-blank
string when present. That is the same conditional shape as `closed_at`.
Option C's example `summary: required: false` would therefore encode the
rule the skill just stopped teaching; a mapping that models it needs a
draft condition, as `closed_at` needs its status condition.
`tests/test_card_schema_summary_rule.py` now reads that rule from the
engine. Information only; gate unchanged.
