## 2026-12-07T04:45:00Z — Staleness re-check

9035615a (closing
[attest-passes-cards-that-validate-rejects-though-docs-promise-a-schema-check](../attest-passes-cards-that-validate-rejects-though-docs-promise-a-schema-check/))
added a `schema-validates` layer-3 check that runs `validate_card` on the
closing card, and moved this card's check out of `_run_derived_check` into
`_check_advanced_by_closed` unchanged. It covers part of this card, not all
of it.

- **Covered.** Under a config that lists `schema-validates` (the shipped
  template from 9035615a on, and this repo's), a card whose `advanced_by`
  names a missing card now fails attestation:
  `[ ] schema-validates — 1 schema error: advanced_by: references unknown title '…'`.
  That is the closure-gating effect Option B was after, delivered as a
  configured check rather than a pre-check that changes attest's exit
  semantics.
- **Still fires.** `reproduce.py` → exit 1, `passed=True summary='all 2 closed'`:
  `advanced-by-closed` still drops dangling titles and its pass message
  still says they are closed, beside the new FAIL line. A deck whose
  `config.yaml` predates 9035615a (`goc upgrade` preserves it) does not run
  `schema-validates`, so there the false pass still lets the card close.
- **Re-anchored** `goc/engine.py:6832-6853` → `:6866-6882`
  (`def _check_advanced_by_closed(`) in the Location section; the code
  excerpt under What's broken is the same logic at its old position.

Gate unchanged. The choice between A and B is still open; B's half of the
trade-off now reads as "already shipped as `schema-validates`", which may
make A (the accurate per-check message) the only remaining work.
