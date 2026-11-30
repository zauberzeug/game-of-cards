## 2026-11-30T02:10:00Z — Filed by the 2026-11-30 refine-deck pass

Structural finding from that pass's stale-unverified-parks category. Both
parks past the 90-day line were refuted on evidence and both are gated, so
the category's prescribed `disproved` flip was refused for each, and its
refusal points at `goc decide`. The pass gave both cards the stale-parks
category's re-check disposition instead (log entry, dashboard rewritten in
place, gate and tags unchanged, named for a human to retire); this card asks
the decay category to say that itself.

Filed at `human_gate: none`. The fix has one obvious shape (mirror the
sibling category's existing branch), and the decision it rests on was
already taken for `superseded` on 2026-10-22 in
`parked-decision-cards-are-never-re-checked-against-the-code-that-moved-under-them`.
`reproduce.py` exits 1 on today's tree, and a copy pointed at a patched
section that names the gate exits 0, so it can tell the two states apart.

## 2026-11-30T02:30:00Z — Widened to the stale-open category; wired into the doc-accuracy family

The pattern-generalization check at the end of the filing pass ran a verb
sweep (`disproved` across `goc/templates/skills/` at `2560e7e8`). It found a
second prescribed flip in the same skill. The stale-open category says "Flip
to `disproved` if the original evidence has rotted away", and 83 of the 86
stale-open cards that day were gated. One edit fixes both, so the card is
widened instead of a sibling being filed beside it: summary, Location, What's
broken, Fix and DoD now name both categories. `reproduce.py` checks both
sections and keys on `human_gate` / "gated", since the stale-open section
already says "gate" in its escalate bullet. It exits 1 today, still exits 1
when only the decay section is patched, and exits 0 when both are.

Wired as the forty-first instance of
`doc-accuracy-guards-are-opt-in-per-claim-and-new-doc-facts-keep-missing-them`
(`advances` edge, row in its instance list, counts reconciled). The fortieth
was rotted by the same engine commit. A DoD item keeps this card's row
current at closure.
