---
title: refine-deck-unverified-decay-prescribes-a-disproved-flip-the-engine-refuses-on-gated-cards
summary: "RESOLVED (2026-12-01): Skill(refine-deck) prescribed a `disproved` flip in two categories — a refuted or thrice-unreproduced park in its 90-day unverified decay, and a stale-open card whose evidence rotted — that the engine refuses on every card whose human_gate is not none, while its refusal points at `goc decide`, the human's verb. Both categories now say the flip needs `human_gate: none` and give a gated card the stale-parks disposition instead: a Staleness re-check entry, falsified claims rewritten in place, gate and tags kept, and the card named for a human to retire, with the long form in reference.md § Gated refutations. tests/test_refine_deck_gated_refutations.py pins the branch in every Step 2 category that prescribes the flip."
status: done
stage: null
contribution: medium
created: "2026-11-30T02:03:57Z"
closed_at: "2026-12-01T04:50:58Z"
human_gate: none
advances:
  - doc-accuracy-guards-are-opt-in-per-claim-and-new-doc-facts-keep-missing-them
advanced_by: []
tags: [bug, documentation]
definition_of_done: |
  - [x] TDD: `reproduce.py` exits zero — the `### Stale unverified parks` and `### Stale-open cards` sections of the shipped skill both speak of gated cards.
  - [x] MECHANICAL: both categories gain a gated-card branch. Where the evidence would justify `disproved` (refuted, three failed rounds, or rotted evidence), a card whose `human_gate` is not `none` gets a `## <ts> — Staleness re-check` entry with the evidence and verdict, its falsified dashboard claims rewritten in place, gate and tags left unchanged, and a Step 4 report line naming it for a human to retire. The plain `disproved` flip stays for `human_gate: none` cards. Edited in `goc/templates/skills/refine-deck/`, long form in `reference.md` if `SKILL.md` has no room.
  - [x] TDD: a regression test pins the branch in the shipped skill text — each category that prescribes `disproved` names the gate, prescribes the re-check entry for a gated card, and never sends an agent to `goc decide` — so a later edit cannot drop it silently.
  - [x] MECHANICAL: mirrors re-synced (`python scripts/sync_plugin_assets.py --check` clean) and the OpenClaw port re-run (`python3 scripts/port_skills_to_openclaw.py --check` clean); `tests/test_skill_body_size.py` passes, with any cap raise recorded in its comment block like the earlier ones.
  - [x] MECHANICAL: this card's row in the instance list of `doc-accuracy-guards-are-opt-in-per-claim-and-new-doc-facts-keep-missing-them` names the guard test and the closure date.
  - [x] PROCESS: `uv run goc validate` clean; `uv run python -m unittest discover -s tests` green.
worker: {who: "claude[bot]", where: main}
---

# Refine-deck prescribes `disproved` flips the engine refuses on gated cards

## Location (as filed, on `21a63f07`)

- `goc/templates/skills/refine-deck/SKILL.md:90-97` — § Stale unverified
  parks: the "Retry the falsifying recipe" and "Demote to disproved" options.
- `goc/templates/skills/refine-deck/SKILL.md:113` — § Stale-open cards:
  "Flip to `disproved` if the original evidence has rotted away."
- `goc/templates/skills/refine-deck/SKILL.md:131` — § Stale parks (gated
  cards): "Never lower a gate."
- `goc/templates/skills/refine-deck/reference.md:311-316` — § Stale-parks
  scan, the "No longer reproduces" branch the two categories lack.
- `goc/engine.py:7079-7086` — `_cmd_status`, the terminal-flip refusal on a
  gated card.
- `goc/schema.yaml:27` — `human_gate_default: decision`.

## What was broken

The 90-day decay category in `Skill(refine-deck)` offers three options for an
unverified park, and two of them end at `disproved`:

> - **Retry the falsifying recipe.** If the body's
>   "what-evidence-would-falsify-it" recipe is now feasible (infra
>   exists, sweep budget available), run it. On evidence: drop the
>   `unverified` tag (promote) or flip to `disproved`.
> - **Demote to disproved.** If three independent rounds have failed
>   to reproduce, the lead is dead. `Skill(advance-card) <title>
>   disproved` with a one-line "Three rounds attempted; no
>   reproduction" rebuttal.

