"""Regression guard: refine-deck's citation repair survives a SECOND pass.

The hygiene pass repairs a rotted `file:line` cite by reading the cited
line's text at some earlier commit (the ANCHOR) and relocating that text
in HEAD. Which commit to anchor at is the whole question, and it only
becomes visible on the second pass: while a cite still carries the number
the card was filed with, the card's creating commit and the commit that
wrote the number are the same commit. Once a repair pass has rewritten
the number — its entire job — they diverge, and reading the new number at
the creating commit resolves whatever unrelated code sat at that offset
back then. The recipe then finds that text elsewhere in HEAD and moves
the cite onto it, passing its own uniqueness guard because the wrong
anchor is genuinely unique.

Measured on this project's deck one week after its first repair pass, the
creating-commit anchor would have moved 165 of 850 correct open-card
cites onto unrelated code (the card
`second-citation-repair-pass-moves-correct-cites-onto-unrelated-code`
carries the replay). That measurement can only ever be taken on a deck
that has already been repaired once, so the fixture below builds the
two-pass shape directly: a cite is filed, drifts, is repaired, and drifts
again. Both recipes agree on every commit but the last.

The recipe under test is the one the skill PROSE specifies — parsed out
of `SKILL.md` — not a copy of it, so the guard fails when the shipped
instructions regress, which is where the defect lived.

The same file also guards the recipe's SCOPE, for the same reason at one
remove: `citation-repair-pass-has-no-rule-for-cites-inside-fenced-code-blocks`
found that the recipe said whether a number could be relocated and
nothing about whether it should be, so a cite inside a fenced block was
left to each pass's invention. The two defensible inventions — every
fenced cite is evidence, skip it; a fence means nothing, rewrite it —
disagree on every fenced cite in the deck, and each is wrong on one of
the two shapes a fence holds (49 comment labels that must be repaired,
17 pasted-output records that must not). Prose that names the fence
without naming both dispositions leaves the invention open, so the
guard classifies rather than greps.

A third gap in the same recipe gets the same treatment, and needs a
functional half as well:
`citation-repair-pass-maps-range-endpoints-independently-and-corrupts-the-range`
found that a range cite's two endpoints were mapped as independent
single-line lookups, with nothing asking afterwards whether the pair
still bounded a block. Endpoints usually move together, so the rule
reads correct until the day one endpoint relocates and the other reads
`current` at its own line — and from then on the wreck is invisible,
because both numbers anchor cleanly in isolation and no pass ever
declines it. Twelve such cites sat across eight open cards. So the prose
classifier below is paired with a fixture reproducing exactly that
divergence, and the guard proves the shipped recipe DECLINES the repair
it must decline rather than only proving the words changed.

A fourth gap in the recipe, and the only one on the DECIDE side:
`citation-repair-pass-calls-a-cite-current-when-its-anchor-line-is-a-brace-or-blank`
found the non-triviality predicate running on the relocate step alone.
The same line the recipe refuses as evidence FOR a rewrite — a blank, a
bare brace, "anything under roughly 12 characters, which match
everywhere" — was accepted as evidence AGAINST one, because step 3 was a
bare text comparison with no predicate on what it compared. So `}` at
the cited offset in HEAD matching `}` at the anchor commit verdicted
`current`, and a `current` verdict is silence: no decline line, no
residue row, nothing a reader could notice. Measured on this deck, 46 of
413 such verdicts over 28 open cards rested on a line the recipe's own
guard called unusable. The fixture below is the worst shape of it,
because a blank line cannot decay: an author's off-by-one is frozen into
a permanent `current` that every later pass re-certifies.

A fifth gap sits one level under the anchor rule itself:
`citation-repair-pass-gives-two-cites-in-one-card-the-same-anchor-when-their-numbers-collide`
found that the walk identifies a cite by its TOKEN and tests presence
with a substring search, neither of which pins the OCCURRENCE being
repaired. So `path:N` reads as present inside a `path:N-M` the same card
carries and inherits the range's older anchor; and where a past repair
has landed one cite on a number another already held, the two
occurrences share one history and no walk can anchor them apart at all.
Either way the cite is anchored on text it never named, verdicted
defunct while correct, and moved. The last fixture below is the first
half — a card carrying a range and a single-line cite, where the two
readings each produce a confident unique relocation onto a different
line — and the decline is the second, because occurrence-awareness in
the presence test cannot rescue a token the card holds twice.

A later gap sits in no per-cite rule at all, but in WHEN the closing
re-run runs:
`citation-idempotence-re-run-reports-false-repairs-until-the-pass-commits`
found the fixed-point check reading the card's history out of `git log`
while the rewrites it was checking sat uncommitted in the working tree. A
cite the pass had just written therefore anchored on the last COMMITTED
turn of its number — on a renumbering pass, a retired occurrence that
named a different cite — and the check proposed moving a correct cite
onto that cite's code: three such proposals over one pass's 269 repairs,
and zero once the same pass had committed. The classifier pins the order
and its reason, and the fixture replays that second pass both ways.

The last gap sits under the walk's own premise:
`citation-repair-pass-moves-correct-cites-when-a-parallel-commit-lands-beside-the-card`
found the commit that WROTE a number read as the tree the number was
COUNTED on. On a branch several agents commit to, a card can be counted
against a parallel commit to the cited file that lands minutes after it, or
against the tree just before one that landed minutes ahead of it; either way
the anchor names code its author never read, and the recipe moves a correct
cite past every guard it has (five cites over two cards on this deck). The
fixtures replay both directions with pinned commit times, the classifier
pins the window, the two readings, the prose read and the decline, and the
scope tests prove the rule leaves an ordinary repair alone.

Committing first did not close the re-run either:
`citation-re-run-still-proposes-false-repairs-when-a-cite-inherits-its-siblings-old-number`
found a commit that writes a number without the token ever turning. When
two cites of one card sit exactly one shift apart, a renumbering pass moves
one cite off `N` and the other onto it in the same commit, so the token is
present on both sides of the commit that wrote the inheriting cite's number
and the walk takes the sibling's older turn. The 2026-11-16 pass's committed
re-run proposed two such moves, both false. The fixture builds that pass,
on two lines and inside one line, and a reworded line proves the rule
leaves a cite that merely kept its number alone.

The scope rule had a gap of its own, in where its test reaches:
`citation-repair-pass-rewrites-tracebacks-quoted-in-card-prose` found the
comment-marker test, the scope rule's only mechanical record test, reading
fenced lines only. A traceback frame quoted in a prose bullet therefore read
as a cite about HEAD, and every pass after the rule shipped renumbered the one
such frame on this deck, four in a row, until a hand restore. The classifier
beside the fenced-scope one pins the move that brings such a record under the
marker test (into a fence, numbers as filed) and the reason for it, and two
weaker rules prove the classifier refuses a record recognised but left in
prose, and one fenced only after its numbers moved.

The relocate step's own decline had one more gap:
`citation-repair-pass-declines-repeated-lines-that-their-enclosing-function-tells-apart`
found step 4 declining every anchor line HEAD holds more than once, though a
statement that repeats in a file usually repeats in different functions and
the anchor tree and HEAD both name the function around each copy. The
2026-12-14 pass left 71 such declines in 50 decision-gated cards, and the
enclosing definition places 49 of them. The classifier pins the tie-break, its
read of the anchor tree and the shapes that still decline; the fixture puts
the cited guard in three predicates and proves the documented recipe places
it in the one the card names, where the copy nearest the old number is a
sibling's.

That tie-break's trigger had a gap of its own:
`citation-repair-pass-moves-a-cite-into-another-function-when-its-line-survives-only-there`
found it counting copies in HEAD alone. When a definition rewrites its copy of
a repeated line while a sibling's copy survives, HEAD holds one copy, the
match reads as unique, and the recipe moved the cite into the sibling past
every guard: one live cite on this deck, a sister call site, would have landed
on the call site its card contrasts it with. The classifier pins the count at
the anchor commit, the fixture replays that rewrite and the rename the rule
costs, and a scope test proves a line unique at the anchor commit still
follows a renamed function.
"""

from __future__ import annotations

import ast
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "goc" / "templates" / "skills" / "refine-deck" / "SKILL.md"
REFERENCE = ROOT / "goc" / "templates" / "skills" / "refine-deck" / "reference.md"

CREATING = "creating-commit"
AUTHORING = "authoring-commit"

# Fenced-cite scope verdicts. BLANKET covers both inventions the silence
# allowed: they differ only in which shape they damage, and neither states
# a disposition per shape, so the prose reads the same to the classifier.
SPLIT_BY_CLAIM = "split-by-what-the-cite-claims"
BLANKET = "one-rule-for-every-fenced-cite"

# Prose-record verdicts. PROSE_RECORD_UNREACHED is the scope rule as it
# shipped from 2026-09-01 to 2026-11-23: its one mechanical record test, the
# marker test, reads fenced lines only, so a record quoted in prose reads as a
# cite about HEAD unless a pass recognises it by reading — on every pass anew.
PROSE_RECORD_FENCED = "prose-record-moved-under-the-marker-test"
PROSE_RECORD_UNREACHED = "prose-record-left-to-each-pass"

# Range-repair verdicts. PAIR_UNCHECKED is the recipe as it shipped from
# 2026-08-10 to 2026-09-07: two endpoints mapped, nothing asked afterwards
# about what they bound.
COHERENCE_GUARDED = "pair-checked-after-both-endpoints-map"
PAIR_UNCHECKED = "endpoints-mapped-independently"

# Decide-step verdicts. DECIDE_UNGUARDED is the recipe as it shipped from
# 2026-08-10 to 2026-09-14: compare the two texts and believe the answer,
# with the non-triviality predicate reserved for the relocate step below it.
DECIDE_GUARDED = "trivial-anchor-refused-before-comparing"
DECIDE_UNGUARDED = "compared-whatever-the-anchor-line-held"

# Anchor-walk verdicts. TOKEN_WALK is the recipe as it shipped from
# 2026-08-17 to 2026-09-14: presence tested as a substring of the README
# text, with a cite identified by its token and nothing else.
OCCURRENCE_GUARDED = "token-exact-and-repeats-declined"
TOKEN_WALK = "substring-presence-on-a-bare-token"

# Relocate-step verdicts. EXACT_LINE_ONLY is the recipe as it shipped from
# 2026-08-10 to 2026-09-14: full-line equality, which makes the anchor LINE
# the unit of identity even where the line is a definition.
NAME_GUARDED = "definition-relocated-by-its-name"
EXACT_LINE_ONLY = "exact-full-line-equality"

# Re-run ordering verdicts. RERUN_UNORDERED is the recipe as it shipped from
# 2026-09-14 to 2026-09-25: apply the rewrites, then re-run, with the commit
# named nowhere — so a pass reading it literally re-runs over a working tree
# the history walk cannot see.
COMMIT_THEN_RERUN = "rewrites-committed-before-the-re-run"
RERUN_UNORDERED = "re-run-with-the-commit-unplaced"

# Neighbouring-commit verdicts. NEIGHBOUR_UNREAD is the recipe as it shipped
# from 2026-08-10 to 2026-11-09: the commit that wrote a number is read as the
# tree the number was counted on, and no other tree is ever consulted.
NEIGHBOUR_GUARDED = "neighbour-tree-read-and-decided-by-the-prose"
NEIGHBOUR_UNREAD = "neighbour-tree-never-read"

# Hand-off verdicts. HANDOFF_UNSEEN is the recipe as it shipped from
# 2026-08-17 to 2026-11-20: a commit with the token on both sides never
# wrote it, so a number one rewrite moved from one cite to another keeps
# the first cite's history.
HANDOFF_FOLLOWED = "slot-compared-where-the-token-is-on-both-sides"
HANDOFF_UNSEEN = "a-token-kept-across-a-commit-was-never-written-there"

# Repeated-line verdicts. TEXT_ONLY is the recipe as it shipped from 2026-08-10
# to 2026-12-14: an anchor line HEAD holds more than once is an ambiguous match
# and declines, however plainly the definition around each copy tells them
# apart. The two cheaper tie-breaks a pass might invent in its place, the copy
# nearest the old number and a line diff, identify the line by its text and a
# coordinate, and read the same.
ENCLOSING_GUARDED = "repeated-line-placed-by-its-enclosing-definition"
TEXT_ONLY = "repeated-line-identified-by-its-text-alone"

# Copy-count verdicts. HEAD_COPIES_ONLY is the recipe as it shipped on
# 2026-12-14: the tie-break above runs on two or more copies in HEAD, so a line
# the anchor tree held twice and HEAD holds once reads as a unique match
# wherever that copy sits, in a sibling's definition included.
ANCHOR_COPIES_COUNTED = "copies-counted-in-head-and-at-the-anchor-commit"
HEAD_COPIES_ONLY = "copies-counted-in-head-alone"

# What the recipe answers about one cited line.
CURRENT = "current"
DEFUNCT = "defunct"
DECLINE_TRIVIAL = "decline-trivial-anchor"
DECLINE_OCCURRENCE = "decline-ambiguous-occurrence"
DECLINE_ANCHOR_TREE = "decline-anchor-tree-ambiguous"

# How the pass finds the cites in a card — reused as the membership test the
# fixed presence rule prescribes, so the fixture cannot drift into a second
# extractor the way the prose drifted into a second predicate.
CITE_TOKEN = re.compile(r"[\w./-]+\.py:\d+(?:-\d+)?")

# A definition line, and the name that identifies it. Mirrors the shape the
# shipped prose names — `def <name>(` / `class <name>(` — so the fixture
# cannot drift into a looser matcher than the one the recipe prescribes.
DEFN = re.compile(r"^\s*(?:async\s+)?(def|class)\s+([A-Za-z_]\w*)\s*\(")

# A repaired pair wider than this is no longer addressing a block. Mirrors
# the threshold the shipped prose names and the one the card's reproduce.py
# scans the deck with.
MAX_PLAUSIBLE_SPAN = 500

# A commit to the cited file this close to the anchor commit, on either side,
# may hold the tree the number was counted on. Mirrors the ten minutes the
# shipped prose names; both instances on this deck sit inside it (+400 s and
# -37 s).
WINDOW_SECONDS = 600

CARD = "a-card-whose-cite-was-repaired-once"
CITED_FILE = "src/app.py"

# Line 6 is `def target(payload):` — what the card is about.
# Line 11 is the decoy's return — unrelated code that the creating-commit
# anchor lands on once the cite has been repaired to 11.
V1 = [
    '"""Fixture module."""',
    "",
    "def helper():",
    '    return "helper result"',
    "",
    "def target(payload):",
    "    return payload * 2",
    "",
    "",
    "def decoy():",
    '    return "decoy sentinel that is long and unique"',
    "",
    "def tail():",
    "    return None",
]
INSERT_1 = ["import os", "import sys", "", "CONST_A = 1", ""]
INSERT_2 = ["import json", "import re", "", "CONST_B = 2", ""]

TARGET_LINE_IN_HEAD = 16  # `def target(payload):` after both inserts
DECOY_LINE_IN_HEAD = 21  # the decoy return after both inserts

# The range fixture, and the one coincidence the defect needs. The cited
# block is lines 6-8. Line 8's text is a repeated idiom that also sits at
# line 4, so inserting exactly that gap — four lines — above the module
# leaves the END anchor reading unchanged AT ITS OWN NUMBER while the START
# anchor has moved down. Each endpoint is then correct in isolation and the
# pair is inverted, the same coincidence that broke twelve cites on this
# deck. The insert is sized to the gap deliberately: a shorter or longer
# one makes the end endpoint defunct too, and it relocates ambiguously.
RANGE_V1 = [
    '"""Fixture module."""',
    "",
    "def alpha():",
    "    return compute(payload)",
    "",
    "def target(payload):",
    "    value = payload * 2",
    "    return compute(payload)",
    "",
    "def omega():",
    "    return None",
]
RANGE_INSERT = ["import os", "import sys", "", "CONST_A = 1"]
RANGE_CITED = (6, 8)
RANGE_START_IN_HEAD = 10  # `def target(payload):` after the insert
RANGE_END_UNMOVED = 8  # line 8 in HEAD is the idiom from old line 4

# The blank-anchor fixture reuses V1 and INSERT_1, because between them they
# already hold the coincidence the defect needs. Line 5 of V1 is the blank
# directly above `def target(payload):` — the off-by-one a card author writes
# once and no pass can catch. INSERT_1 is five lines ending in a blank, so
# line 5 of HEAD is blank as well: anchor and HEAD agree, the cite verdicts
# `current`, and the function it names has moved to line 11.
TRIVIAL_CITED = 5
TRIVIAL_TARGET_IN_HEAD = 11

# The colliding-anchor fixture. The card carries TWO cites — a range over the
# target block and a single line inside the helper above it — and the story is
# the one the deck produced: the file grows, a pass repairs both, and the
# number the single-line cite lands on is one the RANGE already spelled at an
# older commit. A substring presence test therefore sees that token as present
# from the range's own filing and anchors the helper cite on whatever sat at
# that offset back then, which here is the target's `def` line. Both readings
# then relocate uniquely and confidently, onto different lines: this is the
# shape that WRITES rather than mis-verdicts.
COLLIDE_V1 = [
    '"""Fixture module."""',
    "",
    "def alpha():",
    '    return "alpha sentinel value"',
    "",
    "def target(payload):",
    "    value = payload * 2",
    "    return value",
    "",
    "def omega():",
    "    return None",
]
COLLIDE_INSERT_1 = ["import os", "import sys"]
COLLIDE_INSERT_2 = ["import json", "import re", "CONST_B = 2"]

COLLIDE_BLOCK_FILED = (6, 8)  # the target block at the filing commit
COLLIDE_BLOCK_REPAIRED = (8, 10)  # the same block after the first insert
COLLIDE_SINGLE_LINE = 6  # the helper's return, after the first insert
COLLIDE_SINGLE_CITE = f"{CITED_FILE}:{COLLIDE_SINGLE_LINE}"
ALPHA_LINE_IN_COLLIDE_HEAD = 9  # where the helper's return actually went
TARGET_LINE_IN_COLLIDE_HEAD = 11  # where the RANGE's anchor text went


# The signature-drift fixture. The card cites a function by its `def` line;
# the file then grows AND the function gains a keyword-only parameter, so the
# anchor text is nowhere in HEAD while the function it names is one grep away
# and uniquely named. This is the shape one refactor produces in families —
# five install-time writers on this repo gained `*, probe: bool = False` in a
# single commit and every card citing any of them lost its anchor at once.
SIG_V1 = [
    '"""Fixture module."""',
    "",
    "def helper():",
    '    return "helper result"',
    "",
    "def target(payload):",
    "    return payload * 2",
    "",
    "def omega():",
    "    return None",
]
SIG_INSERT = ["import os", "import sys", "", "CONST_A = 1", ""]
SIG_HEAD_DEF = "def target(payload, *, probe: bool = False):"
SIG_CITED = 6
SIG_TARGET_IN_HEAD = 11  # `def target(...)` after the insert

# The range half, built on the same coincidence the earlier range fixture
# needs: line 8's text is a repeated idiom that also sits at line 4, so an
# insert of exactly that gap leaves the END anchor reading unchanged AT ITS
# OWN NUMBER while the START — a `def` line whose signature also changed —
# only the NAME rule can map. The pair the mapper then hands over is
# inverted, which is what makes the pair check the deciding step.
SIG_RANGE_V1 = [
    '"""Fixture module."""',
    "",
    "def alpha():",
    "    return compute(payload)",
    "",
    "def target(payload):",
    "    value = payload * 2",
    "    return compute(payload)",
    "",
    "def omega():",
    "    return None",
]
SIG_RANGE_INSERT = ["import os", "import sys", "", "CONST_A = 1"]
SIG_RANGE_CITED = (6, 8)
SIG_RANGE_START_IN_HEAD = 10  # where the name rule maps the start
SIG_RANGE_END_UNMOVED = 8  # line 8 in HEAD is the idiom from old line 4

