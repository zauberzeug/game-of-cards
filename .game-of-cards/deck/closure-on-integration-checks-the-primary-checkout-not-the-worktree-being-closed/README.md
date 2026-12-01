---
title: closure-on-integration-checks-the-primary-checkout-not-the-worktree-being-closed
summary: "Under worktree_deck: shared, goc done runs git merge-base --is-ancestor HEAD origin/main in DECK_ROOT, the primary working tree, while the work being closed lives in the linked worktree (REPO_ROOT). Unmerged worktree work therefore closes, and integrated work is refused whenever the primary carries an unpushed commit. UNVERIFIED: a hunter reproduced both directions with scratch remotes; no reproduce.py yet."
status: active
stage: null
contribution: medium
created: "2026-11-30T01:05:56Z"
closed_at: null
human_gate: none
advances: []
advanced_by: []
tags: [bug, api-contract, unverified]
definition_of_done: |
  - [ ] TDD: reproduce.py builds a bare origin, a primary checkout on `main` and a linked worktree on a feature branch under `worktree_deck: shared`. It shows `goc done` in the worktree closing unmerged work, and refusing integrated work while the primary holds an unpushed commit. It exits 1 before the fix (drop `unverified` then), or the recipe disproves it and the card flips to `disproved`.
  - [ ] TDD: under shared mode the reachability check tests the worktree's HEAD (`REPO_ROOT`), the tree attest's automated checks already run in
  - [ ] PROCESS: `uv run python -m unittest discover -s tests` and `uv run goc validate` pass
worker: {who: "claude[bot]", where: main}
---

# closure_on_integration checks the primary checkout, not the worktree being closed

## Location

`goc/engine.py:6257-6276`, in `_enforce_closure_on_integration_or_exit`
(`goc/engine.py:6243`).

## Hypothesis (verbatim quote)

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
`HEAD` is the primary's HEAD. The engine's own model puts the code being
closed somewhere else. `_resolve_project_roots` (`goc/engine.py:196-209`)
says: "there `deck_root` is the primary tree, while the code being worked on
is the linked worktree's own checkout, so `repo_root` is that tree's top
level". Attest's automated checks already run with `cwd=str(REPO_ROOT)`
(`goc/engine.py:6675`).

## Why it matters

The check exists so that `done` means "visible to every participant". In
shared mode it asks that question about the wrong checkout. Unmerged work on
a worktree branch closes with exit 0. A worktree whose work already reached
`origin/main` is refused whenever the primary has one local unpushed commit,
which is the usual state right after an auto-committed claim. Sibling defects
in the same check:
[closure-on-integration-check-silently-skips-on-non-origin-main-repos](../closure-on-integration-check-silently-skips-on-non-origin-main-repos/)
and
[closure-on-integration-check-only-runs-for-done-not-disproved-or-superseded](../closure-on-integration-check-only-runs-for-done-not-disproved-or-superseded/).
The closed
[goc-move-runs-git-operations-in-the-wrong-tree-under-shared-deck-worktree-mode](../goc-move-runs-git-operations-in-the-wrong-tree-under-shared-deck-worktree-mode/)
sent deck-file git operations to `DECK_ROOT`. This call does not operate on
deck files: it asks whether the code was integrated. Refs are shared between
worktrees, so it does not matter which tree runs the `git fetch`. Only the
`HEAD` being tested does.

## Why deferred (unverified)

An audit-deck hunter agent (general-purpose) surfaced this and reproduced
both directions with scratch remotes: a bare origin, a primary checkout on
`main`, and a linked worktree on `feature`.

- Shared mode with an unmerged worktree branch: `goc done ship-feature`
  exited 0.
- The same setup without shared mode: the closure_on_integration ERROR,
  exit 2.
- Worktree work pushed to main, but the primary one commit ahead: the
  same ERROR, exit 2.

The filing pass verified the code path by reading it. It had no budget for
a reproduce.py this round.

## Falsification recipe

1. `git init --bare origin.git`, clone it to `primary/`, commit, and push
   `main`. Scaffold a deck there with `workflow.worktree_deck: shared` and
   `workflow.closure_on_integration: true`.
2. `git -C primary worktree add ../wt -b feature`. Commit unpushed work in
   `wt`. File, author and claim a gate-`none` card from `wt`, and tick its
   DoD.
3. Run `goc done <card>` from `wt`. The hypothesis holds if it exits 0 while
   `git -C wt merge-base --is-ancestor HEAD origin/main` exits 1.

If `goc done` refuses there, flip the card to `disproved`.
