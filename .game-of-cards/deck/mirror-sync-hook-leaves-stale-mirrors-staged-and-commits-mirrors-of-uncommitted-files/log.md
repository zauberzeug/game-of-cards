## 2026-12-21T00:56:29Z — Filed by the 2026-12-21 audit-deck pass

Found by reading the sync hook's staging step against AGENTS.md §
"Parallel-Agent Commit Safety". The section prescribes `git commit -- <path>`,
and goc's `_git_auto_commit` commits the same way. The hook stages with a plain
`git add`, so the question was which index that `git add` writes during a
partial commit. A minimal hook in a scratch repo answered it: the temporary
one. Two scenarios followed, and both reproduced against this repo's real
hook entry in a shallow clone.

Re-run with pre-commit 4.7.0 (`uvx --from pre-commit`) and the repo's own
`.pre-commit-config.yaml`. The framework changes neither scenario. A's template
change is part of the commit, and B's source is untracked, which the framework
never stashes. The framework added a third symptom: the first commit made from
the index after A aborts inside pre-commit's stash restore and takes the
checkout's other unstaged edits out of the working tree. The evidence section
quotes that run.

The probe phase was clean: 1634 tests passed and `goc validate` exited 0. The
regression suite never installs a pre-commit hook. Dedup covered the deck for
the temporary index, partial commits, `GIT_INDEX_FILE`, the pre-commit stash
messages, and cards naming both the sync script and pathspec commits. The
nearest cards (the failed-auto-commit phantom stage, the pathspec auto-commit
fix, the `always_run` fix and the prune-direction card) are cross-linked in the
README with how each differs.

Filed at `human_gate: none` with the recommended fix (mirror from the index
being committed; on a partial commit refuse with the paths instead of staging)
and the simpler refuse-on-untracked alternative named, per the runner's
instruction. Raise the gate if the alternative is preferred.
