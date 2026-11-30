## 2026-11-30T01:59:50Z — Staleness re-check

Unverified park past 90 days (filed 2026-08-31, no entry since). Ran the
falsification recipe against the workflow's own output rather than a scratch
issue. Issue #8 was opened by `app/github-actions` on 2026-07-06, and the
step's `gh issue edit` rewrites it on every stale run (most recently
2026-11-28 09:46 UTC, per its `_Last checked:` line). It carries the exact body
this card describes. None of its seven lines starts with whitespace. The
`**What to do:**` paragraph, the submission URL and the `[workflow run](…)`
link all start at column 0 and render as prose.

Why the hypothesis fails: the `body=` assignment sits inside the step's
`run: |` literal block scalar. YAML strips the block's content indentation
(the ten spaces of its first line) from every line before the runner hands
the script to the shell. The `cat -A` expansion in § Hypothesis was taken
from the file's raw lines, not from the parsed `run:` value. Parsing
`.github/workflows/marketplace-pin-check.yml` with PyYAML and expanding the
assignment with bash gives the same seven lines, with 0 indented by four or
more spaces. The workflow file is unchanged since b0a0deb1 (2026-07-05), so
the premise was already false on the day the card was filed.

The sibling `marketplace-pin-check-crashes-on-repos-without-version-tags`
is a separate defect (`grep` under `set -euo pipefail`) and is unaffected.
It is now the only fix waiting for a human with workflow-write permission.

Verdict: no longer reproduces (it never did) — left at its gate for a human
to retire with `goc decide`, then `disproved`. DoD items 2 and 3 are moot.
Gate unchanged.