# The retired-occurrence fixture reuses V1 and INSERT_1. The card carries two
# single-line cites, both correct when filed: `:6` on the target's `def` and
# `:11` on the decoy's return. The file first grows BETWEEN them, so only the
# decoy cite rots, and a first pass moves it to `:16` — retiring the token
# `:11` from the card. The file then grows above both, and a second pass
# repairs the target cite onto `:11`: correct, and the very number the decoy
# cite carried two passes ago. Until that second pass commits, `:11`'s newest
# absent-to-present turn is the FILING commit, where line 11 was the decoy.
RETIRE_MID_INSERT = ["LIMIT_A = 1", "LIMIT_B = 2", "LIMIT_C = 3", "LIMIT_D = 4", ""]
RETIRE_FILED = (6, 11)  # (target, decoy) at the filing commit
RETIRE_PASS_1 = (6, 16)  # the first pass repairs the decoy cite only
RETIRE_PASS_2 = (11, 21)  # the second pass: both correct in HEAD
RETIRED_TOKEN = f"{CITED_FILE}:11"

# The hand-off fixture reuses V1, INSERT_1 and the retire card's sentences,
# with the two cites filed exactly one shift apart: `:6` on the target's `def`
# and `:11` on the decoy's return, five lines apart, and INSERT_1 is five
# lines. Growing the file above both moves the target onto 11 and the decoy
# onto 16, so ONE repair commit moves the decoy cite off `:11` and the target
# cite onto it. `:11` is present on both sides of that commit — the decoy's
# before, the target's after — and never turns there.
HANDOFF_FILED = (6, 11)  # (target, decoy) at the filing commit
HANDOFF_PASS = (11, 16)  # one commit repairs both: both correct in HEAD
HANDED_TOKEN = f"{CITED_FILE}:11"

# The neighbouring-commit fixtures carry pinned commit times, because the rule
# is a window: the file's first commit lands an hour before the card, the card
# lands at T_CARD, and any later growth a day after it — all outside the
# window — so the only commit inside it is the parallel one a fixture places.
T_BASE = 1_790_000_000
T_CARD = T_BASE + 3_600
T_LATER = T_CARD + 86_400

# The later tree, after the OpenClaw instance (a parallel commit 400 s after the
# card added lines above both handlers it cites). The card is counted against
# the tree that commit produces, so at the card's own commit each cited number
# holds the line just below the handler it names: a guard inside one handler,
# and a comment inside the other that names its handler too. Each sits
# uniquely in HEAD one line further down, which is where the anchor moves it.
LATER_V1 = [
    '"""Fixture plugin."""',
    "",
    "def on_session_start(ctx):",
    '    return ctx.notify("session reminder")',
    "",
    "def on_prompt(ctx):",
    "    if (ctx.exploring or ctx.tooling) and not ctx.has_work: return None",
    '    return ctx.append_system_context("deck-first reminder")',
    "",
    "def on_agent_end(ctx):",
    "    # TODO(verify-context-shape): on_agent_end's ctx shape is a guess",
    '    return ctx.notify("generalization check")',
]
LATER_NEIGHBOUR_INSERT = ['DECK_DIR = ".game-of-cards/deck"']
LATER_NEIGHBOUR_DELAY = 400
LATER_PROMPT_CITE = f"{CITED_FILE}:7"  # `def on_prompt` in the neighbour's tree
LATER_AGENT_END_CITE = f"{CITED_FILE}:11"  # `def on_agent_end` there
LATER_PROMPT_DECOY = 8  # the guard the anchor reads, in HEAD
LATER_AGENT_END_DECOY = 12  # the comment the anchor reads, in HEAD

# The earlier tree, after the auto-commit instance (a parallel commit 37 s
# before the card added lines above the calls it cites). The card is counted
# against the tree BEFORE that commit, so at the card's own commit its number
# holds the `print` one line above the call it names; a day later the file
# grows, the cite reads defunct, and the anchor tracks the `print`.
ENGINE_V1 = [
    '"""Fixture engine."""',
    "",
    "def cmd_status(card, targets):",
    '    print(f"Next: implement {card}; tick DoD items as you go.")',
    '    if auto_commit(targets, f"deck: {card} claimed"):',
    "        return 0",
    "    return 1",
]
ENGINE_NEIGHBOUR_INSERT = ["import shutil"]  # lands above the cited call
ENGINE_NEIGHBOUR_APPEND = ["", "def cmd_wait(card):", "    return None"]  # below it
ENGINE_GROWTH = ["import json", "import re", ""]
EARLIER_NEIGHBOUR_LEAD = 37
EARLIER_CITED = 5  # the call in the tree before the neighbour
EARLIER_DECOY_IN_HEAD = 8  # the `print` the anchor reads, after both inserts
EARLIER_CALL_IN_HEAD = 9  # the call the card names, after both inserts
# The scope controls. A card counted on its own tree cites the call at its
# position after the neighbour's insert; 313 s is the lead on the card whose
# seven repairs inside the window the 2026-11-09 census checked and found right.
ANCHOR_TREE_LEAD = 313
ANCHOR_TREE_CITED = 6
CALL_IN_HEAD_WITHOUT_INSERT = 8  # no neighbour above the call: growth only

# The repeated-line fixture, after the live instance on this deck. The card
# cites the impediment guard inside `card_is_ready`; the file then grows above
# it and gains two sibling predicates that carry the same guard, one above the
# cited predicate and one below it ending in the same tail. HEAD holds the
# guard three times, once per predicate, so the exact rule declines, while the
# definition the guard sat in names exactly one copy. The copy nearest the old
# number is the sibling above.
REPEAT_GUARD = "    if waiting_impedes(card):"
REPEAT_V1 = [
    '"""Fixture module: two predicates over a card."""',
    "",
    "def card_is_ready(card):",
    '    """True iff the card can be pulled."""',
    '    if card.status != "open":',
    "        return False",
    '    if card.human_gate != "none":',
    "        return False",
    REPEAT_GUARD,
    "        return False",
    "    return True",
    "",
    "def waiting_impedes(card):",
    '    """True iff an impediment hides the card."""',
    "    return bool(card.waiting_on)",
]
REPEAT_LISTED = [
    "def card_is_listed(card):",
    '    """True iff a listing shows the card."""',
    REPEAT_GUARD,
    "        return False",
    '    return card.status != "done"',
    "",
]
REPEAT_READY = [
    "def card_is_ready(card):",
    '    """True iff the card can be pulled."""',
    '    if card.status != "open":',
    "        return False",
    "    if card.draft:",
    "        return False",
    '    if card.human_gate != "none":',
    "        return False",
    REPEAT_GUARD,
    "        return False",
    "    return True",
    "",
]
REPEAT_SCHEDULER = [
    "def card_is_workable_for_scheduler(card):",
    '    """Mirror of card_is_ready for the scheduler axis."""',
    '    if card.status == "done":',
    "        return False",
    "    if card.draft:",
    "        return False",
    '    if card.human_gate != "none":',
    "        return False",
    REPEAT_GUARD,
    "        return False",
    "    return True",
    "",
]
REPEAT_GROWTH = [f"SETTING_{i:02d} = {i}" for i in range(30)] + [""]


def repeat_head(ready: list[str] = REPEAT_READY) -> list[str]:
    """HEAD of the repeated-line fixture, with `card_is_ready` swappable."""
    return (
        ['"""Fixture module: three predicates over a card."""', ""]
        + REPEAT_GROWTH
        + REPEAT_LISTED
        + ready
        + REPEAT_SCHEDULER
        + REPEAT_V1[-3:]
    )


REPEAT_CITED = 9  # the guard inside `card_is_ready` at the filing commit
REPEAT_IN_LISTED = 36  # the copies in HEAD, one per predicate
REPEAT_IN_READY = 48
REPEAT_IN_SCHEDULER = 60

# The sibling-survivor fixture, after the live instance on this deck. Two
# writers share a guard, and the card cites the copy in `write_source`, the
# sister call site, to contrast it with `append_block`. `write_source` then
# rewrites its own copy while the file grows above both, so HEAD holds the
# guard once, inside `append_block`: a unique match in the very definition the
# card contrasts the cite with.
SIBLING_GUARD = "    if pattern.search(text):"
SIBLING_APPEND = [
    "def append_block(text, block):",
    '    """Replace the marker block, or append one."""',
    '    pattern = re.compile(r"<!-- BEGIN -->.*?<!-- END -->", re.DOTALL)',
    SIBLING_GUARD,
    "        return pattern.sub(lambda _: block, text)",
    "    return text + block",
    "",
]
SIBLING_APPEND_REWRITTEN = [
    "def append_block(text, block):",
    '    """Replace every marker block, or append one."""',
    '    pattern = re.compile(r"<!-- BEGIN -->.*?<!-- END -->", re.DOTALL)',
    "    replaced, count = pattern.subn(lambda _: block, text)",
    "    return replaced if count else text + block",
    "",
]
SIBLING_WRITE = [
    "def write_source(text, value):",
    '    """Set the `source:` key, replacing the first match."""',
    '    pattern = re.compile(r"^#?source:.*$", re.MULTILINE)',
    SIBLING_GUARD,
    '        return pattern.sub(lambda _: f"source: {value}", text, count=1)',
    '    return text + f"source: {value}"',
]
SIBLING_WRITE_REWRITTEN = [
    "def write_source(text, value):",
    '    """Set the `source:` key, preferring an active line to a comment."""',
    '    active = re.compile(r"^source:.*$", re.MULTILINE)',
    "    if active.search(text):",
    '        return active.sub(lambda _: f"source: {value}", text, count=1)',
    '    return text + f"source: {value}"',
]
SIBLING_WRITE_RENAMED = ["def set_source(text, value):"] + SIBLING_WRITE[1:]


def sibling_source(*definitions: list[str], grown: bool = False) -> list[str]:
    """The fixture module: its definitions, below two lines of growth if `grown`."""
    preamble = ['"""Fixture module: two writers check a pattern first."""', "import re", ""]
    growth = ["LIMIT = 3", ""] if grown else []
    return preamble + growth + [line for d in definitions for line in d]


SIBLING_V1 = sibling_source(SIBLING_APPEND, SIBLING_WRITE)
SIBLING_HEAD = sibling_source(SIBLING_APPEND, SIBLING_WRITE_REWRITTEN, grown=True)
SIBLING_CITED = 14  # the guard inside `write_source` at the filing commit
SIBLING_IN_APPEND = 9  # the one copy HEAD holds, inside `append_block`
SIBLING_KEPT_IN_WRITE = 15  # where the guard sits once the OTHER copy goes
# The scope fixture: the guard sits once at the anchor commit, inside
# `write_source`, and HEAD renames the function around it.
SCOPE_V1 = sibling_source(SIBLING_APPEND_REWRITTEN, SIBLING_WRITE)
SCOPE_HEAD = sibling_source(SIBLING_APPEND_REWRITTEN, SIBLING_WRITE_RENAMED, grown=True)
SCOPE_CITED = 13  # the guard inside `write_source` at the filing commit
SCOPE_IN_RENAMED = 15  # the same guard inside `set_source` in HEAD


def documented_anchor(prose: str) -> str | None:
    """Which anchor commit does this stretch of skill prose prescribe?

    The two recipes are told apart by the git incantation each one needs:
    the creating-commit rule exists only to find the README's ADD commit
    (`--diff-filter=A`), while the authoring rule walks the README's own
    history (`--follow`) for the commit where the cite token turns from
    absent to present. Prose naming both, or neither, is unclassifiable —
    a finding in itself, so this returns None rather than guessing.
    """
    walk = "--follow" in prose and "absent to present" in prose
    add_commit = "--diff-filter=A" in prose
    if walk and not add_commit:
        return AUTHORING
    if add_commit and not walk:
        return CREATING
    return None


def documented_fenced_scope(prose: str) -> str | None:
    """Which fenced-cite rule does this stretch of skill prose prescribe?

    A pass needs three things from the prose to avoid inventing one: that
    a fence is not itself decisive, the shape inside a fence that IS an
    assertion about HEAD (a comment label), and the shape that is a dated
    record it must never rewrite. Prose that names no fence at all is
    SILENT — returns None, the state the defect was filed for. Prose that
    names the fence but not both dispositions is BLANKET, which is the
    invention restated rather than a rule.
    """
    lower = prose.lower()
    if "fenced" not in lower and "code block" not in lower:
        return None
    labels_repaired = "comment label" in lower
    records_excluded = "transcript" in lower and (
        "out of scope" in lower or "leave the records" in lower
    )
    if labels_repaired and records_excluded:
        return SPLIT_BY_CLAIM
    return BLANKET


# The sentence carrying the prose-record rule: from its claim to the next full
# stop, so the move, the numbers and the reason must sit in one sentence with
# it rather than anywhere in a section that mentions "as filed" for its own
# reasons (the reference sibling's anchor walk does, twice).
_PROSE_RECORD_SENTENCE = re.compile(r"in prose is still a record\b[^.]*")


def documented_prose_record_rule(prose: str) -> str | None:
    """Does this stretch of skill prose bring a record quoted in PROSE under the marker test?

    The scope rule's only mechanical record test is the marker test, and it
    reads fenced lines only. Outside a fence nothing marks a cite as output,
    so a traceback frame quoted in a prose bullet reads like any cite about
    HEAD: its anchor is a real line, its match is unique, and every guard in
    the recipe passes on the move. One sentence of the prose has to carry
    four things, and a pass needs all four. That a record in prose is still a
    record. That the pass MOVES it into a fence: a rule that only recognises
    it leaves the recognition to every later pass, and per-pass recognition
    is what failed four passes running. That its numbers go in as filed,
    since a fence around a renumbered frame protects the fabrication. And the
    reason, the next pass's marker test holding it without a re-read,
    because without it leaving the line alone reads as the cautious choice.

    Prose with no fenced-scope rule is not the scope rule and returns None.
    Prose that scopes without all four is PROSE_RECORD_UNREACHED — the shipped
    text this was filed against, which reads as complete because its first
    sentence does reach prose: it calls every prose cite an assertion about
    where code lives now.
    """
    if documented_fenced_scope(prose) is None:
        return None
    for match in _PROSE_RECORD_SENTENCE.finditer(_flat(prose)):
        sentence = match.group(0)
        moved = "into a fence" in sentence
        as_filed = "as filed" in sentence or "unchanged" in sentence
        reason = "marker test" in sentence and "re-read" in sentence
        if moved and as_filed and reason:
            return PROSE_RECORD_FENCED
    return PROSE_RECORD_UNREACHED


def _flat(prose: str) -> str:
    """Hard-wrapped prose as one lowercase line, so rules survive rewrapping."""
    return " ".join(prose.split()).lower()


def documented_range_coherence(prose: str) -> str | None:
    """Which range-repair rule does this stretch of skill prose prescribe?

    A pass needs two things the endpoint recipe cannot supply on its own.
    First, a check on the PAIR it is about to write — ordered, and still
    narrow enough to be a block — because two individually valid
    relocations can bound nothing. Second, a refusal to re-map a range
    that ARRIVES incoherent, whose endpoints anchor to whatever an earlier
    pass moved them onto, so running the recipe launders the corruption
    into a fresh one that looks repaired.

    Prose that says nothing about ranges is unclassifiable and returns
    None. Prose that describes ranges without both rules is
    PAIR_UNCHECKED — the shipped text the defect was filed against, which
    reads as a complete instruction and is exactly why no pass went
    looking for the missing half.
    """
    flat = _flat(prose)
    if "range" not in flat:
        return None
    pair_checked = "start <= end" in flat and "span still fits a block" in flat
    declines = "decline" in flat
    keeps_hands_off = "arrives incoherent" in flat and "launder" in flat
    if pair_checked and declines and keeps_hands_off:
        return COHERENCE_GUARDED
    return PAIR_UNCHECKED


def documented_decide_guard(prose: str) -> str | None:
    """Does this stretch of skill prose guard the DECIDE step, or only relocate?

    A pass needs the non-triviality predicate applied BEFORE the anchor
    text is compared to HEAD, not after. The ordering is the whole rule:
    a line that "matches everywhere" matches at the cited offset too, so
    using it to certify a cite is the same unsound step as using it to
    move one — and the certification is the dangerous half, because it
    prints nothing.

    Prose that never reaches a defunct/current verdict is not the
    deciding rule and returns None. Prose that decides without naming the
    predicate at all, or names it only downstream of the comparison, is
    DECIDE_UNGUARDED — the shipped text this was filed against, which
    reads as complete precisely because the guard IS in it, one step too
    late.
    """
    flat = _flat(prose)
    if "defunct" not in flat:
        return None
    if "bare brace" not in flat:
        return DECIDE_UNGUARDED
    guarded = (
        flat.index("bare brace") < flat.index("defunct")
        and "decline" in flat
        and "never `current`" in flat
    )
    return DECIDE_GUARDED if guarded else DECIDE_UNGUARDED


def documented_occurrence_rule(prose: str) -> str | None:
    """Does this stretch of skill prose tie the anchor walk to an OCCURRENCE?

    Two rules, and a pass needs both. Presence has to be SET MEMBERSHIP
    over the version's own extracted cite tokens, because a substring
    search reads `path:N` as present inside a `path:N-M` the same card
    carries, and the single-line cite then inherits the range's older
    anchor. And a token the card holds at two or more occurrences has to
    be DECLINED, because those occurrences share one history and no walk
    separates them — token-exactness cannot rescue that one, since the
    token genuinely WAS present at the earlier commit, at the other
    occurrence.

    Prose that never walks the history is not the anchor rule and
    returns None. Prose that walks it without both rules is TOKEN_WALK —
    the shipped text this was filed against, which called the token
    "exact" and so read as precise already: the word modified the token
    while the test around it was still a substring `in`.
    """
    flat = _flat(prose)
    if "absent to present" not in flat:
        return None
    token_exact = "set membership" in flat and "substring" in flat
    repeats_declined = (
        "two or more" in flat or "more than one" in flat
    ) and "decline" in flat
    return OCCURRENCE_GUARDED if token_exact and repeats_declined else TOKEN_WALK


def documented_definition_rule(prose: str) -> str | None:
    """Does this stretch of skill prose relocate a DEFINITION by its name?

    Exact full-line equality makes the anchor LINE the unit of identity.
    For a statement inside a body that is right — the line is all the card
    ever meant. For a `def` or `class` line it is wrong: the card means the
    definition, and the line is only how it announced itself on the day the
    cite was written, so a keyword-only parameter appended to the signature
    turns a uniquely named function that is one grep away into "anchor text
    absent", permanently.

    Three things have to be in the prose, and a pass needs all three. The
    retry itself, on a unique `def <name>(` / `class <name>(` match. The
    DECLINE when HEAD holds that name twice, since nearest-match is no more
    available here than to the exact rule. And the subordination to the pair
    check, because seven of the twelve cites this was filed for are range
    endpoints and relocating a start while the end stays put is the
    corruption the range card closed.

    Prose that never relocates is not this rule and returns None. Prose that
    relocates without all three is EXACT_LINE_ONLY — the shipped text this
    was filed against, which reads as complete because its refusal to guess
    IS complete; what it gets wrong is what the anchor identifies.
    """
    flat = _flat(prose)
    if "relocate" not in flat and "look for the anchor text" not in flat:
        return None
    by_name = "def <name>(" in flat and "class <name>(" in flat
    ambiguity_declined = "definitions of that name" in flat and "decline" in flat
    pair_still_governs = "pair check still" in flat
    if by_name and ambiguity_declined and pair_still_governs:
        return NAME_GUARDED
    return EXACT_LINE_ONLY


