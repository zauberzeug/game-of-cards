## 2026-10-23 — One more inverted reproducer observed

`goc-upgrade-drops-plugin-mode-claude-in-dual-claude-codex-installs/reproduce.py`
prints `DEFECT CONFIRMED` and exits 0 on main at `0a457032`. Noted while that
card was linked to a new root decision card. It was not fixed there, so it is
left for this card's EMPIRICAL sweep.

## 2026-10-25 — Inverted reproducer found and fixed on close

`goc-attest-mutates-log-md-on-already-closed-cards/reproduce.py` printed
`DEFECT REPRODUCED` and exited 0, and exited 1 once the defect was gone,
under a DoD that read `reproduce.py exits zero`. It was rewritten to the
0/1/2 contract when that card closed: exit 1 against the pre-fix engine,
exit 0 after. Unlike the 2026-10-23 instance, this one needs no sweep.

## 2026-10-28 — Two more inverted reproducers fixed on close

`goc-unadvance-claims-success-when-removing-a-non-existent-edge/reproduce.py`
and `goc-advance-claims-success-when-adding-an-already-existing-edge/reproduce.py`
both exited 0 while their defect fired. Each was rewritten to the 0/1/2
contract when its card closed (exit 1 against the pre-fix engine, exit 0
after), so neither needs the sweep.

The advance card is a variant the sweep should expect. Its DoD had been
worded to match the inversion — `reproduce.py exits non-zero (defect no
longer fires …)` — while its body said the DoD "flips this so exit 0 only
happens once the fix is in", so a sweep keyed on the DoD wording alone would
have read the pair as consistent. The DoD line now says `exits zero`. The
script spelled the inversion `sys.exit(0 if defect_fires else 1)`, which a
static scan for a literal `return 0` on the defect-present branch would not
match.

## 2026-10-28 — Third inverted reproducer in the family fixed on close

`goc-decide-accepts-empty-decision-and-because-arguments/reproduce.py` was
the same variant as the advance card: `sys.exit(0 if defect_fires else 1)`,
a DoD reading `reproduce.py exits non-zero (defect no longer fires …)`, and
a body saying the DoD "flips this". It was rewritten to the 0/1/2 contract
when the card closed (exit 1 against the pre-fix engine, exit 0 after), and
its DoD line now says `exits zero`.

A further shape for the sweep to expect: the inverted script never ran its
defect-absent branch, so it could not handle it. Against the fixed engine it
died on `out.splitlines()[0]` of an empty stdout (`IndexError`, exit 1)
before printing any verdict. Under its own inverted DoD that crash would have
read as "fixed", and under the 0/1/2 contract it reads as "fires". Either
way the exit code reflects the crash, not the defect, so a classification
run should treat a traceback as exit 2 (harness broken), whatever the code.

## 2026-10-28 — Fourth inverted reproducer in the family fixed on close

`goc-attest-silently-ignores-unknown-skip-names/reproduce.py` printed
`DEFECT REPRODUCED` and returned 0 on its defect-present branch — the plain
`return 0` shape a static scan would match — under a DoD that already read
`reproduce.py exits zero`. It was rewritten to the 0/1/2 contract when the
card closed (exit 1 against the pre-fix engine, exit 0 after), so it needs
no sweep.

One more shape for the sweep to expect: the inverted script recognised a fix
only by a phrase in stderr (`do not match any configured check` or
`unknown skip name`) from the fix sketch. The landed message words it
differently, so against the fixed engine it reported `typo accepted
silently: True` beside its `No defect` verdict. A reproducer that keys its
verdict on prose the fix had not yet written can misread the fix; the
rewrite keys on exit code, `ERROR:`, whether any check ran and whether
log.md changed.

## 2026-10-29 — Fifth inverted reproducer in the family fixed on close

