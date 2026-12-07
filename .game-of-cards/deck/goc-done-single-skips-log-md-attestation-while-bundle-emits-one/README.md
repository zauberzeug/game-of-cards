---
title: goc-done-single-skips-log-md-attestation-while-bundle-emits-one
summary: "`_cmd_done_bundle` writes a `## Closure verification … — bundled` attestation block and a `## … — Closure (bundled)` entry into each member card's `log.md`; `_cmd_done` (single) writes nothing there. Re-checked 2026-11-30: this is documented intent, not drift — finish-card's Bundled closures section has used `--bundle` in place of per-card `goc attest` + `goc done` since 2026-05-29, the day before filing, and a single close gets both records from finish-card Steps 4-5. Left at its decision gate for a human to retire as disproved."
status: open
stage: null
contribution: low
created: "2026-05-30T09:41:51Z"
closed_at: null
human_gate: decision
advances: []
advanced_by: []
tags: [bug, api-contract, unverified]
definition_of_done: |
  - [ ] PROCESS: Decision recorded on whether `_cmd_done` should emit any log.md block (none, a minimal closure marker, or the full attestation `goc attest` writes).
  - [ ] PROCESS: If "yes," `_cmd_done` is updated to match the bundle path's log.md emission OR a reduced shape, and a regression test asserts the file is non-empty post-close.
  - [ ] PROCESS: If "no," the bundle path's automatic attestation emission is reconsidered for consistency, OR the `attest`/`done` separation in the skill docs is updated to explain why bundle implicitly attests and single does not.
---

# goc done (single) writes no log.md; goc done --bundle writes attestation + closure

## Hypothesis (file:line)

- `_cmd_done` at `goc/engine.py:5683-5753` — flips status to `done`,
  sets `closed_at`, prints to stdout. No `log.md` mutation.
- `_cmd_done_bundle` at `goc/engine.py:5782-5790` — for each bundled
  member, unconditionally appends `attestation_block + closure_entry`
  to that member's `log.md` (the attestation block is the same shape
  `goc attest` writes; the closure entry is a `## <ts> — Closure
  (bundled)` block listing the other co-closing members).

Empirically: after `goc done <single>`, `log.md` is empty (or
unchanged). After `goc done --bundle a b`, both `a/log.md` and
`b/log.md` carry the attestation table + a closure block.

## Decision required

Two near-twin closure paths emit different in-card records. Pick one:

1. **Leave as-is + document** — bundle's auto-attestation is an
   intentional convenience because the co-closing-members set is
   structured payload worth recording; single done has no payload
   beyond what frontmatter already captures.
2. **Make single match bundle** — `_cmd_done` should emit at least a
   closure marker (and possibly the full attestation table) so every
   closed card has an in-card history regardless of how it was
   closed.
3. **Strip bundle's auto-attestation** — both paths require an
   explicit `goc attest` invocation if the user wants an in-card
   attestation record; bundle stops doing it implicitly.

## Why deferred (unverified), and what the re-check found

The closely-related disproved card
[state-flip-verbs-skip-log-md-entry](../state-flip-verbs-skip-log-md-entry/)
established that CLI silence on status flips is by design: the CLI
writes `log.md` only when it has structured semantic payload. That
lens supports option (1) — bundle records the co-closing-members set,
which IS structured payload, while single done has nothing extra to
record.

But bundle also writes the attestation table (the same shape
`goc attest` writes as a separate verb), which is what made the
asymmetry feel like more than just "bundle records a list of peers."

Re-checked 2026-11-30 (`log.md`): that attestation is documented intent.
`finish-card/reference.md` § Bundled closures has said since 2026-05-29,
the day before this card was filed, that `--bundle` writes both records
and is used in place of per-card `goc attest` + `goc done`. A card closed
singly gets the same two records from finish-card Step 4 (the closer's
`## <ts> — Closure` entry) and Step 5 (`goc attest`). Option (1) is the
shipped state; what remains is a human retiring the card.

## Falsification recipe

1. Re-read the disproved predecessor and `Skill(finish-card)` end-to-end:
   is bundle's automatic attestation an intentional convenience, or a
   doc-undocumented side effect?
2. Probe both paths on a scratch deck and diff the two `log.md` results.
3. Decide per the three options above and update either the code or the
   skill docs.

## Surfaced by

`audit-deck` round, 2026-05-30, `general-purpose` hunter candidate #2
of 3.
