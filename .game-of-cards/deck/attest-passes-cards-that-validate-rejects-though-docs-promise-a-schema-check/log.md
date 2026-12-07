## 2026-12-07T01:10:00Z — Parked unverified by an audit-deck pass

Surfaced by the round's general-purpose hunter agent and parked under the
skill's park-or-disprove rule. The filing pass re-read
`_run_derived_check` and the shipped config. It re-ran attest beside
validate in a scratch deck and got exit 0 against exit 1 on the same card.
No reproduce.py yet; the falsification recipe in the README is the next
step.

## 2026-12-07T04:37:00Z — Closure

- **What changed**: `goc/engine.py` `_check_schema_validates` — a `schema-validates` derived check that runs `validate_card` (`goc validate`'s per-card rules, project-local tags merged) on the closing card and fails naming up to three errors; a crash inside `validate_card` becomes a failed check, not a traceback. The four derived checks now sit behind one mapping, `engine.DERIVED_CHECKS`, which `_run_derived_check` dispatches through with its signature unchanged. `schema-validates` ships first in the template's `layer_3_goc_dod` and in this repo's config. card-schema `reference.md` § DoD layers, finish-card `reference.md` (two passages) and finish-card `SKILL.md` Step 5 name the four checks by their config names; the card-schema passage also says an existing config gains the check through `Skill(upgrade)`, since `goc upgrade` preserves `config.yaml`. Mirrors synced; OpenClaw skills re-ported.
- **Verification**: `reproduce.py` exited 1 before the fix (`goc attest` exit 0 with `Attestation OK.` beside `goc validate` exit 1 on `tags: unknown tag 'not-a-canonical-tag'`) and exits 0 after (attest exit 2 on `[ ] schema-validates — 1 schema error: tags: unknown tag 'not-a-canonical-tag' — …`). The two new test files fail on the pre-fix tree (27 failures/errors in a worktree at `48776304`) and pass on the fix. The five deck reproducers that call `_run_derived_check` exit with the same codes before and after the dispatch refactor.
- **Found while fixing**: the new check would have made `goc attest` crash on a card whose `tags` holds a nested list, because `validate_card` raises `TypeError` there (decision-gated `goc-validate-crashes-with-typeerror-on-non-string-element-in-tags-list` and its relationship-list sibling). Before this change attest passed such a card; it now records `[ ] schema-validates — goc validate's per-card rules crash on this card (TypeError: …)` and still writes its block. The validator crash itself stays with those cards.
- **Overlap**: under a config listing `schema-validates`, a card whose `advanced_by` names a missing card now fails attestation, while `advanced-by-closed` still reports `all N closed` for it. The decision-gated `attest-treats-dangling-advanced-by-refs-as-closed` keeps that message defect; its log gets a staleness re-check naming this closure's commit.
- **Audit**: no rubric configured; mechanical fix
- **Project impact**: n/a
- **Tests**: 1591 passed / 0 failed (`uv run python -m unittest discover -s tests`); `tests.test_attest_schema_validates` 11/11, `tests.test_layer_3_closure_check_names` 13/13; `uv run goc validate` exit 0; `scripts/sync_plugin_assets.py --check`, `scripts/port_skills_to_openclaw.py --check`, `check_card_language.py` and `check_card_frontmatter_yaml.py` clean.

## Closure verification (2026-12-07T04:36:46Z)

### Layer-3 (GoC DoD)

- [x] schema-validates — passes goc validate's per-card rules
- [x] advanced-by-closed — no advanced_by edges
- [x] dod-100-percent — 5/5 ticked
- [x] log-md-closure-entry — '## 2026-12-07T04:37:00Z — Closure' present
