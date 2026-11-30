## 2026-11-30T01:07:38Z — Parked by audit-deck (unverified)

A hunter agent in the same audit round surfaced this. It was parked under the
park-or-disprove rule beside the round's filed card,
[published-manual-card-walkthroughs-fail-when-run-as-written](../published-manual-card-walkthroughs-fail-when-run-as-written/).
The filing pass re-read `load_deck_config` and confirmed that `yaml_lite`
rejects both triggers (a leading `---`, a folded `>` scalar). The
end-to-end symptoms come from the hunter's scratch-deck run. Dedup: no open,
done or disproved card covers a parse failure discarding the whole config.

## 2026-11-30T05:03:58Z — Closure

- **What changed**: `goc/engine.py` — `_read_config_file` is the one
  config.yaml reader, for `load_deck_config` and `_shared_deck_request`
  alike. A file that does not parse, does not decode, or is not a mapping
  raises `DeckConfigError` naming the file, the line and the reason.
  `cli()` refuses every verb on it with exit 2 before anything is written
  (`_unreadable_config_error` / `refuse_unreadable_config`).
  `_import_time_project_roots` keeps the import-time resolution from
  raising and hands the error to `cli()`. `goc/cli.py` — `main` catches
  `DeckConfigError` for `goc install` / `goc upgrade`, which bypass `cli()`.
- **Verification**: `reproduce.py` exited 1 before the fix: `{}` from the
  loader, a claim committed 1 → 2 with no message, and attest reporting
  empty check lists. It exits 0 after. The control (no `---`) keeps
  auto-commit off both times. Seven of the eight new regression tests
  failed against an untouched copy of the pre-fix tree, and the eighth,
  the empty-config control, passed. Among the failures: pre-fix
  `goc upgrade` exited 0 and vendored `.claude/skills/` into a
  plugin-mode repo.
- **Scope calls**: every verb is refused, read views included, like the
  dual-tree refusal. There is no exempt-verb list to drift, and in a
  linked worktree every verb resolves its deck through the file. A
  non-mapping config now raises too. The closed
  `load-deck-config-crashes-on-non-mapping-config-yaml` coerced it to `{}`
  to stop a crash, which dropped every setting just as silently. The hooks
  keep their own non-failing text reader, unchanged.
- **Line accuracy**: the reported line is the parser's. yaml_lite reports
  folded-scalar and anchor errors one line late, and its scalar-level
  errors (bad escape, flow trailing content, duplicate flow key) give no
  line. Filed as its own card and fixed in a separate commit in this
  session.
- **Audit**: no rubric configured; mechanical fix
- **Project impact**: n/a
- **Tests**: 1552 passed / 0 failed (`uv run python -m unittest discover -s tests`); `uv run goc validate` exit 0
- **Bundled with**: none

## Closure verification (2026-11-30T05:04:07Z)

### Layer-3 (GoC DoD)

- [x] advanced-by-closed — no advanced_by edges
- [x] dod-100-percent — 3/3 ticked
- [x] log-md-closure-entry — '## 2026-11-30T05:03:58Z — Closure' present
