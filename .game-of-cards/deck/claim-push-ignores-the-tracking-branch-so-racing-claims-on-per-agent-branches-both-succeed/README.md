---
title: claim-push-ignores-the-tracking-branch-so-racing-claims-on-per-agent-branches-both-succeed
summary: "With workflow.claim_push on, goc status <title> active ran git push origin <local branch name>, while the shipped config template and claim_push_enabled promised a push to the remote tracking branch. Two agents on per-agent branches that both track origin/main each created a same-named side branch on the remote, both printed pushed, and neither was refused while origin/main still said open; a clone whose remote is not named origin failed every claim with exit 2. Fixed: the claim goes to the branch's upstream (git push <remote> HEAD:<merge ref>, then fetch, rebase and the racing-worker lookup on its remote-tracking ref), and the success and claim-race lines name it; a branch with no remote upstream still pushes to origin/<branch> and says so."
status: done
stage: null
contribution: medium
created: "2026-12-07T00:51:36Z"
closed_at: "2026-12-07T05:06:00Z"
human_gate: none
advances:
  - doc-accuracy-guards-are-opt-in-per-claim-and-new-doc-facts-keep-missing-them
advanced_by: []
tags: [bug, api-contract]
definition_of_done: |
  - [x] TDD: `reproduce.py` exits zero — no claim prints `pushed` while its tracking branch on the remote still holds `status: open`, and a clone whose `main` tracks `upstream/main` claims with exit 0 and lands the claim on `upstream/main`.
  - [x] TDD: a regression test under `tests/` runs the claim on scratch remotes in three topologies — `main` tracking `origin/main` (the stale second claimer still exits 2), two per-agent branches tracking `origin/main` (the second claimer exits 2 and the remote gains no `agent-*` branch), and `main` tracking `upstream/main` (exit 0, claim visible on `upstream/main`) — and fails on the current engine.
  - [x] MECHANICAL: `_git_claim_push_with_retry` resolves its push, fetch, rebase and racing-worker lookup from the branch's upstream (`@{u}`) rather than the literal `origin` and the local branch name; the success line and the claim-race message name the remote branch the claim was compared against.
  - [x] MECHANICAL: the `claim_push_enabled` docstring, the `goc/templates/game_of_cards/config.yaml` comment and `goc/templates/skills/kickoff/reference.md` § Multi-team coordination opt-ins state where the claim goes, including what happens on a branch with no upstream.
  - [x] MECHANICAL: this card's row in the instance list of `doc-accuracy-guards-are-opt-in-per-claim-and-new-doc-facts-keep-missing-them` names the guard test and the closure date.
  - [x] PROCESS: `uv run python -m unittest discover -s tests` and `uv run goc validate` pass; the plugin engine mirrors are synced.
worker: {who: "claude[bot]", where: main}
---

# claim_push publishes claims to `origin/<local branch>`, not the branch's tracking branch

## Location

As filed, at `bbda6dea`; the applied change is in § Fix.

- `goc/engine.py:6382-6480` — `_git_claim_push_with_retry`. The push target
  is assembled from the literal remote `origin` and the local branch name
  from `git rev-parse --abbrev-ref HEAD` (`:6394-6404`). The two feed the
  push (`:6406-6415`), the fetch (`:6417-6429`), the rebase (`:6431-6437`),
  the racing-worker lookup and refusal text (`:6443-6463`) and the retry
  push (`:6466-6475`).
- `goc/engine.py:6367-6379` — `claim_push_enabled`, whose docstring states
  the contract the code does not keep.
- Called from `_cmd_status` at `goc/engine.py:7268`, after the claim commit.
- Contract text: `goc/templates/game_of_cards/config.yaml:34-41` (shipped to
  every consumer by `goc install`), `goc/templates/skills/kickoff/reference.md:70-78`,
  `goc/templates/skills/deck/reference.md:93-95`,
  `goc/templates/skills/deck/SKILL.md:49-50`, `ABOUT.md:34`,
  `DECK_LOCATION.md:44`.

