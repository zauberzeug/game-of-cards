---
title: mirror-sync-hook-leaves-stale-mirrors-staged-and-commits-mirrors-of-uncommitted-files
summary: "The sync-plugin-assets pre-commit hook regenerates mirrors from the working tree and git-adds them into whatever index the running commit uses. On the pathspec commits AGENTS.md prescribes, that is git's temporary index, so the shared index keeps the old mirror blobs: AGENTS.md reads them as another agent's commit window, and they crash the next plain commit's pre-commit run. And any commit, a goc claim included, carries mirrors of an untracked source it does not contain, so its tree fails goc validate and the CI drift check."
status: active
stage: null
contribution: high
created: "2026-12-21T00:52:50Z"
closed_at: null
human_gate: none
advances: []
advanced_by: []
tags: [bug, infra]
definition_of_done: |
  - [ ] TDD: `reproduce.py` exits zero. After `git commit -- <template>`, `git diff --cached --name-only` lists no mirror path. A `goc status <card> active` claim made while a source under `goc/` is untracked commits nothing outside the card. HEAD passes `sync_plugin_assets.py --check` in both scenarios.
  - [ ] TDD: a regression test in `tests/` installs the hook entry as a git pre-commit hook in a scratch clone and asserts both scenarios. It fails on the current `scripts/sync_plugin_assets.py`.
  - [ ] TDD: the control stays green. A template edit committed from the index (plain `git commit`) lands the template and every mirror in one commit and leaves the index clean. If the fix refuses instead of staging on a pathspec commit, the test asserts the refusal names the mirror paths, and that a retry with those paths lands them and leaves `git diff --cached` empty.
  - [ ] EMPIRICAL: with the real framework installed in a scratch clone (`uvx --from pre-commit pre-commit install`), a pathspec template commit followed by a plain commit neither aborts with `patch does not apply` nor takes unstaged edits out of the working tree. The verdict is recorded in log.md.
  - [ ] MECHANICAL: AGENTS.md § "Parallel-Agent Commit Safety", § "Skill and hook files have two copies" (`AGENTS.md:251-262`), the plugin-assets paragraph (`AGENTS.md:423-426`) and the script's module docstring (`scripts/sync_plugin_assets.py:13-18`) state which sources the hook mirrors and what it does under a pathspec commit.
  - [ ] PROCESS: `uv run python -m unittest discover -s tests`, `uv run goc validate` and `uv run python scripts/sync_plugin_assets.py --check` all pass.
worker: {who: "claude[bot]", where: main}
---

# The mirror-sync pre-commit hook leaves stale mirrors staged and commits mirrors of uncommitted files

## Location

- `scripts/sync_plugin_assets.py:588-592` — pre-commit mode. `_compute_changes()`
  rewrites every mirror that differs from its source on disk, then stages what it
  wrote:

  ```python
  changed = _compute_changes()
  if changed:
      rel = [str(p.relative_to(ROOT)) for p in changed]
      subprocess.run(["git", "add", "--"] + rel, check=True, cwd=ROOT)
  ```

- `scripts/sync_plugin_assets.py:285` (`_sync_dir`) and `:396`
  (`_sync_codex_skill_tree`) — the sources are `src.rglob("*")`, the working
  tree. An untracked file under `goc/` or `goc/templates/` is mirrored like a
  committed one.
- `.pre-commit-config.yaml:26-31` — the `sync-plugin-assets` hook. It has had
  `always_run: true` since `a979cac1`, so it fires on deck-only commits too.
- `goc/engine.py:6091-6111` — `_git_auto_commit` stages the card's paths, then
  runs `git commit -m <message> -- <paths>`. It has committed with a pathspec
  since `ff082c90`, which keeps other agents' staged files out of card commits.

## What's broken

`git commit -- <paths>` is a *partial* commit. Git builds a temporary index
from HEAD plus `<paths>`, runs the pre-commit hook with `GIT_INDEX_FILE`
pointing at it, and writes the commit from it. The real index, the one every
agent on the checkout shares, receives only `<paths>`. A `git add` inside the
hook therefore lands in the commit but never in the shared index. Separately,
the hook derives mirrors from whatever is on disk, not from the content being
committed. Two failures follow.