`goc-move-renames-terminal-status-cards-without-any-guard/reproduce.py`
printed `DEFECT REPRODUCED` and returned 0 on its defect-present branch,
which is the plain `return 0` shape, under a DoD that read
`reproduce.py exits zero`. It was rewritten to the 0/1/2 contract when
the card closed (exit 1 against the pre-fix engine, exit 0 after), so it
needs no sweep.

The script also had a further shape for the sweep to expect: it had no
positive control. Its "No defect" branch fired whenever the closed card
was not renamed, for whatever reason. A fix that broke `goc move`
outright, or an argparse error, would have read as fixed. The rewrite
adds the live-card rename and the `--force` retitle as paired positive
cases, and treats either one failing as exit 2. A classification run
should flag a reproducer whose only fixed-branch evidence is the absence
of the defect.


## 2026-10-29 — A reproducer whose broken harness exited 1, fixed on close

`goc-wait-with-a-past-until-date-leaves-the-card-in-the-queue/reproduce.py`
was not inverted — it returned 1 on its defect-present branch and 0 when
fixed — but it showed the mirror image of the inverted shape. Its setup ran on
bare `assert`s, so a broken harness crashed with exit 1, the code that means
"defect fires". That fired for real: `goc publish` had started refusing a card
without a `summary`, the script's probe cards had none, and against the fixed
engine it crashed in setup with exit 1. A box ticked or left open on that exit
code would have recorded a defect the run never reached. It also had no
positive control: any non-zero `goc wait` exit read as fixed, so an argparse
error or a traceback would have passed.

It was rewritten to the 0/1/2 contract when the card closed: setup failures
and outcomes matching neither verdict exit 2, the fixed verdict needs exit 2 +
`ERROR:` + an untouched README, and a future-date control must still hide its
card. Two more shapes for the classification sweep to expect: a bare `assert`
(or any uncaught exception) in setup turns a harness failure into exit 1, and
a reproducer can go stale through a precondition the engine added after it
was filed.

## 2026-10-30T04:30:14Z — Inverted reproducer fixed on close, inverted on purpose

`goc-new-writes-duplicate-tags-when-tag-flag-is-repeated/reproduce.py`
printed `DUPLICATES PRESENT — defect fires.` and returned 0, which is the plain
`return 0` shape, under a DoD that read `reproduce.py exits zero`. It was
rewritten to the 0/1/2 contract when the card closed (exit 1 against the
pre-fix engine, exit 0 after, exit 2 when its harness breaks), so it needs no
sweep.

A further shape for the sweep to expect: this inversion was deliberate and
documented. The docstring said the exit code was "Inverted from the usual
TDD convention" and planned to flip the boolean when the fix landed. So the
filer knew the DoD convention and still wrote a "succeed when reproduced"
script, and the docstring states its own exit-code mapping. That is a static
signal a classification scan could read before running anything. The script
also showed two shapes already logged here: its fixed verdict was the absence
of the defect signal (a missing `tags:` line read as fixed), and a failing
`goc` call crashed with exit 1. One shape is new: it ran whichever `goc` was
in `.venv/bin` or on PATH, so outside this repo's venv it could exercise an
installed engine instead of the tree under test.

## 2026-10-30 — Three gated reproducers re-run: one inverted, two outrun by the draft guard

A pull-card pass re-ran the reproducers of the four children still gated
under `mutation-verbs-accept-invalid-input-and-report-misleading-no-op-success`.
None of the four was fixed (each card is gated), so all are left for this
card's sweep.

- `goc-unadvance-with-self-target-leaves-card-in-half-edge-state/reproduce.py`
  prints `DEFECT FIRES` and returns 0, then returns 1 on both of its
  "no longer fires" branches. That is the plain `return 0` shape, under a DoD
  that reads `reproduce.py exits zero`.
