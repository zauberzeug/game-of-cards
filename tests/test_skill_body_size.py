"""Regression guard: hot-path skill bodies stay lean.

Skill bodies load into the conversation on every invocation and persist
for the rest of the session, so their size is a per-invocation tax on
every consuming repo (measured downstream: 31% of a project's session
usage went to this plugin, finish-card alone 15%). The workhorse skills
are restructured for progressive disclosure — the happy path lives in
SKILL.md, edge-case material in a sibling ``reference.md`` that the
model reads only when the situation arises. This guard keeps future
edits from re-fattening the hot path: new edge-case prose belongs in
the sibling, not the core.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TEMPLATE_SKILLS = ROOT / "goc" / "templates" / "skills"

# The frontmatter's `allowed-tools` block is not part of the tax: Claude Code
# loads the body without its frontmatter, and the entries are verbatim copies
# of the skill's own `!` fences (pinned by tests/test_skill_preamble_blocks.py).
# Counting them would charge every pre-approved fence twice against the cap.
_ALLOWED_TOOLS_BLOCK = re.compile(r"^allowed-tools:\n(?:[ \t]+- .*\n)+", re.MULTILINE)


def taxed_size(path: Path) -> int:
    """Bytes of SKILL.md minus its frontmatter `allowed-tools` block."""
    text = path.read_text(encoding="utf-8")
    size = len(text.encode("utf-8"))
    if text.startswith("---\n") and "\n---\n" in text[4:]:
        frontmatter = text[: text.index("\n---\n", 4) + 1]
        for block in _ALLOWED_TOOLS_BLOCK.findall(frontmatter):
            size -= len(block.encode("utf-8"))
    return size


# Bytes of SKILL.md (frontmatter + body, minus `allowed-tools`). The capped set is the hot path
# (the per-card-cycle verbs plus the cross-referenced schema skill) and the
# occasional skills that got the same progressive-disclosure split later.
# kickoff's cap is higher because its body is mostly verbatim dialog text
# delivered to the user, which cannot move to the reference sibling.
#
# card-schema and refine-deck were raised on 2026-08-03 by the card
# `meta-fix-predicate-cannot-fire-on-a-newly-filed-umbrella-card`: the
# canonical-tags table gained a per-row `check` column plus the two-line rule
# saying what `judgment` implies for a sweep, and both had been sitting within
# 5 bytes of their cap. The rationale (three measured failures of the old
# single-predicate rule) went to the reference siblings as this guard
# prescribes; what stayed is the contract itself, which a reader of the table
# cannot act on from a pointer.
#
# refine-deck was raised again on 2026-08-10 by the card
# `refine-deck-citation-check-cannot-detect-line-drift-in-a-growing-file`: the
# defunct-citation check was specified as a `line <= EOF` bounds test with
# measured recall 0 of 482, and its replacement is an anchor comparison plus a
# four-step repair recipe. The long form (why bounds fails, the resolution
# rules, the residue table) went to the reference sibling; the rule and the
# recipe stayed in the core because an agent that has to follow a pointer to
# learn the test will run the bounds test it already remembers.
#
# refine-deck was raised a third time on 2026-08-17 by the card
# `second-citation-repair-pass-moves-correct-cites-onto-unrelated-code`: step 2
# of that same recipe anchored on the card's creating commit, which is correct
# exactly once — a repair pass rewrites the number, and reading a rewritten
# number at the creating commit resolves unrelated code (measured: 165 of 850
# correct cites would have been moved on this deck's second pass). Its
# replacement is the history walk that finds the commit which last wrote the
# number. The measurement and the why went to the reference sibling; the walk
# itself stayed in the core for the reason above — an agent that has to follow
# a pointer to learn the anchor will use the one-liner in front of it.
#
# create-card and finish-card were raised on 2026-08-24 by the card
# `parked-decision-cards-are-never-re-checked-against-the-code-that-moved-under-them`:
# dedup ran on titles only, and a title is written in the filer's vocabulary
# while the symbol sits in the body. Measured on this deck, three cards
# described one `goc --waiting` defect; two sat at `human_gate: decision` for
# 61 days after the third was fixed and closed, with no edge between them.
# The two skills now carry the body-grep at both ends of a card's life —
# create-card before filing, finish-card before the close. The measurement,
# the worked instance and the gated-card etiquette went to the reference
# siblings; what stayed in each core is the one-line rule plus the grep,
# because an agent that has to follow a pointer to learn that titles are
# insufficient will run the title grep it already remembers. create-card was
# at 9996 of 10000 before this, so no addition of any size would have fit.
#
# refine-deck was raised a fourth time on 2026-09-01 by the card
# `citation-repair-pass-has-no-rule-for-cites-inside-fenced-code-blocks`: the
# repair recipe said whether a number CAN be relocated and nothing about
# whether it SHOULD be, so a cite inside a fenced block was left to each
# pass's invention — and the two defensible inventions disagree on every
# fenced cite in the deck (measured: 49 comment labels, which must be
# repaired, against 17 pasted-output records, which must not). The 2026-08-31
# pass invented "skip every fenced cite" and left 28 defunct labels it had
# already computed valid relocations for. What stayed in the core is the
# scope rule and its marker test; the census, the failed pass and the
# reporting shape went to the reference sibling. A pointer would not have
# worked here for a sharper reason than the earlier three raises: the defect
# IS a pass inventing the missing rule rather than going to look for it.
#
# refine-deck was raised a fifth time on 2026-09-07 by the card
# `citation-repair-pass-maps-range-endpoints-independently-and-corrupts-the-range`:
# step 1 of the recipe mapped a range's two endpoints as independent
# single-line lookups and never asked whether the repaired pair still bounded
# a block, so a pass that relocated one endpoint and left the other emitted a
# range naming nothing (measured: twelve such cites across eight open cards,
# one inverted span reaching 232 lines from a 3-line block). The wreck is then
# invisible — both endpoints anchor cleanly in isolation, so the next pass
# verdicts it `current` and never declines. What stayed in the core is the
# pair check and the refusal to re-map an already-incoherent range; the
# census, the compounding trace and the fourth decline row went to the
# reference sibling. Same reason as the fourth raise: the defect IS a pass
# filling in a rule the recipe did not state, so a pointer is what failed.
#
# refine-deck was raised a sixth time on 2026-09-14 by the card
# `citation-repair-pass-calls-a-cite-current-when-its-anchor-line-is-a-brace-or-blank`:
# the recipe's non-triviality predicate ran on the relocate step only, so a
# line too weak to move a cite by one line was strong enough to certify it for
# another pass — `}` at the cited offset in HEAD matching `}` at the anchor
# commit verdicts `current` (measured: 46 of 413 `current` verdicts over 28
# open cards, one of them certifying a cite that missed its named function by
# 910 lines through three consecutive passes). What stayed in the core is the
# refusal itself, moved ahead of the comparison into step 3; the asymmetry
# argument, the census and the widened decline row went to the reference
# sibling. A pointer fails here for the same reason as the fourth and fifth
# raises, sharpened: the verdict this catches emits NO output at all, so a
# pass that does not already carry the rule has nothing to go look it up from.
#
# refine-deck was raised a seventh time on 2026-09-14 by the card
# `citation-repair-pass-gives-two-cites-in-one-card-the-same-anchor-when-their-numbers-collide`:
# step 2's history walk identified a cite by its TOKEN and tested presence with
# a substring search, so `path:N` read as present inside a `path:N-M` the same
# card carried and inherited the range's older anchor — and where one token
# sits at two occurrences of a card, the two share one history and no walk can
# anchor them apart at all (measured: two colliding anchors proposed for a
# rewrite onto the line above the function their card named, over a population
# of 63 open cards holding a repeated token). What stayed in the core is the
# set-membership presence test and the repeated-token DECLINE, plus the
# closing re-run that asserts the pass is a fixed point; the why, the census
# and the fifth decline row went to the reference sibling. A pointer fails
# here for a reason the sixth raise does not cover: every per-cite rule PASSES
# on the repair this produces — real anchor, unique match, confident rewrite —
# so a pass carrying only a pointer has no symptom that would send it looking.
#
# refine-deck was raised an eighth time on 2026-09-14 by the card
# `citation-repair-pass-declines-a-moved-function-whose-definition-line-gained-a-parameter`:
# step 4 relocated a defunct cite on exact full-line equality, which makes the
# anchor LINE the unit of identity even where the line is a `def` — so a
# keyword-only parameter appended to a signature reports the function as
# refactored away while it sits uniquely named a few lines down (measured: 12
# declines over 9 open cards, and ONE refactor that added `*, probe: bool =
# False` to five install-time writers produced most of them). What stayed in
# the core is the name retry, its ambiguity DECLINE, and its subordination to
# step 1's pair check; the identity argument, the census and the two narrowed
# residue rows went to the reference sibling. A pointer fails here the way it
# failed on the fourth through seventh raises, with one twist of its own: the
# decline is honest OUTPUT, so a pass carrying only a pointer reads a
# well-formed refusal and has no reason to suspect a rule is missing behind it.
#
# deck was raised on 2026-10-04 by the card
# `deck-skill-promises-git-merge-settles-claim-races-the-default-config-never-detects`:
# its parallel-sessions sentence said git's merge settles a simultaneous claim
# race, whichever commits first wins. By default a claim stays in the
# claimer's clone, so two clones both claim one card and nothing merges at
# claim time; the protection exists only as the opt-in `workflow.claim_push`.
# The integration behavior per identity setup went to the reference sibling.
# What stayed in the core is the default and the opt-in's name, because the
# old sentence was itself the false reassurance: a core that only points at
# the sibling still tells a reader who stops there nothing about claim_push.
# The skill had 35 bytes of headroom.
#
# refine-deck was raised a ninth time on 2026-10-24 by the card
# `parked-decision-cards-are-never-re-checked-against-the-code-that-moved-under-them`:
# nothing re-checked a gated card against the code it cites, so a parked card
# whose defect later work had fixed kept advertising it (two cards, 61 days),
# and the maintainer decided the remedy is a refine-deck category. What stayed
# in the core is the ordering (the scan runs BEFORE the citation repair, which
# moves numbers onto lines that exist and so erases the very signal the scan
# reads), the as-filed anchor, and the reproduce-first, never-retire rule
# (measured 2026-10-22: 37 of 38 anchor-stale gated cards were still live, so
# an absent anchor read as a fix would have retired 37 real bug reports). The
# scan script, the measurements and the entry template went to the reference
# sibling. A pointer alone fails twice over: a pass that has not read the rule
# runs the repair step it already knows and destroys the evidence first, and a
# pass that finds an absent anchor without the rule reads it as the fix the
# citation step's own decline row half-invites. The skill had 26 bytes of
# headroom.
#
# refine-deck was raised a tenth time on 2026-10-30 by the card
# `goc-validate-accepts-a-card-body-that-carries-a-second-copy-of-the-frontmatter`:
# a 2026-08-24 pass rewriting a decision section located it by searching the
# whole README, matched the heading's text inside a DoD line first, and spliced
# a DoD fragment, the `---` closer and a stale second body into the card (206
# lines became 397, unnoticed for two months). What stayed in the core is the
# rule — edit the body, find a section by its line-anchored heading — and the
# name of the warning `goc validate` now emits for the damage; the incident,
# the split snippet and the repair recipe went to the reference sibling. A
# pointer alone fails because nothing sends a pass to look for one: a section
# rewrite reads as plain text editing, and the pass that did the damage
# invented its own split. The skill had 48 bytes of headroom.
#
# refine-deck was raised an eleventh time on 2026-11-09 by the card
# `citation-repair-pass-moves-correct-cites-when-a-parallel-commit-lands-beside-the-card`:
# the citation recipe read the commit that WROTE a number as the tree the
# number was COUNTED on, and on a shared branch a card can be counted against a
# parallel commit to the cited file landing minutes after it, or against the
# tree just before one landing minutes ahead of it (measured: five cites over
# two cards, at +400 s and -37 s; three of them left on `print` lines for four
# months). What stayed in the core is step 4's opening sentence — the
# ten-minute window, the two readings, the prose read — and the new DECLINE in
# the list of declines; the mechanics, the census and the two shapes no window
# reaches went to the reference sibling. A pointer alone fails the way it did
# on the seventh raise: every per-cite rule passes on the move this produces —
# substantial anchor, unique match, a first-round proposal the re-run accepts
# — so a pass carrying only a pointer has no symptom to send it looking. The
# skill had 102 bytes of headroom.
#
# refine-deck was raised a twelfth time on 2026-11-20 by the card
# `citation-re-run-still-proposes-false-repairs-when-a-cite-inherits-its-siblings-old-number`:
# step 2's walk took the commit where a cite token turns from absent to
# present, and a renumbering pass that moves one cite off a number and its
# sibling onto it in ONE commit writes the sibling's number without the token
# ever turning, so the walk anchored the inheriting cite on the sibling's code
# (measured: the 2026-11-16 pass's committed re-run proposed two such moves,
# both false, and by 2026-11-20 the file had grown past the HEAD check that
# had held them back). What stayed in the core is the slot comparison — the
# cite's line with numbers masked plus its place on the line, and the two
# tests that make a commit a hand-off; the shape, the reworded-line case and
# the census went to the reference sibling. A pointer alone fails the way it
# did on the seventh and eleventh raises: every per-cite rule passes on the
# move, and the next pass meets it in its FIRST round, where nothing sets it
# apart from a real repair. The skill had 25 bytes of headroom.
#
# refine-deck was raised a thirteenth time on 2026-11-23 by the card
# `citation-repair-pass-rewrites-tracebacks-quoted-in-card-prose`: the scope
# rule's only mechanical record test, the comment-marker test, reads fenced
# lines only, so a traceback frame quoted in a prose bullet read as a cite
# about HEAD (measured: every pass after the rule shipped renumbered the one
# such frame on this deck, four in a row, until a hand restore, and the next
# pass proposed the move again). What stayed in the core is one sentence —
# a record quoted in prose is still a record, moved into a fence with its
# numbers as filed so the marker test holds it from then on — plus "left in
# place" for an undecidable cite; the history, the restore-from-history rule
# and the rejected keyword test went to the reference sibling. A pointer
# alone fails the way it did on the fourth raise, sharpened: the core's own
# test calls every prose cite an assertion, so a pass that applies it has no
# reason to suspect a record. The skill had 26 bytes of headroom.
#
# create-card was raised on 2026-11-23 by the same card: Step 5 said which
# evidence a card carries and not where it goes, so a card quoted a
# traceback's frame chain in a prose bullet, outside the only place the
# citation pass can tell a record from a cite. The rule that quoted output
# goes verbatim in a fenced block is the authoring half of that fix, and it
# has to sit on the line an author writes the evidence from: a pointer is
# followed only by a reader who already suspects a rule. The skill had 1 byte
# of headroom, so no addition of any size would have fit.
#
# refine-deck was raised a fourteenth time on 2026-12-01 by the card
# `refine-deck-unverified-decay-prescribes-a-disproved-flip-the-engine-refuses-on-gated-cards`:
# two Step 2 categories, the 90-day unverified decay and the stale-open survey,
# prescribed a `disproved` flip that the engine has refused since 2026-05-30 on
# every card whose `human_gate` is not `none`, and `goc new` files at
# `decision` by default (measured 2026-11-30: 5 of 8 live unverified parks and
# 83 of 86 stale-open cards gated; that day's pass refuted two gated parks and
# had to borrow a disposition from the stale-parks category by analogy). What
# stayed in the core is the rule, in each category: the flip needs
# `human_gate: none`, and a gated card gets the Staleness re-check entry, keeps
# its gate and tags, and is named for a human to retire. The four-part
# disposition, the triage-preview note and the verdict lines went to the
# reference sibling. A pointer alone fails here because the symptom points the
# wrong way: a pass that tries the flip meets an error naming `goc decide`, so
# the only remedy in front of it is the one it must not take. The skill had 60
# bytes of headroom.
#
# refine-deck was raised a fifteenth time on 2026-12-14 by the card
# `citation-repair-pass-declines-repeated-lines-that-their-enclosing-function-tells-apart`:
# step 4 declined every anchor line HEAD holds more than once as an ambiguous
# match, though a statement that repeats in a file usually repeats in
# different functions, and the anchor tree and HEAD both name the function
# around each copy (measured: 71 such declines in 50 cards, every one
# decision-gated, a median 144 days after their numbers were written; the
# enclosing definition places 49 of them). What stayed in the core is the
# tie-break — keep the copies whose enclosing `def`/`class` chain equals the
# anchor line's, relocate on exactly one — and the shapes that still decline;
# the identity argument, the census, the `ast` reader and the two rejected
# tie-breaks went to the reference sibling. A pointer alone fails the way it
# did on the eighth raise: the decline is honest OUTPUT, so a pass carrying
# only a pointer reads a well-formed refusal with no reason to look behind it,
# and the tie-break in front of it, the copy nearest the old number, is the
# wrong one. The skill had 102 bytes of headroom.
BODY_CAPS = {
    "create-card": 10_600,
    "finish-card": 10_500,
    "advance-card": 10_000,
    "decide-card": 10_000,
    "next-card": 10_000,
    "pull-card": 10_000,
    "card-schema": 12_800,
    "deck": 10_100,
    "refine-deck": 17_200,
    "kickoff": 11_000,
    "audit-deck": 10_000,
}


# Bytes of the marker-bounded briefing block template injected into every
# consumer's AGENTS.md / CLAUDE.md. Consumers' bootstrap files have hard
# char budgets (OpenClaw trims at bootstrapMaxChars, default 20k), so the
# goc-owned block must stay a pointer surface: discovery signal, skill
# list, one-line rules. Methodology prose belongs in the skills.
BRIEFING_CAP = 2_500
BRIEFING_TEMPLATE = ROOT / "goc" / "templates" / "AGENTS_GOC.md"


class SkillBodySizeTest(unittest.TestCase):
    def test_hot_path_skill_bodies_fit_their_caps(self) -> None:
        over_cap: list[str] = []
        for name, cap in sorted(BODY_CAPS.items()):
            path = TEMPLATE_SKILLS / name / "SKILL.md"
            size = taxed_size(path)
            if size > cap:
                rel = path.relative_to(ROOT)
                over_cap.append(f"{rel}: {size} > {cap}")
        self.assertEqual([], over_cap)

    def test_capped_skills_exist(self) -> None:
        for name in BODY_CAPS:
            self.assertTrue(
                (TEMPLATE_SKILLS / name / "SKILL.md").is_file(),
                f"capped skill vanished: {name}",
            )


class BriefingBlockSizeTest(unittest.TestCase):
    def test_briefing_template_fits_its_cap(self) -> None:
        size = BRIEFING_TEMPLATE.stat().st_size
        self.assertLessEqual(
            size,
            BRIEFING_CAP,
            f"{BRIEFING_TEMPLATE.relative_to(ROOT)}: {size} > {BRIEFING_CAP}; "
            "the marker block is always-loaded in every consumer — move new "
            "prose into a skill and leave a one-line pointer.",
        )


if __name__ == "__main__":
    unittest.main()
