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

## 2026-12-07T05:05:55Z — Closure

- **What changed**: `goc/engine.py` — new `_ClaimPushTarget` / `_claim_push_target` resolve a claim's destination from the current branch's upstream (`branch.<name>.remote`, `branch.<name>.merge`, `for-each-ref` `%(upstream)` / `%(upstream:short)`). `_git_claim_push_with_retry` pushes `HEAD:<merge ref>` to that remote, fetches that ref, rebases onto and reads the racing worker from its remote-tracking ref, and names the short upstream (`origin/main`) in the success, failure and claim-race lines. No upstream, a local one (`.`) or an unmapped one falls back to `origin/<branch>`, with `(<branch> has no remote upstream)` on the success line. The `claim_push_enabled` docstring, `goc/templates/game_of_cards/config.yaml` (and this repo's `.game-of-cards/config.yaml`) and kickoff `reference.md` § Multi-team coordination opt-ins state the target and the fallback. Mirrors synced; OpenClaw skills re-ported. The family card's instance row names the guard and the closure date.
- **Verification**: `reproduce.py` exited 1 before the fix (both per-agent claims `pushed` while origin/main said `open`, the remote gained `agent-a` and `agent-b`; the `upstream` clone exited 2) and exits 0 after (claim B exits 2 with `claim race`, no side branch; the `upstream` clone exits 0 with the claim on `upstream/main`). The new `tests/test_claim_push_targets_the_upstream.py` fails 5/5 on a `git archive` of the pre-fix tree (`d55189bc`) and passes 5/5 on the fix. Checked by hand: a branch tracking local `main` falls back with the note, and a linked worktree on a per-agent branch cut from `origin/main` claims on `origin/main`.
- **Consequence for a parked sibling**: per-agent branches tracking `origin/main` now race on `origin/main`, so the claim-race message's `reset to origin/main` advice, parked in `claim-push-calls-any-failed-rebase-a-claim-race-and-advises-a-reset`, can now fire there too. Its log gets a staleness re-check naming this closure's commit.
- **Audit**: no rubric configured; mechanical fix
- **Project impact**: n/a
- **Tests**: 1607 passed / 0 failed (`uv run python -m unittest discover -s tests`); `tests.test_claim_push_targets_the_upstream` 5/5; `uv run goc validate` exit 0; `scripts/sync_plugin_assets.py --check` and `scripts/port_skills_to_openclaw.py --check` clean.

## Closure verification (2026-12-07T05:05:57Z)

### Layer-3 (GoC DoD)

- [x] schema-validates — passes goc validate's per-card rules
- [x] advanced-by-closed — no advanced_by edges
- [x] dod-100-percent — 6/6 ticked
- [x] log-md-closure-entry — '## 2026-12-07T05:05:55Z — Closure' present