## What's broken

The docs say where a claim goes. The shipped config template:

```yaml
  # claim_push: true        # uncomment for multi-human / multi-agent setups.
  #                         # When set, `goc status <title> active` pushes the
  #                         # claim commit to the remote tracking branch and
  #                         # retries once on non-fast-forward; if a rebase
  #                         # conflict reveals a concurrent claim, the command
  #                         # aborts with the racing worker's identity.
```

`claim_push_enabled`'s docstring repeats it: "pushes the claim commit to the
remote tracking branch and retries once on non-fast-forward". The kickoff
reference recommends the option for teams that "work the same deck across
branches", and the deck skill, `ABOUT.md` and `DECK_LOCATION.md` all promise
that it "refuses a later conflicting claimer". The closed design card
[design-claim-protocol-with-branch-and-author-metadata](../design-claim-protocol-with-branch-and-author-metadata/)
states the invariant the option exists to keep: "A claim must always land on
main (so all participants see it)."

The code pushes somewhere else:

```python
    branch_proc = subprocess.run(
        ["git", "rev-parse", "--abbrev-ref", "HEAD"], ...)
    branch = branch_proc.stdout.strip()
    ...
    push = subprocess.run(
        ["git", "push", "origin", branch], ...)
    if push.returncode == 0:
        print("  pushed")
        return True
    fetch = subprocess.run(
        ["git", "fetch", "--quiet", "origin", branch], ...)
    ...
    rebase = subprocess.run(
        ["git", "rebase", f"origin/{branch}"], ...)
```

A refspec without `:<dst>` updates the remote ref of the same name, so the
claim lands on `origin/<local branch name>`. That is the tracking branch in
exactly one topology: the remote is called `origin` and the local branch has
its upstream's name. Two common topologies break it.

1. **Per-agent branches.** Each agent works on its own branch created from
   `origin/main` (`git switch -c agent-a --track origin/main`, or
   `git worktree add -b agent-a ... origin/main`). The branch's upstream is
   `origin/main`, but the claim is pushed to a new remote branch `agent-a`.
   The second agent's push goes to `agent-b`, creates it, and succeeds. Both
   claims print `pushed`, neither is refused, and `origin/main`, the branch
   both agents pull from, still holds `status: open`.
2. **A remote not named `origin`.** `git clone -o upstream ...` gives `main`
   tracking `upstream/main`. The push names `origin`, the push and the fetch
   both fail, and every claim exits 2 with `push failed and fetch failed:
   fatal: 'origin' does not appear to be a git repository`. The local claim
   commit has already landed, so the card is half-claimed.

## Empirical evidence

`uv run python .game-of-cards/deck/claim-push-ignores-the-tracking-branch-so-racing-claims-on-per-agent-branches-both-succeed/reproduce.py`
on `bbda6dea`:

```
control   (both clones on main -> origin/main): first claim exit 0, origin/main now says 'active'; stale second claim exit 2 (claim race: True)
per-agent (agent-a, agent-b -> origin/main): claim A exit 0 pushed=True, origin/main then says 'open'; claim B exit 0 pushed=True, origin/main then says 'open'; branches the claims created on the remote: agent-a, agent-b
[FAIL] per-agent: a claim reports 'pushed' while its tracking branch origin/main still holds status: open — the second claimer is never refused
non-origin (main -> upstream/main): claim exit 2, upstream/main now says 'open'; first stderr line: push failed and fetch failed: fatal: 'origin' does not appear to be a git repository
[FAIL] non-origin: the claim fails although its tracking branch upstream/main is reachable
DEFECT CONFIRMED: claim_push targets origin/<local branch>, not the remote tracking branch
```

The control shows the protocol itself works: when both clones sit on `main`,
the stale second claimer is refused with `claim race`. The per-agent and
non-origin scenarios differ from it only in the branch's name or the
remote's name, and git confirms each clone's `@{u}` before the claim.