def documented_enclosing_rule(prose: str) -> str | None:
    """Does this stretch of skill prose tell a repeated line apart by its definition?

    A statement that repeats in a file usually repeats in different functions:
    a guard two sibling predicates share, a timestamp stamp in every verb that
    writes one. The exact rule calls every such anchor an ambiguous match and
    declines it, on this pass and every later one, though the anchor tree says
    which definition the cited copy sat in and HEAD says which definition each
    copy sits in now.

    Four things have to be in the prose, and a pass needs all four. The
    tie-break itself, on the enclosing `def`/`class` chain. The side it reads
    the anchor line on, the anchor commit, since in HEAD the line is what is
    being looked for. The survivor rule, exactly one copy left. And the decline
    for an anchor line in no definition, which has no name to be told apart by.

    Prose that never relocates is not the recipe and returns None. Prose that
    relocates without all four is TEXT_ONLY: the shipped text this was filed
    against, which reads as complete because its refusal to guess IS complete,
    and equally the two cheaper tie-breaks a pass might invent in its place.
    """
    flat = _flat(prose)
    if "relocate" not in flat and "look for the anchor text" not in flat:
        return None
    tie_break = "enclosing `def`/`class` chain" in flat
    anchor_side = "at the anchor commit" in flat
    one_left = "exactly one" in flat
    module_level_declined = "no enclosing definition" in flat and "decline" in flat
    if tie_break and anchor_side and one_left and module_level_declined:
        return ENCLOSING_GUARDED
    return TEXT_ONLY


# A trigger that counts copies in both trees: "two or more copies in HEAD or
# at the anchor commit", or "... times ...". The words "at the anchor commit"
# alone are no evidence, since the tie-break already reads the anchor line's
# chain there.
_BOTH_TREES = re.compile(r"\b(?:copies|times) in head or at the anchor commit\b")


def documented_anchor_copy_rule(prose: str) -> str | None:
    """Does this stretch of skill prose count copies at the anchor commit?

    The enclosing-definition tie-break tells copies of a line apart, so what
    its trigger counts decides which lines it ever sees. Counted in HEAD alone,
    it never sees the line whose cited copy its own definition rewrote while a
    sibling's copy survives: HEAD holds one copy, the match reads as unique,
    and the cite moves into the sibling past every guard. A line the anchor
    tree held twice never had an identity apart from its definition, so the
    count has to cover both trees.

    Prose that never relocates is not the recipe and returns None. Prose that
    relocates with a trigger naming HEAD alone is HEAD_COPIES_ONLY: the
    shipped text this was filed against, which reads the anchor commit for the
    chain and still counts its copies nowhere.
    """
    flat = _flat(prose)
    if "relocate" not in flat and "look for the anchor text" not in flat:
        return None
    return ANCHOR_COPIES_COUNTED if _BOTH_TREES.search(flat) else HEAD_COPIES_ONLY


def documented_idempotence_check(prose: str) -> bool:
    """Does this stretch of skill prose close the pass by re-running it?

    The colliding-anchor class is invisible per cite: every second-round
    proposal it produces is individually well-formed — a real anchor, a
    unique match, a confident rewrite — so no per-cite rule declines it.
    Re-running the decision phase over what the pass just wrote and
    finding it EMPTY is the only check that sees the class at all, and
    it is how this one was found.
    """
    flat = _flat(prose)
    return ("re-run" in flat or "re-running" in flat) and (
        "zero further repairs" in flat
    )


def documented_rerun_order(prose: str) -> str | None:
    """Does this stretch of skill prose commit the rewrites BEFORE re-running?

    The re-run's anchor walk reads `git log`, so it sees a rewrite only once
    the rewrite is committed. Re-run over the working tree instead and a cite
    the pass has just written anchors on the last commit that carried its
    number — on a renumbering pass, routinely a RETIRED occurrence that named
    a different cite — so the fixed-point check proposes moving a correct cite
    onto that cite's code. Two things have to be in the prose: the order
    itself, commit and THEN re-run, and the reason for it, because a pass
    holding the order without the reason has no ground to refuse a pre-commit
    re-run that looks like extra diligence.

    Prose with no re-run in it is not the idempotence rule and returns None.
    Prose that re-runs without both is RERUN_UNORDERED — the shipped text this
    was filed against, which reads as complete because the re-run IS in it,
    and never says when.
    """
    if not documented_idempotence_check(prose):
        return None
    flat = _flat(prose)
    ordered = (
        re.search(r"\bcommit(?:ting)?(?: the rewrites)?, then re-run", flat)
        is not None
    )
    reason = "git log" in flat and "uncommitted" in flat
    return COMMIT_THEN_RERUN if ordered and reason else RERUN_UNORDERED


def documented_neighbour_rule(prose: str) -> str | None:
    """Does this stretch of skill prose read the tree beside the anchor commit?

    The anchor commit is the one that WROTE a number, and on a shared branch it
    need not hold the tree the number was COUNTED on: a parallel commit to the
    cited file can land minutes after the card (the author counted on its
    tree) or minutes before it (the author counted on the tree it replaced).
    Four things have to be in the prose, and a pass needs all four. The
    trigger: a commit to the cited file within ten minutes of the anchor that
    changed the cited line. The two readings that trigger opens, one from the
    tree on that commit's other side. The prose read that picks between them,
    since both relocate uniquely. And the decline when the prose does not
    decide, so the pass reports what it cannot settle rather than guessing.

    Prose that never relocates is not the recipe and returns None. Prose that
    relocates without all four is NEIGHBOUR_UNREAD — the shipped text this was
    filed against, and equally a window that declines without ever reading
    the second tree, the rule's own first draft.
    """
    flat = _flat(prose)
    if "relocat" not in flat:
        return None
    trigger = "ten minutes" in flat and "cited file" in flat and "changed the" in flat
    readings = "two readings" in flat and "other side" in flat
    prose_read = "prose names" in flat or "prose naming" in flat
    declined = "anchor tree ambiguous" in flat and "decline" in flat
    if trigger and readings and prose_read and declined:
        return NEIGHBOUR_GUARDED
    return NEIGHBOUR_UNREAD


def documented_handoff_rule(prose: str) -> str | None:
    """Does this stretch of skill prose follow a number one commit hands over?

    The walk's turn identifies the commit that wrote a number only while one
    cite holds the token. A renumbering pass moves cite B off `N` and cite A
    onto it in one commit whenever the two sit one shift apart, so the token
    is present on both sides of the commit that wrote A's number. Three
    things have to be in the prose, and a pass needs all three. The trigger:
    a commit with the token on BOTH sides. The identity that survives a
    renumbering: the cite's SLOT, its line with cite numbers masked plus its
    place among that line's cites, since hand-offs happen inside one line
    too. And both tests that make the commit a hand-off: the slot holding the
    token held another number before, or the slot that held it holds another
    number after.

    Prose that never walks the history is not the anchor rule and returns
    None. Prose that walks it without all three is HANDOFF_UNSEEN — the
    shipped text this was filed against, which reads as complete because the
    walk IS complete for every commit where only one cite ever held the token.
    """
    flat = _flat(prose)
    if "absent to present" not in flat:
        return None
    trigger = "both sides" in flat
    slot = "masked" in flat and "place among" in flat
    both_tests = "another number before" in flat and "another number after" in flat
    return HANDOFF_FOLLOWED if trigger and slot and both_tests else HANDOFF_UNSEEN


def documented_decline_count(prose: str) -> str | None:
    """The word this prose uses for how many ways the declines split.

    Read through `_flat` like every rule above: the phrase runs through
    hard-wrapped prose, and a line break inside it is still the same claim.
    """
    match = re.search(r"declines split (\w+) ways", _flat(prose))
    return match.group(1) if match else None


def documented_decline_names(prose: str) -> list[str] | None:
    """The decline reasons the core skill's summary sentence names, in order."""
    match = re.search(
        r"cites the recipe declines — (.+?) — are reported", _flat(prose)
    )
    if match is None:
        return None
    return [part.strip() for part in match.group(1).split(",")]


def skill_citation_section() -> str:
    """The core skill's § Defunct file:line citations, that subsection only."""
    body = SKILL.read_text(encoding="utf-8")
    match = re.search(
        r"^### Defunct file:line citations$.*?(?=^#{1,3} \S)", body, re.S | re.M
    )
    if match is None:
        raise AssertionError(
            "refine-deck SKILL.md no longer has a "
            "'### Defunct file:line citations' section"
        )
    return match.group(0)


def skill_step_one() -> str:
    """Step 1 of the core skill's per-cite recipe — path and range resolution."""
    body = SKILL.read_text(encoding="utf-8")
    match = re.search(r"^1\. Resolve the path .*?(?=^2\. )", body, re.S | re.M)
    if match is None:
        raise AssertionError(
            "refine-deck SKILL.md no longer has a step 1 starting "
            "'1. Resolve the path ' in the defunct-citation check"
        )
    return match.group(0)


def skill_step_two() -> str:
    """Step 2 of the core skill's per-cite recipe."""
    body = SKILL.read_text(encoding="utf-8")
    match = re.search(r"^2\. Anchor = .*?(?=^3\. )", body, re.S | re.M)
    if match is None:
        raise AssertionError(
            "refine-deck SKILL.md no longer has a step 2 starting "
            "'2. Anchor = ' in the defunct-citation check"
        )
    return match.group(0)


def skill_step_three() -> str:
    """Step 3 of the core skill's per-cite recipe — the defunct/current verdict.

    Scoped to the citation subsection first, so the numbered-list match
    cannot wander into another step list elsewhere in the skill body.
    """
    match = re.search(r"^3\. .*?(?=^4\. )", skill_citation_section(), re.S | re.M)
    if match is None:
        raise AssertionError(
            "refine-deck SKILL.md no longer has a step 3 in the "
            "defunct-citation check"
        )
    return match.group(0)


def skill_step_four() -> str:
    """Step 4 of the core skill's per-cite recipe — the relocate rule.

    Scoped to the citation subsection first, then to the numbered item: the
    list's items carry no blank line of their own, so the first one ends it.
    """
    match = re.search(r"^4\. .*?(?=\n\n)", skill_citation_section(), re.S | re.M)
    if match is None:
        raise AssertionError(
            "refine-deck SKILL.md no longer has a step 4 in the "
            "defunct-citation check"
        )
    return match.group(0)


def reference_deciding_paragraph() -> str:
    """The reference sibling's **Deciding.** paragraph, that paragraph only."""
    match = re.search(
        r"^\*\*Deciding\.\*\* .*?(?=\n\n\*\*)", reference_anchor_section(), re.S | re.M
    )
    if match is None:
        raise AssertionError(
            "refine-deck reference.md § Citation anchor check no longer has a "
            "'**Deciding.**' paragraph"
        )
    return match.group(0)


def reference_commit_first_paragraph() -> str:
    """The reference sibling's paragraph on why the re-run waits for the commit."""
    match = re.search(
        r"^\*\*The commit comes first because the walk reads history\.\*\* "
        r".*?(?=\n\n|\Z)",
        reference_anchor_section(),
        re.S | re.M,
    )
    if match is None:
        raise AssertionError(
            "refine-deck reference.md § Citation anchor check no longer has a "
            "'**The commit comes first because the walk reads history.**' "
            "paragraph"
        )
    return match.group(0)


def reference_anchor_section() -> str:
    """The reference sibling's § Citation anchor check."""
    body = REFERENCE.read_text(encoding="utf-8")
    match = re.search(
        r"^## Citation anchor check$.*?(?=^## )", body, re.S | re.M
    )
    if match is None:
        raise AssertionError(
            "refine-deck reference.md no longer has a "
            "'## Citation anchor check' section"
        )
    return match.group(0)


def residue_rows() -> list[str]:
    """The decline reasons the reference's residue table actually carries."""
    rows = []
    for line in reference_anchor_section().splitlines():
        if not line.startswith("|"):
            continue
        cell = line.split("|")[1].strip()
        if cell in ("Decline", "") or set(cell) <= {"-"}:
            continue
        rows.append(cell)
    return rows


def card_cite_tokens(text: str) -> list[str]:
    """Every cite token in a card body, in order — the pass's own extractor."""
    return CITE_TOKEN.findall(text)


def git(repo: Path, *args: str) -> str:
    env = {**os.environ, "PRE_COMMIT_ALLOW_NO_CONFIG": "1"}
    return subprocess.run(
        ["git", *args], cwd=repo, check=True, capture_output=True,
        text=True, env=env,
    ).stdout


def write_source(repo: Path, lines: list[str]) -> None:
    (repo / CITED_FILE).write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_card(repo: Path, cited_line: int) -> None:
    (repo / card_readme()).write_text(
        f"# {CARD}\n\n"
        f"`{CITED_FILE}:{cited_line}` is the entry point this card is about.\n",
        encoding="utf-8",
    )


def card_readme() -> str:
    return f".game-of-cards/deck/{CARD}/README.md"


def build_two_pass_repo(repo: Path) -> None:
    """File a cite, drift it, repair it, drift it again."""
    git(repo, "init", "-q", "-b", "main")
    git(repo, "config", "user.email", "test@example.com")
    git(repo, "config", "user.name", "Test")
    (repo / CITED_FILE).parent.mkdir(parents=True)
    (repo / card_readme()).parent.mkdir(parents=True)

    write_source(repo, V1)
    write_card(repo, 6)  # correct at this commit
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "file the card citing src/app.py:6")

    write_source(repo, INSERT_1 + V1)  # target moves 6 -> 11
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "grow the source; the cite rots")

    write_card(repo, 11)  # first repair pass: correct again
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "hygiene pass: repair the cite to 11")

    write_source(repo, INSERT_2 + INSERT_1 + V1)  # target moves 11 -> 16
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "grow the source again; the cite rots again")


def write_range_card(repo: Path, start: int, end: int) -> None:
    (repo / card_readme()).write_text(
        f"# {CARD}\n\n"
        f"`{CITED_FILE}:{start}-{end}` is the block this card is about.\n",
        encoding="utf-8",
    )


def build_range_repo(repo: Path) -> None:
    """File a range cite over a block, then grow the file above it."""
    git(repo, "init", "-q", "-b", "main")
    git(repo, "config", "user.email", "test@example.com")
    git(repo, "config", "user.name", "Test")
    (repo / CITED_FILE).parent.mkdir(parents=True)
    (repo / card_readme()).parent.mkdir(parents=True)

    write_source(repo, RANGE_V1)
    write_range_card(repo, *RANGE_CITED)  # correct at this commit
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "file the card citing src/app.py:6-8")

    write_source(repo, RANGE_INSERT + RANGE_V1)  # block moves; line 8 does not
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "grow the source above the block")


def build_trivial_anchor_repo(repo: Path) -> None:
    """File a cite on the blank line above the target, then grow the file."""
    git(repo, "init", "-q", "-b", "main")
    git(repo, "config", "user.email", "test@example.com")
    git(repo, "config", "user.name", "Test")
    (repo / CITED_FILE).parent.mkdir(parents=True)
    (repo / card_readme()).parent.mkdir(parents=True)

    write_source(repo, V1)
    write_card(repo, TRIVIAL_CITED)  # one line off from the start it meant
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "file the card citing src/app.py:5")

    write_source(repo, INSERT_1 + V1)  # target moves 6 -> 11; line 5 stays blank
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "grow the source; the cite rots unnoticed")


def write_two_cite_card(repo: Path, block: tuple[int, int], single: int) -> None:
    (repo / card_readme()).write_text(
        f"# {CARD}\n\n"
        f"`{CITED_FILE}:{block[0]}-{block[1]}` is the block this card is about,\n"
        f"and `{CITED_FILE}:{single}` is the helper it returns from.\n",
        encoding="utf-8",
    )


def write_repeated_cite_card(repo: Path, line: int) -> None:
    """The convergence shape: one token, two in-scope occurrences."""
    (repo / card_readme()).write_text(
        f"# {CARD}\n\n"
        f"`{CITED_FILE}:{line}` is the helper this card is about.\n\n"
        f"Its only caller is at `{CITED_FILE}:{line}` as well, since the last\n"
        f"repair pass moved the two onto the same number.\n",
        encoding="utf-8",
    )


def build_collision_repo(repo: Path) -> None:
    """File a range and a single-line cite, grow the file, repair both, grow again.

    The single-line cite is repaired ONTO a number the range spelled at the
    filing commit, which is the whole coincidence: from that commit on, a
    substring presence test can no longer see the single-line token turn
    from absent to present.
    """
    git(repo, "init", "-q", "-b", "main")
    git(repo, "config", "user.email", "test@example.com")
    git(repo, "config", "user.name", "Test")
    (repo / CITED_FILE).parent.mkdir(parents=True)
    (repo / card_readme()).parent.mkdir(parents=True)

    write_source(repo, COLLIDE_V1)
    write_two_cite_card(repo, COLLIDE_BLOCK_FILED, 4)  # both correct here
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "file the card citing src/app.py:6-8 and :4")

    write_source(repo, COLLIDE_INSERT_1 + COLLIDE_V1)  # everything shifts +2
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "grow the source; both cites rot")

    write_two_cite_card(repo, COLLIDE_BLOCK_REPAIRED, COLLIDE_SINGLE_LINE)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "hygiene pass: repair both cites")

    write_source(repo, COLLIDE_INSERT_2 + COLLIDE_INSERT_1 + COLLIDE_V1)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "grow the source again; both cites rot again")


def build_signature_drift_repo(repo: Path) -> None:
    """File a cite on a `def` line, then grow the file AND the signature."""
    git(repo, "init", "-q", "-b", "main")
    git(repo, "config", "user.email", "test@example.com")
    git(repo, "config", "user.name", "Test")
    (repo / CITED_FILE).parent.mkdir(parents=True)
    (repo / card_readme()).parent.mkdir(parents=True)

    write_source(repo, SIG_V1)
    write_card(repo, SIG_CITED)  # correct at this commit
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "file the card citing src/app.py:6")

    grown = SIG_INSERT + SIG_V1
    grown[len(SIG_INSERT) + SIG_CITED - 1] = SIG_HEAD_DEF
    write_source(repo, grown)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "grow the file; target gains a probe parameter")


def build_signature_range_repo(repo: Path) -> None:
    """The same drift under a RANGE cite, with the end endpoint left unmoved."""
    git(repo, "init", "-q", "-b", "main")
    git(repo, "config", "user.email", "test@example.com")
    git(repo, "config", "user.name", "Test")
    (repo / CITED_FILE).parent.mkdir(parents=True)
    (repo / card_readme()).parent.mkdir(parents=True)

    write_source(repo, SIG_RANGE_V1)
    write_range_card(repo, *SIG_RANGE_CITED)  # correct at this commit
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "file the card citing src/app.py:6-8")

    grown = SIG_RANGE_INSERT + SIG_RANGE_V1
    grown[len(SIG_RANGE_INSERT) + SIG_RANGE_CITED[0] - 1] = SIG_HEAD_DEF
    write_source(repo, grown)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "grow the file above the block; signature changes")


