## 2026-12-07T01:05:00Z — Filed by an audit-deck pass

Found by the filing pass's own hunt of the engine's mutation verbs. The
seam was `claim_push_enabled` / `_git_claim_push_with_retry`. Their
documented target ("the remote tracking branch") did not match the literal
`git push origin <branch>`. No existing card covered the push target. The
three open or closed claim-push cards are about how the rebase result is
read and about the docs' default-push wording.

`reproduce.py` exits 1 on `bbda6dea`. Its control (two clones on `main`)
still sees the race. A scratch copy of the engine that pushes to `@{u}`
makes it exit 0, so it can tell the two states apart.

Filed at `human_gate: none` with a `## Decision (rubric-derived)` section.
The config template and `claim_push_enabled` name the target, and the
design card's "a claim must always land on main" invariant agrees. The fix
widens nothing the same-name path does not already publish. The sibling
`closure-on-integration-check-silently-skips-on-non-origin-main-repos`
stays parked on its own question. Its rejection of `@{u}` is specific to
closure and does not carry over to claims.