With the fix applied (§ Fix), the same script exits 0: claim B exits 2 with
`claim race`, the remote gains no `agent-*` branch, and the `upstream`
clone's claim lands on `upstream/main`:

```
control   (both clones on main -> origin/main): first claim exit 0, origin/main now says 'active'; stale second claim exit 2 (claim race: True)
per-agent (agent-a, agent-b -> origin/main): claim A exit 0 pushed=True, origin/main then says 'active'; claim B exit 2 pushed=False, origin/main then says 'active'; branches the claims created on the remote: (none)
non-origin (main -> upstream/main): claim exit 0, upstream/main now says 'active'; first stderr line: (no stderr)
OK: every claim reaches its remote tracking branch or stops reporting success
```

Exit codes: 1 while the defect fires, 0 once it does not, 2 if the control
fails or a clone does not track what its scenario says.

## Why it matters

`claim_push` is the only engine mechanism that detects a claim race.
`DECK_LOCATION.md:44`: "Without `claim_push`, nothing detects the race." A
team enables it for the setup `ABOUT.md:34` calls the default mode, "N
sessions + M scheduled agents". Such agents often run on per-session or
per-worktree branches, and on those branches the protection does nothing
while reporting `pushed`. The `worker.where` field records the claim's branch
precisely because claims are expected off `main`.

Reachability takes no unusual input. A per-agent branch tracking
`origin/main` is what `git switch -c <name> origin/main` and
`git worktree add -b <name> <path> origin/main` create by default
(`branch.autoSetupMerge`). The `upstream` remote name comes from
`git clone -o upstream`, or from any remote added under another name.

The second shape fails loudly but leaves a half-done claim behind: the card
is `active` and committed locally, `goc status` exits 2, and the message
blames the fetch.

The regression suite does not see it. `tests/test_deck_location_claim_rows.py`
and `tests/test_claim_race_reassurance.py` run the protocol only with clones
on `main` and a remote named `origin`, the one topology where the literal and
the tracking branch agree.

Instance of the doc-accuracy family, as its forty-fourth instance:
[doc-accuracy-guards-are-opt-in-per-claim-and-new-doc-facts-keep-missing-them](../doc-accuracy-guards-are-opt-in-per-claim-and-new-doc-facts-keep-missing-them/).
The documented target was already under a run-it guard, but the guard's fixtures
use only the topology where `origin/<branch>` and the tracking branch coincide.

Related, not duplicates:

- [closure-on-integration-check-silently-skips-on-non-origin-main-repos](../closure-on-integration-check-silently-skips-on-non-origin-main-repos/)
  is the sibling opt-in with the same hardcoded-`origin` shape. It pins
  closure to `origin/main` and is parked on choosing the canonical branch.
  Its option 2 rejects `@{u}` *for closure*, because "my branch's upstream"
  is not "integrated to main". For a claim the opposite holds: the claim
  must reach the place the other workers pull from, and that is their
  upstream. The two fixes need not wait on each other.
- [claim-push-calls-any-failed-rebase-a-claim-race-and-advises-a-reset](../claim-push-calls-any-failed-rebase-a-claim-race-and-advises-a-reset/)
  and
  [claim-push-reports-success-when-rebase-drops-identical-racing-claim](../claim-push-reports-success-when-rebase-drops-identical-racing-claim/)
  are about how the function reads the rebase result, not where it pushes.
  A fix here changes the ref they compare against but not their defects.
- [parallel-agents-double-close-cards-because-claim-protections-are-disabled](../parallel-agents-double-close-cards-because-claim-protections-are-disabled/)
  decides whether this repo turns `claim_push` on. Its agents work on local
  `main`, the topology that works, so this finding does not change its
  options.

## Decision (rubric-derived)

- **Choice:** push the claim to the current branch's upstream. Use the remote
  from `branch.<name>.remote` and the destination from `branch.<name>.merge`,
  as in `git push <remote> HEAD:<merge-ref>`. Fetch that ref and rebase onto
  `@{u}`. Read the racing worker from `@{u}:<card>/README.md` and name that
  ref in the success and refusal lines. On a branch with no upstream, keep
  today's `origin <branch>` push and say where the claim went.
