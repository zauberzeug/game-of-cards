---
title: hook-registration-check-comment-promises-a-template-fallback-that-never-runs
summary: "validate_plugin_hook_registration skips any payload without a hooks.json, so by the time it picks the shipped script set the hooks directory always exists and the fallback to the template set can never run. The comment above it promises a fallback for freshly cloned payload dirs that never happens, and anyone reading the code believes a branch exists that does not."
status: active
stage: null
contribution: low
created: "2026-12-21T01:07:52Z"
closed_at: null
human_gate: none
advances: []
advanced_by: []
tags: [documentation, infra, unverified]
definition_of_done: |
  - [ ] TDD: a test or `reproduce.py` shows that, for a payload whose `hooks/` holds only `hooks.json`, `validate_plugin_hook_registration` reports the registered scripts as not shipped. That pins today's actual behavior, and the `unverified` tag is dropped once it lands.
  - [ ] MECHANICAL: the unreachable `else shipped_by_source` branch and the comment promising it are removed (`goc/engine.py:1934-1941`), or replaced by a fallback that can run, if one is wanted. Each kept line describes what the check does.
  - [ ] PROCESS: `uv run python -m unittest discover -s tests`, `uv run goc validate` and `uv run python scripts/sync_plugin_assets.py --check` pass.
worker: {who: "claude[bot]", where: main}
---

# The hook-registration check's comment promises a template fallback that never runs

Parked `unverified` by the 2026-12-21 audit-deck pass under its
park-or-disprove rule. The round's general-purpose hunter agent surfaced it,
and the filing pass re-read the code. Nobody has written a test or
`reproduce.py` yet.

## Hypothesis

`validate_plugin_hook_registration` (`goc/engine.py:1868`) skips every payload
that has no `hooks.json`:

```python
hooks_dir = REPO_ROOT / plugin / "hooks"
registry = hooks_dir / "hooks.json"
if not registry.exists():
    continue
```

Eight lines later (`goc/engine.py:1934-1941`) it picks the set of shipped
scripts:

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

`registry` lives inside `hooks_dir`, so whenever this line runs `hooks_dir`
exists, and `else shipped_by_source` cannot execute. The branch has been
unreachable since it landed in `cdef05a0`
([plugin-payload-hooks-json-never-registers-a-newly-added-hook-script](../plugin-payload-hooks-json-never-registers-a-newly-added-hook-script/)).
The comment describes a fallback for a payload directory that has a
`hooks.json` but no scripts yet. In that state the check compares against the
empty set and reports every registered script as not shipped. The hunter
reproduced this in a temp copy of the tree: three errors of the form
`registers deck_prompt_router.py, which claude-plugin/hooks/ does not ship`.

## Why it matters, and why it is low

No shipped behavior is wrong. The payloads commit their hook scripts, so a
fresh clone never reaches the state the comment describes. And reporting the
scripts as not shipped is arguably the right verdict there. The defect is that
the code tells its next editor a safety net exists. Anyone changing how the
shipped set is computed would reason from a branch that never runs.

## Why deferred

This round filed one card with a reproducer
([mirror-sync-hook-leaves-stale-mirrors-staged-and-commits-mirrors-of-uncommitted-files](../mirror-sync-hook-leaves-stale-mirrors-staged-and-commits-mirrors-of-uncommitted-files/)).
This one needs no reproducer to be acted on, only a decision about which side
to keep.

## Falsification recipe

Copy the tree to a temp dir and leave `claude-plugin/hooks/` holding only
`hooks.json`. Then call `validate_plugin_hook_registration()` with the
engine's `REPO_ROOT` and `PACKAGE_DIR` pointed at the copy. The hypothesis is
disproved if the result compares against the template set (no "does not ship"
errors for scripts the templates provide), or if some path reaches the
`shipped` expression with `hooks_dir` absent.
