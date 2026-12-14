"""Regression guards: the shipped skills must state an `advances` edge's
direction the way goc builds and scores it.

Two claim shapes, one guard class each. Both run the engine rather than
restate it, and each is shown to fire on the shipped text it was written for.

**Verb examples** (`SkillAdvanceExampleDirectionTest`) — a shipped
`goc advance` example must build the edge its own prose claims.

`goc advance <title> --by <advancer>` writes `advancer.advances += title`, so a
skill body that states an encoding (``child.advances: [epic]``) and then hands
the reader a verb form is making a claim no derive-from-tree check can see: the
text is internally consistent English either way, and only *running* it reveals
which direction it builds. The aggregation-epic recipe shipped the swapped form
in all six skill trees until
`shipped-epic-recipe-builds-the-backwards-edge-its-own-next-bullet-forbids`
— every consumer following it built the `BACKWARDS_EPIC_EDGE` shape the same
bullet forbids nine lines down.

So this walks every `goc advance A --by B` occurrence in every shipped skill
body, pairs it with the encoding claim stated in the same block, and executes
it against a scratch deck. Examples written with generic placeholders
(`<title> --by <other>`) carry no role-named claim to compare against and are
reported as uncovered rather than silently dropped; the vacuity check below
fails if the covered set ever empties.

**Which end inherits priority** (`SkillValueInheritanceDirectionTest`) — a
shipped sentence saying which end of an edge inherits the other's priority or
value must name the end `compute_values` raises.

advance-card's § Edge vs tag told agents "The dependent inherits the source's
priority" from the day it was written until
`advance-card-guide-says-priority-flows-the-wrong-way-along-an-advances-edge`,
while the guard above passed the same section: a direction stated in words
is neither a verb example nor a backticked encoding. An agent following the
sentence wires the edge backwards to lift a card it means to raise.

So the second guard asks the engine instead of restating it: a two-card
scratch deck and one `compute_values` call say which end gains. It then reads
every inheritance sentence in every shipped skill body, maps its role words
onto the edge's ends — through the block's own `x.advances: [y]` encoding
when it states one, else `_DEFAULT_ROLE_ENDS` — and fails on a sentence that
names the other end. It is fail-closed on phrasing: an `inherit…` that has
`priority` or `value` within a few words but that no `_INHERITANCE_CLAIMS`
pattern parses fails the build too, so a reworded claim cannot slip out of
scope the way the first one slipped past the verb guard.
"""

from __future__ import annotations

import dataclasses
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from goc import engine  # noqa: E402

# Every tree that ships a skill body to a reader: the templates plus the two
# dogfood mirrors and the three plugin payloads. Derived by globbing rather
# than enumerated so a seventh consumer is covered on the day it lands.
_SKILL_ROOTS = (
    ROOT / "goc" / "templates" / "skills",
    ROOT / ".claude" / "skills",
    ROOT / ".codex" / "skills",
    ROOT / "claude-plugin" / "skills",
    ROOT / "codex-plugin" / "skills",
    ROOT / "openclaw-plugin" / "skills",
)

# `goc advance <a> --by <b>`, with the angle brackets optional so prose forms
# (`goc advance X --by Y`) are caught too. Run against whitespace-collapsed
# block text, so a line-wrapped example still matches.
_ADVANCE_EXAMPLE = re.compile(r"goc advance +<?([A-Za-z][\w-]*)>? +--by +<?([A-Za-z][\w-]*)>?")

# An encoding claim: `<role>.advances: [<role>]` / `<role>.advanced_by: [<role>]`.
_ENCODING_CLAIM = re.compile(r"`([A-Za-z][\w-]*)\.(advances|advanced_by): \[([A-Za-z][\w-]*)\]`")

_BULLET = re.compile(r"^ *(?:[-*+]|\d+\.) ")

# Plurals the skill bodies actually use for a role ("children" for the child
# side of an epic). Roles are English words chosen by the author, so the
# mapping is a convention, not a derivation.
_IRREGULAR_SINGULARS = {"children": "child"}


