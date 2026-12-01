## 2026-11-30T01:07:38Z — Parked by audit-deck (unverified)

A hunter agent in the same audit round surfaced this. It was parked under the
park-or-disprove rule beside the round's filed card,
[published-manual-card-walkthroughs-fail-when-run-as-written](../published-manual-card-walkthroughs-fail-when-run-as-written/).
The filing pass confirmed the cited `git_cwd = str(DECK_ROOT)` and the
`REPO_ROOT` contract in `_resolve_project_roots` by reading them. The
both-direction reproduction is the hunter's. Dedup: the three other
closure_on_integration cards cover other defects in the same check.

## 2026-12-01T04:36:41Z — Closure

- **What changed**: `goc/engine.py:6329` — `_enforce_closure_on_integration_or_exit` runs its fetch and `git merge-base --is-ancestor HEAD origin/main` in `REPO_ROOT` instead of `DECK_ROOT`, so under `worktree_deck: shared` it tests the linked worktree's HEAD, the work being closed; the docstring says why. New `tests/test_closure_on_integration_shared_worktree.py` (two end-to-end scenarios and one unit test of the tree `git merge-base` runs in). `reproduce.py` added and the `unverified` tag dropped: the hunter's recipe reproduced in both directions.
- **Verification**: `reproduce.py` exits 1 on `43ae34a1` (unmerged worktree work closed with exit 0; worktree work already on origin/main refused with exit 2 while the primary held its unpushed claim commit) and 0 after the fix; its no-worktree control refuses in both. The three new tests fail on the pre-fix engine and pass after. `tests/test_bare_repository_fixtures_name_their_git_dir.py` picks up the new module and passes.
- **Audit**: no rubric configured; mechanical fix
- **Project impact**: n/a
- **Tests**: 1555 passed / 0 failed / 0 xfailed (`uv run python -m unittest discover -s tests`); `uv run goc validate` exit 0
- **Bundled with**: none

## Closure verification (2026-12-01T04:36:44Z)

### Layer-3 (GoC DoD)

- [x] advanced-by-closed — no advanced_by edges
- [x] dod-100-percent — 3/3 ticked
- [x] log-md-closure-entry — '## 2026-12-01T04:36:41Z — Closure' present