def build_repeated_line_repo(
    repo: Path, head: list[str] | None = None
) -> None:
    """File a cite on a guard, then grow the file and repeat the guard twice."""
    init_fixture_repo(repo)
    write_source(repo, REPEAT_V1)
    (repo / card_readme()).write_text(
        f"# {CARD}\n\n"
        f"`card_is_ready` (`{CITED_FILE}:{REPEAT_CITED}`) hides an impeded card "
        "from the queue.\n",
        encoding="utf-8",
    )
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "file the card citing the guard in card_is_ready")

    write_source(repo, repeat_head() if head is None else head)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "grow the file; two siblings repeat the guard")


def build_sibling_survivor_repo(
    repo: Path, filed: list[str], head: list[str], cited_line: int
) -> None:
    """File a cite on the sister call site's guard, then change the writers."""
    init_fixture_repo(repo)
    write_source(repo, filed)
    (repo / card_readme()).write_text(
        f"# {CARD}\n\n"
        "`append_block` does not pass `count=1`; the sister call site in "
        f"`write_source` (`{CITED_FILE}:{cited_line}`) does.\n",
        encoding="utf-8",
    )
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "file the card citing the sister call site")

    write_source(repo, head)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "grow the file; rework the writers")


def write_retire_card(repo: Path, target: int, decoy: int) -> None:
    (repo / card_readme()).write_text(
        f"# {CARD}\n\n"
        f"`{CITED_FILE}:{target}` is the entry point this card is about,\n"
        f"and `{CITED_FILE}:{decoy}` is the sentinel it must never return.\n",
        encoding="utf-8",
    )


def build_retired_occurrence_repo(repo: Path) -> None:
    """File two cites, repair one, then grow the file above both.

    Ends at the second pass's INPUT state: the pass has not run yet, and the
    token it is about to write for the target cite is one the card retired.
    """
    git(repo, "init", "-q", "-b", "main")
    git(repo, "config", "user.email", "test@example.com")
    git(repo, "config", "user.name", "Test")
    (repo / CITED_FILE).parent.mkdir(parents=True)
    (repo / card_readme()).parent.mkdir(parents=True)

    write_source(repo, V1)
    write_retire_card(repo, *RETIRE_FILED)  # both correct at this commit
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "file the card citing src/app.py:6 and :11")

    grown = V1[:8] + RETIRE_MID_INSERT + V1[8:]  # the decoy moves 11 -> 16
    write_source(repo, grown)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "grow the source between the two cites")

    write_retire_card(repo, *RETIRE_PASS_1)  # `:11` leaves the card here
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "hygiene pass: repair the decoy cite to 16")

    write_source(repo, INSERT_1 + grown)  # target 6 -> 11, decoy 16 -> 21
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "grow the source above both cites")


def commit_at(repo: Path, message: str, when: int) -> None:
    """Stage everything and commit it with both dates pinned to `when`."""
    env = {
        **os.environ,
        "PRE_COMMIT_ALLOW_NO_CONFIG": "1",
        "GIT_AUTHOR_DATE": f"@{when} +0000",
        "GIT_COMMITTER_DATE": f"@{when} +0000",
    }
    for args in (["add", "-A"], ["commit", "-q", "-m", message]):
        subprocess.run(
            ["git", *args], cwd=repo, check=True, capture_output=True,
            text=True, env=env,
        )


def init_fixture_repo(repo: Path) -> None:
    git(repo, "init", "-q", "-b", "main")
    git(repo, "config", "user.email", "test@example.com")
    git(repo, "config", "user.name", "Test")
    (repo / CITED_FILE).parent.mkdir(parents=True)
    (repo / card_readme()).parent.mkdir(parents=True)


def build_later_tree_repo(repo: Path) -> None:
    """File a card counted on the tree of a parallel commit that lands after it."""
    init_fixture_repo(repo)
    write_source(repo, LATER_V1)
    commit_at(repo, "the plugin as the card's author found it", T_BASE)

    (repo / card_readme()).write_text(
        f"# {CARD}\n\n"
        f"- `{LATER_PROMPT_CITE}` — `on_prompt`: reads the prompt and appends "
        "the reminder.\n"
        f"- `{LATER_AGENT_END_CITE}` — `on_agent_end`: reads the tool calls.\n",
        encoding="utf-8",
    )
    commit_at(repo, "file the card, counted on the fix still in flight", T_CARD)

    write_source(repo, LATER_V1[:1] + LATER_NEIGHBOUR_INSERT + LATER_V1[1:])
    commit_at(repo, "a parallel fix lands", T_CARD + LATER_NEIGHBOUR_DELAY)


def build_engine_repo(
    repo: Path, *, cited_line: int, neighbour: str | None = None, lead: int = 0
) -> None:
    """ENGINE_V1, a parallel commit `lead` seconds before the card, the card, growth.

    `neighbour` is "insert" (a line lands above the cited call), "append" (it
    lands below), or None (no parallel commit at all).
    """
    init_fixture_repo(repo)
    source = list(ENGINE_V1)
    write_source(repo, source)
    commit_at(repo, "the engine as the card's author found it", T_BASE)

    if neighbour == "insert":
        source = source[:1] + ENGINE_NEIGHBOUR_INSERT + source[1:]
    elif neighbour == "append":
        source = source + ENGINE_NEIGHBOUR_APPEND
    if neighbour is not None:
        write_source(repo, source)
        commit_at(repo, "a parallel commit to the cited file", T_CARD - lead)

    (repo / card_readme()).write_text(
        f"# {CARD}\n\n"
        f"- `{CITED_FILE}:{cited_line}` — `auto_commit`: commits the claim.\n",
        encoding="utf-8",
    )
    commit_at(repo, "file the card", T_CARD)

    write_source(repo, source[:1] + ENGINE_GROWTH + source[1:])
    commit_at(repo, "the file grows a day later", T_LATER)


def write_handoff_card(
    repo: Path, target: int, decoy: int, *, one_line: bool = False
) -> None:
    """The retire card's two cites, on two lines or side by side on one."""
    if not one_line:
        write_retire_card(repo, target, decoy)
        return
    (repo / card_readme()).write_text(
        f"# {CARD}\n\n"
        f"`{CITED_FILE}:{target}` is the entry point and `{CITED_FILE}:{decoy}` "
        "the sentinel it must never return.\n",
        encoding="utf-8",
    )


def build_handoff_repo(repo: Path, *, one_line: bool = False) -> None:
    """File two cites one shift apart, grow the file above both, repair both.

    Ends AFTER the pass's commit, the state the retired-occurrence fix made the
    closing re-run wait for: the rewrites are history, and the walk reads them.
    """
    init_fixture_repo(repo)
    write_source(repo, V1)
    write_handoff_card(repo, *HANDOFF_FILED, one_line=one_line)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "file the card citing src/app.py:6 and :11")

    write_source(repo, INSERT_1 + V1)  # target 6 -> 11, decoy 11 -> 16
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "grow the source above both cites")

    write_handoff_card(repo, *HANDOFF_PASS, one_line=one_line)  # `:11` changes hands
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "hygiene pass: repair both cites")


def build_reworded_line_repo(repo: Path) -> None:
    """File two cites, grow the file above both, then reword the target's line.

    Ends at a pass's INPUT state: both cites are defunct, and the target cite's
    slot changed beyond its number after the number was written — a prose edit,
    the only shape on this deck where a slot changes without a hand-off.
    """
    init_fixture_repo(repo)
    write_source(repo, V1)
    write_retire_card(repo, *HANDOFF_FILED)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "file the card citing src/app.py:6 and :11")

    write_source(repo, INSERT_1 + V1)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "grow the source above both cites")

    (repo / card_readme()).write_text(
        f"# {CARD}\n\n"
        f"`{CITED_FILE}:{HANDOFF_FILED[0]}`, the entry point, is what this card "
        "is about,\n"
        f"and `{CITED_FILE}:{HANDOFF_FILED[1]}` is the sentinel it must never "
        "return.\n",
        encoding="utf-8",
    )
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "reword the entry-point sentence")


def cite_slots(text: str, *, by_place: bool = True) -> dict[tuple[str, int], list[str]]:
    """Every cite's SLOT in one version of a card, mapped to the token(s) there.

    A slot is what a renumbering leaves alone: the cite's line with every
    cite number masked, plus its place among that line's cites. `by_place=
    False` drops the place, the weaker reading under which a hand-off inside
    one line keeps its slot.
    """
    slots: dict[tuple[str, int], list[str]] = {}
    for line in text.splitlines():
        masked = CITE_TOKEN.sub(lambda m: m.group(0).rsplit(":", 1)[0] + ":#", line)
        for place, token in enumerate(card_cite_tokens(line)):
            slots.setdefault((masked, place if by_place else 0), []).append(token)
    return slots


def handed_off(
    before: str, after: str, cite_token: str, *, by_place: bool = True
) -> bool:
    """Did the commit between these two versions hand `cite_token` to a new cite?

    Both versions hold the token. The same slot on both sides is one cite
    keeping its number. A different slot is a hand-off — the commit wrote the
    number — when the slot holding it now held another number before, or the
    slot that held it holds another number after. A slot that changed beyond
    its numbers on both sides is a reworded line, and the token was kept.
    """
    old = cite_slots(before, by_place=by_place)
    new = cite_slots(after, by_place=by_place)
    held_before = {slot for slot, tokens in old.items() if cite_token in tokens}
    held_after = {slot for slot, tokens in new.items() if cite_token in tokens}
    if held_before & held_after:
        return False
    return any(slot in old for slot in held_after) or any(
        slot in new for slot in held_before
    )


def anchor_commit(
    repo: Path,
    cite_token: str,
    mode: str,
    *,
    exact: bool = False,
    handoff: bool = False,
    by_place: bool = True,
) -> str:
    """Run the anchor rule `mode` names over the card's README history.

    `exact=False` is the presence test as it shipped — a substring search
    over the README text. `exact=True` is the fixed rule: membership in
    that version's own extracted cite tokens. `handoff=True` adds the slot
    comparison at every commit with the token on both sides, so a commit
    that handed the token to this cite counts as the one that wrote it.
    """
    history = git(
        repo, "log", "--follow", "--format=%H", "--", card_readme()
    ).split()
    history.reverse()  # oldest first
    if mode == CREATING:
        return history[0]
    intro, present_before, previous = history[0], False, ""
    for commit in history:
        version = git(repo, "show", f"{commit}:{card_readme()}")
        present = (
            cite_token in card_cite_tokens(version)
            if exact
            else cite_token in version
        )
        if present and not present_before:
            intro = commit
        elif present and handoff and handed_off(
            previous, version, cite_token, by_place=by_place
        ):
            intro = commit
        present_before, previous = present, version
    return intro


def trivial_anchor(line: str | None) -> bool:
    """The recipe's non-triviality predicate — blanks, bare braces, <~12 chars.

    One predicate, used at both steps: the fix this file guards is that it
    runs at the DECIDE step as well, not only when relocating.
    """
    if line is None:
        return True
    stripped = line.strip()
    return len(stripped) < 12 or bool(re.fullmatch(r"[{}()\[\],;:]+", stripped))


def decide(
    anchored: list[str], head: list[str], cited_line: int, *, guard: bool
) -> str:
    """Step 3 for ONE endpoint: is the cite current, defunct, or undecidable?

    `guard=False` is the recipe as it shipped: compare the anchor text to
    HEAD's text at the same offset and believe the answer. `guard=True`
    adds the rule the fixed prose prescribes — refuse the comparison when
    the anchor line is one that matches everywhere, and report it.
    """
    anchor = anchored[cited_line - 1] if cited_line <= len(anchored) else None
    if anchor is None:
        return DEFUNCT
    if guard and trivial_anchor(anchor):
        return DECLINE_TRIVIAL
    at_head = head[cited_line - 1] if cited_line <= len(head) else None
    return CURRENT if at_head == anchor else DEFUNCT


def relocate_by_name(anchor: str, head: list[str]) -> int | None:
    """Where a DEFINITION went, identified by its name rather than its line.

    None when the anchor is not a definition at all, and None when HEAD
    holds that name more than once — an ambiguous match is a decline here
    for the same reason it is one for the exact rule.
    """
    match = DEFN.match(anchor)
    if match is None:
        return None
    kind, name = match.groups()
    pattern = re.compile(
        r"^\s*(?:async\s+)?" + kind + r"\s+" + re.escape(name) + r"\s*\("
    )
    hits = [i + 1 for i, line in enumerate(head) if pattern.match(line)]
    return hits[0] if len(hits) == 1 else None


def enclosing_chain(lines: list[str], number: int) -> str | None:
    """The dotted `def`/`class` chain around line `number`, outermost first.

    Read with `ast`, as the shipped prose prescribes: the definitions whose
    span holds the line, `lineno < number <= end_lineno`. A definition's own
    `def` line therefore belongs to its parent, like a statement's. None for a
    module-level line, and None for a file that does not parse.
    """
    try:
        tree = ast.parse("\n".join(lines))
    except SyntaxError:
        return None
    holders = sorted(
        (
            node
            for node in ast.walk(tree)
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
            and node.lineno < number <= node.end_lineno
        ),
        key=lambda node: node.lineno,
    )
    return ".".join(node.name for node in holders) or None


def relocate_by_enclosing(
    anchored: list[str], head: list[str], cited_line: int, hits: list[int]
) -> int | None:
    """Which copy of a repeated line the cite meant, told by its definition.

    None when the anchor line sits in no definition, and None unless exactly
    one hit sits in a definition whose chain equals the anchor line's at the
    anchor commit: none left and several left are ambiguous matches still.
    """
    owner = enclosing_chain(anchored, cited_line)
    if owner is None:
        return None
    same = [hit for hit in hits if enclosing_chain(head, hit) == owner]
    return same[0] if len(same) == 1 else None


def relocate(
    anchored: list[str],
    head: list[str],
    cited_line: int,
    *,
    by_name: bool = False,
    by_enclosing: bool = False,
    anchor_copies: bool = False,
) -> int | None:
    """Steps 3-4 for ONE endpoint: compare to HEAD, relocate the anchor text.

    `by_name=False` is the recipe as it shipped: exact full-line equality,
    so any edit to the anchor line itself reads as "the code is gone".
    `by_name=True` adds the rule the fixed prose prescribes — when the
    anchor is a definition and its exact text is ABSENT, retry on a unique
    match of that definition's name. `by_enclosing=True` adds the tie-break
    for the opposite case — exact text found TWICE OR MORE — keeping the
    copies whose enclosing definition is the anchor line's.
    `anchor_copies=True` counts the copies the anchor tree held as well, so a
    lone HEAD copy of a line the anchor tree held twice is no unique match:
    it goes to the tie-break, or declines without one.

    Returns the line number the pass would write, or None where step 4
    declines (anchor gone, ambiguous, or trivial).
    """
    if cited_line > len(anchored):
        return None
    anchor = anchored[cited_line - 1]
    if cited_line <= len(head) and head[cited_line - 1] == anchor:
        return cited_line  # not defunct
    if trivial_anchor(anchor):
        return None  # matches everywhere: never guess
    hits = [i + 1 for i, line in enumerate(head) if line == anchor]
    held_twice = anchor_copies and anchored.count(anchor) > 1
    if len(hits) == 1 and not held_twice:
        return hits[0]
    if by_name and not hits:
        return relocate_by_name(anchor, head)
    if by_enclosing and hits:
        return relocate_by_enclosing(anchored, head, cited_line, hits)
    return None  # gone, or ambiguous on the exact text: never guess


def repair(
    repo: Path,
    mode: str,
    *,
    by_name: bool = False,
    by_enclosing: bool = False,
    anchor_copies: bool = False,
) -> int | None:
    """The skill's per-cite recipe on a single-line cite."""
    readme = (repo / card_readme()).read_text(encoding="utf-8")
    cited_line = int(re.search(rf"{re.escape(CITED_FILE)}:(\d+)", readme).group(1))
    cite_token = f"{CITED_FILE}:{cited_line}"

    commit = anchor_commit(repo, cite_token, mode)
    anchored = git(repo, "show", f"{commit}:{CITED_FILE}").splitlines()
    head = (repo / CITED_FILE).read_text(encoding="utf-8").splitlines()
    return relocate(
        anchored,
        head,
        cited_line,
        by_name=by_name,
        by_enclosing=by_enclosing,
        anchor_copies=anchor_copies,
    )


def repair_token(
    repo: Path,
    cite_token: str,
    *,
    occurrence: bool,
    handoff: bool = False,
    by_place: bool = True,
):
    """The recipe on ONE single-line cite token, occurrence rule on or off.

    `occurrence=False` is the recipe as it shipped: a substring presence
    test over the README text, with the cite identified by its token and
    nothing else. `occurrence=True` adds the two rules the fixed prose
    prescribes — presence is membership in the version's extracted cite
    tokens, and a token the card holds at two or more in-scope
    occurrences is DECLINED, since no walk can anchor them apart.
    `handoff=True` adds the slot comparison (`anchor_commit`).

    Returns the line number the pass would write, None where step 4
    declines, or DECLINE_OCCURRENCE.
    """
    readme = (repo / card_readme()).read_text(encoding="utf-8")
    cited_line = int(cite_token.rsplit(":", 1)[1])
    if occurrence and card_cite_tokens(readme).count(cite_token) > 1:
        return DECLINE_OCCURRENCE
    commit = anchor_commit(
        repo, cite_token, AUTHORING, exact=occurrence, handoff=handoff,
        by_place=by_place,
    )
    anchored = git(repo, "show", f"{commit}:{CITED_FILE}").splitlines()
    head = (repo / CITED_FILE).read_text(encoding="utf-8").splitlines()
    return relocate(anchored, head, cited_line)


def coherent(start: int, end: int) -> bool:
    """Does this pair still address a block?"""
    return start <= end and end - start <= MAX_PLAUSIBLE_SPAN


def repair_range(
    repo: Path, *, coherence: bool, by_name: bool = False
) -> tuple[int, int] | None:
    """The recipe on a RANGE cite, with the pair check switched on or off.

    `coherence=False` is the recipe as it shipped: map both endpoints,
    write whatever comes back. `coherence=True` adds the two rules the
    fixed prose prescribes — refuse a range that arrives incoherent, and
    refuse to write a repaired pair that no longer bounds a block.
    Returns the pair the pass would write, or None where it declines.
    """
    readme = (repo / card_readme()).read_text(encoding="utf-8")
    match = re.search(rf"{re.escape(CITED_FILE)}:(\d+)-(\d+)", readme)
    start, end = int(match.group(1)), int(match.group(2))
    if coherence and not coherent(start, end):
        return None  # arrived broken: report it, never re-map it

    commit = anchor_commit(repo, f"{CITED_FILE}:{start}-{end}", AUTHORING)
    anchored = git(repo, "show", f"{commit}:{CITED_FILE}").splitlines()
    head = (repo / CITED_FILE).read_text(encoding="utf-8").splitlines()
    mapped = [relocate(anchored, head, n, by_name=by_name) for n in (start, end)]
    if any(n is None for n in mapped):
        return None  # an endpoint declined; a half-mapped range is not a repair
    new_start, new_end = mapped
    if coherence and not coherent(new_start, new_end):
        return None  # both endpoints resolved, and together they bound nothing
    return new_start, new_end


def cite_rewrites(
    repo: Path, *, handoff: bool = False, by_place: bool = True
) -> dict[str, int]:
    """One round of the decision phase over the card as it stands on disk.

    Maps every single-line cite token the round would rewrite to the number
    it would write. A cite verdicted current, or declined, proposes nothing.
    The card is read from the working tree and its history from `git log`,
    which is the retired-occurrence defect: the two disagree until the pass
    commits. `handoff` switches the slot comparison on.
    """
    readme = (repo / card_readme()).read_text(encoding="utf-8")
    rewrites = {}
    for token in card_cite_tokens(readme):
        new = repair_token(
            repo, token, occurrence=True, handoff=handoff, by_place=by_place
        )
        if isinstance(new, int) and new != int(token.rsplit(":", 1)[1]):
            rewrites[token] = new
    return rewrites