class Example(NamedTuple):
    """One `goc advance` example and the edge direction its block claims."""

    title_arg: str      # the positional the example passes
    advancer_arg: str   # the `--by` argument
    owner: str          # role whose field the claim describes
    field: str          # "advances" | "advanced_by"
    target: str         # role the claim says that field holds
    source: str         # "<path>:<line>" of the block the pair was read from

    @property
    def key(self) -> tuple[str, str, str, str, str]:
        """Identity of the *claim*, ignoring which tree it was read from."""
        return (self.title_arg, self.advancer_arg, self.owner, self.field, self.target)


def _blocks(lines: list[str]) -> list[tuple[int, str]]:
    """Split markdown into (1-indexed start line, whitespace-collapsed text).

    A block is one list item or one paragraph — narrower than a paragraph-only
    split, which would pool the aggregation-epic bullet together with the
    "Backwards aggregation — `epic.advances: [children]`. **Never.**" bullet
    six lines below it and read the forbidden shape as the claim.
    """
    out: list[tuple[int, str]] = []
    start = 0
    cur: list[str] = []

    def flush() -> None:
        nonlocal cur
        if cur:
            out.append((start, re.sub(r"\s+", " ", " ".join(cur)).strip()))
            cur = []

    for lineno, line in enumerate(lines, 1):
        if not line.strip():
            flush()
            continue
        if _BULLET.match(line) and cur:
            flush()
        if not cur:
            start = lineno
        cur.append(line)
    flush()
    return out


def _singular(word: str, known: set[str]) -> str | None:
    """Normalize a claim's role word onto one of the example's arguments."""
    if word in known:
        return word
    irregular = _IRREGULAR_SINGULARS.get(word)
    if irregular in known:
        return irregular
    if word.endswith("s") and word[:-1] in known:
        return word[:-1]
    return None


def _examples_in(text: str, source: str) -> tuple[list[Example], list[str]]:
    """Return (claimed examples, uncovered `<path>:<line>` example sites)."""
    claimed: list[Example] = []
    uncovered: list[str] = []
    for lineno, block in _blocks(text.splitlines()):
        found = _ADVANCE_EXAMPLE.findall(block)
        if not found:
            continue
        for title_arg, advancer_arg in found:
            roles = {title_arg, advancer_arg}
            pairs = [
                (owner, field, target)
                for raw_owner, field, raw_target in _ENCODING_CLAIM.findall(block)
                for owner in [_singular(raw_owner, roles)]
                for target in [_singular(raw_target, roles)]
                if owner and target and owner != target
            ]
            if len(pairs) == 1:
                owner, field, target = pairs[0]
                claimed.append(Example(title_arg, advancer_arg, owner, field, target, f"{source}:{lineno}"))
            else:
                uncovered.append(f"{source}:{lineno}")
    return claimed, uncovered


def _scan() -> tuple[dict[tuple[str, str, str, str, str], list[Example]], list[str]]:
    """Read every shipped skill body once, grouping claims across the mirrors."""
    claims: dict[tuple[str, str, str, str, str], list[Example]] = {}
    uncovered: list[str] = []
    for root in _SKILL_ROOTS:
        if not root.is_dir():
            continue
        for path in sorted(root.rglob("*.md")):
            found, missing = _examples_in(
                path.read_text(encoding="utf-8"), str(path.relative_to(ROOT))
            )
            for example in found:
                claims.setdefault(example.key, []).append(example)
            uncovered.extend(missing)
    return claims, uncovered