- **Principle:** the documented contract governs. The config template and
  `claim_push_enabled` name the remote tracking branch, and the design card's
  invariant needs the claim where every participant reads. The audit mindset
  presumes the code drifted, not the docs.
- **Why it adds no new risk:** on the topology that works today (`main`
  tracking `origin/main`), the push already publishes every unpushed commit
  on the branch. Pushing `HEAD` to the upstream on the other topologies
  publishes the same commits, to the ref the docs name rather than to a side
  branch nobody reads. A protected upstream rejects the push, and the
  existing failure path reports it with exit 2. That is honest, where today
  the command reports `pushed`.
- **Primary sources (git 2.56.1 man pages):** git-rev-parse(1), on
  `@{upstream}`: "A branch B may be set up to build on top of a branch X
  (configured with branch.<name>.merge) at a remote R". `git rev-parse
  --abbrev-ref --symbolic-full-name @{u}` resolves it, and `reproduce.py`
  asks exactly that before each claim. git-push(1): "`<src>` without a `:<dst>` means to
  update the same ref as the `<src>`, unless the `remote.<repository>.push`
  configuration specifies a different `<dst>`". That rule is why today's push
  creates `agent-a`.

## Fix

Applied in `goc/engine.py`. A new `_claim_push_target` resolves the claim's
destination once, from the current branch's upstream: the remote from
`branch.<name>.remote`, the destination ref from `branch.<name>.merge`, and
the remote-tracking ref with its short name from `git for-each-ref`'s
`%(upstream)` and `%(upstream:short)`. `for-each-ref` maps the upstream even
before that ref exists locally, where `rev-parse @{u}` fails.
`_git_claim_push_with_retry` threads the result through every step:

- the push and the retry push run `git push <remote> HEAD:<merge ref>`;
- the fetch runs `git fetch --quiet <remote> <merge ref>`, which also
  refreshes the remote-tracking ref;
- the rebase and the racing-worker lookup read that remote-tracking ref
  (`refs/remotes/origin/main`), not `origin/<local branch>`;
- every line names the short name: `pushed to origin/main`,
  `pushed to origin/main (after rebase)`, `claim race — already claimed by
  'agent-a' on origin/main. … reset to origin/main …`, and
  `push to origin/main failed …`.

A branch with no upstream, with a local upstream (`branch.<name>.remote` is
`.`), or with an upstream no fetch refspec maps has no remote branch to
honour. It keeps the old destination, `origin/<branch>`, and the success
line says why: `pushed to origin/solo (solo has no remote upstream)`.
Whether such a claim should warn or refuse stays out of scope, as filed.

The contract texts now say where the claim goes: the `claim_push_enabled`
docstring, the shipped config template's comment (and this repo's own copy
of it in `.game-of-cards/config.yaml`) and
`goc/templates/skills/kickoff/reference.md` § Multi-team coordination
opt-ins. Each names the current branch's upstream, gives the per-agent
example and states the no-upstream fallback. The kickoff reference also
tells per-agent setups to give each branch an upstream.

Guard: `tests/test_claim_push_targets_the_upstream.py`
(`ClaimPushTargetsTheUpstreamTest`) claims on scratch bare remotes in five
topologies. The DoD's three are `main` tracking `origin/main` (the stale
second claimer still exits 2), two per-agent branches tracking `origin/main`
(the second claimer exits 2 and the remote gains no branch), and `main`
tracking `upstream/main` (exit 0, claim on `upstream/main`). Two more pin
the retry path and the fallback: a per-agent branch behind `origin/main`
lands after the rebase, beside the newer work, and a branch with no upstream
lands on `origin/solo` and says so. Git runs under a global config of the
test's own (an identity and `safe.bareRepository = explicit`), with no
system config. All five tests fail on the pre-fix engine.