def show_lines(repo: Path, rev: str, path: str) -> list[str] | None:
    """`git show <rev>:<path>` as lines, or None where that tree has no file."""
    res = subprocess.run(
        ["git", "show", f"{rev}:{path}"], cwd=repo, capture_output=True, text=True
    )
    return res.stdout.splitlines() if res.returncode == 0 else None


def line_at(lines: list[str] | None, number: int) -> str | None:
    if lines is None or not 0 < number <= len(lines):
        return None
    return lines[number - 1]


def neighbour_trees(
    repo: Path, anchor: str, path: str, cited_line: int
) -> list[list[str]]:
    """The second tree each neighbouring commit offers, as the prose names it.

    A neighbour is a commit to `path`, other than the anchor, whose committer
    time is within WINDOW_SECONDS of the anchor's and which changed the line
    at the cited number. Its tree is the one on its OTHER side from the
    anchor: its own for a commit after the anchor, its parent's for one before.
    """
    anchor_time = int(git(repo, "log", "-1", "--format=%ct", anchor))
    trees = []
    for entry in git(repo, "log", "--format=%H %ct", "--", path).splitlines():
        commit, when = entry.split()
        if commit == anchor or abs(int(when) - anchor_time) > WINDOW_SECONDS:
            continue
        before = show_lines(repo, f"{commit}^", path)
        after = show_lines(repo, commit, path)
        if line_at(before, cited_line) == line_at(after, cited_line):
            continue  # it did not touch what sits at the cited number
        lands_after = subprocess.run(
            ["git", "merge-base", "--is-ancestor", anchor, commit],
            cwd=repo, capture_output=True,
        ).returncode == 0
        other_side = after if lands_after else before
        if other_side is not None:
            trees.append(other_side)
    return trees


# The identifiers a card's sentence names, in backticks. A cite token never
# matches: its path breaks the identifier before the closing backtick.
PROSE_SYMBOL = re.compile(r"`([A-Za-z_]\w*)`")


def sentence_of(readme: str, cite_token: str) -> str:
    """The card line a cite sits in — one cite per line in these fixtures."""
    return next(
        line for line in readme.splitlines()
        if cite_token in card_cite_tokens(line)
    )


def prose_names(sentence: str, line: str | None) -> bool:
    """Does the cite's sentence name this line?

    The recipe hands this judgment to the agent reading the card. Held here to
    its mechanical core — a backticked identifier from the sentence sits on
    the line as a whole word — so the fixtures exercise the decision around
    it, and a sentence whose symbol sits on both readings stays undecided, as
    `agent_end` did on this deck's later-tree card.
    """
    if line is None:
        return False
    return any(
        re.search(rf"\b{re.escape(symbol)}\b", line)
        for symbol in PROSE_SYMBOL.findall(sentence)
    )


def repair_beside_neighbours(repo: Path, cite_token: str, *, neighbour_rule: bool):
    """Steps 2-4 on one single-line cite, the neighbouring-commit rule on or off.

    `neighbour_rule=False` is the recipe as it shipped: the anchor commit's
    tree is the tree the number was counted on. `neighbour_rule=True` adds the
    rule the fixed prose prescribes — when a defunct cite has a neighbouring
    commit that changed its line, anchor on the reading the card's prose
    names and decide again, and DECLINE when the prose names both or neither.

    Returns the number the pass would write (the cited number itself for a
    cite that is right as it stands), None where step 4 declines, or the name
    of the decline.
    """
    readme = (repo / card_readme()).read_text(encoding="utf-8")
    cited_line = int(cite_token.rsplit(":", 1)[1])
    commit = anchor_commit(repo, cite_token, AUTHORING, exact=True)
    anchored = show_lines(repo, commit, CITED_FILE)
    head = (repo / CITED_FILE).read_text(encoding="utf-8").splitlines()
    verdict = decide(anchored, head, cited_line, guard=True)
    if verdict == DECLINE_TRIVIAL:
        return DECLINE_TRIVIAL
    if verdict == CURRENT:
        return cited_line

    readings = [anchored]
    if neighbour_rule:
        readings += neighbour_trees(repo, commit, CITED_FILE, cited_line)
    if len(readings) > 1:
        sentence = sentence_of(readme, cite_token)
        named = [t for t in readings if prose_names(sentence, line_at(t, cited_line))]
        if len({line_at(t, cited_line) for t in named}) != 1:
            return DECLINE_ANCHOR_TREE  # both, or neither: never guess
        readings = named
    chosen = readings[0]
    if decide(chosen, head, cited_line, guard=True) == DECLINE_TRIVIAL:
        return DECLINE_TRIVIAL
    return relocate(chosen, head, cited_line)


class DocumentedAnchorRuleTest(unittest.TestCase):
    def test_core_skill_anchors_at_the_commit_that_wrote_the_number(self) -> None:
        self.assertEqual(
            AUTHORING,
            documented_anchor(skill_step_two()),
            "refine-deck SKILL.md step 2 must anchor at the commit that last "
            "WROTE the cited number (the `git log --follow` walk), not at the "
            "commit that created the card",
        )

    def test_reference_sibling_prescribes_the_same_anchor(self) -> None:
        self.assertEqual(
            documented_anchor(skill_step_two()),
            documented_anchor(reference_anchor_section()),
            "refine-deck's core skill and its reference sibling prescribe "
            "different anchor commits; an agent following either would get a "
            "different repair",
        )


class SecondRepairPassTest(unittest.TestCase):
    """The shape the live-deck replay can only measure after the fact."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self._tmp.name)
        build_two_pass_repo(self.repo)
        self.addCleanup(self._tmp.cleanup)

    def test_documented_recipe_repairs_a_repaired_cite_to_the_right_line(
        self,
    ) -> None:
        mode = documented_anchor(skill_step_two())
        self.assertIsNotNone(
            mode, "refine-deck SKILL.md step 2 no longer names an anchor commit"
        )
        self.assertEqual(
            TARGET_LINE_IN_HEAD,
            repair(self.repo, mode),
            "the recipe refine-deck ships must move a once-repaired cite onto "
            "the code the card is about",
        )

    def test_creating_commit_anchor_moves_the_cite_onto_unrelated_code(
        self,
    ) -> None:
        # Not a spec — the fixture's own proof that it exercises the defect.
        # The cite is correct for the code at line 11 of the FIRST pass's
        # output; anchoring at the card's creating commit reads the decoy
        # that happened to sit at line 11 when the card was filed, and moves
        # the cite there.
        self.assertEqual(DECOY_LINE_IN_HEAD, repair(self.repo, CREATING))


class DocumentedFencedScopeTest(unittest.TestCase):
    """A cite's scope is what it claims, not whether a fence surrounds it."""

    def test_core_skill_splits_fenced_cites_by_what_they_claim(self) -> None:
        self.assertEqual(
            SPLIT_BY_CLAIM,
            documented_fenced_scope(skill_citation_section()),
            "refine-deck SKILL.md § Defunct file:line citations must say "
            "which cites inside a fenced block are repaired (comment labels, "
            "which assert where code lives now) and which are left and "
            "reported (pasted output and transcripts, which are dated "
            "records); silence there is re-invented differently every pass",
        )

    def test_reference_sibling_prescribes_the_same_scope(self) -> None:
        self.assertEqual(
            documented_fenced_scope(skill_citation_section()),
            documented_fenced_scope(reference_anchor_section()),
            "refine-deck's core skill and its reference sibling scope fenced "
            "cites differently; a pass following either would repair a "
            "different set",
        )

    def test_both_surfaces_give_a_mechanical_test_for_the_label_shape(
        self,
    ) -> None:
        # "comment label" is the name of the shape; a pass also needs to be
        # able to recognise one without re-deriving the deck census.
        for label, prose in (
            ("SKILL.md", skill_citation_section()),
            ("reference.md", reference_anchor_section()),
        ):
            with self.subTest(surface=label):
                self.assertTrue(
                    "`#`" in prose and "`//`" in prose and "marker" in prose,
                    f"refine-deck {label} names the comment-label shape but "
                    "not the marker test that identifies it",
                )

    def test_silent_prose_is_classified_as_silent(self) -> None:
        # The fixture's own proof that the classifier can fail: the recipe as
        # it shipped before this rule existed named no fence at all.
        self.assertIsNone(
            documented_fenced_scope(
                "Relocate the anchor text in HEAD and rewrite the number only "
                "on a unique match of a non-trivial line. Never guess."
            )
        )


class DocumentedProseRecordRuleTest(unittest.TestCase):
    """A record quoted in prose is still a record; the fence is what says so."""

    # The core skill's scope paragraph as it shipped from 2026-09-01 to
    # 2026-11-23. Under it the one traceback frame this deck quoted in prose
    # was renumbered by every pass, four in a row, until a hand restore.
    SHIPPED_SCOPE = (
        "Scope by what the cite CLAIMS, not by where it sits. A cite asserting "
        "where code lives NOW is in scope in prose and inside a fenced block "
        "alike — the fenced form is a COMMENT LABEL, a `#` or `//` marker "
        "before the cite on its line. A cite that is part of a dated record — "
        "pasted `grep -n` output (`path:line:content`), a `reproduce.py` "
        "transcript, a quoted error — is OUT of scope: rewriting its number "
        "fabricates output the command never produced. Repair the labels; "
        "leave the records and report their count apart from the declines "
        "below. Undecidable → record."
    )
    # A plausible weaker rule: the record is recognised and left where it
    # sits, so the next pass must recognise it again by reading the line.
    RECOGNISED_IN_PLACE = SHIPPED_SCOPE + (
        " A record quoted in prose is still a record: leave it where it sits "
        "with its numbers as filed, and re-read it on the next pass."
    )
    # Another: the record is fenced, but with whatever number the pass has
    # just given it, so the fence protects a frame no traceback printed.
    FENCED_AFTER_REPAIR = SHIPPED_SCOPE + (
        " A record quoted in prose is still a record: once its numbers are "
        "repaired, move it into a fence, so the next pass's marker test holds "
        "it without a re-read."
    )

    def test_core_skill_moves_a_prose_record_into_a_fence(self) -> None:
        self.assertEqual(
            PROSE_RECORD_FENCED,
            documented_prose_record_rule(skill_citation_section()),
            "refine-deck SKILL.md § Defunct file:line citations must say that "
            "a record quoted in prose is still a record and that the pass "
            "moves it into a fence with its numbers as filed, so the next "
            "pass's marker test holds it without a re-read; the marker test "
            "reads fenced lines only, and a traceback frame in a prose bullet "
            "reads as a cite about HEAD to every pass that does not stop to "
            "read it",
        )

    def test_reference_sibling_prescribes_the_same_rule(self) -> None:
        self.assertEqual(
            documented_prose_record_rule(skill_citation_section()),
            documented_prose_record_rule(reference_anchor_section()),
            "refine-deck's core skill and its reference sibling disagree on "
            "what a pass does with a record quoted in prose",
        )

    def test_the_shipped_scope_this_amended_is_classified_as_unreached(
        self,
    ) -> None:
        # The classifier's own proof that it can fail: the shipped paragraph
        # is a complete fenced-scope rule and still leaves prose records to
        # each pass.
        self.assertEqual(
            SPLIT_BY_CLAIM, documented_fenced_scope(self.SHIPPED_SCOPE)
        )
        self.assertEqual(
            PROSE_RECORD_UNREACHED,
            documented_prose_record_rule(self.SHIPPED_SCOPE),
        )

    def test_a_record_recognised_but_left_in_prose_is_not_the_rule(
        self,
    ) -> None:
        self.assertEqual(
            PROSE_RECORD_UNREACHED,
            documented_prose_record_rule(self.RECOGNISED_IN_PLACE),
        )

    def test_a_record_fenced_after_its_numbers_moved_is_not_the_rule(
        self,
    ) -> None:
        self.assertEqual(
            PROSE_RECORD_UNREACHED,
            documented_prose_record_rule(self.FENCED_AFTER_REPAIR),
        )

    def test_prose_with_no_scope_rule_is_unclassifiable(self) -> None:
        self.assertIsNone(
            documented_prose_record_rule(
                "Relocate the anchor text in HEAD and rewrite the number only "
                "on a unique match of a non-trivial line. Never guess."
            )
        )


class DocumentedRangeCoherenceTest(unittest.TestCase):
    """A range names a block; two valid endpoints need not still bound one."""

    def test_core_skill_checks_the_repaired_pair(self) -> None:
        self.assertEqual(
            COHERENCE_GUARDED,
            documented_range_coherence(skill_step_one()),
            "refine-deck SKILL.md step 1 must check the PAIR a range repair "
            "is about to write (ordered, span still a block) and must refuse "
            "to re-map a range that arrives incoherent; without both, a pass "
            "emits a range that names nothing and the next pass certifies it",
        )

    def test_reference_sibling_prescribes_the_same_rule(self) -> None:
        self.assertEqual(
            documented_range_coherence(skill_step_one()),
            documented_range_coherence(reference_anchor_section()),
            "refine-deck's core skill and its reference sibling disagree on "
            "range repair; a pass following either would write a different "
            "set of ranges",
        )

    def test_the_shipped_rule_this_replaced_is_classified_as_unchecked(
        self,
    ) -> None:
        # The classifier's own proof that it can fail: the sentence the recipe
        # shipped from 2026-08-10 to 2026-09-07, which reads like a complete
        # instruction and is the whole of the defect.
        self.assertEqual(
            PAIR_UNCHECKED,
            documented_range_coherence(
                "A range (`file.py:120-140`) maps its endpoints independently "
                "and is rewritten only when both resolve."
            ),
        )

    def test_prose_that_never_mentions_a_range_is_unclassifiable(self) -> None:
        self.assertIsNone(
            documented_range_coherence(
                "Resolve the path — cards write `engine.py:N` for "
                "`goc/engine.py:N`; prefer a non-mirror match."
            )
        )


class RangeRepairTest(unittest.TestCase):
    """The endpoint divergence the deck census found, reproduced."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self._tmp.name)
        build_range_repo(self.repo)
        self.addCleanup(self._tmp.cleanup)

    def test_documented_recipe_declines_the_incoherent_repair(self) -> None:
        self.assertEqual(
            COHERENCE_GUARDED,
            documented_range_coherence(skill_step_one()),
            "refine-deck SKILL.md step 1 no longer prescribes the pair check",
        )
        self.assertIsNone(
            repair_range(self.repo, coherence=True),
            "the recipe refine-deck ships must DECLINE a range repair whose "
            "endpoints would no longer bound a block, and report it — "
            "leaving the drifted cite, which at least points somewhere",
        )

    def test_unguarded_recipe_writes_an_inverted_range(self) -> None:
        # Not a spec — the fixture's own proof that it exercises the defect.
        # Both endpoints resolve, each is right on its own, and the pair the
        # pass writes runs backwards.
        self.assertEqual(
            (RANGE_START_IN_HEAD, RANGE_END_UNMOVED),
            repair_range(self.repo, coherence=False),
        )
        start, end = repair_range(self.repo, coherence=False)
        self.assertGreater(start, end)

    def test_a_range_that_arrives_broken_is_not_re_mapped(self) -> None:
        # The second rule: once a pass has written an inverted pair, its
        # endpoints anchor to whatever they were moved onto, so re-running
        # the recipe would launder the corruption into a fresh one.
        write_range_card(self.repo, RANGE_START_IN_HEAD, RANGE_END_UNMOVED)
        self.assertIsNone(repair_range(self.repo, coherence=True))

    def test_a_blown_out_span_is_not_a_block(self) -> None:
        # The other half of the pair check, which the deck census caught as
        # a 50-line body repaired into a 2512-line one.
        self.assertTrue(coherent(120, 140))
        self.assertFalse(coherent(120, 121 + MAX_PLAUSIBLE_SPAN))
        self.assertFalse(coherent(140, 120))


class DocumentedDecideGuardTest(unittest.TestCase):
    """The predicate that refuses a rewrite must also refuse a certification."""

    def test_core_skill_refuses_a_trivial_anchor_before_comparing(self) -> None:
        self.assertEqual(
            DECIDE_GUARDED,
            documented_decide_guard(skill_step_three()),
            "refine-deck SKILL.md step 3 must apply the non-triviality "
            "predicate BEFORE comparing the anchor to HEAD and DECLINE rather "
            "than verdict `current`; a blank or a brace matching at the cited "
            "offset is not evidence, and the verdict it produces is silent",
        )

    def test_reference_sibling_prescribes_the_same_rule(self) -> None:
        self.assertEqual(
            documented_decide_guard(skill_step_three()),
            documented_decide_guard(reference_deciding_paragraph()),
            "refine-deck's core skill and its reference sibling decide a cite "
            "differently; a pass following either would certify a different "
            "set of cites as current",
        )

    def test_the_shipped_rule_this_replaced_is_classified_as_unguarded(
        self,
    ) -> None:
        # The classifier's own proof that it can fail: the paragraph the
        # recipe shipped from 2026-08-10 to 2026-09-14. It NAMES the
        # predicate — which is why it read as complete — one step after the
        # comparison that needed it.
        self.assertEqual(
            DECIDE_UNGUARDED,
            documented_decide_guard(
                "Anchor text \u2260 the text at that line in HEAD \u2192 defunct. Then "
                "look for the anchor text in HEAD and rewrite the number only "
                "when the match is UNIQUE and the line is NON-TRIVIAL: skip "
                "blanks, bare braces, and anything under roughly 12 "
                "characters, which match everywhere."
            ),
        )

    def test_prose_that_reaches_no_verdict_is_unclassifiable(self) -> None:
        self.assertIsNone(
            documented_decide_guard(
                "Resolve the path \u2014 cards write `engine.py:N` for "
                "`goc/engine.py:N`; prefer a non-mirror match."
            )
        )

    def test_residue_table_carries_the_undecidable_decline(self) -> None:
        # The verdict has to land somewhere a human reads. Absorbed back into
        # `current` it is the silence the whole anchored recipe replaced.
        rows = [
            line
            for line in reference_anchor_section().splitlines()
            if line.startswith("|") and "trivial anchor" in line
        ]
        self.assertEqual(
            1,
            len(rows),
            "refine-deck reference.md § Citation anchor check must carry "
            "exactly one residue row for the trivial-anchor decline",
        )
        row = _flat(rows[0])
        self.assertIn("undecidable", row)
        self.assertIn(
            "no evidence the cite is current",
            row,
            "the residue row must say what the decline means on the DECIDE "
            "side, not only that the address cannot be relocated",
        )


class TrivialAnchorDecideTest(unittest.TestCase):
    """A blank anchor cannot decay, so its false clean is permanent."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self._tmp.name)
        build_trivial_anchor_repo(self.repo)
        self.addCleanup(self._tmp.cleanup)

    def verdict(self, *, guard: bool) -> str:
        readme = (self.repo / card_readme()).read_text(encoding="utf-8")
        cited = int(
            re.search(rf"{re.escape(CITED_FILE)}:(\d+)", readme).group(1)
        )
        commit = anchor_commit(self.repo, f"{CITED_FILE}:{cited}", AUTHORING)
        anchored = git(self.repo, "show", f"{commit}:{CITED_FILE}").splitlines()
        head = (self.repo / CITED_FILE).read_text(encoding="utf-8").splitlines()
        return decide(anchored, head, cited, guard=guard)

    def test_documented_recipe_declines_the_undecidable_cite(self) -> None:
        self.assertEqual(
            DECIDE_GUARDED,
            documented_decide_guard(skill_step_three()),
            "refine-deck SKILL.md step 3 no longer refuses a trivial anchor",
        )
        self.assertEqual(
            DECLINE_TRIVIAL,
            self.verdict(guard=True),
            "the recipe refine-deck ships must DECLINE a cite whose anchor "
            "line is blank and report it, rather than certify it `current` "
            "on a match that carries no information",
        )

    def test_unguarded_recipe_certifies_a_cite_that_names_nothing(self) -> None:
        # Not a spec \u2014 the fixture's own proof that it exercises the defect.
        # The anchor is "", HEAD's line 5 is "", the texts match, and the
        # function the card is about sits six lines further down.
        self.assertEqual(CURRENT, self.verdict(guard=False))
        head = (self.repo / CITED_FILE).read_text(encoding="utf-8").splitlines()
        self.assertEqual("", head[TRIVIAL_CITED - 1])
        self.assertEqual(
            "def target(payload):", head[TRIVIAL_TARGET_IN_HEAD - 1]
        )

    def test_a_bare_brace_is_refused_like_a_blank(self) -> None:
        # The predicate is one predicate; the blank is only its worst case.
        self.assertTrue(trivial_anchor(""))
        self.assertTrue(trivial_anchor("    }"))
        self.assertTrue(trivial_anchor("        });"))
        self.assertTrue(trivial_anchor("    return 0"))
        self.assertFalse(trivial_anchor("def target(payload):"))