Since `2560e7e8` (2026-05-30) the engine refuses every terminal flip on a card
whose `human_gate` is not `none`, and its error names the way through:

```python
    if new_status in TERMINAL_STATUSES and t.human_gate != "none":
        print(
            f"ERROR: {title}: human_gate is {t.human_gate!r}; "
            f"run `goc decide {title} --decision <choice> --because <reason>` "
            f"to lower the gate before closing into {new_status!r}.",
```

`goc decide` is the human's verb. `Skill(decide-card)` calls it "the human's
one-action handoff so pull-card can resume", and the very next category of
`Skill(refine-deck)` forbids an agent to touch a park's gate: "Never lower a
gate." Its reference gives the reason, for the `superseded` flip: an agent
that cleared human gates to tidy the board would be worse than the rot. The
decay category dates from 2026-05-04 and 2026-05-08, before the guard
existed, and was never reconciled with it. It names neither the gate nor what
to do when the flip is refused.

The stale-open category, two sections down, carries the same instruction in
one line: "Flip to `disproved` if the original evidence has rotted away." Its
population is every open card with no `log.md` entry in 60 days, and most of
those are parked behind a gate, so the line meets the refusal on most of the
cards it covers. Its neighbouring bullet, "Escalate the gate from `none` to
`decision`", suggests the section had only ungated cards in mind. Among skill
templates, `2560e7e8` touched `card-schema/SKILL.md` alone; a sweep for the
verb it tightened (`disproved` across `goc/templates/skills/`) lists both
categories' lines.

## Empirical evidence

`reproduce.py` reads both shipped sections, runs the flip against a scratch
deck holding one unverified park at the default gate, and counts this deck's
live unverified parks by gate:

```text
[skill] goc/templates/skills/refine-deck/SKILL.md § Stale unverified parks
        prescribes a `disproved` flip: True
        speaks of gated cards (human_gate / gated): False
[skill] goc/templates/skills/refine-deck/SKILL.md § Stale-open cards
        prescribes a `disproved` flip: True
        speaks of gated cards (human_gate / gated): False
[engine] goc status scratch-gated-park disproved  (human_gate: decision)
        exit 2; card unchanged: True
        stderr: ERROR: scratch-gated-park: human_gate is 'decision'; run `goc decide scratch-gated-park --decision <choice> --because <reason>` to lower the gate before closing into 'disproved'.
[deck]  live unverified parks: 8; by gate: {'decision': 4, 'none': 3, 'session': 1}
        gated (no executable disposition under the category): 5
DEFECT PRESENT: 2 categories (Stale unverified parks, Stale-open cards) prescribe a `disproved` flip with no gated-card branch, and the engine refuses that flip on a gated card while pointing the caller at `goc decide`.
```

Five of the eight live unverified parks are gated, and that ratio is built
in: an unverified park is filed through `goc new`, whose default gate is
`decision`, unless the filer passes `--gate none`. The stale-open population
is gated more heavily still: the 2026-11-30 pass counted 86 open cards with
no `log.md` entry in 60 days, 83 of them at `decision` or `session`.

After the fix, on 2026-12-01, `reproduce.py` exits 0: both sections report
`speaks of gated cards (human_gate / gated): True`. Its engine half is
unchanged, as it should be: the gated flip still exits 2 and writes
nothing, which is the behavior the branch exists for. The deck then held
six live unverified parks, five of them gated.

The 2026-11-30 refine-deck pass hit the gap on both parks past the 90-day
line, and refuted both on evidence.
[marketplace-pin-issue-body-renders-its-instructions-as-a-code-block](../marketplace-pin-issue-body-renders-its-instructions-as-a-code-block/)
(`session`) was refuted by the tracking issue the workflow itself writes.
[goc-done-single-skips-log-md-attestation-while-bundle-emits-one](../goc-done-single-skips-log-md-attestation-while-bundle-emits-one/)
(`decision`) was answered by the finish-card docs. The category said to flip
both to `disproved`, and the engine would refuse both. The pass borrowed the
stale-parks category's "no longer reproduces" disposition by analogy: a
`## <ts> — Staleness re-check` entry, the dashboard claim rewritten in place,
gate and tags unchanged, and each card named for a human to retire.

