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

## 2026-12-01T04:50:39Z — Closure

- **What changed**: `goc/templates/skills/refine-deck/SKILL.md`
  § Stale unverified parks and § Stale-open cards (no log activity) — each
  now says the `disproved` flip needs `human_gate: none` and gives a gated
  card the `## <ts> — Staleness re-check` entry instead, gate and tags
  kept, named in Step 4 for a human to retire. `reference.md`
  § Gated refutations (new, right after § Stale-parks scan) — the long
  form, plus a gated line in § Example Step 4 output.
  `tests/test_refine_deck_gated_refutations.py` (new) — the guard.
  `tests/test_skill_body_size.py` — refine-deck cap 16,500 → 16,900, the
  fourteenth raise recorded in its comment block.
- **Verification**: `reproduce.py` exit 0 (exit 1 before the edit). The
  new guard is 8/8 green and fails 4 of 8 against the pre-fix tree (a
  detached worktree of `a0827d48` with only the test copied in).
  `scripts/sync_plugin_assets.py --check` and
  `scripts/port_skills_to_openclaw.py --check` clean; `goc validate`
  exit 0, warnings all pre-existing.
- **Audit**: no rubric configured; mechanical fix
- **Project impact**: n/a
- **Tests**: 1563 passed / 0 failed / 0 xfailed

Two details went into the long form beyond the filing's four steps.
`goc triage` previews a card's `## Decision required` section instead of
its summary when one exists (`_cmd_triage` falls back to the summary
only without it), so a summary rewrite alone would not reach a human
reading the queue there; the disposition opens that section with the
refutation line and leaves its options as filed. And a later pass that
finds a card already left at its gate does not re-run the evidence —
the decay category's clock would otherwise bring a refuted park back
every 90 days.

The doc-accuracy family row now names the four guard classes and the
closure date. No other open card describes this defect: a body grep for
the decay category's wording and for `refine-deck` beside `disproved`
over open and active cards hit only the family card and two unrelated
cards.

## Closure verification (2026-12-01T04:50:55Z)

### Layer-3 (GoC DoD)

- [x] advanced-by-closed — no advanced_by edges
- [x] dod-100-percent — 6/6 ticked
- [x] log-md-closure-entry — '## 2026-12-01T04:50:39Z — Closure' present
