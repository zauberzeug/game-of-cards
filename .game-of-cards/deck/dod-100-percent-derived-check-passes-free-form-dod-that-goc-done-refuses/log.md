## 2026-12-14T01:55:43Z — Staleness re-check

As-filed anchor gone from HEAD: `goc/engine.py:4054`
(`if name == "dod-100-percent":`), removed by `9035615a`, which replaced
`_run_derived_check`'s if-chain with the `DERIVED_CHECKS` table and moved
each check into its own function; the free-form branch moved unchanged into
`_check_dod_100_percent`.
Reproducer: `reproduce.py` → exit 1, "VERDICT: pre-fix. attest claims
dod-100-percent PASSED (freeform DoD), but done refuses without --force."
on 72b748a0: `goc attest` exits 0 and writes `[x] dod-100-percent —
freeform DoD`, `goc done` exits 2.
Verdict: still live. Re-anchored by reading: the check `engine.py:6854-6859`
→ `:6960-6965` (Location and § Fix), the `[~] … SKIPPED —` rendering
`engine.py:6938-6940` → `:7073-7075`, and the two `--force` refusals, which
no pass had moved since filing (their first line,
`if t.dod_freeform and not force:`, occurs twice in the file):
`engine.py:3492-3494` → `:5713-5715` and `engine.py:3566-3571` →
`:5808-5813`. The code excerpt under § What's broken now quotes
`_check_dod_100_percent`. Option wording unchanged; only the cite inside
option 1 moved.
Gate unchanged.
