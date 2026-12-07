## 2026-12-07T01:15:00Z — Parked unverified by an audit-deck pass

Surfaced by the round's general-purpose hunter agent and parked under the
skill's park-or-disprove rule. The filing pass re-read the `### summary`
paragraph, `summary_problem`, the `validate_card` call site, the skill's
own draft section and reference, and dated the drift with `git log -S`.
No reproduce.py yet; the falsification recipe in the README is the next
step.

## 2026-12-07T04:49:49Z — Verified; `unverified` dropped

`reproduce.py` committed. Against the pre-fix tree it printed the
`### summary` paragraph and `goc validate`'s
`ERROR: probe-card: summary: missing — required on published cards`
(exit 1) for a published scratch card with no `summary:` line, and
exited 1 on the paragraph's `'Optional'`. The premise held, so the tag
came off (the `unverified` row's "no working `reproduce.py`" no longer
fits). Probing `validate_card` directly also showed the asymmetry the
DoD's "exempt only while the card is a draft" glosses: a draft is
exempt from the *missing* check only — a blank or non-string summary on
a draft is still an error.

## 2026-12-07T04:49:49Z — Closure

- **What changed**: `goc/templates/skills/card-schema/SKILL.md:78-84` — the `### summary` field reference now says the field is required (`goc validate` rejects one that is missing, blank or not a string) and that only a draft may leave it out; "Optional" and "Convention, not validator-enforced" are gone. Mirrors re-synced (`.claude/`, `.codex/`, `claude-plugin/`, `codex-plugin/`), OpenClaw re-ported. New guard `tests/test_card_schema_summary_rule.py` (`SummaryRuleProbeTest`, `CardSchemaSummaryRuleTest`, `PreFixTextFiresTest`, 11 tests) probes `summary_problem`, `validate_card` and `summary_release_error` for the rule and holds the `### summary`, `### draft` and `reference.md` § Draft contract passages to it. The family card's instance-list row now names the guard and today's date.
- **Verification**: `reproduce.py` exit 1 before the fix, exit 0 after; the guard against the pre-fix `SKILL.md` (`git show HEAD`) reports 7 problems and passes on the fixed file; card-schema stays under its body-size cap (12,725 of 12,800 bytes); `sync_plugin_assets.py --check` and `port_skills_to_openclaw.py --check` clean; `goc validate` exit 0.
- **Audit**: no rubric configured; mechanical fix.
- **Project impact**: n/a
- **Tests**: 1602 passed / 0 failed / 0 xfailed
- **Bundled with**: none. Not touched: `goc/schema.yaml` still lists `summary` under `optional_fields`; modelling its conditional requirement is the decision-gated `schema-yaml-omits-closed-at-conditional-requirement-for-terminal-status`, whose log now carries a pointer here.

## Closure verification (2026-12-07T04:50:03Z)

### Layer-3 (GoC DoD)

- [x] schema-validates — passes goc validate's per-card rules
- [x] advanced-by-closed — no advanced_by edges
- [x] dod-100-percent — 5/5 ticked
- [x] log-md-closure-entry — '## 2026-12-07T04:49:49Z — Closure' present
