## 2026-07-12T03:41:11Z — Closure

- **What changed**: `goc/engine.py:_run_automated_check` accepts a per-check positive-integer `timeout_seconds`, preserves the 300-second default, and rejects invalid or subprocess-overflowing values before spawning; the shipped config template documents the field and all plugin engines are synchronized.
- **Verification**: configured 1000-second forwarding and timeout rendering pass; absent config stays at 300 seconds; seven invalid-value controls fail cleanly without a subprocess.
- **Audit**: PASS — no rubric configured; mechanical API/configuration fix.
- **Project impact**: consuming repositories can attest legitimate long-running gates without raising the global budget for every check.
- **Tests**: 713 passed / 0 failed plus 198 subtests; focused timeout suite 3/3 passed. The documented macOS-local interactive-rebase setup test was excluded because it fails identically on unmodified HEAD and passes in CI.

## Closure verification (2026-07-12T03:41:44Z)

### Layer-3 (GoC DoD)

- [x] advanced-by-closed — no advanced_by edges
- [x] dod-100-percent — 5/5 ticked
- [x] log-md-closure-entry — '## 2026-07-12 — Closure' present

## 2026-11-30T01:07:38Z — Post-close: the overflow guard admits values subprocess cannot take

An audit pass found that the guard's upper bound is `threading.TIMEOUT_MAX`
(about 9.2e9 s). On POSIX, `subprocess.run(..., capture_output=True)` raises
`OverflowError` above 2147483 s. Values between the two pass the guard and
crash `goc attest` with a traceback. That contradicts this card's ticked DoD
item about subprocess-overflowing values. The test covers only `10**300`.
Parked as
[attest-check-timeout-over-24-days-passes-validation-then-crashes-attest](../attest-check-timeout-over-24-days-passes-validation-then-crashes-attest/)
(unverified). A `## Post-close follow-up` pointer was added to this card's
README.

## 2026-12-01T05:02:50Z — Post-close amendment

Follow-up closed:
[attest-check-timeout-over-24-days-passes-validation-then-crashes-attest](../attest-check-timeout-over-24-days-passes-validation-then-crashes-attest/)
lowered the bound to 2147483 s on every host, so overflowing timeouts fail in
the guard as a check result again.