**A. Every template edit committed the way AGENTS.md prescribes leaves its
mirrors staged backwards.** AGENTS.md § "Parallel-Agent Commit Safety"
(`AGENTS.md:554-556`) says to "commit with an explicit pathspec:
`git commit -- <path>...`". § "Skill and hook files have two copies"
(`AGENTS.md:255-258`) says editing the template is enough because the hook
"regenerates those mirrors from the templates on every commit and stages them
automatically". Following both, `git add goc/templates/skills/deck/SKILL.md;
git commit -- goc/templates/skills/deck/SKILL.md` gives a correct commit
(template plus four mirrors). But the shared index still holds every mirror's
pre-commit blob. `git status` shows `MM` on each mirror, and
`git diff --cached --name-only` lists them. Later pathspec commits start their
temporary index from HEAD, so they never clear the entries. Two things break:

- **A collision signal nobody can clear.** The same section
  (`AGENTS.md:544-547`) defines exactly this as the collision signal: "before
  staging, run `git diff --cached --name-only`. If it lists files you did not
  stage, another agent is in its commit window; wait with a short backoff or
  surface the collision instead of pushing through." The next agent that
  follows the rule waits for a commit that never comes.
- **The next commit from the index fails.** The trigger is a plain
  `git commit`. With pre-commit installed, the framework stashes the
  stale-blob-to-worktree difference as an unstaged change. The hook then
  rewrites and stages the mirrors, and the stash no longer applies. pre-commit
  aborts with `An unexpected error has occurred: CalledProcessError ... patch
  does not apply`, and the commit does not land. Every other unstaged edit in
  the checkout went into the same stash, so it leaves the working tree too. It
  survives only in `~/.cache/pre-commit/patch*`. With `--no-verify` the same
  commit lands and silently reverts the mirrors in HEAD to their old content,
  which fails CI's drift check.

**B. A commit carries mirrors of a source it does not contain.** When a
source file under `goc/` is untracked, for example a skill another agent is
still writing, `_sync_dir` mirrors it. The hook stages the copies into
whatever commit is running. This does not depend on the pathspec: a plain
commit does it as well. The pre-commit framework never stashes untracked
files, so installing it does not help. Since the hook gained
`always_run: true`, goc's own deck-only auto-commits run it as well. A
`goc status <card> active` claim, whose commit message names only the card,
ships `claude-plugin/skills/…`, `codex-plugin/skills/…`, `.claude/skills/…`
and `.codex/skills/…` copies of the unfinished file. The committed tree fails
`goc validate` (plugin mirror drift) and the CI step
`uv run python scripts/sync_plugin_assets.py --check` (`ci.yml:84`). With
`workflow.claim_push` on, the claim push publishes that tree at once. This
breaks AGENTS.md's claim for the pathspec (`AGENTS.md:555-556`): "The
pathspec is the last guard against accidentally bundling unrelated staged
files". The hook stages after the pathspec is chosen, so that guard covers
nothing the sync touches. The script's docstring (`scripts/sync_plugin_assets.py:13`)
says it "stages the changes so they're included in the same commit". That is
true of the commit, but the docstring says nothing about the index the stage
lands in or about which sources it reads.

## Empirical evidence

`reproduce.py` works in a throwaway shallow clone of HEAD with no remote. It
copies in the working tree's `scripts/sync_plugin_assets.py` and installs a
plain git pre-commit hook that runs that script, which is the hook's entry
without `uv run`. Then it runs a control and the two scenarios. Exit 1 while
either scenario reproduces:

```
Control. template edit committed with plain `git commit`
   commit exit 0; HEAD carries 5 path(s); staged afterwards: none