## Why it matters

- A pass that follows either category literally reaches the refusal, and the
  refusal's only remediation is `goc decide`. Following the error text clears
  a human gate with an agent-authored decision — the outcome the stale-parks
  category exists to prevent.
- A pass that does not follow it has to improvise, so dispositions drift
  from pass to pass: one keeps a refuted park, another rewrites its dashboard,
  a third drops `unverified` from a card that is refuted, not confirmed.
- In the decay category, "Keep parked" is the only option left executable on
  a gated card, and it resets the 90-day clock. A refuted park can cycle through
  re-checks indefinitely, still advertising a defect nobody believes in.

## Fix (applied)

Both categories carry the gated-card branch the stale-parks category
already had, and the plain `disproved` flip stays for `human_gate: none`
cards. Edited in `goc/templates/skills/refine-deck/`, mirrors re-synced and
the OpenClaw port re-run:

- `### Stale unverified parks` gained a paragraph after its three options.
  Both `disproved` exits need `human_gate: none`. A gated card is never
  flipped: it gets the `## <ts> — Staleness re-check` entry, has what the
  evidence falsifies rewritten in place, keeps its gate and tags, and is
  named in Step 4 for a human to retire, routed to `reference.md`
  § Gated refutations.
- The flip bullet of `### Stale-open cards (no log activity)` now sends a
  gated card (`human_gate` ≠ `none`) to the same entry.
- `reference.md` § Gated refutations sits directly after § Stale-parks scan,
  whose "No longer reproduces" branch it mirrors. It carries the long form:
  why the flip is refused and why `goc decide` is the human's verb, the
  four-part disposition (record, correct the dashboard, leave gate and tags,
  report), the three verdict lines, and two details the filing did not
  name. `goc triage` previews a card's `## Decision required` section
  instead of its summary when it has one, so that section opens with the
  same refutation line, its options left as filed. A later pass that finds
  a card already left at its gate does not re-run the evidence.
  § Example Step 4 output gained a gated line beside the ungated one.
- Neither category names `goc decide`; the reference names it only as the
  human's step.

`tests/test_refine_deck_gated_refutations.py` pins the branch. Every Step 2
category that prescribes `disproved` must name `human_gate`, prescribe the
`Staleness re-check` entry and never name `goc decide`; the category's
pointer must resolve; the long form must state the disposition; the engine
must still refuse the gated flip and perform the ungated one; and a fixture
of the pre-fix text, plus a wrong fix that follows the refusal into
`goc decide`, proves the predicate fires. Against the pre-fix tree the file
fails four of its eight tests.

The core grew by 358 bytes against 60 bytes of headroom, so
`tests/test_skill_body_size.py` raised refine-deck's cap from 16,500 to
16,900, the fourteenth raise recorded in its comment block. The engine's
refusal text is unchanged, as scoped: its `goc decide` hint is right for
the human operator it addresses.

## Related

- [doc-accuracy-guards-are-opt-in-per-claim-and-new-doc-facts-keep-missing-them](../doc-accuracy-guards-are-opt-in-per-claim-and-new-doc-facts-keep-missing-them/)
  — this card is its forty-first instance (`advances` edge, row in its
  instance list): a shipped instruction an agent executes, rotted by a later
  engine commit and caught by no guard. The fortieth,
  [published-manual-card-walkthroughs-fail-when-run-as-written](../published-manual-card-walkthroughs-fail-when-run-as-written/),
  was rotted by the same commit, `2560e7e8`, on human-facing pages.
- [parked-decision-cards-are-never-re-checked-against-the-code-that-moved-under-them](../parked-decision-cards-are-never-re-checked-against-the-code-that-moved-under-them/)
  decided on 2026-10-22 that the gate keeps blocking `superseded` and that a
  re-check leaves retirement to the human. This card applies the same rule to
  the two categories' `disproved` flips. No edge: neither card's closure waits
  on the other.
- [goc-done-marks-cards-done-without-clearing-or-checking-human-gate](../goc-done-marks-cards-done-without-clearing-or-checking-human-gate/)
  (done) added the refusal and its "run `goc decide` first" redirect.