class DocumentedOccurrenceRuleTest(unittest.TestCase):
    """A cite is an occurrence in a card, not a token the card contains."""

    def test_core_skill_anchors_per_occurrence(self) -> None:
        self.assertEqual(
            OCCURRENCE_GUARDED,
            documented_occurrence_rule(skill_step_two()),
            "refine-deck SKILL.md step 2 must test presence by MEMBERSHIP in "
            "the version's extracted cite tokens (so `path:N` does not read "
            "as present inside `path:N-M`) and must DECLINE a token the card "
            "holds at two or more occurrences; without both, the walk hands a "
            "cite an anchor decided by a different cite's history",
        )

    def test_reference_sibling_prescribes_the_same_rule(self) -> None:
        self.assertEqual(
            documented_occurrence_rule(skill_step_two()),
            documented_occurrence_rule(reference_anchor_section()),
            "refine-deck's core skill and its reference sibling anchor cites "
            "differently; a pass following either would read a different "
            "commit for the same cite",
        )

    def test_the_shipped_rule_this_replaced_is_classified_as_token_only(
        self,
    ) -> None:
        # The classifier's own proof that it can fail: the sentence the recipe
        # shipped from 2026-08-17 to 2026-09-14. It calls the token "exact",
        # which is why it read as precise — the word modifies the token, while
        # the test around it is still a substring search.
        self.assertEqual(
            TOKEN_WALK,
            documented_occurrence_rule(
                "Find it by walking the card's own history: list `git log "
                "--follow --format=%H -- <deck>/<card>/README.md` oldest to "
                "newest, read the README at each commit, and take the newest "
                "commit at which the exact cite token turns from absent to "
                "present."
            ),
        )

    def test_prose_that_never_walks_the_history_is_unclassifiable(self) -> None:
        self.assertIsNone(
            documented_occurrence_rule(
                "Resolve the path \u2014 cards write `engine.py:N` for "
                "`goc/engine.py:N`; prefer a non-mirror match."
            )
        )

    def test_a_range_token_does_not_contain_the_single_line_token(self) -> None:
        # The substring half in one line: the same text answers the two
        # presence tests differently, and only one of the answers is a cite.
        prose = f"`{CITED_FILE}:6-8` is the block this card is about."
        self.assertIn(COLLIDE_SINGLE_CITE, prose)
        self.assertNotIn(COLLIDE_SINGLE_CITE, card_cite_tokens(prose))

    def test_residue_table_carries_the_ambiguous_occurrence_decline(self) -> None:
        rows = [row for row in residue_rows() if "ambiguous occurrence" in row]
        self.assertEqual(
            1,
            len(rows),
            "refine-deck reference.md \u00a7 Citation anchor check must carry "
            "exactly one residue row for the repeated-token decline; a "
            "decline absorbed back into a rewrite is the silence the anchored "
            "recipe replaced",
        )


class ResidueAccountingTest(unittest.TestCase):
    """Both surfaces must count the declines the table actually carries.

    The core skill's summary line had been naming three reasons since the
    range card added a fourth, which is the failure mode this guards: a
    decline reason lands in the reference table and the surface an agent
    reads never mentions it.
    """

    WORDS = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7}

    def test_reference_counts_its_own_residue_rows(self) -> None:
        word = documented_decline_count(reference_anchor_section())
        self.assertIsNotNone(
            word,
            "refine-deck reference.md \u00a7 Citation anchor check no longer "
            "says how many ways the declines split",
        )
        self.assertEqual(
            len(residue_rows()),
            self.WORDS.get(word),
            "the reference's decline count and its residue table disagree",
        )

    def test_core_skill_names_every_decline_the_table_carries(self) -> None:
        named = documented_decline_names(skill_citation_section())
        self.assertIsNotNone(
            named,
            "refine-deck SKILL.md no longer lists what the citation recipe "
            "declines",
        )
        self.assertEqual(
            len(residue_rows()),
            len(named),
            "refine-deck SKILL.md names {} decline reasons while the "
            "reference's residue table carries {}; an agent reads the core "
            "skill and would never learn the missing one".format(
                len(named), len(residue_rows())
            ),
        )

    def test_both_reads_survive_a_rewrap(self) -> None:
        # A line break is whitespace to every reader of this markdown. Turn
        # every space of the two paragraphs carrying the claims into one, and
        # both reads must still return what they return on the shipped text
        # rather than report the claim gone.
        def rewrapped(section: str, opening: str) -> str:
            start = section.index(opening)
            end = section.find("\n\n", start)
            end = len(section) if end == -1 else end
            return (
                section[:start]
                + section[start:end].replace(" ", "\n")
                + section[end:]
            )

        reference = reference_anchor_section()
        skill = skill_citation_section()
        self.assertEqual(
            documented_decline_count(reference),
            documented_decline_count(
                rewrapped(reference, "**The residue is output, not silence.**")
            ),
        )
        self.assertEqual(
            documented_decline_names(skill),
            documented_decline_names(rewrapped(skill, "Cites the recipe declines")),
        )

    def test_reads_report_what_the_prose_says(self) -> None:
        # The reads' own proof that they read rather than recite: a sentence
        # of another length comes back at its own length, and prose that
        # never makes the claim comes back None, which the tests above report.
        self.assertEqual(
            "four", documented_decline_count("The declines split four ways:")
        )
        self.assertEqual(
            ["a", "b", "c"],
            documented_decline_names(
                "Cites the recipe declines — a, b, c — are REPORTED."
            ),
        )
        self.assertIsNone(documented_decline_count("Declines are reported."))
        self.assertIsNone(documented_decline_names("Declines are reported."))


class DocumentedIdempotenceCheckTest(unittest.TestCase):
    """The only guard that sees the class rather than the instances."""

    def test_core_skill_closes_the_step_with_a_re_run(self) -> None:
        self.assertTrue(
            documented_idempotence_check(skill_citation_section()),
            "refine-deck SKILL.md \u00a7 Defunct file:line citations must end "
            "by re-running the decision phase over what the pass just wrote "
            "and asserting zero further repairs; every per-cite rule passes "
            "on a pass repairing its own output",
        )

    def test_reference_sibling_prescribes_the_same_check(self) -> None:
        self.assertEqual(
            documented_idempotence_check(skill_citation_section()),
            documented_idempotence_check(reference_anchor_section()),
            "refine-deck's core skill and its reference sibling disagree on "
            "whether the citation pass has to prove itself a fixed point",
        )

    def test_prose_without_the_re_run_is_classified_as_missing(self) -> None:
        # The classifier's own proof that it can fail: the closing sentence
        # the recipe shipped with, which stops at reporting the declines.
        self.assertFalse(
            documented_idempotence_check(
                "Cites the recipe declines \u2014 trivial anchor, anchor gone, "
                "ambiguous, incoherent pair \u2014 are REPORTED for a human to "
                "read, never silently skipped."
            )
        )


class CollidingCiteAnchorTest(unittest.TestCase):
    """Two cites, one number: whose history decides the anchor?"""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self._tmp.name)
        build_collision_repo(self.repo)
        self.addCleanup(self._tmp.cleanup)

    def test_documented_recipe_repairs_the_cite_onto_the_code_it_named(
        self,
    ) -> None:
        self.assertEqual(
            OCCURRENCE_GUARDED,
            documented_occurrence_rule(skill_step_two()),
            "refine-deck SKILL.md step 2 no longer pins the walk to an "
            "occurrence",
        )
        self.assertEqual(
            ALPHA_LINE_IN_COLLIDE_HEAD,
            repair_token(self.repo, COLLIDE_SINGLE_CITE, occurrence=True),
            "the recipe refine-deck ships must anchor a cite on the commit "
            "that wrote THAT cite, not on the older commit where a range in "
            "the same card happened to spell its number",
        )

    def test_token_walk_moves_the_cite_onto_the_other_cites_code(self) -> None:
        # Not a spec \u2014 the fixture's own proof that it exercises the defect.
        # The substring walk anchors the helper cite at the filing commit,
        # where line 6 held the target's `def`, and relocates it there:
        # unique, confident, and the wrong function.
        self.assertEqual(
            TARGET_LINE_IN_COLLIDE_HEAD,
            repair_token(self.repo, COLLIDE_SINGLE_CITE, occurrence=False),
        )
        head = (self.repo / CITED_FILE).read_text(encoding="utf-8").splitlines()
        self.assertEqual(
            "def target(payload):", head[TARGET_LINE_IN_COLLIDE_HEAD - 1]
        )
        self.assertEqual(
            '    return "alpha sentinel value"',
            head[ALPHA_LINE_IN_COLLIDE_HEAD - 1],
        )

    def test_a_token_the_card_holds_twice_is_declined(self) -> None:
        # Convergence: a later pass lands the second cite on the same number.
        # Both occurrences now share one history, so token-exactness buys
        # nothing and the honest answer is a decline.
        write_repeated_cite_card(self.repo, COLLIDE_SINGLE_LINE)
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "a pass lands both cites on :6")
        self.assertEqual(
            DECLINE_OCCURRENCE,
            repair_token(self.repo, COLLIDE_SINGLE_CITE, occurrence=True),
            "the recipe refine-deck ships must DECLINE a token the card holds "
            "at two or more in-scope occurrences and report it, rather than "
            "rewrite both from one occurrence's history",
        )
        self.assertEqual(
            TARGET_LINE_IN_COLLIDE_HEAD,
            repair_token(self.repo, COLLIDE_SINGLE_CITE, occurrence=False),
            "fixture check: the unguarded recipe rewrites both occurrences "
            "and reports a successful repair",
        )


class DocumentedDefinitionNameRuleTest(unittest.TestCase):
    """A cite naming a function means the FUNCTION, not the line it sat on."""

    def test_core_skill_relocates_a_definition_by_its_name(self) -> None:
        self.assertEqual(
            NAME_GUARDED,
            documented_definition_rule(skill_step_four()),
            "refine-deck SKILL.md step 4 must retry a `def`/`class` anchor on "
            "a unique match of its NAME when the exact line is gone, DECLINE "
            "when HEAD holds that name twice, and leave the range pair check "
            "deciding; without the retry a function that gained a parameter "
            "reads as refactored away on this pass and on every later one",
        )

    def test_reference_sibling_prescribes_the_same_rule(self) -> None:
        self.assertEqual(
            documented_definition_rule(skill_step_four()),
            documented_definition_rule(reference_anchor_section()),
            "refine-deck's core skill and its reference sibling relocate a "
            "moved definition differently; a pass following either would "
            "repair a different set of cites",
        )

    def test_the_shipped_rule_this_replaced_is_classified_as_line_only(
        self,
    ) -> None:
        # The classifier's own proof that it can fail: step 4 as the recipe
        # shipped from 2026-08-10 to 2026-09-14. It reads as complete because
        # its refusal to guess IS complete; what it gets wrong is what the
        # anchor identifies.
        self.assertEqual(
            EXACT_LINE_ONLY,
            documented_definition_rule(
                "Relocate the anchor text in HEAD and rewrite the number "
                "**only** on a UNIQUE match \u2014 step 3 already refused the "
                "lines that match everywhere. Never guess."
            ),
        )

    def test_prose_that_never_relocates_is_unclassifiable(self) -> None:
        self.assertIsNone(
            documented_definition_rule(
                "Resolve the path \u2014 cards write `engine.py:N` for "
                "`goc/engine.py:N`; prefer a non-mirror match."
            )
        )

    def test_residue_table_stops_reading_an_absent_anchor_as_a_refactor(
        self,
    ) -> None:
        # The decline is honest, and its advice has to be too: a reader told
        # the code was refactored away goes looking for a defect that is
        # still live, finds nothing at the address, and may close the card.
        rows = [
            line
            for line in reference_anchor_section().splitlines()
            if line.startswith("|") and "anchor text absent" in line
        ]
        self.assertEqual(
            1,
            len(rows),
            "refine-deck reference.md \u00a7 Citation anchor check must carry "
            "exactly one residue row for the absent-anchor decline",
        )
        row = _flat(rows[0])
        self.assertIn(
            "unique `def`/`class` of that name",
            row,
            "the absent-anchor row must say the name test ran too, or the "
            "decline reads as stronger evidence than it is",
        )
        self.assertIn(
            "renamed",
            row,
            "the absent-anchor row must offer a reading other than 'the code "
            "was refactored away', which is what sent readers looking for a "
            "defect that is still live",
        )

    def test_residue_table_carries_the_ambiguous_name_match(self) -> None:
        rows = [row for row in residue_rows() if "ambiguous match" in row]
        self.assertEqual(1, len(rows))
        full = [
            line
            for line in reference_anchor_section().splitlines()
            if line.startswith("|") and "ambiguous match" in line
        ]
        self.assertIn(
            "definition name head holds more than once",
            _flat(full[0]),
            "the name rule's own decline has to land in the residue table; "
            "a second definition of the name is where it declines",
        )


class SignatureDriftRelocateTest(unittest.TestCase):
    """The anchor line changed; the function it named did not move away."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self._tmp.name)
        build_signature_drift_repo(self.repo)
        self.addCleanup(self._tmp.cleanup)

    def test_documented_recipe_finds_the_function_that_gained_a_parameter(
        self,
    ) -> None:
        self.assertEqual(
            NAME_GUARDED,
            documented_definition_rule(skill_step_four()),
            "refine-deck SKILL.md step 4 no longer relocates by definition name",
        )
        mode = documented_anchor(skill_step_two())
        self.assertEqual(
            SIG_TARGET_IN_HEAD,
            repair(self.repo, mode, by_name=True),
            "the recipe refine-deck ships must move a cite whose `def` line "
            "gained a keyword-only parameter onto the function it names",
        )

    def test_exact_equality_declines_a_function_one_grep_away(self) -> None:
        # Not a spec \u2014 the fixture's own proof that it exercises the defect.
        # The anchor text is nowhere in HEAD, so the exact rule reports it
        # gone; the function is right there, uniquely named, four lines below
        # where the cite points.
        self.assertIsNone(repair(self.repo, AUTHORING))
        head = (self.repo / CITED_FILE).read_text(encoding="utf-8").splitlines()
        self.assertEqual(SIG_HEAD_DEF, head[SIG_TARGET_IN_HEAD - 1])
        self.assertEqual(
            1, sum(1 for line in head if line.startswith("def target("))
        )

    def test_a_name_head_holds_twice_is_declined(self) -> None:
        # The constraint that keeps the relaxation honest: an overload in a
        # mirror tree, or a method beside a module-level function, and the
        # matcher has nothing to choose with. Nearest-match is not available.
        head = (self.repo / CITED_FILE).read_text(encoding="utf-8").splitlines()
        write_source(
            self.repo,
            head + ["", "def target(payload, *, probe=True):", "    return None"],
        )
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "a second definition of that name")
        self.assertIsNone(
            repair(self.repo, AUTHORING, by_name=True),
            "the recipe refine-deck ships must DECLINE a definition name HEAD "
            "holds more than once and report it, rather than take the first",
        )


class SignatureDriftRangeTest(unittest.TestCase):
    """The name rule feeds the endpoint mapper; the pair check still decides."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self._tmp.name)
        build_signature_range_repo(self.repo)
        self.addCleanup(self._tmp.cleanup)

    def test_documented_recipe_declines_the_range_the_name_rule_inverts(
        self,
    ) -> None:
        self.assertEqual(
            NAME_GUARDED,
            documented_definition_rule(skill_step_four()),
            "refine-deck SKILL.md step 4 no longer relocates by definition name",
        )
        self.assertEqual(
            COHERENCE_GUARDED,
            documented_range_coherence(skill_step_one()),
            "refine-deck SKILL.md step 1 no longer prescribes the pair check",
        )
        self.assertIsNone(
            repair_range(self.repo, coherence=True, by_name=True),
            "the recipe refine-deck ships must DECLINE a range whose start "
            "the name rule relocates past an end that stayed put \u2014 seven of "
            "the twelve cites this rule was written for are range endpoints",
        )

    def test_the_name_rule_is_what_makes_the_pair_check_load_bearing_here(
        self,
    ) -> None:
        # Not a spec \u2014 the fixture's own proof. With the pair check off, the
        # mapped pair IS emitted and runs backwards, so the decline above came
        # from the pair check rather than from an endpoint that never mapped.
        self.assertEqual(
            (SIG_RANGE_START_IN_HEAD, SIG_RANGE_END_UNMOVED),
            repair_range(self.repo, coherence=False, by_name=True),
        )
        start, end = repair_range(self.repo, coherence=False, by_name=True)
        self.assertGreater(start, end)
        self.assertIsNone(
            repair_range(self.repo, coherence=False, by_name=False),
            "fixture check: without the name rule the start never maps, so "
            "the same range declines one step earlier and for a reason that "
            "hides the moved function",
        )


class DocumentedRerunOrderTest(unittest.TestCase):
    """The re-run reads history, so it has to come after the commit."""

    # The closing paragraphs as they shipped from 2026-09-14: each re-runs,
    # and neither says when the commit happens.
    SHIPPED_SKILL = (
        "End the step by RE-RUNNING the decision phase over the cards you just "
        "wrote: a correctly repaired deck is a FIXED POINT, so it must propose "
        "ZERO further repairs. A non-empty second round is a recipe defect to "
        "file, not more rewrites to apply."
    )
    SHIPPED_REFERENCE = (
        "**Close the step by re-running it.** After applying the rewrites, run "
        "the decision phase again over the cards just written and assert it "
        "proposes ZERO further repairs."
    )

    def test_core_skill_commits_before_it_re_runs(self) -> None:
        self.assertEqual(
            COMMIT_THEN_RERUN,
            documented_rerun_order(skill_citation_section()),
            "refine-deck SKILL.md § Defunct file:line citations must commit "
            "the rewrites BEFORE re-running the decision phase, and say why: "
            "the walk reads `git log`, so over an uncommitted rewrite the "
            "re-run anchors a correct cite on a retired occurrence and "
            "proposes moving it",
        )

    def test_reference_sibling_prescribes_the_same_order(self) -> None:
        self.assertEqual(
            documented_rerun_order(skill_citation_section()),
            documented_rerun_order(reference_anchor_section()),
            "refine-deck's core skill and its reference sibling disagree on "
            "whether the rewrites are committed before the re-run",
        )

    def test_the_shipped_order_this_replaced_is_classified_as_unordered(
        self,
    ) -> None:
        # The classifier's own proof that it can fail.
        for prose in (self.SHIPPED_SKILL, self.SHIPPED_REFERENCE):
            with self.subTest(prose=prose[:40]):
                self.assertEqual(RERUN_UNORDERED, documented_rerun_order(prose))

    def test_the_order_without_its_reason_is_classified_as_unordered(
        self,
    ) -> None:
        self.assertEqual(
            RERUN_UNORDERED,
            documented_rerun_order(
                "Commit the rewrites, then re-run the decision phase and "
                "assert it proposes ZERO further repairs."
            ),
        )

    def test_prose_without_a_re_run_is_unclassifiable(self) -> None:
        self.assertIsNone(
            documented_rerun_order(
                "Commit the rewrites as a `chore(deck): hygiene pass` commit."
            )
        )

    def test_residue_table_carries_the_retired_occurrence_decline(self) -> None:
        rows = [row for row in residue_rows() if "retired occurrence" in row]
        self.assertEqual(
            1,
            len(rows),
            "refine-deck reference.md § Citation anchor check must carry "
            "exactly one residue row for the retired-occurrence shape, so a "
            "pass that meets one before its commit reads it as a known "
            "decline rather than as a repair to apply",
        )


