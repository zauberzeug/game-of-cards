## 2026-08-17T05:10:00Z — Pull session priced the options and parked on the pick

Claimed off the ready queue, confirmed the defect still reproduces, then
measured the three fix options against the live deck instead of estimating
them. `reproduce.py` exits 1 at HEAD: the 2026-08-10 pass is now 7 days old
with 227 of its 329 citations (69%) already wrong, against a 25% budget.

The census changed one of the card's own claims and is written back into the
README dashboard in place. The corpus is 845 cite occurrences over 190
open/active cards, deduping to 729 distinct `(path, line)` pairs across 154
cards, all resolvable. It is far more Python-heavy than the filing assumed:

- 615 cites (84.4%) point at `.py`, 450 of them into `goc/engine.py` alone
  and 110 into `goc/install.py`.
- Option B's stated cost — "a resolver for the non-Python surfaces that carry
  a third of the cites" — is wrong by better than 2×. Non-Python is 15.6%,
  and 49 of those 114 are `.md`, where 48 sit under a heading and the
  `§ Heading` form already used in card prose works today. Only 65 cites
  (8.9%) sit on surfaces with no resolver at all.
- Option B's real cost is granularity, not coverage: 543 of 615 Python cites
  (88.3%) resolve to a `def`/`class`, but the 615 cover only 417 distinct
  lines collapsing into 156 symbols — `engine.py::_build_parser` absorbs 22
  separately cited lines across 266 lines of body.
- Option A's migration is 85% mechanical right now: 620 of 729 cites sit on a
  line that is unique in its file and longer than 12 characters. The 109-cite
  residue is 39 repeated lines, 39 trivial, 31 blank — smaller than the 236
  the current recipe declines, because a written anchor needs no history
  recovery. Measured immediately after a repair pass, so it is an upper bound
  that decays with the deck.

Gate raised `none` → `decision`, status returned `active` → `open`, and
`## Fix options` rewritten as a contract-shaped `## Decision required` (DoD
item 2 repointed at it). Two reasons the puller did not pick:

1. The convention is set in a skill shipped to every PyPI/npm/ClawHub
   consumer, so the choice changes the methodology GoC prescribes to repos
   that have never seen this deck, and commits someone to migrating 729 live
   cites. Who pays — author, tooling, or reader — is a judgement, and
   `.game-of-cards/hooks/pull-card.md` defines no project-local rubric that
   answers it, so the Andon cord routes it to the human.
2. No citation form can make a *historical* repair pass survive, so DoD item
   1 can only go green by redefining what `reproduce.py` counts as decay —
   and which redefinition is legitimate follows from the form chosen.
   Weakening a defect test should carry a human's name, not an agent's.

A fourth option the census surfaced is recorded for completeness: symbol plus
anchor with no line number at all, which is B's stability and A's
verifiability at the cost of both migrations and of clickability. Leaning
recorded as A, non-binding, because it is the only option under which a cold
reader can tell whether the cite in front of them is still true.

No code changed. `uv run goc validate` clean.

## 2026-08-24 — hygiene pass: the one-week decay rate reproduced (71%, was 69%)

Ran `reproduce.py` at HEAD before landing that day's repair commit, so the
measurement is of `f290f5f7`'s decay rather than of the pass measuring itself.

```
f290f5f7f     7d    195/273   ( 71%)
69e1e4f22    13d    246/329   ( 75%)
9fa3a2421   110d     60/60    (100%)
```

`f290f5f7` is 71% decayed at seven days — the same age at which `69e1e4f2`
measured 69%. That is the load-bearing addition: the original filing had one
datapoint at one week, so 69% could have been a bad week. Two independent
passes decaying identically seven days apart makes ~70%-at-one-week the
steady-state rate. `goc/engine.py` grew 6979 → 7093 and `goc/install.py`
1838 → 1866 over the interval, with no refactor involved.

