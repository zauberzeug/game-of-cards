---
title: closure-on-integration-checks-the-primary-checkout-not-the-worktree-being-closed
summary: "Under worktree_deck: shared, goc done ran git merge-base --is-ancestor HEAD origin/main in DECK_ROOT, the primary working tree, while the work being closed lives in the linked worktree (REPO_ROOT). Unmerged worktree work closed with exit 0, and integrated work was refused whenever the primary held an unpushed commit, the state an auto-committed claim leaves. reproduce.py confirmed both directions. The check now runs in REPO_ROOT, the tree attest's automated checks run in."
status: done
stage: null
contribution: medium
created: "2026-11-30T01:05:56Z"
closed_at: "2026-12-01T04:36:46Z"
human_gate: none
advances: []
advanced_by: []
tags: [bug, api-contract]
definition_of_done: |
  - [x] TDD: reproduce.py builds a bare origin, a primary checkout on `main` and a linked worktree on a feature branch under `worktree_deck: shared`. It shows `goc done` in the worktree closing unmerged work, and refusing integrated work while the primary holds an unpushed commit. It exits 1 before the fix (drop `unverified` then), or the recipe disproves it and the card flips to `disproved`.
  - [x] TDD: under shared mode the reachability check tests the worktree's HEAD (`REPO_ROOT`), the tree attest's automated checks already run in
  - [x] PROCESS: `uv run python -m unittest discover -s tests` and `uv run goc validate` pass
worker: {who: "claude[bot]", where: main}
---

# closure_on_integration checks the primary checkout, not the worktree being closed

## Location

`_enforce_closure_on_integration_or_exit` (`goc/engine.py:6306`): the tree
its `git fetch` and `git merge-base` run in (`goc/engine.py:6329`).

## What was broken

Before the fix, the check ran git in the deck's tree:

```python
    git_cwd = str(DECK_ROOT)
```

```python
    check = subprocess.run(
        ["git", "merge-base", "--is-ancestor", "HEAD", "origin/main"],
        capture_output=True,
        cwd=git_cwd,
        check=False,
    )
```

Under `worktree_deck: shared`, `DECK_ROOT` is the primary working tree, so
`HEAD` was the primary's HEAD. The engine's own model puts the code being
closed somewhere else. `_resolve_project_roots` (`goc/engine.py:234`) says:
"there `deck_root` is the primary tree, while the code being worked on is the
linked worktree's own checkout, so `repo_root` is that tree's top level".
Attest's automated checks already ran with `cwd=str(REPO_ROOT)`
(`goc/engine.py:6783`).

## Why it matters

The check exists so that `done` means "visible to every participant". In
shared mode it asked that question about the wrong checkout. Unmerged work on
a worktree branch closed with exit 0. A worktree whose work had already
reached `origin/main` was refused whenever the primary held one local unpushed
commit. That is the usual state right after a claim, because under shared
mode the claim auto-commits in the primary. Sibling defects in the same check:
[closure-on-integration-check-silently-skips-on-non-origin-main-repos](../closure-on-integration-check-silently-skips-on-non-origin-main-repos/)
and
[closure-on-integration-check-only-runs-for-done-not-disproved-or-superseded](../closure-on-integration-check-only-runs-for-done-not-disproved-or-superseded/).
The closed
[goc-move-runs-git-operations-in-the-wrong-tree-under-shared-deck-worktree-mode](../goc-move-runs-git-operations-in-the-wrong-tree-under-shared-deck-worktree-mode/)
sent deck-file git operations to `DECK_ROOT`. This call does not operate on
deck files: it asks whether the code was integrated. Refs are shared between
worktrees, so it does not matter which tree runs the `git fetch`. Only the
`HEAD` being tested does.

## Empirical evidence

`reproduce.py` automates the recipe an audit-deck hunter first ran by hand.
Each scenario builds its own bare `origin.git`, a primary on `main` holding the
deck (`worktree_deck: shared`, `closure_on_integration: true`) and a linked
worktree on `feature`. It claims the card from the worktree, which
auto-commits the claim in the primary's deck. Before each `goc done`, git
itself is asked which HEAD is on `origin/main`, and a control without a
worktree proves the check runs at all. The script exits 2 when the recipe
breaks: the control closes, the check warns and skips, or the claim misses
the primary's deck.

Output on `main` at `43ae34a1`, before the fix (stderr lines omitted), exit 1:

```
control (no worktree, unpushed claim): worktree HEAD on origin/main: n/a; primary HEAD on origin/main: False
  goc done (from primary): exit 2, card status 'active'
unmerged worktree work: worktree HEAD on origin/main: False; primary HEAD on origin/main: True
  goc done (from wt): exit 0, card status 'done'
integrated worktree work: worktree HEAD on origin/main: True; primary HEAD on origin/main: False
  goc done (from wt): exit 2, card status 'active'

DEFECT FIRES: under worktree_deck: shared the check tests the primary's HEAD:
  - goc done closed unmerged worktree work (card status 'done')
  - goc done refused worktree work already on origin/main
```

After the fix, exit 0. The control still refuses:

```
unmerged worktree work: worktree HEAD on origin/main: False; primary HEAD on origin/main: True
  goc done (from wt): exit 2, card status 'active'
integrated worktree work: worktree HEAD on origin/main: True; primary HEAD on origin/main: False
  goc done (from wt): exit 0, card status 'done'

OK: under worktree_deck: shared the check tests the worktree's HEAD.
```

## Fix

`_enforce_closure_on_integration_or_exit` runs its fetch and
`git merge-base --is-ancestor HEAD origin/main` in `REPO_ROOT`, the checkout
holding the work being closed, where attest's automated checks run too.
`REPO_ROOT` equals `DECK_ROOT` everywhere except under the shared-deck
redirect, so no other layout changes. The function's docstring records why.

`tests/test_closure_on_integration_shared_worktree.py` pins it. Two
end-to-end tests run the unmerged and the integrated scenario through the
checked-out engine's launcher, each first asserting git's own answer for both
HEADs. A unit test asserts that `git merge-base` runs in `REPO_ROOT` when the
two roots differ. All three fail on the pre-fix engine. The module creates a
bare origin, so `tests/test_bare_repository_fixtures_name_their_git_dir.py`
runs it under `safe.bareRepository=explicit`, and its isolated git config
carries that setting itself.

The shipped docs (`goc/templates/game_of_cards/config.yaml`,
`goc/templates/skills/kickoff/reference.md`) say the check tests "HEAD"
without naming a tree. After the fix that reads as the checkout `goc done`
runs in, so they needed no change.