class RetiredOccurrenceRerunTest(unittest.TestCase):
    """A second pass writes a number the card retired: when may it re-run?"""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self._tmp.name)
        build_retired_occurrence_repo(self.repo)
        self.addCleanup(self._tmp.cleanup)

    def run_pass(self, *, commit_before_rerun: bool) -> dict[str, int]:
        """Round one, apply it, commit or not, then return round two."""
        self.assertEqual(
            {
                f"{CITED_FILE}:{RETIRE_PASS_1[0]}": RETIRE_PASS_2[0],
                f"{CITED_FILE}:{RETIRE_PASS_1[1]}": RETIRE_PASS_2[1],
            },
            cite_rewrites(self.repo),
            "fixture check: round one must repair both cites correctly, so "
            "whatever round two proposes is the pass repairing its own output",
        )
        write_retire_card(self.repo, *RETIRE_PASS_2)
        if commit_before_rerun:
            git(self.repo, "add", "-A")
            git(self.repo, "commit", "-q", "-m", "hygiene pass: repair both cites")
        return cite_rewrites(self.repo)

    def test_documented_order_re_runs_to_a_fixed_point(self) -> None:
        order = documented_rerun_order(skill_citation_section())
        self.assertIsNotNone(
            order, "refine-deck SKILL.md no longer closes the step with a re-run"
        )
        self.assertEqual(
            {},
            self.run_pass(commit_before_rerun=order == COMMIT_THEN_RERUN),
            "the re-run refine-deck ships must find a correctly repaired card "
            "a fixed point; a proposal here moves a cite the pass just wrote "
            "correctly onto the code of the cite that held its number before",
        )

    def test_re_run_before_the_commit_proposes_a_false_repair(self) -> None:
        # Not a spec — the fixture's own proof that it exercises the defect.
        # The fresh `:11` is right, and the proposal moves it onto the decoy:
        # the sentinel the card's OTHER cite names, which is why it is unique.
        self.assertEqual(
            {RETIRED_TOKEN: RETIRE_PASS_2[1]},
            self.run_pass(commit_before_rerun=False),
        )
        head = (self.repo / CITED_FILE).read_text(encoding="utf-8").splitlines()
        self.assertEqual("def target(payload):", head[RETIRE_PASS_2[0] - 1])
        self.assertEqual(
            '    return "decoy sentinel that is long and unique"',
            head[RETIRE_PASS_2[1] - 1],
        )

    def test_the_colliding_occurrence_is_in_the_cards_past(self) -> None:
        # Neither occurrence guard can see it: the proposal came through the
        # set-membership presence test, and the token occurs once in the card.
        # The walk collides with the FILING commit, where `:11` was the decoy
        # cite's number until the first pass moved it.
        self.run_pass(commit_before_rerun=False)
        readme = (self.repo / card_readme()).read_text(encoding="utf-8")
        self.assertEqual(1, card_cite_tokens(readme).count(RETIRED_TOKEN))
        history = git(self.repo, "log", "--format=%H", "--", card_readme()).split()
        self.assertEqual(
            history[-1],
            anchor_commit(self.repo, RETIRED_TOKEN, AUTHORING, exact=True),
        )
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "hygiene pass: repair both cites")
        self.assertEqual(
            git(self.repo, "rev-parse", "HEAD").strip(),
            anchor_commit(self.repo, RETIRED_TOKEN, AUTHORING, exact=True),
            "once committed, the fresh cite anchors on the commit that wrote it",
        )


class DocumentedHandoffRuleTest(unittest.TestCase):
    """A commit can write a number without the token ever turning."""

    # Step 2's walk as it shipped from 2026-08-17 to 2026-11-20, abridged to
    # the sentences the classifier reads: the turn, and presence by membership.
    SHIPPED_STEP_TWO = (
        "2. Anchor = that line's text at the commit that last WROTE the number: "
        "walk `git log --follow --format=%H -- <card>/README.md` oldest → newest "
        "and take the newest commit where the cite token turns from absent to "
        "present — the filing commit for a virgin cite, the repair commit for "
        "one an earlier pass rewrote. Presence is SET MEMBERSHIP over that "
        "version's extracted cite tokens, never a substring search."
    )
    # A plausible weaker rule: the line alone, without the cite's place on it.
    # A hand-off between two cites sharing one line leaves it unchanged.
    LINE_ONLY = SHIPPED_STEP_TWO + (
        " Where the token is on both sides of a commit, compare the line holding "
        "it with cite numbers masked: if that line held another number before, "
        "or the line that held it holds another number after, that commit "
        "wrote it."
    )

    def test_core_skill_compares_the_slot_where_the_token_is_on_both_sides(
        self,
    ) -> None:
        self.assertEqual(
            HANDOFF_FOLLOWED,
            documented_handoff_rule(skill_step_two()),
            "refine-deck SKILL.md step 2 must say how a commit with the token on "
            "BOTH sides can still have written it: compare the cite's slot — "
            "its line with cite numbers masked, plus its place among that "
            "line's cites — and take the commit when the slot holding the token "
            "held another number before, or the slot that held it holds another "
            "number after; without it a cite that inherited its sibling's "
            "number is anchored on the sibling's code",
        )

    def test_reference_sibling_prescribes_the_same_rule(self) -> None:
        self.assertEqual(
            documented_handoff_rule(skill_step_two()),
            documented_handoff_rule(reference_anchor_section()),
            "refine-deck's core skill and its reference sibling disagree on "
            "which commit wrote a number one rewrite handed between two cites",
        )

    def test_the_shipped_walk_this_amended_is_classified_as_unseen(self) -> None:
        # The classifier's own proof that it can fail.
        self.assertEqual(
            HANDOFF_UNSEEN, documented_handoff_rule(self.SHIPPED_STEP_TWO)
        )

    def test_a_line_without_the_cites_place_is_not_the_rule(self) -> None:
        self.assertEqual(HANDOFF_UNSEEN, documented_handoff_rule(self.LINE_ONLY))

    def test_prose_that_never_walks_the_history_is_unclassifiable(self) -> None:
        self.assertIsNone(
            documented_handoff_rule(
                "Resolve the path — cards write `engine.py:N` for "
                "`goc/engine.py:N`; prefer a non-mirror match."
            )
        )

    def test_reference_no_longer_calls_the_commit_sufficient(self) -> None:
        # The claim this card disproved: a committed re-run still proposed two
        # false moves, because the commit it waited for was the hand-off.
        paragraph = _flat(reference_commit_first_paragraph())
        self.assertIn(
            "not sufficient",
            paragraph,
            "refine-deck reference.md must not say committing alone makes the "
            "closing re-run valid: the pass's own commit can hand a number "
            "between two of its cites",
        )
        self.assertIn(
            "slot",
            paragraph,
            "the paragraph must name what makes the committed re-run valid "
            "across a hand-off — step 2's slot comparison",
        )

    def test_retired_occurrence_row_names_the_hand_off(self) -> None:
        rows = [
            line
            for line in reference_anchor_section().splitlines()
            if line.startswith("|") and "retired occurrence" in line
        ]
        self.assertEqual(1, len(rows))
        self.assertIn(
            "hand-off",
            _flat(rows[0]),
            "the retired-occurrence row assumed the colliding occurrence lay in "
            "an earlier commit than the pass's own; it must name the shape where "
            "the pass's own rewrite retires it",
        )


class SameCommitHandoffTest(unittest.TestCase):
    """One commit moves a cite off a number and its sibling onto it."""

    def rewrites(self, *, one_line: bool = False, **rule: bool) -> dict[str, int]:
        """The closing re-run over the committed pass, under the given rule."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        build_handoff_repo(self.repo, one_line=one_line)
        return cite_rewrites(self.repo, **rule)

    def documented(self) -> bool:
        rule = documented_handoff_rule(skill_step_two())
        self.assertIsNotNone(
            rule, "refine-deck SKILL.md step 2 no longer walks the card's history"
        )
        return rule == HANDOFF_FOLLOWED

    def test_documented_recipe_re_runs_to_a_fixed_point(self) -> None:
        self.assertEqual(
            {},
            self.rewrites(handoff=self.documented()),
            "the committed re-run refine-deck ships must find a card whose two "
            "cites one commit renumbered a fixed point; a proposal here moves "
            "the cite that inherited its sibling's number onto the sibling's "
            "code",
        )

    def test_documented_recipe_follows_a_hand_off_inside_one_line(self) -> None:
        self.assertEqual(
            {},
            self.rewrites(one_line=True, handoff=self.documented()),
            "the recipe refine-deck ships must follow a hand-off between two "
            "cites sharing one line, where the line with its numbers masked "
            "reads the same before and after",
        )

    def test_token_walk_moves_the_inheriting_cite_onto_its_sibling(self) -> None:
        # Not a spec — the fixture's own proof that it exercises the defect.
        # Both cites are right in HEAD, and the proposal moves the target cite
        # onto the decoy: a number the card already holds for the decoy.
        self.assertEqual(
            {HANDED_TOKEN: HANDOFF_PASS[1]}, self.rewrites(handoff=False)
        )
        head = (self.repo / CITED_FILE).read_text(encoding="utf-8").splitlines()
        self.assertEqual("def target(payload):", line_at(head, HANDOFF_PASS[0]))
        self.assertEqual(
            '    return "decoy sentinel that is long and unique"',
            line_at(head, HANDOFF_PASS[1]),
        )

    def test_the_commit_the_walk_needed_is_already_in_history(self) -> None:
        # Committing first did not help: the pass's commit is HEAD, and the
        # token never turned there, so the walk anchors at the filing commit.
        self.rewrites()
        history = git(self.repo, "log", "--format=%H", "--", card_readme()).split()
        pass_commit, filing = history[0], history[-1]
        self.assertEqual(
            filing, anchor_commit(self.repo, HANDED_TOKEN, AUTHORING, exact=True)
        )
        self.assertEqual(
            pass_commit,
            anchor_commit(
                self.repo, HANDED_TOKEN, AUTHORING, exact=True, handoff=True
            ),
            "the slot comparison anchors the inheriting cite on the commit that "
            "handed it the number",
        )

    def test_the_line_alone_misses_a_hand_off_inside_one_line(self) -> None:
        # Not a spec — the proof that the cite's place on its line is
        # load-bearing: without it, the one-line hand-off keeps its slot.
        self.assertEqual(
            {HANDED_TOKEN: HANDOFF_PASS[1]},
            self.rewrites(one_line=True, handoff=True, by_place=False),
        )


class RewordedLineScopeTest(unittest.TestCase):
    """A slot that changed beyond its numbers is a reworded line, not a hand-off."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self._tmp.name)
        build_reworded_line_repo(self.repo)
        self.addCleanup(self._tmp.cleanup)

    def test_a_reworded_line_keeps_the_anchor_its_number_was_written_at(
        self,
    ) -> None:
        guarded = cite_rewrites(self.repo, handoff=True)
        self.assertEqual(
            {
                f"{CITED_FILE}:{HANDOFF_FILED[0]}": HANDOFF_PASS[0],
                f"{CITED_FILE}:{HANDOFF_FILED[1]}": HANDOFF_PASS[1],
            },
            guarded,
            "a cite whose line was reworded after its number was written must "
            "be repaired as before; the rewording wrote no number",
        )
        self.assertEqual(cite_rewrites(self.repo, handoff=False), guarded)

    def test_anchoring_at_the_reword_would_certify_the_rotted_cite(self) -> None:
        # Not a spec — why a reworded line reads as kept rather than as the
        # commit that wrote the number. The reword's tree is the grown file,
        # whose line 6 is still there in HEAD: anchored at it, the cite reads
        # `current` while the function it names sits five lines further down.
        reword = git(self.repo, "log", "-1", "--format=%H", "--", card_readme())
        at_reword = show_lines(self.repo, reword.strip(), CITED_FILE)
        head = (self.repo / CITED_FILE).read_text(encoding="utf-8").splitlines()
        self.assertEqual(
            CURRENT, decide(at_reword, head, HANDOFF_FILED[0], guard=True)
        )
        self.assertEqual("def target(payload):", line_at(head, HANDOFF_PASS[0]))


class DocumentedNeighbourRuleTest(unittest.TestCase):
    """The commit that wrote a number need not hold the tree it was counted on."""

    # Step 4 as it shipped from 2026-09-14 to 2026-11-09, opening sentence: it
    # relocates whatever the anchor commit's tree holds at the cited number.
    SHIPPED_STEP_FOUR = (
        "4. Relocate the anchor text in HEAD and rewrite the number **only** on "
        "a UNIQUE match — step 3 already refused the lines that match "
        "everywhere. Never guess."
    )
    # The rule as the card that found the defect first drafted it: a window and
    # a HEAD test, no second reading, no prose read. It misses the earlier tree
    # outright, and declines every later-tree cite a nearby commit touched.
    FIRST_DRAFT = (
        "Before relocating, DECLINE a cite as `anchor tree ambiguous` when the "
        "next commit to the cited file lands within an hour of the anchor "
        "commit and HEAD still holds its line at the cited number."
    )

    def test_core_skill_reads_the_tree_beside_the_anchor(self) -> None:
        self.assertEqual(
            NEIGHBOUR_GUARDED,
            documented_neighbour_rule(skill_step_four()),
            "refine-deck SKILL.md step 4 must, before relocating, check the "
            "commits to the cited file within ten minutes of the anchor commit; "
            "one that changed the cited line gives the cite two readings, the "
            "card's prose picks between them, and prose naming both or neither "
            "is DECLINED as `anchor tree ambiguous` — without it a card counted "
            "beside a parallel commit has its correct cites moved",
        )

    def test_reference_sibling_prescribes_the_same_rule(self) -> None:
        self.assertEqual(
            documented_neighbour_rule(skill_step_four()),
            documented_neighbour_rule(reference_anchor_section()),
            "refine-deck's core skill and its reference sibling disagree on "
            "which tree a cite beside a parallel commit was counted on",
        )

    def test_the_shipped_rule_this_replaced_reads_no_second_tree(self) -> None:
        # The classifier's own proof that it can fail.
        self.assertEqual(
            NEIGHBOUR_UNREAD, documented_neighbour_rule(self.SHIPPED_STEP_FOUR)
        )

    def test_a_window_that_never_reads_the_second_tree_is_not_the_rule(
        self,
    ) -> None:
        self.assertEqual(NEIGHBOUR_UNREAD, documented_neighbour_rule(self.FIRST_DRAFT))

    def test_prose_that_never_relocates_is_unclassifiable(self) -> None:
        self.assertIsNone(
            documented_neighbour_rule(
                "Resolve the path — cards write `engine.py:N` for "
                "`goc/engine.py:N`; prefer a non-mirror match."
            )
        )

    def test_residue_table_carries_the_anchor_tree_decline(self) -> None:
        rows = [row for row in residue_rows() if "anchor tree ambiguous" in row]
        self.assertEqual(
            1,
            len(rows),
            "refine-deck reference.md § Citation anchor check must carry "
            "exactly one residue row for the anchor-tree decline; a cite the "
            "prose cannot settle that leaves no trace is a guess by omission",
        )


class LaterTreeNeighbourTest(unittest.TestCase):
    """Counted on the tree of a parallel commit that landed after the card."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self._tmp.name)
        build_later_tree_repo(self.repo)
        self.addCleanup(self._tmp.cleanup)

    def test_documented_recipe_leaves_a_cite_the_prose_settles(self) -> None:
        self.assertEqual(
            NEIGHBOUR_GUARDED,
            documented_neighbour_rule(skill_step_four()),
            "refine-deck SKILL.md step 4 no longer reads the tree beside the "
            "anchor commit",
        )
        self.assertEqual(
            int(LATER_PROMPT_CITE.rsplit(":", 1)[1]),
            repair_beside_neighbours(self.repo, LATER_PROMPT_CITE, neighbour_rule=True),
            "the recipe refine-deck ships must leave a cite whose prose names "
            "the neighbour's line, and HEAD still holds it at the cited number",
        )

    def test_documented_recipe_declines_a_cite_the_prose_cannot_settle(
        self,
    ) -> None:
        self.assertEqual(
            NEIGHBOUR_GUARDED,
            documented_neighbour_rule(skill_step_four()),
            "refine-deck SKILL.md step 4 no longer reads the tree beside the "
            "anchor commit",
        )
        self.assertEqual(
            DECLINE_ANCHOR_TREE,
            repair_beside_neighbours(
                self.repo, LATER_AGENT_END_CITE, neighbour_rule=True
            ),
            "the recipe refine-deck ships must DECLINE a cite whose prose "
            "names the line of both readings, rather than take the anchor's",
        )

    def test_the_anchor_alone_moves_both_correct_cites(self) -> None:
        # Not a spec — the fixture's own proof that it exercises the defect.
        # Both cites are right in HEAD, and the anchor moves each one line
        # down: onto a guard, and onto a comment naming the handler as well.
        head = (self.repo / CITED_FILE).read_text(encoding="utf-8").splitlines()
        self.assertEqual("def on_prompt(ctx):", line_at(head, 7))
        self.assertEqual("def on_agent_end(ctx):", line_at(head, 11))
        self.assertEqual(
            LATER_PROMPT_DECOY,
            repair_beside_neighbours(self.repo, LATER_PROMPT_CITE, neighbour_rule=False),
        )
        self.assertEqual(
            LATER_AGENT_END_DECOY,
            repair_beside_neighbours(
                self.repo, LATER_AGENT_END_CITE, neighbour_rule=False
            ),
        )


class EarlierTreeNeighbourTest(unittest.TestCase):
    """Counted on the tree before a parallel commit that landed first."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self._tmp.name)
        build_engine_repo(
            self.repo, cited_line=EARLIER_CITED, neighbour="insert",
            lead=EARLIER_NEIGHBOUR_LEAD,
        )
        self.addCleanup(self._tmp.cleanup)
        self.cite = f"{CITED_FILE}:{EARLIER_CITED}"

    def test_documented_recipe_relocates_by_the_line_the_prose_names(self) -> None:
        self.assertEqual(
            NEIGHBOUR_GUARDED,
            documented_neighbour_rule(skill_step_four()),
            "refine-deck SKILL.md step 4 no longer reads the tree beside the "
            "anchor commit",
        )
        self.assertEqual(
            EARLIER_CALL_IN_HEAD,
            repair_beside_neighbours(self.repo, self.cite, neighbour_rule=True),
            "the recipe refine-deck ships must relocate a cite counted on the "
            "tree before a parallel commit by the line its prose names, not by "
            "the line the anchor commit holds at that number",
        )

    def test_the_anchor_alone_tracks_the_line_above(self) -> None:
        # Not a spec — the fixture's own proof. The anchor holds the `print`
        # above the call; the auto-commit card's three cites tracked theirs
        # through every anchored pass from 2026-08-10.
        head = (self.repo / CITED_FILE).read_text(encoding="utf-8").splitlines()
        self.assertEqual(ENGINE_V1[3], line_at(head, EARLIER_DECOY_IN_HEAD))
        self.assertEqual(ENGINE_V1[4], line_at(head, EARLIER_CALL_IN_HEAD))
        self.assertEqual(
            EARLIER_DECOY_IN_HEAD,
            repair_beside_neighbours(self.repo, self.cite, neighbour_rule=False),
        )


