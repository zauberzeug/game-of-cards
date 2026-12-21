## 2026-05-26 — reclassified blocked → open + waiting_on: external

Reclassified off the `status: blocked` axis as part of the three-axis
migration (`migrate-existing-blocked-cards-to-open-or-waiting-overlay`).
This is an exogenous wait on an upstream OpenClaw release containing
the `alsoAllow` fix (PR #51388 or successor), not a card-blocks-card
dependency, so the shipped impediment overlay
(`waiting_on: external`) is the correct stored signal. The overlay
hides the card from the pull queue without overloading the progress
status; once OpenClaw ships the fix, `goc wait <title> --clear` and
re-pull to retest the remaining DoD items.

## 2026-05-10 — Slack sandbox first-class tool ENOENT follow-up

A Slack-thread retest found the first-class `goc` plugin tool can be visible but fail with `python3 ENOENT` in sandboxed Slack sessions, while the local CLI fallback works.

Likely cause: the plugin tool executes through OpenClaw's host-side plugin runtime and passes the agent-provided sandbox cwd (for example `/workspace`) into `runCommandWithTimeout(["python3", ...], { cwd })`. On the host, `/workspace` does not exist, so Node reports `spawn python3 ENOENT`; this is probably a cwd-path mismatch, not a missing Python binary. A local repro on the host confirms `spawnSync("python3", ..., { cwd: "/workspace" })` produces `ENOENT`.

Follow-up for the plugin-side fix: normalize sandbox paths such as `/workspace` to the corresponding host workspace before calling `runCommandWithTimeout`, or fall back to a known existing project directory when the requested cwd does not exist. Keep the sandbox CLI wrapper as a temporary fallback only.

## 2026-10-22T05:10:01Z — Upstream thread is dead; the external wait needs a re-check

- Absorbed the duplicate `openclaw-subagent-spawn-doesnt-project-plugin-tools` (filed 2026-05-09, same symptom, never linked to this card) via `supersedes`; the maintainer approved the retirement in a human session on 2026-10-22.
- Upstream state checked with `gh` today: openclaw/openclaw issue #23359 ("tools.subagents.tools.alsoAllow is accepted by schema but ignored at runtime") is CLOSED as completed since 2026-02-22 — before this card was filed — and PR #51388 ("fix(tool-policy): include alsoAllow entries in plugin tool allowlist") was closed **unmerged** on 2026-05-24.
- So the `waiting_on: external` overlay points at a thread that will not deliver a fix. Re-check against current OpenClaw: re-run the "## Retest recipe" on the newest release, and either close this card (fixed by another change), or find/open the live upstream issue and point the wait at it. The overlay is left unchanged until that re-check happens.

## 2026-12-21T02:07:19Z — Refine-deck stale-open check: the upstream picture is unchanged

The card has had no log entry for 60 days, so the hygiene pass re-read it.
The lead stands: nothing in this repo can fix it, because the defect is
OpenClaw's plugin-tool projection for subagents.

- Checked read-only with `gh` today: openclaw/openclaw PR #51388 is still
  closed unmerged (2026-05-24). Searching that repo's pull requests for
  `alsoAllow` returns tool-policy work merged through 2026-12-19. None of the
  matches names the subagent `alsoAllow` projection in its title, so nothing
  yet replaces the thread this overlay points at.
- The deciding check is still this card's "## Retest recipe" on a current
  OpenClaw release. It needs an OpenClaw host, which the hygiene runner does
  not have. The `waiting_on: external` overlay and the gate are left as they
  were.