- `goc-status-silently-drops-worker-overrides-on-non-active-transitions/reproduce.py`
  is not inverted, since it exits 1 when it sees a drop, but its verdict no
  longer means what it says. It files its probe cards with `goc new`, which
  now writes draft scaffolds, so the draft guard refuses its `disproved` and
  `superseded` transitions (exit 2). The script counts each refusal as a
  drop, because its only evidence is the absent `worker` field. Its third
  probe starts from `open`, so it hits the same-status no-op instead of a
  transition. Two shapes already logged here combine: an absence-of-effect
  verdict with no check that the command succeeded, and a precondition the
  engine added after filing.
- `goc-status-superseded-discards-by-override-when-target-already-superseded/reproduce.py`
  exits 2 in setup, when the draft guard refuses its first `goc status …
  superseded` on a `goc new` scaffold. That is the honest harness-broken
  signal, but it no longer reaches the defect.

Another shape for the sweep to expect: `goc new` stamps `draft: true`, and
only `goc publish`, `goc status … active` or `goc done` clears it. So a
reproducer that files fixtures with `goc new` and drives `goc status …
superseded|disproved` on them before publishing or claiming them now hits
the draft guard. (`goc publish` itself now refuses a summary-less card, as
in the 2026-10-29 entry.) Re-run against the current engine, such a
reproducer either aborts in setup or, without a success check, misreads the
refusal as its verdict.

## 2026-10-31T05:48:42Z — Instance: reproducers coupled to engine private signatures

Surfaced while closing
[closure-log-attestation-misfires-across-utc-midnight](../closure-log-attestation-misfires-across-utc-midnight/)
(ee682d87). This is a new route to the crash-exits-1 ambiguity above, and
it comes from outside the reproducer. Four deck reproducers call
`goc.engine._run_derived_check(check, card, all_cards, today)` with
`today` passed positionally. Two of them belong to open decision-gated
cards (`attest-treats-dangling-advanced-by-refs-as-closed`,
`advances-graph-readers-each-trust-one-field-and-disagree-on-half-edged-decks`),
and the other two to closed ones. Others import privates like `_date_part`.
After ee682d87 no check reads `today`. Dropping it from the signature would
have made all four die with a `TypeError` and exit 1, which this contract
reads as "defect fires", so the parameter stays, with a comment saying why.
Nothing in CI runs deck reproducers, so an engine refactor breaks them
without warning. That is one more reason a classification run must read a
traceback as exit 2 whatever the code, and a reason a refactor should grep
`.game-of-cards/deck/*/reproduce.py` before changing a signature.

## 2026-11-09T02:22:47Z — Refine-deck staleness re-check: 31 gated reproducers classified

The first refine-deck pass to run the stale-parks category (`1a76d728`) ran
the reproducers of 31 gated cards and read each one's output, not just its
exit code. Against the 0/1/2 contract:

- **20 on contract**: exit 1 with the defect printed. This includes
  `goc-validate-crashes-with-typeerror-on-non-string-element-in-relationship-list`,
  whose traceback is the defect itself.
- **8 inverted**: exit 0 while printing the defect. None is listed above yet:
  `plugin-context-detection-never-fires-on-real-marketplace-installs`,
  `bundled-closure-skips-configured-attestation-checks`,
  `editing-one-field-rewrites-unrelated-created-and-summary-lines`,
  `upgrade-divergence-report-marks-pristine-config-as-authored-divergence`,
  `draft-gating-is-opt-in-per-surface-and-new-verbs-keep-missing-it`,
  `mutate-frontmatter-field-append-truncates-final-keep-block-scalar`,
  `vendored-engine-reports-co-installed-distribution-version-not-its-own`
  (exits 0 whichever verdict it prints), and
  `openclaw-plugin-manifest-config-options-do-not-behave-as-documented`.
  The bundled-closure card's DoD also reads "reproduce.py exits zero after
  the fix", which this script cannot satisfy.
