
## 2026-08-31 — refine-deck: stale park re-checked, kept

93 days parked. Re-read against HEAD: the asymmetry is unchanged.
`_cmd_done_bundle` still writes both an attestation block and a
`— Closure (bundled)` entry into each member's `log.md`
(`goc/engine.py:4938-4944`); `_cmd_done` (single) still writes nothing to
`log.md` at all — a grep of the whole single-close function for `log.md`
or `Closure` returns zero hits.

Kept parked rather than promoted. The card's own summary already names why:
the asymmetry may be intentional (a bundle has a structured payload — the
co-closing member set — that a single close does not), so a `reproduce.py`
would only re-state what the two functions plainly say. What is missing is
the intent call, not the evidence, and that is the decision gate's job.

## 2026-11-30T01:59:50Z — Staleness re-check

Unverified park past 90 days since the 2026-08-31 re-check. That entry
kept the card parked because the open question was intent, not evidence.
This pass ran falsification-recipe step 1, which is the intent question:
is the bundle's attestation an intended convenience or an undocumented
side effect?

The shipped docs say intended, and said so a day before the card was
filed. 0c1421a8 (2026-05-29 04:37 UTC) replaced finish-card's per-card
bundled flow ("run `goc attest <title>` then `goc done <title>` for
each") with `goc done --bundle`. It documented the shared `— bundled`
verification block and the `— Closure (bundled)` entry written into every
member's `log.md`, and said to use the verb "in place of running
`goc attest` + `goc done` once per card when the closures genuinely share
an attestation". That text now sits in `finish-card/reference.md`
§ Bundled closures. A single close gets the same two records by other
hands: finish-card Step 4 has the closer append the `## <ts> — Closure`
entry, and Step 5 runs `goc attest`. So the two paths are not near-twins
that disagree. `--bundle` is the documented batch form of attest + done,
and option 1 under `## Decision required` (leave as-is + document) is
already the shipped state, docs included.

Code re-read at HEAD, unchanged in substance: `_cmd_done`
(`goc/engine.py:5620-5690`) writes only the README (status, `closed_at`,
dropping `draft`). `_cmd_done_bundle` writes the attestation block and
closure entry into each member's `log.md` in the loop at
`goc/engine.py:5782-5790`. The citation pass declines the README cite
`goc/engine.py:4939-4947` because its end line is a bare `)`. It is
re-anchored to `:5782-5790` by reading: the nine-line loop is
byte-identical between 9bad9881 and HEAD.

Verdict: the asymmetry is still in the code, and the docs have stated it
as intended since before filing. Left at its gate for a human to retire
with `goc decide` (recording option 1), then `disproved`. Gate unchanged.