class NeighbourRuleScopeTest(unittest.TestCase):
    """The rule opens a second reading only where a neighbour moved the line."""

    def replay(self, cited_line: int, neighbour: str | None, lead: int = 0):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        repo = Path(tmp.name)
        build_engine_repo(repo, cited_line=cited_line, neighbour=neighbour, lead=lead)
        cite = f"{CITED_FILE}:{cited_line}"
        anchor = anchor_commit(repo, cite, AUTHORING, exact=True)
        return (
            repair_beside_neighbours(repo, cite, neighbour_rule=True),
            repair_beside_neighbours(repo, cite, neighbour_rule=False),
            neighbour_trees(repo, anchor, CITED_FILE, cited_line),
        )

    def test_ordinary_drift_is_repaired_by_the_anchor_alone(self) -> None:
        guarded, unguarded, trees = self.replay(EARLIER_CITED, None)
        self.assertEqual([], trees)
        self.assertEqual(CALL_IN_HEAD_WITHOUT_INSERT, guarded)
        self.assertEqual(unguarded, guarded)

    def test_a_neighbour_below_the_cited_line_opens_no_second_reading(
        self,
    ) -> None:
        guarded, unguarded, trees = self.replay(
            EARLIER_CITED, "append", EARLIER_NEIGHBOUR_LEAD
        )
        self.assertEqual([], trees, "the append left the cited number alone")
        self.assertEqual(CALL_IN_HEAD_WITHOUT_INSERT, guarded)
        self.assertEqual(unguarded, guarded)

    def test_a_cite_counted_on_the_anchor_tree_is_still_repaired(self) -> None:
        # The window flags candidates, not misreads: here the neighbour DID
        # move the cited line, the prose names the anchor's reading, and the
        # rule repairs the cite exactly as the anchor alone would have.
        guarded, unguarded, trees = self.replay(
            ANCHOR_TREE_CITED, "insert", ANCHOR_TREE_LEAD
        )
        self.assertEqual(1, len(trees), "fixture check: the neighbour is read")
        self.assertEqual(EARLIER_CALL_IN_HEAD, guarded)
        self.assertEqual(unguarded, guarded)


class DocumentedEnclosingRuleTest(unittest.TestCase):
    """A statement is its text plus the definition it sits in."""

    # Step 4's relocate sentences as they shipped from 2026-09-14 to
    # 2026-12-14: the name retry for a definition whose text is gone, and a
    # flat decline for an anchor line HEAD holds more than once.
    SHIPPED_STEP_FOUR = (
        "Then relocate the anchor text in HEAD and rewrite the number **only** "
        "on a UNIQUE match \u2014 step 3 already refused the lines that match "
        "everywhere. Never guess. When the anchor is a `def`/`class` line whose "
        "exact text is gone, retry on a unique `def <name>(` / `class <name>(`: "
        "a definition is identified by its NAME, not by its parameter list, so "
        "a keyword-only argument appended to a signature must not read as "
        '"the code was refactored away". Two or more definitions of that name '
        "is an ambiguous match \u2014 DECLINE. The name rule feeds the endpoint "
        "mapper only; step 1's pair check still decides what a range emits."
    )
    # The two tie-breaks a pass reaches for first. Each picks a copy on every
    # ambiguous match and names no definition, so each reads as complete.
    NEAREST_COPY = (
        "Relocate the anchor text in HEAD; on two or more matches take exactly "
        "one, the copy nearest the cited number, and DECLINE a tie."
    )
    LINE_DIFF = (
        "Relocate the anchor text in HEAD; on two or more matches, map the "
        "cited number from the anchor commit with `git diff --histogram` and "
        "keep exactly one copy, the one it lands on."
    )

    def test_core_skill_places_a_repeated_line_by_its_definition(self) -> None:
        self.assertEqual(
            ENCLOSING_GUARDED,
            documented_enclosing_rule(skill_step_four()),
            "refine-deck SKILL.md step 4 must break a two-or-more match on the "
            "enclosing `def`/`class` chain the anchor line had at the anchor "
            "commit, relocate only when exactly one copy is left, and DECLINE "
            "an anchor line in no enclosing definition; without it every "
            "statement HEAD holds twice is declined on every pass, and the "
            "cite stays wrong where a human reads it",
        )

    def test_reference_sibling_prescribes_the_same_rule(self) -> None:
        self.assertEqual(
            documented_enclosing_rule(skill_step_four()),
            documented_enclosing_rule(reference_anchor_section()),
            "refine-deck's core skill and its reference sibling tell repeated "
            "lines apart differently; a pass following either would place a "
            "different set of cites",
        )

    def test_the_shipped_rule_this_amended_is_classified_as_text_only(
        self,
    ) -> None:
        # The classifier's own proof that it can fail.
        self.assertEqual(
            TEXT_ONLY, documented_enclosing_rule(self.SHIPPED_STEP_FOUR)
        )

    def test_the_two_cheaper_tie_breaks_are_not_the_rule(self) -> None:
        self.assertEqual(TEXT_ONLY, documented_enclosing_rule(self.NEAREST_COPY))
        self.assertEqual(TEXT_ONLY, documented_enclosing_rule(self.LINE_DIFF))

    def test_prose_that_never_relocates_is_unclassifiable(self) -> None:
        self.assertIsNone(
            documented_enclosing_rule(
                "Resolve the path \u2014 cards write `engine.py:N` for "
                "`goc/engine.py:N`; prefer a non-mirror match."
            )
        )

    def test_residue_table_names_what_still_declines(self) -> None:
        # The row is where a reader learns why a cite was left alone, so once
        # the definition places most repeats it has to name the shapes that
        # are left: the row as shipped blamed boilerplate in general.
        full = [
            line
            for line in reference_anchor_section().splitlines()
            if line.startswith("|") and "ambiguous match" in line
        ]
        self.assertEqual(1, len(full))
        row = _flat(full[0])
        for shape in (
            "module level",
            "non-python",
            "inside one definition",
            "definition name head holds more than once",
        ):
            self.assertIn(
                shape,
                row,
                "the ambiguous-match row must name what the enclosing "
                f"definition cannot tell apart; missing: {shape!r}",
            )


class RepeatedLineRelocateTest(unittest.TestCase):
    """Three copies of the cited guard; the definition it sat in names one."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)

    def replay(self, head: list[str] | None = None) -> int | None:
        """The documented recipe on the fixture, rules read off the prose."""
        build_repeated_line_repo(self.repo, head)
        return repair(
            self.repo,
            documented_anchor(skill_step_two()),
            by_name=documented_definition_rule(skill_step_four()) == NAME_GUARDED,
            by_enclosing=(
                documented_enclosing_rule(skill_step_four()) == ENCLOSING_GUARDED
            ),
        )

    def test_documented_recipe_places_the_cite_in_the_definition_it_named(
        self,
    ) -> None:
        self.assertEqual(
            REPEAT_IN_READY,
            self.replay(),
            "the recipe refine-deck ships must move a cite on a guard HEAD "
            "holds three times onto the copy inside the function the guard sat "
            "in at the anchor commit, `card_is_ready`",
        )

    def test_the_fixture_holds_one_copy_per_predicate(self) -> None:
        # Not a spec \u2014 the fixture's own proof that it exercises the defect:
        # three exact copies, so the exact rule declines, and each in its own
        # definition, so the enclosing one has something to tell apart.
        head = repeat_head()
        hits = [i + 1 for i, line in enumerate(head) if line == REPEAT_GUARD]
        self.assertEqual(
            [REPEAT_IN_LISTED, REPEAT_IN_READY, REPEAT_IN_SCHEDULER], hits
        )
        self.assertEqual("card_is_ready", enclosing_chain(REPEAT_V1, REPEAT_CITED))
        self.assertEqual(
            ["card_is_listed", "card_is_ready", "card_is_workable_for_scheduler"],
            [enclosing_chain(head, hit) for hit in hits],
        )
        build_repeated_line_repo(self.repo)
        self.assertIsNone(repair(self.repo, AUTHORING, by_name=True))

    def test_the_copy_nearest_the_old_number_is_a_siblings(self) -> None:
        # Why the rule is not the tie-break a pass reaches for first: in a
        # file that grew, the old number is a stale coordinate, and the copy
        # nearest it is whichever sibling landed above the cited one.
        nearest = min(
            (REPEAT_IN_LISTED, REPEAT_IN_READY, REPEAT_IN_SCHEDULER),
            key=lambda hit: abs(hit - REPEAT_CITED),
        )
        self.assertEqual("card_is_listed", enclosing_chain(repeat_head(), nearest))

    def assert_rule_shipped(self) -> None:
        # The limits below decline with the rule off too, so without this
        # they would pass on the very wording the rule replaced.
        self.assertEqual(
            ENCLOSING_GUARDED,
            documented_enclosing_rule(skill_step_four()),
            "refine-deck SKILL.md step 4 no longer tells repeated lines apart "
            "by their enclosing definition",
        )

    def test_two_copies_inside_the_named_definition_still_decline(self) -> None:
        self.assert_rule_shipped()
        guard_twice = [REPEAT_GUARD, "        return False"]
        ready = REPEAT_READY[:6] + guard_twice + REPEAT_READY[6:]
        self.assertIsNone(
            self.replay(repeat_head(ready)),
            "two copies inside one definition are as alike to the enclosing "
            "rule as to the exact one; the recipe must DECLINE, not take the "
            "first",
        )

    def test_a_renamed_definition_leaves_no_copy_to_place(self) -> None:
        self.assert_rule_shipped()
        ready = ["def card_is_pullable(card):"] + REPEAT_READY[1:]
        self.assertIsNone(
            self.replay(repeat_head(ready)),
            "with no copy left in the definition the anchor line sat in, the "
            "recipe must DECLINE; a rename is not the matcher's call",
        )


class DocumentedAnchorCopyRuleTest(unittest.TestCase):
    """A line the anchor tree held twice was never identified by its text."""

    # Step 4's tie-break sentences as they shipped on 2026-12-14: the anchor
    # commit is read for the chain, and the copies are counted in HEAD alone.
    SHIPPED_STEP_FOUR = (
        "Then relocate the anchor text in HEAD and rewrite the number **only** "
        "on a UNIQUE match — step 3 already refused the lines that match "
        "everywhere. Never guess. Two or more exact matches in a `.py` file: a "
        "statement is its text plus the definition it sits in, so keep the "
        "hits whose enclosing `def`/`class` chain (`Cls.method`, read with "
        "`ast`) equals the anchor line's at the anchor commit. Exactly one "
        "left → relocate there; none, several, or no enclosing definition "
        "→ DECLINE."
    )

    def test_core_skill_counts_copies_at_the_anchor_commit(self) -> None:
        self.assertEqual(
            ANCHOR_COPIES_COUNTED,
            documented_anchor_copy_rule(skill_step_four()),
            "refine-deck SKILL.md step 4 must count the anchor line's copies "
            "at the anchor commit as well as in HEAD; counted in HEAD alone, "
            "a line whose cited copy was rewritten while a sibling's survived "
            "reads as a unique match and moves into the sibling",
        )

    def test_reference_sibling_prescribes_the_same_count(self) -> None:
        self.assertEqual(
            documented_anchor_copy_rule(skill_step_four()),
            documented_anchor_copy_rule(reference_anchor_section()),
            "refine-deck's core skill and its reference sibling count a "
            "repeated line's copies in different trees; a pass following "
            "either would move a different set of cites",
        )

    def test_the_shipped_count_this_amended_is_head_only(self) -> None:
        # The classifier's own proof that it can fail: the shipped sentence
        # names the anchor commit, for the chain, and counts nothing there.
        self.assertIn("at the anchor commit", _flat(self.SHIPPED_STEP_FOUR))
        self.assertEqual(
            HEAD_COPIES_ONLY, documented_anchor_copy_rule(self.SHIPPED_STEP_FOUR)
        )

    def test_prose_that_never_relocates_is_unclassifiable(self) -> None:
        self.assertIsNone(
            documented_anchor_copy_rule(
                "Anchor = that line's text at the commit that last WROTE the "
                "number, counted on the anchor commit's tree."
            )
        )

    def test_residue_row_counts_copies_at_the_anchor_commit(self) -> None:
        # The row is where a reader learns why a cite was left alone, and a
        # cite whose lone HEAD copy sits in a sibling now declines here.
        full = [
            line
            for line in reference_anchor_section().splitlines()
            if line.startswith("|") and "ambiguous match" in line
        ]
        self.assertEqual(1, len(full))
        row = _flat(full[0])
        self.assertIn(
            "at the anchor commit",
            row,
            "the ambiguous-match row must count the copies the anchor tree "
            "held, or a decline of a lone HEAD copy reads as unexplained",
        )


class SiblingSurvivorRelocateTest(unittest.TestCase):
    """The cited copy is rewritten; the only copy left is a sibling's."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)

    def replay(
        self,
        filed: list[str] = SIBLING_V1,
        head: list[str] = SIBLING_HEAD,
        cited_line: int = SIBLING_CITED,
    ) -> int | None:
        """The documented recipe on the fixture, rules read off the prose."""
        build_sibling_survivor_repo(self.repo, filed, head, cited_line)
        step_four = skill_step_four()
        return repair(
            self.repo,
            documented_anchor(skill_step_two()),
            by_name=documented_definition_rule(step_four) == NAME_GUARDED,
            by_enclosing=documented_enclosing_rule(step_four) == ENCLOSING_GUARDED,
            anchor_copies=(
                documented_anchor_copy_rule(step_four) == ANCHOR_COPIES_COUNTED
            ),
        )

    def test_documented_recipe_keeps_the_cite_out_of_the_sibling(self) -> None:
        self.assertIsNone(
            self.replay(),
            "the recipe refine-deck ships must DECLINE a cite whose line the "
            "anchor tree held twice when the one copy left in HEAD sits in "
            "another definition; moving it there lands the sister call site's "
            "cite on the call site its card contrasts it with",
        )

    def test_the_fixture_leaves_one_copy_in_the_sibling(self) -> None:
        # Not a spec — the fixture's own proof that it exercises the
        # defect: two copies at the anchor commit, one per writer, and one in
        # HEAD, inside the writer the card does not cite, which the recipe as
        # shipped on 2026-12-14 takes as a unique match.
        filed = [i + 1 for i, line in enumerate(SIBLING_V1) if line == SIBLING_GUARD]
        left = [i + 1 for i, line in enumerate(SIBLING_HEAD) if line == SIBLING_GUARD]
        self.assertEqual(2, len(filed))
        self.assertIn(SIBLING_CITED, filed)
        self.assertEqual([SIBLING_IN_APPEND], left)
        self.assertEqual("write_source", enclosing_chain(SIBLING_V1, SIBLING_CITED))
        self.assertEqual(
            "append_block", enclosing_chain(SIBLING_HEAD, SIBLING_IN_APPEND)
        )
        build_sibling_survivor_repo(self.repo, SIBLING_V1, SIBLING_HEAD, SIBLING_CITED)
        self.assertEqual(
            SIBLING_IN_APPEND,
            repair(self.repo, AUTHORING, by_name=True, by_enclosing=True),
        )

    def assert_rule_shipped(self) -> None:
        # The cases below hold with the count in HEAD alone too, so without
        # this they would pass on the very wording the rule replaced.
        self.assertEqual(
            ANCHOR_COPIES_COUNTED,
            documented_anchor_copy_rule(skill_step_four()),
            "refine-deck SKILL.md step 4 no longer counts copies at the anchor "
            "commit",
        )

    def test_the_copy_left_in_the_cited_definition_still_relocates(self) -> None:
        # The sibling's copy went away instead: the lone copy is the cited one,
        # in the definition the anchor line sat in, and the count changes
        # nothing about where it goes.
        self.assert_rule_shipped()
        head = sibling_source(SIBLING_APPEND_REWRITTEN, SIBLING_WRITE, grown=True)
        self.assertEqual(
            SIBLING_KEPT_IN_WRITE,
            self.replay(head=head),
            "a lone HEAD copy inside the anchor line's own definition is the "
            "one hit left by the tie-break; the recipe must relocate it",
        )

    def test_a_rename_that_also_lost_the_sibling_declines(self) -> None:
        # The documented cost: with the sibling's copy gone AND the cited
        # definition renamed, no copy sits in the anchor's chain, and the
        # anchor tree cannot say the survivor is the cited copy.
        self.assert_rule_shipped()
        head = sibling_source(
            SIBLING_APPEND_REWRITTEN, SIBLING_WRITE_RENAMED, grown=True
        )
        self.assertIsNone(
            self.replay(head=head),
            "a line the anchor tree held twice has no identity apart from its "
            "definition; renamed, it is a reader's call, not a relocation",
        )


class AnchorCopyRuleScopeTest(unittest.TestCase):
    """A line unique at the anchor commit relocates as it did before."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)

    def test_a_line_unique_at_the_anchor_commit_follows_a_renamed_function(
        self,
    ) -> None:
        build_sibling_survivor_repo(self.repo, SCOPE_V1, SCOPE_HEAD, SCOPE_CITED)
        step_four = skill_step_four()
        rules = dict(
            by_name=documented_definition_rule(step_four) == NAME_GUARDED,
            by_enclosing=documented_enclosing_rule(step_four) == ENCLOSING_GUARDED,
        )
        documented = repair(
            self.repo,
            documented_anchor(skill_step_two()),
            anchor_copies=(
                documented_anchor_copy_rule(step_four) == ANCHOR_COPIES_COUNTED
            ),
            **rules,
        )
        self.assertEqual(
            SCOPE_IN_RENAMED,
            documented,
            "a line the anchor tree held once is the cited statement wherever "
            "it now sits; the recipe must carry the cite into the renamed "
            "function, not decline it for its new chain",
        )
        self.assertEqual(
            repair(self.repo, AUTHORING, anchor_copies=False, **rules), documented
        )

    def test_the_scope_fixture_crosses_into_another_chain(self) -> None:
        # Not a spec — the fixture's own proof that a veto on every unique
        # match whose chain differs would decline it: one copy then, one now,
        # and the definition around it renamed.
        self.assertEqual(1, SCOPE_V1.count(SIBLING_GUARD))
        self.assertEqual(SIBLING_GUARD, SCOPE_V1[SCOPE_CITED - 1])
        self.assertEqual(SIBLING_GUARD, SCOPE_HEAD[SCOPE_IN_RENAMED - 1])
        self.assertEqual(1, SCOPE_HEAD.count(SIBLING_GUARD))
        self.assertEqual("write_source", enclosing_chain(SCOPE_V1, SCOPE_CITED))
        self.assertEqual("set_source", enclosing_chain(SCOPE_HEAD, SCOPE_IN_RENAMED))


if __name__ == "__main__":
    unittest.main()
