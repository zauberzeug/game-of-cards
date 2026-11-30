## 2026-11-30T00:59:38Z — Filed by audit-deck

Found while checking contributor-facing docs against the CLI. `ABOUT.md:94`
still carries the `goc new "card title"` example that
[manual-new-examples-use-invalid-card-titles](../manual-new-examples-use-invalid-card-titles/)
closed against. The sweep for the same shape found no other quoted
`goc new` example. Running the new → claim → close blocks of
`CONTRIBUTING.md`, `goc.md` and `site/llms.txt` found the two stalls.

- Evidence: `reproduce.py` exits 1 with seven refused commands on
  `3edc7e7e`. A control lifecycle filed with `--gate none --summary`
  completes. Against a scratch copy of the pages with both fix shapes applied,
  the script exits 0.
- History: the title example moved `README.md` → `ABOUT.md` in `e6dece2e`
  the morning of 2026-05-05, and the closing fix `2b40e9c7` edited only
  `goc.md`. The close step broke on 2026-05-30 (`2560e7e8`). The claim step
  broke on 2026-10-06 (`cf12dd7b`).
- Gate `none`: the refusals are recorded decisions on two closed cards, so
  the fix is on the pages and in the `goc new` hint, not in the verbs.
- Wired: advances
  [doc-accuracy-guards-are-opt-in-per-claim-and-new-doc-facts-keep-missing-them](../doc-accuracy-guards-are-opt-in-per-claim-and-new-doc-facts-keep-missing-them/)
  as its fortieth instance. A forward pointer was added to the closed card.
- Dedup: no open, done or disproved card covers `ABOUT.md`'s `goc new`
  example after its closure, or any of the three lifecycle blocks.
  `ContributorGuideAccuracyTest` guards seven other `CONTRIBUTING.md` claims
  but not its deck walkthrough.
