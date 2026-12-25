## 2026-12-21T01:12:00Z — Parked unverified by the 2026-12-21 audit-deck pass

Surfaced by the round's general-purpose hunter agent, which reproduced the
"does not ship" errors in a temp copy of the tree. The filing pass re-read
`validate_plugin_hook_registration` and confirmed the `registry.exists()` skip
makes the `else shipped_by_source` branch unreachable. `git log -S` puts the
branch's arrival at `cdef05a0`. Dedup covered `shipped_by_source`,
`hooks_dir.exists` and the comment's wording, with no deck hits.

Parked at low: the code is dead and the comment is misleading, but no shipped
behavior changes.

## 2026-12-25T04:34:00Z — Verified; DoD amended

Hypothesis holds. `test_registry_alone_is_held_to_the_payload_not_the_templates`
(`tests/test_plugin_hook_json_registration.py`) passed on the unchanged engine:
a payload whose `hooks/` holds only `hooks.json` gets one "does not ship" error
per registered script, although the templates provide all three. The check never
consulted the template set. In a scratch copy with a fallback that could run, the
same test failed and the file's other 13 passed, so the test can catch the
regression it guards. The `unverified` tag comes off.

Removing the branch left `shipped_by_source` with no reader, and the
`templates/hooks` early return above it guarded nothing else. That gate keyed on
the running engine's package rather than the tree under check. The OpenClaw
payload's engine copy is the only one without `templates/hooks/*.py`: its sync
pair excludes them, and git keeps no empty directory. So for that copy alone the
gate silenced the check in the goc source tree. A probe confirmed it on a
fresh-clone layout of `4cbbbda1` with `claude-plugin/hooks/deck_prompt_router.py`
deleted: the main engine reported 1 error, the OpenClaw copy 0. Both report it
after the fix.

As filed, the DoD named only the branch and its comment. A third box, added and
ticked at closure, records the gate, the set and the `deck_hook_scripts` import
going too. Its clause "Each kept line describes what the check does" covers them,
and the docstring already called `_is_goc_source_tree()` the check's only gate.
A working fallback was not added. A host never runs `templates/hooks/`, so the
fallback would mask the missing-script failure the check exists to report.

## 2026-12-25T04:38:00Z — Closure

- **What changed**: `goc/engine.py` `validate_plugin_hook_registration` — the shipped set is the payload's own `hooks/*.py` with no template fallback. The unreachable branch, its comment, the `templates/hooks` gate, `shipped_by_source` and the `deck_hook_scripts` import are removed, and the three payload engine mirrors are re-synced. New regression test in `tests/test_plugin_hook_json_registration.py`.
- **Verification**: new test green before and after the fix, red against a reachable fallback. Probe: the OpenClaw engine copy reports a missing payload script after the fix (0 errors → 1).
- **Audit**: no rubric configured; mechanical fix
- **Project impact**: n/a
- **Tests**: 1645 passed / 0 failed / 0 xfailed (`uv run python -m unittest discover -s tests`); `uv run goc validate` exit 0; `sync_plugin_assets.py --check` OK
- **Bundled with**: none

## Closure verification (2026-12-25T04:37:37Z)

### Layer-3 (GoC DoD)

- [x] schema-validates — passes goc validate's per-card rules
- [x] advanced-by-closed — no advanced_by edges
- [x] dod-100-percent — 4/4 ticked
- [x] log-md-closure-entry — '## 2026-12-25T04:38:00Z — Closure' present
