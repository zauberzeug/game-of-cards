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