The residue also reproduced in shape and size. This pass repaired 286
occurrences across 83 cards and declined: 126 trivial anchors, 89 ambiguous
matches, 44 absent anchors, 1 ambiguous path, and 153 range cites where one
endpoint was unsafe (the recipe rewrites neither endpoint in that case, per
`reference.md` § Citation anchor check). The 2026-08-17 pass declined 236 of
the same three kinds. So the decline residue is a property of the scheme, not
of a given pass's diligence — which is the argument the `## Decision
required` options are priced against.

Two of this pass's declined anchors turned out to matter beyond citation
hygiene: the absent-anchor bucket is what surfaced that two parked
decision-gated cards had been describing an already-fixed defect for two
months. Recorded here because it is evidence for Option A specifically — an
absent anchor is the only signal in the current scheme that says "re-read
this card", and it only fires by accident. Filed as
`parked-decision-cards-are-never-re-checked-against-the-code-that-moved-under-them`.

README dashboard rewritten in place with the new datapoint. Gate and status
unchanged; no code changed.

## 2026-08-24T05:35:00Z — Evidence: repair coverage measured, and a second cost for the bare-line-number form

Measured while working
[`parked-decision-cards-are-never-re-checked-against-the-code-that-moved-under-them`](../parked-decision-cards-are-never-re-checked-against-the-code-that-moved-under-them/),
over the 189 gated open/active cards: **133 of the 157 that carry a
`file:line` cite (85%) have had at least one cite rewritten by a repair pass.**
That is a coverage figure for the recurring-work argument this card makes — the
repair treadmill has already touched five sixths of the gated backlog.

The new part is a cost the census did not price. A bare line number is not only
*wrong* between passes; repairing it **destroys a signal**. An anchor that
resolves nowhere in HEAD is the deck's only evidence that a card's cited code
was refactored away, and step 4 of the repair recipe relocates the number onto
a line that does exist. Measured on the two cards known to describe an
already-fixed defect: anchoring at the last-write commit (what the repaired
tree yields) catches **0 of 2**; anchoring at the filing commit catches
**2 of 2**.

This does not favour one option in this card's `## Decision required` on its
own, but it adds a criterion the options should be scored against: a
self-anchoring text form carries its own evidence and cannot be silently
repaired into looking current, while a bare line number can. No gate change and
no edit to the options — that is the human's call.

## 2026-08-31 — refine-deck: fourth datapoint, and it isolates the mechanism

The 2026-08-24 hygiene pass (`e8449764`) is the fourth measurable repair.
Measured at HEAD, 7 days later:

| Repair pass | Age | Cites it wrote that are wrong at HEAD |
|---|---|---|
| `e8449764` fourth pass | 7 days | 237 / 250 (**95%**) |

That is well above the ~70%-at-one-week steady state this card recorded from
`69e1e4f2` and `f290f5f7`, and the reason matters more than the number.

**Decay tracks where the earliest edit lands, not how much changed.**
`goc/engine.py` grew 7092 → 7142 over the interval — net +50 lines, one
commit (`dc5f3279`, the emitter quote-trigger fix), no refactor. Its earliest
hunk starts at line 208 of a 7142-line file. 296 of the 349 uniquely
relocatable `goc/engine.py` cites in the deck shifted by exactly +50; no other
delta accounts for more than 4. So a single small insertion near the top of
the most-cited file invalidated essentially every cite below it.

This weakens the "just keep repairing" option more than the earlier
datapoints did: the prior weeks had ~114 lines of growth and decayed less,
so decay cannot be predicted from churn volume. Any repair cadence has to
assume worst case.

**A second new fact: the repair pass cannot reach about a quarter of the rot.**
Full census this round — 819 distinct cites across 164 open cards, 633 (77%)
defunct. Splitting the 633 by what the anchor recipe can decide:

| | count | share of defunct |
|---|---|---|
| uniquely relocatable (repaired this round) | 458 | 72% |
| anchor text now ambiguous (multiple matches) | 72 | 11% |
| range whose end-point anchor did not map | 41 | 6% |
| anchor text too trivial to match on (≤12 chars) | 34 | 5% |
| anchor text gone (refactored away) | 28 | 4% |

So 175 defunct cites (28%) are structurally beyond a mechanical pass: no rule
relocates them without guessing, and the recipe correctly refuses to guess.
Repair is not merely recurring work, it is *incomplete* recurring work, and
the residue accumulates across passes. That prices the `## Decision required`
options: a self-anchoring form does not just remove the repair, it reaches the
28% that repair never will.

Evidence is a full census, not a sample; no card was filed for it because this
card already owns the finding.

## 2026-09-07 — refine-deck: fourth residue measurement, same shape

The 2026-09-07 pass anchored 893 in-scope cites across 156 open cards and
repaired 296 occurrences in 90 cards. The residue it could not repair: 110
trivial anchors, 95 ambiguous, 57 absent — 262 declines, against 236 (2026-08-17)
and 260 (2026-08-24). Four passes, four near-identical residues; the README's
"permanent residue of a scheme that has to re-derive an address that was never
stable" now has a fourth datapoint rather than a third.