A. template edit committed with `git commit -- <template>`
   commit exit 0; HEAD carries 5 path(s): .claude/skills/deck/SKILL.md, .codex/skills/deck/SKILL.md, claude-plugin/skills/deck/SKILL.md, codex-plugin/skills/deck/SKILL.md, goc/templates/skills/deck/SKILL.md
   staged afterwards, never staged by the author: ['.claude/skills/deck/SKILL.md', '.codex/skills/deck/SKILL.md', 'claude-plugin/skills/deck/SKILL.md', 'codex-plugin/skills/deck/SKILL.md']
     .claude/skills/deck/SKILL.md: index acbdbe69 = the pre-commit blob, HEAD 2e7437e1
     .codex/skills/deck/SKILL.md: index 53b9ad42 = the pre-commit blob, HEAD d86d0837
     claude-plugin/skills/deck/SKILL.md: index acbdbe69 = the pre-commit blob, HEAD 2e7437e1
     codex-plugin/skills/deck/SKILL.md: index 53b9ad42 = the pre-commit blob, HEAD d86d0837
   sync_plugin_assets.py --check on HEAD: exit 0
   [FAIL] the real index keeps the old mirror blobs (`git status`: MM)
B. untracked template file present while `goc status <card> active` auto-commits
   claim exit 0; HEAD subject: deck: sync-hook-probe-card open → active
   paths in the claim commit outside the card: ['.claude/skills/deck/scratch-note.md', '.codex/skills/deck/scratch-note.md', 'claude-plugin/skills/deck/scratch-note.md', 'codex-plugin/skills/deck/scratch-note.md']
   source goc/templates/skills/deck/scratch-note.md in the commit: False
   staged afterwards: ['.claude/skills/deck/scratch-note.md', '.codex/skills/deck/scratch-note.md', 'claude-plugin/skills/deck/scratch-note.md', 'codex-plugin/skills/deck/scratch-note.md']
   sync_plugin_assets.py --check on HEAD: exit 1
     ERROR: sync targets are out of sync with goc/ + goc/templates/:
       claude-plugin/skills/deck/scratch-note.md
       .claude/skills/deck/scratch-note.md
       codex-plugin/skills/deck/scratch-note.md
       .codex/skills/deck/scratch-note.md
     Fix: run `python scripts/sync_plugin_assets.py` and commit the result.
   [FAIL] the claim commit carries mirrors of a source it does not contain

2 of 2 scenarios reproduce
```

The control shows the pathspec is what separates A from a clean commit: the
same edit committed from the index leaves nothing staged.

Both scenarios also reproduce with the real framework. The run used
pre-commit 4.7.0 and this repo's own `.pre-commit-config.yaml`, installed
with `pre-commit install` in a scratch clone. In B, all four hooks passed, the
`goc status … active` claim printed `committed`, and on that commit
`goc validate` exited 1:

```
ERROR: plugin mirror drift: goc/templates/skills vs codex-plugin/skills: deck/scratch-note.md (only in codex-plugin/skills)
ERROR: plugin mirror drift: goc/templates/skills vs claude-plugin/skills: deck/scratch-note.md (only in claude-plugin/skills)
```

In A, a later unrelated `git commit -- n1.txt` left all four `MM` entries in
place. The clone then held an unrelated unstaged edit to `README.md`, and
`git add note.txt; git commit -m "plain commit"` ran without a pathspec. The
output below keeps the lines naming the failure, with blank lines dropped:

```
[WARNING] Stashed changes conflicted with hook auto-fixes... Rolling back fixes...
An unexpected error has occurred: CalledProcessError: command: ('/usr/lib/git-core/git', '-c', 'core.autocrlf=false', 'apply', '--whitespace=nowarn', '/home/runner/.cache/pre-commit/patch1797814556-30506')
return code: 1
    error: patch failed: .claude/skills/deck/SKILL.md:185
    error: .claude/skills/deck/SKILL.md: patch does not apply
    error: patch failed: .codex/skills/deck/SKILL.md:208
    error: .codex/skills/deck/SKILL.md: patch does not apply
    error: patch failed: claude-plugin/skills/deck/SKILL.md:185
    error: claude-plugin/skills/deck/SKILL.md: patch does not apply
    error: patch failed: codex-plugin/skills/deck/SKILL.md:208
    error: codex-plugin/skills/deck/SKILL.md: patch does not apply
