## 2026-11-30T01:07:38Z — Parked by audit-deck (unverified)

A hunter agent in the same audit round surfaced this. It was parked under the
park-or-disprove rule beside the round's filed card,
[published-manual-card-walkthroughs-fail-when-run-as-written](../published-manual-card-walkthroughs-fail-when-run-as-written/).
The filing pass confirmed the bound mismatch in isolation: `subprocess.run`
with `capture_output` returns at 2147483 s and raises `OverflowError` at
2147484 s, while the guard admits up to `threading.TIMEOUT_MAX`. A forward
pointer was added to `attest-timeout-cannot-fit-project-check-runtime`.