- **3 harness drift**: exit 1 from a crash before the defect is reached, each
  through a precondition or private name the engine changed after filing:
  `auto-commit-publishes-dangling-edges-when-counterpart-endpoint-is-a-draft`
  (`goc publish` now requires a summary; the shape in the 2026-10-29 entry),
  `repair-edges-apply-writes-superseded-by-onto-non-superseded-cards`
  (`goc new` refuses without a deck since `3e17e3b3`; the script never
  creates `.game-of-cards/deck/`), and
  `pattern-generalization-opt-out-regex-matches-anywhere-in-the-file`
  (imports `_opted_out`, which `d6f53e79` renamed to `_enabled` and
  inverted). Scratch copies of the first two that fix only the setup still
  print their defect.

Two shapes not logged above:

- **Pinned line numbers.**
  `skill-context-blocks-truncate-deck-output-hiding-active-cards-and-breaking-json`
  asserts its six probe sites by line number, so it prints six "block
  drifted" FAILs about its own pins. It cannot exit 0 after a fix until its
  `BLOCKS` list is re-pinned: the same drift the citation pass repairs in
  card prose, but inside an executable verdict.
- **A copy of the code under test.**
  `append-marker-block-matches-prose-mentions-of-the-marker-syntax` runs its
  own copy of `_append_marker_block`'s regex instead of calling the
  function. The copy matches today, and calling the real function shows the
  defect, but a fix to the function would leave the reproducer failing.

Every verdict and crash is recorded in that card's `Staleness re-check`
entry. The four reproducers this pass landed follow the contract, each with a
positive control: the plugin-mirror, backfill and legacy-deck parks, and the
new parallel-commit citation card.

## 2026-12-14T01:55:43Z — Refine-deck staleness re-check: one more inverted reproducer, broken in setup

The 2026-12-14 stale-parks scan re-ran two gated reproducers. The one for
`dod-100-percent-derived-check-passes-free-form-dod-that-goc-done-refuses`
is on contract (exit 1, defect printed).
`claim-push-reports-success-when-rebase-drops-identical-racing-claim/reproduce.py`
is inverted (it returns 0 on `DEFECT CONFIRMED`) and its fixture no longer
reaches the defect, for three reasons that each came from the engine after
filing: `goc new` refuses without a deck, a claim refuses to release a
summary-less draft, and `41ec6a02` reworded the success line it matches to
`pushed to <upstream> (after rebase)`. A scratch copy that fixes only those
three still prints the defect.

The combination is the worst reading this card's contract guards against.
On an inverted script, exit 1 is the "defect no longer fires" branch, so a
broken fixture prints `Defect no longer fires (or output shape changed)` and
reads as a fix. A pass that trusted the exit code would have reported a live
claim race as resolved. The verdict and the three setup fixes are in that
card's `Staleness re-check` entry; the shipped script is unchanged.

## 2026-12-21T02:30:00Z — Refine-deck pass: a reproducer that goes green when its window holds nothing to measure

[`file-line-citations-drift-again-within-days-of-every-repair-pass/reproduce.py`](../file-line-citations-drift-again-within-days-of-every-repair-pass/)
exits 0 today and prints `PASS: repaired citations survive ordinary code
growth.` Its contract is in order: exit 0 is the "no longer fires" branch, and
the harness runs. Its population was empty of the cause, though. It measures
how many of the newest bulk repair pass's cites have decayed, and in the seven
days since the 2026-12-14 pass no commit touched a Python file under `goc/`,
so 0 of 75 could decay. The defect, bare line numbers that every later edit
above them moves, is unchanged. The 2026-11-16 pass, measured the same way,
was 99% wrong after six days.

This shape is not an inverted exit code. The script's exit code follows what
it measured, and the measurement window held nothing that could exercise the
defect. It belongs in this card's classification for the same reason as the
inverted ones: a closer who trusted exit 0 would tick that card's first DoD
box on a quiet week. The instance is logged on that card, whose `## Decision
required` already says the box can only go green honestly by redefining what
the script counts as decay. A contract statement here could ask a measuring
reproducer to report "not exercised" instead of passing when its window
contains no change to the cited code.