exit=1
```

HEAD did not move and `note.txt` stayed staged. The `README.md` edit was gone
from the working tree (`grep -c` 0), and the patch file named above held it
(`grep -c` 1). In a second clone in the same `MM` state,
`git commit --no-verify` of `note.txt` landed. It removed the probe line from
all four mirrors in HEAD while the template kept it, and
`sync_plugin_assets.py --check` on that commit exited 1, naming the four
mirrors.

On a plain commit the hook sees `GIT_INDEX_FILE=.git/index`; on
`git commit -- <path>` it sees `.git/next-index-<pid>.lock`, the temporary
index; on `commit -a` / `-i` it sees `.git/index.lock`. That difference
decides where the hook's `git add` lands.

## Why it matters

- **Who runs into it.** Anyone with `pre-commit install` in this repo.
  AGENTS.md and CONTRIBUTING.md both describe the hook as running on every
  commit. The autonomous GitHub runs install no pre-commit hooks (see
  [pull-card-workflow-skips-pre-commit-so-bot-commits-bypass-goc-validate](../pull-card-workflow-skips-pre-commit-so-bot-commits-bypass-goc-validate/)),
  so this happens on maintainer machines and in local agent sessions. That is
  exactly the shared local `main` that § "Parallel-Agent Commit Safety" was
  written for.
- **A needs no mistake.** The documented workflow is the trigger: edit only
  the template, as the script's docstring says ("editing only
  `goc/templates/skills/foo/SKILL.md` is enough"), and commit with the
  pathspec AGENTS.md asks for.
- **B turns a card claim into a CI-red commit** whose diff gives no reason
  for the mirrors in it. The fault lands on whoever claimed, not on the agent
  whose untracked file was swept in.
- **Same symptom, different cause:**
  [failed-auto-commit-leaves-card-files-staged-in-the-shared-git-index](../failed-auto-commit-leaves-card-files-staged-in-the-shared-git-index/)
  also leaves phantom staged entries in the shared index, from a different
  mechanism (a rejected auto-commit's `git add` is never undone). The fixes
  are independent.
- **How it became reachable:**
  [deck-auto-commit-sweeps-unrelated-staged-files-into-card-commits](../deck-auto-commit-sweeps-unrelated-staged-files-into-card-commits/)
  made goc's auto-commit a pathspec commit (correctly), and
  [commits-touching-only-generated-mirrors-skip-every-pre-commit-hook](../commits-touching-only-generated-mirrors-skip-every-pre-commit-hook/)
  made the sync run on every commit (correctly). Each fix was right on its
  own; together they route goc's claim commits through a hook that stages
  from the disk.
- **Other cards on the same hook:**
  [sync-plugin-assets-deletes-user-authored-skills-and-hooks-from-dogfood-dirs](../sync-plugin-assets-deletes-user-authored-skills-and-hooks-from-dogfood-dirs/)
  covers the hook's prune direction, which deletes files that have no
  template source. That is an ownership question, separate from this one.

## Fix

Recommended: have the hook mirror what is being committed, and stop it
staging into an index the author cannot see.

1. **Mirror from the index, not the disk.** In pre-commit mode, read the
   sources from the index the hook runs against. `git ls-files -s -- goc/`
   lists them and `git cat-file blob <sha>` reads them. Both honour
   `GIT_INDEX_FILE`, so under a pathspec commit they read the commit's own
   temporary index. An untracked or unstaged source then never reaches a
   mirror, which closes B. `--check` keeps reading the disk, which is what CI
   checks out.
2. **On a partial commit, refuse instead of staging.** When the mirrors the
   commit needs differ from the mirrors it contains, write them to the
   working tree. Then exit 1 naming the paths to add to the pathspec, the
   contract pre-commit already applies to formatter hooks. The author re-runs
   `git commit -- <template> <mirrors…>`, and the shared index ends up
   holding exactly what HEAD holds, which closes A. A commit made from the
   real index (`GIT_INDEX_FILE` names `git rev-parse --git-path index`, or
   its lock) can keep auto-staging: that index is the shared one.
3. Update AGENTS.md and the script's docstring to match (DoD, MECHANICAL).

Alternative: keep the working-tree derivation but refuse whenever a source
under `goc/` is untracked or differs from the index being committed. That is
simpler, but every unrelated commit, goc's auto-commits included, would then
fail while any agent has a new file under `goc/`. That turns B into
auto-commit failures, the shape of the failed-auto-commit card above. Raise
the gate if that trade-off is preferred.