One thing the residue table does *not* capture, and which bears on the option
pick: the recipe can also produce a cite that is wrong without ever declining.
Twelve range cites in the deck have their endpoints mapped independently onto
unrelated lines, and because each endpoint anchors cleanly the pass verdicts the
result `current`. Filed as
`citation-repair-pass-maps-range-endpoints-independently-and-corrupts-the-range`.
A self-anchoring form would not have this failure mode at all, which is a point
for that option that this card's corpus census did not price.

## 2026-09-07T05:05:00Z — The range-endpoint instance closed; what it does and does not settle

`citation-repair-pass-maps-range-endpoints-independently-and-corrupts-the-range`
closed in `a990a849`. The twelve corrupt cites are repaired by hand, and the
recipe now checks the pair a range repair would write (ordered, span still a
block) and refuses to re-map a range that arrives already incoherent —
reported as a fourth residue reason, `incoherent range pair`, beside trivial
/ ambiguous / absent.

Bearing on the option pick recorded above. The entry of 2026-09-07 priced
"the recipe can produce a cite that is wrong without ever declining" as an
unpriced point FOR a self-anchoring form. That failure mode is now bounded
rather than open: the pass refuses the rewrite instead of certifying it, so
the wrong-without-declining path costs a decline in the residue rather than
a silently corrupt cite. The argument for self-anchoring survives on its own
terms — a self-anchoring form has no endpoints to diverge in the first place,
and the four near-identical residues this card measures are untouched by the
fix — but it should no longer be weighed as an *unguarded* hazard.

What the fix explicitly does not settle: whether a bare line number should
address code at all. The closed card holds only the narrower invariant, which
any convention has to keep — a range must bound something — and says so.

## 2026-09-14T05:20:00Z — Two more instances closed, and a cost the census never priced

Two gaps in the same recipe closed today.
`citation-repair-pass-calls-a-cite-current-when-its-anchor-line-is-a-brace-or-blank`
(`a0a09fef`) moved the non-triviality predicate ahead of the defunct/current
comparison, reclassifying 46 of 413 `current` verdicts over 28 open cards from
silence into the residue table.
`citation-repair-pass-gives-two-cites-in-one-card-the-same-anchor-when-their-numbers-collide`
(`6090f9a9`) pinned the anchor walk to an occurrence: presence is now set
membership in the version's extracted cite tokens rather than a substring
search, and a token a card holds at two or more in-scope occurrences is
declined as a fifth residue reason.

Bearing on the option pick, and this one is new. The entries above priced the
bare-line-number form on a residue that stayed *flat* across four passes — four
near-identical measurements of a permanent cost. The repeated-token decline is
not flat: the repair passes manufacture it. Neighbouring cites drift by the
same amount, so a pass corrects them together and lands one on a number another
already held, after which the two occurrences share one history and no walk can
anchor them apart even in principle. 63 open cards already hold an in-scope
token at two or more occurrences. That population grows monotonically with
every pass, and each entry into it is a cite that can never again be
auto-repaired — so the bare-line-number form's cost is not a fixed tax but one
its own maintenance compounds.

This is a point FOR a self-anchoring form that the corpus census did not
reach: a self-anchoring cite has no number to collide, so two cites naming the
same code carry the same anchor text and their ambiguity is harmless rather
than terminal. It does not settle the pick — the resolver question and the
22-cites-into-one-266-line-function collapse are untouched — but the
status-quo option should now be weighed as compounding rather than steady.

Also relevant to how this card gets its future datapoints: the recipe now ends
its citation step by re-running the decision phase and asserting zero further
repairs. That re-run is what surfaced the colliding-anchor class — a pass
following the recipe as written would have reported three successful repairs
and left no trace of the three correct cites it moved — so later passes should
report this family's gaps rather than absorb them.

## 2026-09-25T04:56:48Z — The re-run instance closed; it bounds the check the entry above leaned on

`citation-idempotence-re-run-reports-false-repairs-until-the-pass-commits`
closed in `676220e1`. The closing re-run the 2026-09-14 entry counted on to
make later passes report this family's gaps reads `git log`, so when it ran
before the pass committed, it anchored a just-written cite on a RETIRED
occurrence — the number the card held for a different cite until an earlier
pass moved it — and proposed moving a correct cite. Both refine-deck surfaces
now commit the rewrites, then re-run, and the residue table names the shape
as a sixth reason.

