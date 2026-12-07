## 2026-11-16T02:03:00Z — Cite re-anchored by its prose

"the detached-HEAD branch (`goc/engine.py:6061`)" → `:6063`,
`if not branch or branch == "HEAD":`. The number has named the
`["git", "fetch", "--quiet", "origin", branch],` line since filing: at
`ab666138` the branch sat at 5166 and the cite said 5182, the fetch. Every
anchored pass carried it there faithfully; the prose names the branch.

## 2026-12-07T05:06:31Z — Staleness re-check

Commit `41ec6a02` (closing
`claim-push-ignores-the-tracking-branch-so-racing-claims-on-per-agent-branches-both-succeed`)
moved the claim push from `origin/<local branch>` to the current branch's
upstream. The defect here is unchanged: `_git_claim_push_with_retry` still
reads every non-zero `git rebase` exit as a claim race and still prescribes a
reset. Two facts this card's decision should weigh changed:

- The message now names the upstream, not `origin/<branch>`:
  `claim race — already claimed by '<who>' on origin/main. Your local claim
  commit is unpushed; reset to origin/main and pull a different card.` The
  rebase and the racing-worker lookup read the remote-tracking ref of the
  branch's upstream (`_claim_push_target`).
- The advice now reaches per-agent branches. A branch such as `agent-b`
  tracking `origin/main` used to push to its own `origin/agent-b`, where no
  other claimer raced, so the rebase path rarely ran there. It now pushes to
  and rebases onto `origin/main`, so a real race or any failed rebase prints
  `reset to origin/main` on that branch, and a reset there would also drop
  the branch's own unpushed work commits, not only the claim.

No gate change: the remedy wording is still this card's decision.
