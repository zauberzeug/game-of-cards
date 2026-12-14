## 2026-12-14T01:55:43Z — Staleness re-check

As-filed anchor gone from HEAD: `goc/engine.py:4035`
(`print("  pushed (after rebase)")`), moved by `41ec6a02`, which sends
claims to the branch's upstream and words the success line
`pushed to <upstream> (after rebase)` through `report_pushed`.
Reproducer: `reproduce.py` → exit 1, "Defect no longer fires (or output
shape changed) — inspect manually." That is harness drift, not a verdict:
`goc new` now refuses without a deck, so the fixture never files its card
(every claim then exits 2 with `not found`). A scratch copy that only
creates `.game-of-cards/deck/`, passes `--summary` (the claim refuses to
release a summary-less draft) and matches the reworded success line prints
the defect on 72b748a0: clone B's same-identity claim exits 0 with
`pushed to origin/main (after rebase)` and no unpushed commit, while clone
C's different-identity claim gets the claim-race abort (exit 2). The script
keeps its inverted exit (0 = defect confirmed), as its DoD records.
Verdict: still live. Re-anchored `goc/engine.py:6438` → `:6513` and
`goc/engine.py:6474` → `:6549`; the rebase target and success line in the
body's opening paragraph and code excerpt follow HEAD. The transcript keeps
its as-filed output; the decision options are unchanged.
Gate unchanged.