Bearing on the option pick: small, and in the opposite direction from the
repeated-token entry. The shape exists only because bare numbers get
renumbered — a self-anchoring cite has no number to retire — but it does not
compound: committing first removes it outright, and the corrected census
found exactly the three cites one pass wrote, not the 21 first reported
(that count was an artifact of the reproducer's history replay). It adds
nothing to the status-quo option's compounding cost; it repairs the
instrument this card reads its datapoints through.

For those datapoints: a pass's re-run result is evidence only if it ran after
that pass's commit.

## 2026-11-09T02:36:09Z — Evidence for Options B and D: identifiers in prose rot too, and some never existed

A 2026-11-09 refine-deck sweep checked the backticked private identifiers
that live cards name against the code: 11 names on 15 cards appear nowhere in
HEAD. Most are proposed helpers in Fix sections, which is legitimate. Three
are named as existing code but have never existed in code history:
`_migrate_precommit_validate_pattern` and `_precommit_hook_drifted` on
`install-writes-pre-commit-entry-that-fails-on-plugin-only-hosts` (real:
`_refresh_goc_validate_block`), and `_coerce_scalar` on
`frontmatter-emitter-quote-trigger-reenumerates-parser-shapes-and-keeps-drifting`
(real: `_parse_scalar`). Both were corrected in place. One more,
`_opted_out`, was renamed to `_enabled` by `d6f53e79`, and its card still
quotes the old name.

Relevance to the decision: a symbol-relative scheme (B or D) needs a
resolver. The same resolver would flag all three invented names at filing,
which no line-number repair can do, since those cites resolved to real lines
the whole time. Under bare line numbers, as today, these names were caught
only by an agent reading the card against the code. The same pass filed
`citation-repair-pass-moves-correct-cites-when-a-parallel-commit-lands-beside-the-card`,
a second failure that only the line-number scheme has.

## 2026-11-09T05:05:46Z — Parallel-commit instance closed by another recipe rule

`citation-repair-pass-moves-correct-cites-when-a-parallel-commit-lands-beside-the-card`
closed in `69ca3e93` by patching the line-number recipe, not by changing the
scheme this card asks about. For the cost side of the decision: that is
another per-pass step (read the card's sentence for every defunct cite whose
line a commit within ten minutes of its anchor changed — about two dozen on
the 2026-11-09 pass), a seventh decline class (`anchor tree ambiguous`), and
the eleventh raise of the refine-deck `SKILL.md` size cap. Two shapes stay
out of the patch's reach and are recorded in refine-deck's reference: a
misread an earlier pass already applied, and an earlier-tree cite before a
later change moves its line. A symbol-anchored cite would carry neither.

## 2026-11-16T02:05:00Z — Measured: how long a misread an earlier pass applied stays invisible

The entry above names "a misread an earlier pass already applied" as out of
the line-number recipe's reach. The 2026-11-16 pass priced it. Replaying the
2026-08-10 pass (`69e1e4f2`) with the last-write anchor it predated finds 12
of its rewrites anchored at a card's creating commit on cites authored in a
later edit, so each moved onto whatever the creating commit held at that
number. Five were later restored by hand. The other seven, in four open
cards, survived the seven citation passes since, across three months: each
anchored on the previous rewrite, found it unique in HEAD, and called it
current or moved it faithfully. They surfaced only because this pass read
the prose beside each of its 181 proposals, which also found an eighth: an
author's off-by-16 at filing that every pass had carried. All eight are
re-anchored by their prose in the 2026-11-16 commit and logged on their
cards. A symbol-anchored cite would have failed to resolve instead of
resolving cleanly onto the wrong code.

## 2026-11-16T02:31:00Z — Another line-number recipe instance filed

[`citation-re-run-still-proposes-false-repairs-when-a-cite-inherits-its-siblings-old-number`](../citation-re-run-still-proposes-false-repairs-when-a-cite-inherits-its-siblings-old-number/):
the closing re-run proposes moving a correct cite onto its sibling's code when
one commit hands the sibling's number to it, because a token-level walk sees no
turn at that commit. Two live instances on 2026-11-16, neither applied. A
symbol-anchored cite has no number to hand over.

## 2026-11-20T04:41:11Z — The hand-off instance fixed, and what it cost

[`citation-re-run-still-proposes-false-repairs-when-a-cite-inherits-its-siblings-old-number`](../citation-re-run-still-proposes-false-repairs-when-a-cite-inherits-its-siblings-old-number/)
closed: step 2 of the line-number recipe now compares a cite's slot (its
line with cite numbers masked, plus its place among that line's cites)
wherever the token sits on both sides of a commit, and takes a commit that
handed the number over as the one that wrote it. Cost of this patch: one
more clause in step 2, the twelfth raise of the refine-deck size cap
(16,000 to 16,300 bytes), three reference paragraphs, and 14 regression
tests. Between filing and fix the engine grew 269 lines, which carried both
live instances past the "already resolves at HEAD" advice that had held
them back: the bare token walk would have applied both false moves in the
next pass's first round. A symbol-anchored cite has no number to hand over.

## 2026-11-23T02:50:00Z — Another line-number recipe instance filed, and this pass's cost

[`citation-repair-pass-rewrites-tracebacks-quoted-in-card-prose`](../citation-repair-pass-rewrites-tracebacks-quoted-in-card-prose/):
the scope rule tests for records only inside fences, so a traceback frame
quoted in a prose bullet reads as a cite about current code. Every pass after
the rule shipped rewrote it, four in a row, until a hand restore on
2026-11-16. This pass proposed it again in both rounds, and a manual read
held it. Under a verify-only citation form the frame would be reported
instead of rewritten. That removes the damage but not the classification
question, so that card fixes the scope test on its own.

Cost of the 2026-11-23 pass: 258 cites re-anchored across 91 cards (252 in
`goc/engine.py`, which grew 8194 → 8464 lines in seven days). This card's
`reproduce.py` measured the 2026-11-16 pass at 165 of 166 cites (99%)
already wrong after six days. 326 cites were declined for a reader, and
the committed re-run proposed no further repairs.

## 2026-11-23T04:37:55Z — The prose-record instance fixed, and what it cost

[`citation-repair-pass-rewrites-tracebacks-quoted-in-card-prose`](../citation-repair-pass-rewrites-tracebacks-quoted-in-card-prose/)
closed: the scope rule now says a record quoted in prose is still a record,
which the pass moves into a fence with its numbers as filed, so the marker
test reads it as a record on every later pass; `Skill(create-card)` Step 5
puts quoted output in a fenced block from the start, and the one live
instance is fenced. Cost of this patch: one sentence in the scope paragraph,
the thirteenth raise of the refine-deck size cap (16,300 to 16,500 bytes)
plus a create-card raise (10,500 to 10,600), one reference paragraph, and 6
regression tests. As the entry above notes, a citation form chosen here would
change what a misread record costs, not whether a pass must tell a record
from a claim.

## 2026-12-14T02:13:47Z — Another line-number recipe instance filed, and this pass's cost

[`citation-repair-pass-declines-repeated-lines-that-their-enclosing-function-tells-apart`](../citation-repair-pass-declines-repeated-lines-that-their-enclosing-function-tells-apart/):
an ambiguous-match decline is wrong at HEAD by construction, because step 3
has already found its anchor somewhere other than the cited line. The recipe
reports it only in the pass's commit message. Today there are 71 such cites in
50 cards, every card decision-gated, a median 144 days after their numbers
were written. A tie-break on the enclosing def/class chain places 49 of them.
That card fixes the recipe on its own. Under Option A or D the anchor text
would show a reader the rot. Under B the line would never have been a number.

Cost of the 2026-12-14 pass: 78 cites re-anchored across 42 cards. 74 of
them are in `goc/engine.py`, which grew about 135 lines in seven days in two
fixes. 491 occurrences were declined for a reader: 250 ambiguous occurrence,
144 trivial anchor, 71 ambiguous match, 23 anchor text absent, 2 incoherent
ranges and 1 half-moved range. The committed re-run proposed no further
repair. One repaired cite landed on a number two other occurrences of the same
card already held. All three name the same line, so the collision is benign,
but those three now decline as ambiguous occurrence in every later pass.

Outside every pass's reach, and logged on
[`citation-repair-pass-leaves-behind-line-numbers-written-without-a-file-path`](../citation-repair-pass-leaves-behind-line-numbers-written-without-a-file-path/):
75 prose `line N` labels with no path in 32 cards, which no pass extracts.

## 2026-12-14T04:56:00Z — The repeated-line instance fixed, and what it cost

[`citation-repair-pass-declines-repeated-lines-that-their-enclosing-function-tells-apart`](../citation-repair-pass-declines-repeated-lines-that-their-enclosing-function-tells-apart/)
closed: step 4 now breaks an ambiguous match on the enclosing `def`/`class`
chain the anchor line had at the anchor commit, read with `ast`, and
relocates only when exactly one copy is left. Module-level anchors, copies
inside one definition, renamed definitions and non-Python files still
decline. Cost of this patch: two sentences in step 4, the fifteenth raise of
the refine-deck size cap (16,900 to 17,200 bytes), a five-paragraph reference
section, and 11 regression tests. The 49 cites it places wait for the next
pass. The replay behind the fix also found one UNIQUE match that crosses
definitions, a sister call site whose own line was rewritten, held back only
by its range's other endpoint; it is filed as
[`citation-repair-pass-moves-a-cite-into-another-function-when-its-line-survives-only-there`](../citation-repair-pass-moves-a-cite-into-another-function-when-its-line-survives-only-there/).
Both shapes need a line number to have gone wrong first: a symbol-anchored
cite names its function, and neither question arises.

## 2026-12-14T05:25:00Z — The sibling-survivor instance fixed, and what it cost

[`citation-repair-pass-moves-a-cite-into-another-function-when-its-line-survives-only-there`](../citation-repair-pass-moves-a-cite-into-another-function-when-its-line-survives-only-there/)
closed: step 4 now counts the anchor line's copies at the anchor commit as
well as in HEAD. A lone HEAD copy of a line the anchor tree held twice goes to
the enclosing-definition tie-break and declines unless it sits in the anchor
line's definition, so the sister call site's cite no longer maps into the call
site its card contrasts it with. A line unique at the anchor commit still
follows a renamed function. Cost of this patch: one sentence rewritten in step
4 (no cap raise; 19 bytes of headroom left), a three-paragraph reference
section, and 11 regression tests. A closure census found the trigger changes
one endpoint on the deck, the wrong move it was filed for.

The same shape survives in the name rule, which still counts definitions of a
name in HEAD alone. A namesake surviving where the cited definition went away
would take the cite. The reference states it as an unmeasured limit; the rule
reached one endpoint on 2026-12-14, whose anchor tree held the name once. Like
the two instances above, it needs a line number to have gone wrong first.

## 2026-12-21T02:20:00Z — Another line-number recipe instance filed, this pass's cost, and a quiet-week green

[`citation-repair-passes-disagree-on-whether-indentation-is-part-of-a-line-match`](../citation-repair-passes-disagree-on-whether-indentation-is-part-of-a-line-match/):
the recipe identifies a cited line by its text and never says whether that
text includes indentation. The 2026-12-07 and 2026-12-14 passes evidently
compared stripped lines. They left 12 defunct cites, written by the
2026-11-23 pass, as ambiguous matches, though each is unique when compared
exactly, the reading the test suite's `relocate()` implements. That card fixes
the recipe on its own. Any citation form that keeps a text anchor (A or D) has
to state the same reading. Under B the question does not arise.

Cost of the 2026-12-21 pass (9c7f4f71): 54 cites re-anchored across 40 cards,
none of it new drift, since no Python file under `goc/` changed in the week. The
enclosing-definition tie-break placed 42 of them, its first run on the deck.
The other 12 are the cites above. Declined for a reader: 250 ambiguous
occurrence, 146 trivial anchor, 22 anchor text absent, 17 ambiguous match, 2
incoherent ranges as they arrived, and 1 half-moved range. A further 10 cites
name paths that do not resolve, and 2 were held. The committed re-run
proposed no further repair. Six of the repairs stranded a path-less `line N`
label beside them, logged on
[`citation-repair-pass-leaves-behind-line-numbers-written-without-a-file-path`](../citation-repair-pass-leaves-behind-line-numbers-written-without-a-file-path/).

`reproduce.py` exits 0 today: 0 of the 2026-12-14 pass's 75 cites are wrong
after seven days. That is a quiet week, not a fix. No commit in those seven
days touched a Python file under `goc/`, where nearly all of those cites
point; only skill prose changed. The
2026-11-16 pass, measured the same way, was 99% wrong after six days. As
`## Decision required` already says, DoD item 1 can only be met honestly by
redefining what the script counts as decay. Until then, a green run says
how much code changed after the last pass, not which citation form the deck
uses.
