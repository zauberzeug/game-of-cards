
## 2026-12-07T05:07:30Z — Cross-reference: claim_push no longer hardcodes `origin`

Commit `41ec6a02` closed
[claim-push-ignores-the-tracking-branch-so-racing-claims-on-per-agent-branches-both-succeed](../claim-push-ignores-the-tracking-branch-so-racing-claims-on-per-agent-branches-both-succeed/),
the claim-side opt-in with the same hardcoded-`origin` shape. Claims now go to
the current branch's upstream (`_claim_push_target`: `branch.<name>.remote`,
`branch.<name>.merge`, `for-each-ref %(upstream)`), the way
[standup-underreports-closures-and-ignores-unpulled-remote-commits](../standup-underreports-closures-and-ignores-unpulled-remote-commits/)
moved to `@{u}` before it. That leaves `_enforce_closure_on_integration_or_exit`
as the engine's last literal `origin` / `main` pair.

The claim fix does not answer this card's question. A claim has to reach
where the other workers pull, which is their upstream. Closure asks whether
work is integrated to the canonical branch, and this card's option 2 rejects
`@{u}` for that reason. The resolver exists if an option needs a remote's name,
but the decision stays here.
