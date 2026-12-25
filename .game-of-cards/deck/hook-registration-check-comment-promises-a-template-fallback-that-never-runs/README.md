---
title: hook-registration-check-comment-promises-a-template-fallback-that-never-runs
summary: "validate_plugin_hook_registration skipped any payload without a hooks.json, so the template-set fallback its comment promised for freshly cloned payload dirs could never run: the hooks dir always existed by then. A new test pins the verdict the check always gave, every registration reported as not shipped when hooks/ holds only hooks.json, however complete the templates are. The dead branch, its comment and the templates/hooks gate that only fed it are gone. That gate had also silenced the check whenever the OpenClaw payload's engine copy, which ships no hook templates, ran it."
status: done
stage: null
contribution: low
created: "2026-12-21T01:07:52Z"
closed_at: "2026-12-25T04:37:40Z"
human_gate: none
advances: []
advanced_by: []
tags: [documentation, infra]
definition_of_done: |
  - [x] TDD: a test or `reproduce.py` shows that, for a payload whose `hooks/` holds only `hooks.json`, `validate_plugin_hook_registration` reports the registered scripts as not shipped. That pins today's actual behavior, and the `unverified` tag is dropped once it lands.
  - [x] MECHANICAL: the unreachable `else shipped_by_source` branch and the comment promising it are removed (`goc/engine.py:1934-1941`), or replaced by a fallback that can run, if one is wanted. Each kept line describes what the check does.
  - [x] MECHANICAL: the `templates/hooks` early return, the `shipped_by_source` set it guarded and the `deck_hook_scripts` import go too, so the check is gated only on `_is_goc_source_tree()`, as its docstring says (added at closure; see Fix).
  - [x] PROCESS: `uv run python -m unittest discover -s tests`, `uv run goc validate` and `uv run python scripts/sync_plugin_assets.py --check` pass.
worker: {who: "claude[bot]", where: main}
---

# The hook-registration check's comment promises a template fallback that never runs

Verified and fixed on 2026-12-25. The 2026-12-21 audit-deck pass filed it
`unverified`. A regression test now pins the verdict the hypothesis predicted,
and the dead branch is gone, together with the template gate that existed only
to feed it.

## Finding

`validate_plugin_hook_registration` (`goc/engine.py:1868`) skips every payload
that has no `hooks.json`:

```python
hooks_dir = REPO_ROOT / plugin / "hooks"
registry = hooks_dir / "hooks.json"
if not registry.exists():
    continue
```

Until this card's fix, the same loop then picked the set of shipped scripts
like this (as of `4cbbbda1`):

```python
# Compare against what the payload actually ships where present, and
# fall back to the template set otherwise: `--check` runs before the
# sync has copied anything into a freshly cloned payload dir.
shipped = (
    {p.name for p in hooks_dir.glob("*.py")}
    if hooks_dir.exists()
    else shipped_by_source
)
```

`registry` lives inside `hooks_dir`, so whenever that expression ran,
`hooks_dir` existed and `else shipped_by_source` could not execute. The skip and
the branch landed together in `cdef05a0`
([plugin-payload-hooks-json-never-registers-a-newly-added-hook-script](../plugin-payload-hooks-json-never-registers-a-newly-added-hook-script/)),
so the branch was unreachable from its first commit. The comment described a
fallback for a payload whose `hooks/` has a `hooks.json` but no scripts yet. In
that state the check compared against the empty set and reported every
registered script as not shipped.

Above the loop sat a second gate, whose only job was feeding the dead branch:

```python
templates = PACKAGE_DIR / "templates"
if not (templates / "hooks").exists():
    return []
shipped_by_source = set(deck_hook_scripts(templates))
```

It keyed on the *running engine's* package, not on the tree being checked, so it
never made the check inert in a consuming repo. `_is_goc_source_tree()` does
that. Every engine copy ships `templates/hooks/*.py` except the OpenClaw
payload's: its sync pair excludes the hook scripts because
`openclaw-plugin/index.ts` reimplements them, and git keeps no empty directory.
So the gate's one observable effect was to silence the check whenever that
engine copy ran it in the goc source tree. Take a fresh-clone layout of the
pre-fix tree and delete `claude-plugin/hooks/deck_prompt_router.py`: the main
engine reported the missing script, and the OpenClaw engine copy reported
nothing.

## Why it matters, and why it is low

Only one setup could get a wrong verdict: `goc validate` from the OpenClaw
engine copy on this repo, where the check silently came back clean. The
payloads commit their hook scripts, so a fresh
clone never reaches the state the comment describes. And "not shipped" is the
right verdict there: a host only ever runs a `hooks/` copy from an installed
payload, never `templates/hooks/`. Claude Code runs
`${CLAUDE_PLUGIN_ROOT}/hooks/<name>.py`, and Codex's wrapper falls back to a
sibling install's `hooks/<name>.py`. A template fallback would have hidden
exactly the missing-script failure the check exists to report.

The defect was that the code told its next editor a safety net existed. Anyone
changing how the shipped set is computed would have reasoned from a branch that
never ran.

## Fix

- `goc/engine.py` (`validate_plugin_hook_registration`): the shipped set is now
  `{p.name for p in hooks_dir.glob("*.py")}`. Its comment says it is the
  payload's own scripts, and why the templates cannot stand in for one. The
  fallback was not made reachable: per the section above, it would mask a real
  defect.
- The `templates/hooks` early return, the `shipped_by_source` set and the
  `deck_hook_scripts` import are gone. The check reads nothing under
  `templates/`: the reference event mapping comes from `GOC_CLAUDE_HOOKS`, and
  everything else comes from the payloads. It is gated only on
  `_is_goc_source_tree()`, which is what its docstring already said, and is how
  `validate_plugin_mirror_parity` is gated. It now runs from every engine copy,
  the OpenClaw one included.
- `scripts/sync_plugin_assets.py` regenerated the three payload engine mirrors
  (`claude-plugin/goc/`, `codex-plugin/goc/`, `openclaw-plugin/goc/`).

## Verification

- `tests/test_plugin_hook_json_registration.py`:
  `test_registry_alone_is_held_to_the_payload_not_the_templates` gives the
  templates all three hook scripts. Each payload gets a `hooks/` holding only a
  `hooks.json` that registers them on their reference events. The test asserts
  one "does not ship" error per script per payload, and nothing else: 6 errors.
- The test passed on the unchanged engine. That is the falsification recipe's
  verdict: the check never compared against the template set, so the
  hypothesis holds.
- In a scratch copy whose fallback could run (`if any(hooks_dir.glob('*.py'))`
  in place of `if hooks_dir.exists()`), that test failed and the file's other 13
  passed. So the test catches the regression it guards.
- After the fix, all of these pass: the file's 14 tests, the full suite (1645
  tests, OK), `uv run goc validate` (exit 0) and
  `uv run python scripts/sync_plugin_assets.py --check`.