def _run_goc(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    existing = env.get("PYTHONPATH")
    env["PYTHONPATH"] = str(ROOT) if not existing else f"{ROOT}{os.pathsep}{existing}"
    return subprocess.run(
        [sys.executable, "-m", "goc.cli", *args],
        cwd=cwd, env=env, text=True, capture_output=True, check=False,
    )


def _execute(example: Example) -> str | None:
    """Run the example on a scratch deck; return a failure message, or None."""
    slugs = {role: f"scratch-{role}-card" for role in (example.title_arg, example.advancer_arg)}
    with tempfile.TemporaryDirectory() as tmp:
        cwd = Path(tmp)
        (cwd / ".game-of-cards" / "deck").mkdir(parents=True)
        for slug in sorted(slugs.values()):
            created = _run_goc(cwd, "new", slug, "--gate", "none", "--tag", "story")
            if created.returncode != 0:
                return f"could not scaffold {slug}: {created.stdout}{created.stderr}"
        advanced = _run_goc(cwd, "advance", slugs[example.title_arg], "--by", slugs[example.advancer_arg])
        if advanced.returncode != 0:
            return f"the example itself failed: {advanced.stdout}{advanced.stderr}"
        owner_slug = slugs.get(example.owner)
        if owner_slug is None:  # unreachable: _singular already constrained the roles
            return f"claim names {example.owner!r}, which the example never passes"
        card, _ = engine.parse_frontmatter(
            (cwd / ".game-of-cards" / "deck" / owner_slug / "README.md").read_text(encoding="utf-8")
        )
        built = card.get(example.field) or []
        if slugs[example.target] in built:
            return None
        other = "advanced_by" if example.field == "advances" else "advances"
        return (
            f"claims `{example.owner}.{example.field}: [{example.target}]` but "
            f"`goc advance {example.title_arg} --by {example.advancer_arg}` builds "
            f"`{example.owner}.{example.field}: {[s for s in built]}` "
            f"(and `{example.owner}.{other}: {card.get(other) or []}`) — "
            f"swap the example's arguments to `goc advance {example.advancer_arg} "
            f"--by {example.title_arg}`"
        )


class SkillAdvanceExampleDirectionTest(unittest.TestCase):
    def test_every_claimed_advance_example_builds_the_claimed_edge(self) -> None:
        claims, _ = _scan()
        failures = []
        for key, sites in sorted(claims.items()):
            problem = _execute(sites[0])
            if problem:
                where = ", ".join(sorted({s.source for s in sites}))
                failures.append(f"{where}\n    {problem}")
        self.assertEqual(
            [], failures,
            msg="a shipped `goc advance` example builds the opposite edge from the "
                "one its own block states:\n\n" + "\n\n".join(failures),
        )

    def test_the_covered_set_is_not_empty(self) -> None:
        claims, uncovered = _scan()
        self.assertTrue(
            claims,
            msg="no shipped `goc advance` example is paired with an encoding claim, "
                "so the direction check above ran against nothing. Either a block "
                f"lost its `<role>.advances: [<role>]` wording (example sites seen "
                f"but not covered: {sorted(set(uncovered))}) or the block splitter "
                "stopped matching — re-derive it rather than deleting this test.",
        )

    def test_the_guard_fires_on_the_wording_the_card_found(self) -> None:
        """Feed the pre-fix bullet through the guard; it must reject it.

        A static guard that never demonstrates catching its offender is pinning
        nothing — the swapped line read as valid English for as long as it
        shipped.
        """
        historical = (
            "- **Aggregation epic** - its value chain *is* its children; closes\n"
            "  when they close. Encoding: `child.advances: [epic]`. Verb on the\n"
            "  child: `goc advance <child> --by <epic>`.\n"
        )
        found, _ = _examples_in(historical, "fixture")
        self.assertEqual(
            1, len(found),
            msg=f"the guard read no claim out of the pre-fix bullet: {found}",
        )
        self.assertIsNotNone(
            _execute(found[0]),
            msg="fed the pre-fix aggregation-epic bullet verbatim, the guard "
                "accepted it. It is pinning nothing — re-derive it rather than "
                "deleting this fixture.",
        )


# ---------------------------------------------------------------------------
# Which end of an edge inherits priority — derived from `compute_values`.
# ---------------------------------------------------------------------------

# The two ends of an `advances` edge, named by the field each end's card
# carries: the source lists the other card in `advances`, the target lists it
# in `advanced_by`.
SOURCE, TARGET = "advances", "advanced_by"
_END_NAMES = {
    SOURCE: "source (the card carrying `advances: [other]`)",
    TARGET: "target (the card carrying `advanced_by: [other]`)",
}

# End words a sentence may use when its block states no encoding of its own.
# The dependent is the card that cannot close until the other closes, i.e. the
# target; child and epic follow the canonical aggregation encoding
# `child.advances: [epic]`. Like `_IRREGULAR_SINGULARS`, this is a convention
# about English role words, not a derivation.
_DEFAULT_ROLE_ENDS = {
    "source": SOURCE,
    "child": SOURCE,
    "target": TARGET,
    "dependent": TARGET,
    "epic": TARGET,
}

_ROLE = r"[A-Za-z][\w-]*"
_NEGATION = (
    r"(?:stops?|no longer|never|cannot|can't|can’t|(?:do|does|will) not"
    r"|don't|don’t|doesn't|doesn’t|won't|won’t)"
)

# The claim shapes the guard parses, run against whitespace-collapsed blocks.
# `heir` is the role said to inherit (or, with `neg`, said not to); `donor` is
# the role whose priority or value is inherited.
_INHERITANCE_CLAIMS = (
    # "<heir> [negation] inherits [a discounted share of] the <donor>'s priority"
    re.compile(
        rf"\b(?P<heir>{_ROLE}) (?P<neg>{_NEGATION} )?inherit(?:s|ing|ed)? "
        r"(?:(?:a|an|discounted|share|part|piece|portion|of) )*"
        rf"the (?P<donor>{_ROLE})(?:'s|’s|s'|s’) (?:priority|value)\b",
        re.IGNORECASE,
    ),
    # "<heir> [negation] inherits [its] priority from the <donor>"
    re.compile(
        rf"\b(?P<heir>{_ROLE}) (?P<neg>{_NEGATION} )?inherit(?:s|ing|ed)? "
        r"(?:(?:its|their) )?(?:priority|value) from "
        rf"(?:(?:the|its|their) )?(?P<donor>{_ROLE})\b",
        re.IGNORECASE,
    ),
)

# An `inherit…` token with `priority` / `value` up to eight words after it, or
# up to three words before it, in the same clause, states which end gains.
# Every one must sit inside a parsed claim; the group `tok` marks the token.
# A clause ends at `.`, `:`, `;`, `!`, `?` or an em dash.
_SAME_CLAUSE = r"[^\w.:;!?—]+"
_CANDIDATES = (
    re.compile(
        rf"\b(?P<tok>inherit\w*)(?=(?:{_SAME_CLAUSE}[\w'’-]+){{0,8}}?"
        rf"{_SAME_CLAUSE}(?:priority|value)\b)",
        re.IGNORECASE,
    ),
    re.compile(
        rf"\b(?:priority|value)\b(?:{_SAME_CLAUSE}[\w'’-]+){{0,3}}?"
        rf"{_SAME_CLAUSE}(?P<tok>inherit\w*)",
        re.IGNORECASE,
    ),
)


class Inheritance(NamedTuple):
    """One sentence's claim about which end of an edge inherits priority."""

    heir: str              # role word said to inherit (or, negated, not to)
    donor: str             # role word whose priority or value is inherited
    negated: bool
    heir_end: str | None   # SOURCE / TARGET, or None when the role is unmapped
    donor_end: str | None
    clause: str            # the matched text, for the failure message
    source: str            # "<path>:<line>" of the block it was read from


_PROBE_CARD = """\
---
title: {title}
summary: Probe card for the value-flow direction of an advances edge.
status: open
stage: null
contribution: {contribution}
created: "2026-01-01T00:00:00Z"
closed_at: null
human_gate: none
advances: {advances}
advanced_by: {advanced_by}
tags: [bug]
definition_of_done: |
  - [ ] MECHANICAL: probe
---

# {title}

Probe body.
"""


def _engine_heir_end() -> str:
    """Return the end of an `advances` edge that `compute_values` raises.

    Builds a two-card scratch deck, `probe-source` advancing `probe-target`,
    both with the same contribution, and loads it through the engine's own
    card loader. Each card's value with the edge is compared with its value
    once the edge is stripped, so the end that gains is read off the engine,
    not off a restated formula. Exactly one end must gain; anything else
    means the value law changed shape and the guard must be re-derived.
    """
    contribution = next(iter(engine.CONTRIBUTION_RANK))
    titles = {SOURCE: "probe-source", TARGET: "probe-target"}
    with tempfile.TemporaryDirectory() as tmp:
        deck = Path(tmp)
        for end, title in titles.items():
            other = titles[TARGET if end == SOURCE else SOURCE]
            fields = {SOURCE: "[]", TARGET: "[]"}
            fields[end] = f"\n  - {other}"
            (deck / title).mkdir()
            (deck / title / "README.md").write_text(
                _PROBE_CARD.format(
                    title=title, contribution=contribution,
                    advances=fields[SOURCE], advanced_by=fields[TARGET],
                ),
                encoding="utf-8",
            )
        cards = [engine.load_card(deck / title) for title in titles.values()]
    if not all(cards):
        raise AssertionError(f"the probe deck did not load as cards: {cards}")
    edgeless = [
        dataclasses.replace(c, frontmatter={**c.frontmatter, SOURCE: [], TARGET: []})
        for c in cards
    ]
    with_edge = engine.compute_values(cards)
    without = engine.compute_values(edgeless)
    gained = [end for end, t in titles.items() if with_edge[t][0] > without[t][0]]
    if len(gained) != 1:
        raise AssertionError(
            f"`compute_values` raised {gained or 'neither end'} of a two-card "
            f"`advances` edge (values with the edge: "
            f"{ {t: with_edge[t][0] for t in titles.values()} }, without: "
            f"{ {t: without[t][0] for t in titles.values()} }). The guard assumes "
            "exactly one end inherits — re-derive it from the new value law."
        )
    return gained[0]


def _role_ends_in(block: str) -> dict[str, str | None]:
    """Role word → edge end, from the block's own `x.advances: [y]` encodings.

    A role two encodings in one block put on different ends maps to None, so a
    sentence leaning on it is reported instead of being read either way.
    """
    ends: dict[str, str | None] = {}
    for owner, field, other in _ENCODING_CLAIM.findall(block):
        owner_end = SOURCE if field == "advances" else TARGET
        other_end = TARGET if owner_end == SOURCE else SOURCE
        for word, end in ((owner, owner_end), (other, other_end)):
            role = _fold(word)
            ends[role] = end if ends.get(role, end) == end else None
    return ends


def _fold(word: str) -> str:
    """Fold a role word to a singular lower-case key (children → child, epics → epic)."""
    w = word.lower()
    w = _IRREGULAR_SINGULARS.get(w, w)
    return w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w


def _end_of(word: str, block_ends: dict[str, str | None]) -> str | None:
    """The edge end a role word names: the block's encoding first, then the defaults."""
    role = _fold(word)
    if role in block_ends:
        return block_ends[role]
    return _DEFAULT_ROLE_ENDS.get(role)


def _inheritance_claims(text: str, source: str) -> tuple[list[Inheritance], list[str]]:
    """Return (parsed claims, `<path>:<line>: <excerpt>` for unparsed candidates)."""
    claims: list[Inheritance] = []
    unparsed: list[str] = []
    for lineno, block in _blocks(text.splitlines()):
        found = [m for rx in _INHERITANCE_CLAIMS for m in rx.finditer(block)]
        ends = _role_ends_in(block) if found else {}
        for m in found:
            claims.append(Inheritance(
                heir=m["heir"], donor=m["donor"], negated=bool(m["neg"]),
                heir_end=_end_of(m["heir"], ends), donor_end=_end_of(m["donor"], ends),
                clause=m.group(0), source=f"{source}:{lineno}",
            ))
        anchors = sorted({c.start("tok") for rx in _CANDIDATES for c in rx.finditer(block)})
        for anchor in anchors:
            if not any(m.start() <= anchor < m.end() for m in found):
                excerpt = block[max(0, anchor - 60): anchor + 80]
                unparsed.append(f"{source}:{lineno}: …{excerpt}…")
    return claims, unparsed


def _contradiction(claim: Inheritance, heir_end: str) -> str | None:
    """Why `claim` disagrees with the engine's `heir_end`; None if it agrees."""
    if claim.heir_end is None or claim.donor_end is None or claim.heir_end == claim.donor_end:
        return (
            f"cannot place {claim.heir!r} and {claim.donor!r} on opposite ends of "
            f"the edge — use the role words {sorted(_DEFAULT_ROLE_ENDS)}, or state "
            "the encoding as `x.advances: [y]` in the same block"
        )
    # Two ends, exactly one of which inherits: "X does not inherit Y's value"
    # says Y's end is the one that does.
    says = claim.donor_end if claim.negated else claim.heir_end
    if says == heir_end:
        return None
    return (
        f"says the {_END_NAMES[says]} inherits, but `compute_values` raises the "
        f"{_END_NAMES[heir_end]}"
    )


def _scan_inheritance() -> tuple[list[Inheritance], list[str]]:
    """Read every shipped skill body for inheritance sentences."""
    claims: list[Inheritance] = []
    unparsed: list[str] = []
    for root in _SKILL_ROOTS:
        if not root.is_dir():
            continue
        for path in sorted(root.rglob("*.md")):
            found, missing = _inheritance_claims(
                path.read_text(encoding="utf-8"), str(path.relative_to(ROOT))
            )
            claims.extend(found)
            unparsed.extend(missing)
    return claims, unparsed


class SkillValueInheritanceDirectionTest(unittest.TestCase):
    heir_end: str

    @classmethod
    def setUpClass(cls) -> None:
        cls.heir_end = _engine_heir_end()

    def test_every_inheritance_sentence_names_the_end_compute_values_raises(self) -> None:
        claims, _ = _scan_inheritance()
        grouped: dict[tuple[str, str], list[str]] = {}
        for claim in claims:
            problem = _contradiction(claim, self.heir_end)
            if problem:
                grouped.setdefault((claim.clause, problem), []).append(claim.source)
        failures = [
            f"{', '.join(sites)}\n    \"{clause}\"\n    {problem}"
            for (clause, problem), sites in sorted(grouped.items())
        ]
        self.assertEqual(
            [], failures,
            msg="a shipped skill sentence names the wrong end of an `advances` "
                "edge as the one that inherits priority:\n\n" + "\n\n".join(failures),
        )

    def test_every_inheritance_sentence_is_parsed(self) -> None:
        _, unparsed = _scan_inheritance()
        self.assertEqual(
            [], unparsed,
            msg="a shipped skill sentence says something inherits priority or "
                "value, but no `_INHERITANCE_CLAIMS` pattern parses it, so its "
                "direction goes unchecked. Phrase it as '<end> inherits the "
                "<end>'s priority' or extend the patterns:\n\n" + "\n\n".join(unparsed),
        )

    def test_the_covered_set_is_not_empty(self) -> None:
        claims, _ = _scan_inheritance()
        self.assertTrue(
            claims,
            msg="no shipped skill sentence states which end of an `advances` "
                "edge inherits priority, so the direction check above ran "
                "against nothing. Either every such sentence was reworded out "
                "of the patterns or the scan stopped reading the skill trees — "
                "re-derive the patterns rather than deleting this test.",
        )

    def test_the_guard_fires_on_the_sentence_the_card_found(self) -> None:
        """Feed the pre-fix item 1 of § Edge vs tag through the guard."""
        historical = (
            "1. **Same value chain — does the source's closure deliver a piece of\n"
            "   the target's value?** → `advances` edge. The dependent inherits\n"
            "   the source's priority and cannot close until the source closes\n"
            "   (see `Skill(card-schema)` \"Value-flow axis\").\n"
        )
        claims, unparsed = _inheritance_claims(historical, "fixture")
        self.assertEqual([], unparsed, msg="the guard could not parse the pre-fix sentence")
        self.assertEqual(1, len(claims), msg=f"expected one claim, read {claims}")
        self.assertIsNotNone(
            _contradiction(claims[0], self.heir_end),
            msg="fed the pre-fix sentence verbatim, the guard accepted it. It "
                "is pinning nothing — re-derive it rather than deleting this "
                "fixture.",
        )

    def test_a_block_encoding_decides_which_end_its_roles_name(self) -> None:
        """The backwards-aggregation bullet says children *stop* inheriting the
        epic's value. That is true only because its own encoding,
        `epic.advances: [children]`, puts the children on the target end;
        read through the default role words, the same sentence is false."""
        bullet = (
            "- **Backwards aggregation** — `epic.advances: [children]`. **Never.**\n"
            "  Defeats the value law (children stop inheriting the epic's value).\n"
        )
        verdicts = []
        for text in (bullet, bullet.replace("`epic.advances: [children]`", "this shape")):
            claims, unparsed = _inheritance_claims(text, "fixture")
            self.assertEqual(([], 1), (unparsed, len(claims)), msg=f"{text!r}: {claims}")
            verdicts.append(_contradiction(claims[0], self.heir_end) is None)
        self.assertNotEqual(
            verdicts[0], verdicts[1],
            msg="the block's own encoding no longer changes which end its role "
                "words name, so a negated sentence about a backwards shape is "
                "read as a claim about the canonical one",
        )


if __name__ == "__main__":
    unittest.main()
