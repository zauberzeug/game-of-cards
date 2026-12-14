# refine-deck reference — rationale, scripts, and edge cases

Companion to `SKILL.md`. Each section below is routed from the core
skill; read the one that matches the situation at hand.

## Rationale

Scrum's **Backlog Refinement** (Schwaber & Sutherland) applied to the
work surface, paired with Kanban's **continuous improvement** (Anderson):
every iteration the BOARD gets better, not just the code on it. A
deck read by humans and swarms of agents accumulates rot the moment
filing slows down — stale parks, defunct cites, missing summaries,
tags whose predicate no longer fires. The same first-principles edge
that catches code drift catches deck drift; this skill is the recurring
tax that keeps the read-pattern guarantee alive.

The consuming repo may extend this hygiene flow via
`.game-of-cards/hooks/refine-deck.md` (loaded in the core skill) —
e.g., to demand a pattern-discovery pass with specialized reviewers,
override the 90-day decay threshold, surface project-specific
categories beyond the generic ones, or declare which artifacts
(modules, sub-packages, demos) are in-scope for framework-tier
findings so cluster-finding doesn't span the entire repo
indiscriminately — out-of-scope artifacts surface as
`contribution: low` or skip-with-note, never Tier-1/Tier-2 verdicts
or meta-decision-card cluster members.

## Editing card bodies

A card's README is frontmatter, a closing `---`, then the body. Every
rewrite this pass makes (a dashboard section, a ratified decision, a
repaired cite) belongs to the body, so split the file first and search
only the body. A heading's text can sit in the frontmatter too: a DoD
item that says `see "## Decision required"` contains it, and a search
of the whole file finds that occurrence first.

That is how a 2026-08-24 pass on this project's deck damaged a card.
Rewriting a decision section, it split the README at the first
`## Decision required`, which was in the DoD line, and kept everything
after the match. The card gained a heading glued to the tail of the DoD
line, the rest of the DoD, the `---` closer and a stale copy of the
whole old body — 397 lines instead of 206. For two months every later
pass, every `goc validate` run and every agent that read the card saw
nothing wrong: the frontmatter still parsed.

Split the way the engine does (its `parse_frontmatter` and
`emit_frontmatter`, where `goc` is importable):

```python
import re
from pathlib import Path

readme = Path(".game-of-cards/deck") / title / "README.md"
text = readme.read_text(encoding="utf-8")
# The frontmatter ends at the first line after the opener that is exactly `---`.
head, body = re.match(r"(---\n.*?\n---[ \t]*\n)(.*)", text, re.S).groups()
# Find the section by its line-anchored heading, in the body only; it runs
# to the next `## ` heading or the end of the file.
section = re.compile(r"^## Decision required[^\n]*\n.*?(?=^## |\Z)", re.M | re.S)
body, found = section.subn(lambda _: new_section, body, count=1)
assert found == 1, "section not in the body"
readme.write_text(head + body, encoding="utf-8")
```

`goc validate` reports the damage as `BODY_REPEATS_FRONTMATTER`: outside
a code fence, the body holds a frontmatter key line (`title:`,
`human_gate:`, `definition_of_done: |`), a DoD item at the
frontmatter's two-space indent, or a repeat of its own H1. Repair a
flagged card from its history (`git log -p -- <card>/README.md`): drop
a spliced copy, or restore a body a rewrite dropped. Lines the card
shows on purpose belong in a code fence.

## Orphaned-dependency sub-check scripts

The validator catches asymmetric edges (`A.advances=[B]` but
`B.advanced_by` missing `A`). It does NOT catch edge ABSENCE — a
card with `advances: []` looks fine to the schema even when its
body declares a family roster, an epic membership, or a
predecessor in prose. This is the failure mode that left 122/126
open cards naked after the v1→v2 migration.

Four sub-checks:

```bash
# 1. Epics with no linked children
goc --status open --json | \
  python3 -c "
import json, sys
d = json.load(sys.stdin)
epics = [c for c in d if 'epic' in (c.get('tags') or [])]
for ep in epics:
    n = len(ep.get('advances') or []) + len(ep.get('advanced_by') or [])
    if n == 0:
        print(f'{ep[\"title\"]}: epic with zero linked children')
"

# 2. Meta-fix cards with zero edges (neither advances nor
#    advanced_by — family roster declared in body but not wired).
#    Count BOTH edge fields: a correctly-wired umbrella carries
#    advanced_by=[siblings] with advances=[], so testing advances
#    alone false-positives every wired family. `meta-fix` is a
#    `judgment` row, so a surfaced card is a prompt to read it, not
#    a verdict. Three dispositions, and only the first edits YAML:
#      (a) an umbrella whose family members are CARDS that were
#          never wired — wire them (goc advance X --by Y);
#      (b) an umbrella whose family members are CODE SITES, not
#          cards — nothing to wire; the roster lives in the body
#          and the card is correctly tagged. Leave it;
#      (c) a card that plainly is not about a family or its root
#          cause — report it for a human to retag deliberately.
#    Absence of a literal `meta-fix` is not evidence of (c): repos
#    name umbrellas by shape, so most umbrellas never contain the
#    string. Do not strip on this sub-check.
goc --tag meta-fix --status open --json | \
  python3 -c "
import json, sys
d = json.load(sys.stdin)
for c in d:
    n = len(c.get('advances') or []) + len(c.get('advanced_by') or [])
    if n == 0:
        print(f'{c[\"title\"]}: meta-fix with zero edges (family unwired or mistagged?)')
"

# 3. Open cards with legacy markers in body but empty schema arrays
grep -lE '^\*\*(Depends on|Next|Part of):\*\*' deck/*/README.md | \
  while read f; do
    title=$(basename "$(dirname "$f")")
    arrays=$(goc --json --status all 2>/dev/null | \
      python3 -c "
import json, sys
d = json.load(sys.stdin)
for c in d:
    if c['title'] == '$title':
        n = len(c.get('advances') or []) + len(c.get('advanced_by') or [])
        print(n)
        break
")
    if [ "$arrays" = "0" ]; then
      echo "$title: legacy depends-on/next/part-of marker but advances/advanced_by empty"
    fi
  done

# 4. Unactioned migration TODOs in log.md
grep -rE 'Migration v1.v2.*formerly `(parent|spawned_from):' deck/ --include='log.md' | \
  sed -E "s|deck/([^/]+)/log\.md:.*formerly \`(parent\|spawned_from): ([a-z0-9-]+)\`.*|\1 → \3|" | \
  sort -u
```

For each surfaced card: read the body and the migration log
note, judge the direction (epic-of → epic `advanced_by` child;
predecessor → child `advanced_by` predecessor; family member →
instance `advanced_by` meta-fix), and apply via `goc advance X
--by Y`. The advance command is symmetric-by-construction so the
validator stays happy.

## Stale-parks scan

A card at `human_gate: decision` or `session` is a claim about code,
held until a human reads it, and nothing re-evaluates the claim in the
meantime. Later work can fix the defect, or move the code it names,
while the card goes on asserting it. The human who finally reads it
then picks between options for a bug that may be gone, using cites
that no longer resolve.

**Why anchor as filed, and why first.** The citation repair below
anchors a cite at the commit that last WROTE its number. That is the
right rule for repairing a drifted number and the wrong one for this
question. A repair moves the number onto a line that exists, and from
then on the cite resolves cleanly while the code the card was filed
about is gone. Measured on this project's deck 2026-08-24: last-write
anchoring caught 0 of the 2 known stale parks, and anchoring at the
filing commit caught both. So this scan anchors every cite at the
card's filing commit, resolving its path in the filing commit's tree.
It runs before the repair in any pass that does both. A pass that
repairs first destroys the evidence this scan reads.

**A vanished anchor is a screen, not a verdict.** Re-measured on the
same deck 2026-10-22, 38 gated cards had an as-filed anchor gone from
HEAD. 37 of them still carried a live defect and 1 was actually fixed.
The anchors had moved through refactors, not fixes (one rework alone
moved 9), so retiring on an absent anchor would have destroyed 37 live
bug reports. That is why the reproducer runs before anything is
written.

Run from the repo root, with `goc` as your environment invokes it:

```bash
goc --status all --json > "${TMPDIR:-/tmp}/goc-cards.json"
python3 - "${TMPDIR:-/tmp}/goc-cards.json" <<'EOF'
import json, re, subprocess, sys
from pathlib import Path

cards = json.load(open(sys.argv[1], encoding="utf-8"))
DECK = ".game-of-cards/deck" if Path(".game-of-cards/deck").is_dir() else "deck"
CITE = re.compile(r"([A-Za-z0-9_./\-]+\.(?:py|md|ya?ml|json|ts|sh|toml|txt))[:#](\d+)")
RECHECK = re.compile(r"^##\s+.*\bStaleness re-check\b", re.M)
SHA = re.compile(r"[0-9a-f]{40}(?:[0-9a-f]{24})?")
# Mirror/vendored copies; when a cite's basename matches several files,
# prefer the copy outside these. Add your repo's own mirror trees.
MIRROR = (".claude/", ".codex/", "claude-plugin/", "codex-plugin/", "openclaw-plugin/")
MIN_ANCHOR = 12  # shorter lines match everywhere and prove nothing


def git(*args, stdin=None):
    return subprocess.run(["git", *args], capture_output=True, input=stdin).stdout


def blobs(specs):
    """Read many `<rev>:<path>` blobs with one `git cat-file --batch`."""
    specs = list(dict.fromkeys(specs))
    out = git("cat-file", "--batch", stdin="".join(s + "\n" for s in specs).encode())
    got, i = {}, 0
    for spec in specs:
        nl = out.find(b"\n", i)
        if nl < 0:
            break
        header = out[i:nl].decode("utf-8", "replace")
        if header.endswith(("missing", "ambiguous")):
            got[spec], i = None, nl + 1
            continue
        size = int(header.split()[-1])
        got[spec] = out[nl + 1 : nl + 1 + size].decode("utf-8", "replace")
        i = nl + 1 + size + 1
    return got


def suffix_index(rev, deck_dir):
    """Every path suffix -> the files of `rev` ending with it."""
    index = {}
    for path in git("ls-tree", "-r", "-z", "--name-only", rev).decode().split("\0"):
        if path and not path.startswith(deck_dir):
            parts = path.split("/")
            for k in range(len(parts)):
                index.setdefault("/".join(parts[k:]), []).append(path)
    return index


gated = [c for c in cards
         if c["status"] in ("open", "active") and c.get("human_gate") not in (None, "none")]
checked = rechecked = 0
candidates = []
for card in gated:
    folder = Path(DECK) / card["title"]
    log = folder / "log.md"
    if log.is_file() and RECHECK.search(log.read_text(encoding="utf-8")):
        rechecked += 1  # someone already re-read it; see the entry
        continue
    history, sha = [], None
    for tok in git("log", "--follow", "--name-only", "--format=%H", "--",
                   f"{folder}/README.md").decode().split():
        if SHA.fullmatch(tok):
            sha = tok
        elif sha:
            history.append((sha, tok))
    if not history:
        continue
    filing, filed_as = history[-1]  # oldest commit = the filing commit
    body = blobs([f"{filing}:{filed_as}"])[f"{filing}:{filed_as}"] or ""
    index = suffix_index(filing, filed_as.rsplit("/", 2)[0] + "/")
    cites = []
    for m in CITE.finditer(body):
        pool = index.get(m.group(1), [])
        pool = [p for p in pool if not p.startswith(MIRROR)] or pool
        if pool:
            cites.append((m.group(0), int(m.group(2)),
                          min(pool, key=lambda p: (p.count("/"), len(p)))))
    cites = list(dict.fromkeys(cites))
    sources = blobs(f"{filing}:{path}" for _, _, path in cites)
    gone = []
    for token, num, path in cites:
        lines = (sources.get(f"{filing}:{path}") or "").split("\n")
        if not 1 <= num <= len(lines) or len(lines[num - 1].strip()) < MIN_ANCHOR:
            continue
        anchor = lines[num - 1].strip()
        checked += 1
        now = Path(path)
        if not now.is_file() or anchor not in now.read_text(encoding="utf-8", errors="replace"):
            gone.append(f"{token} -> {path}  anchor gone: {anchor[:70]!r}")
    if gone:
        candidates.append(card["title"])
        repro = "yes" if (folder / "reproduce.py").is_file() else "none"
        print(f"{card['title']}  [{card['human_gate']}]  reproduce.py: {repro}")
        for line in gone:
            print(f"    {line}")

print(f"\ngated open/active cards: {len(gated)} ({rechecked} already re-checked, skipped)")
print(f"as-filed anchors checked: {checked}")
print(f"stale-park candidates: {len(candidates)}")
EOF
```

An empty candidate list reads the same whether nothing is stale or
nothing was scanned, so read the `anchors checked` count before
believing it. Zero checked anchors over a deck of cited gated cards
means the scan found nothing to scan: a wrong deck path, or cites in a
form the pattern misses.

**Per candidate — reproducer first.** Run its `reproduce.py` from the
repo root with a timeout, and read the output as well as the exit code.
A reproducer can exit zero while its defect still fires. A traceback,
an import error or a missing fixture is a CRASH, not a verdict: two
reproducers found by the 2026-10-22 pass no longer ran, one importing a
removed function, while their defect was still live. Then:

- **Still reproduces** — the defect is live, so its code exists
  somewhere. Re-anchor each cite whose code moved: read the card's
  prose for what the cite names, find that code in HEAD, and rewrite
  the number. A cite you cannot place stays as it is and is named in
  the entry. Leave pasted output and transcripts alone; the scope rule
  in § Citation anchor check applies here too.
- **No longer reproduces** — record the evidence and stop there. Do not
  lower the gate, do not rewrite the card's options, and do not try
  `goc status <card> superseded`. The engine refuses a gated card, and
  it should: an agent that cleared human gates to tidy the board would
  be worse than the rot. Name the card in the Step 4 report so the
  human can retire it with `goc decide`.
- **Crashed, or no `reproduce.py`** — record that the defect was not
  verified, and why. Reading the code may justify re-anchoring a cite
  whose new home is unambiguous, but it never justifies calling the
  defect fixed. Name the card in the Step 4 report for a human re-read.

Every candidate gets the entry, including the ones nobody could verify.
The heading is the marker this scan skips on, and `Skill(finish-card)`
writes the same heading when a closer's fix retires a gated card. A
card the pass could not verify therefore carries its note where the
human will read it, rather than reappearing in every pass's output.
The entry, appended to the card's `log.md`:

```markdown
## 2026-10-24T05:00:00Z — Staleness re-check

As-filed anchors gone from HEAD: `goc/install.py:920`
(`if write.path.name == "log.md":`), moved by `0be57d4d`.
Reproducer: `reproduce.py` → exit 1, "DEFECT PRESENT: ...".
Verdict: still live. Re-anchored `goc/install.py:920` → `:1034`.
Gate unchanged.
```

The verdict line is one of `still live`, `no longer reproduces — left
at its gate for a human to retire`, or `not verified (reproducer
crashed: <error> | no reproducer) — needs a human re-read`.
`git log -S'<anchor text>' --format='%h %s' -- <path>` names the commit
that moved the anchor.

Commit this category's edits before the citation repair starts. The
repair's history walk reads `git log`, so a re-anchored number still in
the working tree would be anchored on the commit before it.

**What the scan does not see.** Once a card carries the entry, this
scan skips it. If the code moves again later, the re-anchored cites
are caught by the citation repair instead: it anchors them at the
re-check commit, the last commit to write them, and reports any whose
text is gone under `anchor text absent`. No anchor scan sees a card that
is stale by CONTENT while every cite still resolves, or a premise that
was already false the day the card was filed. A cite whose path matches
no file of the filing commit is skipped, not reported.

## Gated refutations

Two categories end at a `disproved` flip: § Stale unverified parks, for
a park its falsifying recipe refutes or three rounds failed to
reproduce, and § Stale-open cards, for a card whose evidence has
rotted away. The flip is for `human_gate: none` cards only. On a gated
card `goc status <title> disproved` exits 2, writes nothing, and names
`goc decide` as the way through. That verb is the human's: an agent
that recorded its own decision to clear the gate would be lowering a
human gate to tidy the board, which § Stale-parks scan rules out for
`superseded` on the same grounds. Gated is the usual case, not the
edge: `goc new` files at `decision` unless the filer passes `--gate`,
so on a deck that keeps the default, most parks and most long-quiet
open cards carry a gate.

A gated card whose evidence would justify the flip gets the
disposition § Stale-parks scan gives a park that no longer reproduces:

1. **Record.** Append a `## <ts> — Staleness re-check` entry to its
   `log.md`: what you ran or read, what it returned, and the verdict —
   `refuted`, `three rounds without reproduction` or `evidence
   rotted`, each followed by `— left at its gate for a human to
   retire`. The heading is the marker § Stale-parks scan skips on.
2. **Correct the dashboard.** Rewrite in place every claim the
   evidence falsifies, the `summary:` first, and say there that the
   card is refuted and waits for a human to retire it. `goc triage`
   previews a card's `## Decision required` section instead of its
   summary when it has one, so open that section with the same line;
   leave its options as filed.
3. **Leave the gate and the tags.** Dropping `unverified` reads as
   promotion, the opposite verdict.
4. **Report.** Name the card in the Step 4 output for a human to
   retire: `goc decide` to record the call, then `goc status <title>
   disproved`.

A later pass that finds a `left at its gate` verdict on a card still
open does not re-run the evidence. The corrected summary and the line
opening `## Decision required` are the standing notice, wherever the
human reads the deck.

## Citation anchor check

**Why the bounds test does not work.** `line ≤ EOF` asks whether a
number is inside a file; citation rot asks whether the number still
names the code the card meant. The two coincide only when a file
SHRINKS past the cite, and source files grow. Measured on this
project's own deck: replaying every cite its open cards carried at
filing time, 482 of 528 had drifted onto unrelated code and the bounds
test flagged 0 of them. Its silence was indistinguishable from a clean
deck for the life of the deck, which is why the rule below anchors on
content rather than on range.

**Scope: what the cite claims, not where it sits.** A cite asserts either
where code lives NOW or what a command printed THEN, and only the first
is repairable. The second — pasted `grep -n` output in
`path:line:content` form, a `reproduce.py` transcript, a quoted error
message — is dated evidence, and rewriting its number fabricates a
result the command never produced, which costs the card the thing it
was filed to carry. Fenced code blocks hold both shapes, so "is it
inside a fence?" is the wrong question. The repairable fenced form is a
COMMENT LABEL — a `#` or `//` marker before the cite on its line, as in
`# goc/engine.py:N` above a quoted snippet or `... # engine.py:N`
beside one — and it is as much an assertion about HEAD as any prose
cite, so it is repaired by the same recipe. Apply the marker test,
repair the labels, and leave the records; report the records' count
under a heading of their own, apart from the declines in the table
below, because a decline is a repair the pass COULD not make while an
out-of-scope cite is one it MUST not. Undecidable → treat it as a
record: a stale label costs a reader one lookup, a rewritten transcript
costs the card its evidence.

Measured on this deck's open cards at the 2026-08-31 pass: 49 fenced
cites were comment labels and 17 were pasted output, spread over 31
cards. That pass read the silence the other way — every fenced cite is
evidence, skip it — and left 28 defunct labels unrepaired, all 28 of
which were labels for which it had already computed a valid unique
relocation. The opposite invention is equally reachable and worse: a
pass reading the silence as "relocate everything" rewrites the 17
records and leaves no trace that it did. Both readings are wrong on one
of the two shapes, which is why the split is stated here rather than
re-derived per pass.

**A record quoted in prose is still a record — and only a fence says so.**
The marker test reads fenced lines only. Outside a fence nothing marks a
cite as output, so a record quoted in prose — a traceback frame, an
error location, a line a command printed, written as a bullet or a
sentence — reads exactly like a cite about HEAD: its anchor is a real
line, its match is unique, every guard in the recipe passes, and the
pass moves it. "Undecidable → record" protects only a line a pass
notices is undecidable, and a quoted result line does not look
undecidable. Recognition by reading therefore has to happen on every
pass, and on this deck it did not. One card quoted a dry-run traceback's
frame chain, `engine.py:N → M`, in a prose bullet; every pass after this
scope rule shipped renumbered its first frame, four in a row, until the
2026-11-16 pass restored it by hand, and the 2026-11-23 pass's classifier
proposed the move again in both its rounds, held only by a manual read.
The second frame carried no path, so no pass touched it: from the first
rewrite on, the card quoted a chain no run of the command could print.
So a record quoted in prose is still a record, and the pass that
recognises one moves it into a fence with its numbers unchanged — as
filed, restoring from the card's own history any number an earlier pass
rewrote — so the next pass's marker test protects it without a re-read.
Recognition then happens once per record instead of once per pass.
Report the records fenced this way with the records' count. Leave an
undecidable prose cite in place: fencing it would put a cite that may be
a label out of every later pass's reach, where it rots unseen. A keyword
test for prose — `traceback`, `→`, "printed" — was rejected: it catches
the one known line, nothing shows it catches the next, and it keeps the
classification a per-pass judgment. New records should not need the
move at all: `Skill(create-card)` Step 5 puts quoted output in a fenced
block when the card is written.

**Resolving the cite.** Cards write paths as they read in prose, so
accept the bare basename (`engine.py:N` for `goc/engine.py:N`) and
prefer a match outside vendored/mirror trees when several exist.

**A range is one cite, not two.** `file.py:120-140` asserts a BLOCK, and
the endpoints are only how the block is addressed — so a repair that
leaves them no longer bounding a block has destroyed the cite rather
than moved it, and is strictly worse than the drifted cite it replaced.
A drifted `file.py:120` still points somewhere a reader can orient from.
Map each endpoint by the recipe below, then check the PAIR before
writing it: emit the rewrite only when it is ordered (`start <= end`)
and the new span still fits a block. An unordered pair, or a span no
block could have (this deck's guard refuses more than 500 lines), is a
DECLINE — reported like every other decline, never written.

Endpoints usually move together, because code inserted above a block
shifts both of its edges by the same amount, and that is exactly what
makes the failure silent when it stops. A pass that relocates one
endpoint and leaves the other — its anchor text happened to still sit
at its own line, so the endpoint read as `current` — emits a pair whose
two numbers each anchor cleanly in isolation. The NEXT pass therefore
verdicts the wreck `current` too, and no decline is ever reported for
it. Measured on this deck: three anchored passes left twelve such cites
across eight open cards, seven of them `human_gate: decision`, none of
them reported by any pass.

**Do not re-map a range that ARRIVES incoherent.** `start > end`, or a
span no block could have, is damage an earlier pass wrote, not drift.
Its endpoints anchor to whatever they were last mistakenly moved onto,
so running the recipe over them relocates that unrelated text and
launders one corrupt cite into a differently corrupt one — the pass
reports a repair and the cite still names nothing. Report it under the
same decline reason and leave the numbers alone; only the card's own
prose says which block it meant.

**Getting the anchor.** A cite means what it meant when its number was
last AUTHORED, so the anchor commit is the one that wrote the number —
the filing commit for a cite no pass has touched, the repair commit for
one an earlier pass rewrote. Find it by walking the card's own history:
list `git log --follow --format=%H -- <deck>/<card>/README.md` oldest to
newest (check the legacy `deck/` path too), read the README at each
commit, and take the newest commit at which the cite token turns from
absent to present — or, with the token on both sides, hands it to this
cite (the slot comparison below). Presence is SET MEMBERSHIP, not a
substring search: extract that version's cite tokens with the same
pattern the pass uses to find cites in the card, and ask whether this
token is one of them. Read the cited file at that commit —
`git show <commit>:<path>` — and take the cited line's text. That text
is what the card meant; the number is only its address at the time.

**Why the presence test has to be token-exact.** A plain text search
reads `path:N` as present inside `path:N-M`, so a single-line cite that
shares its number with a range the same card carries never turns from
absent to present at the commit that actually wrote it — it reads as
present from whenever the range arrived, and inherits the range's older
anchor. Calling the token "exact" is not enough and is why this held for
a month: the word modified the token, while the test around it was still
`in`. Measured on this deck 2026-09-14, two cites anchored this way,
both onto text one line above the function their card names, and both
were proposed for a rewrite onto that wrong line.

**One token at two occurrences — DECLINE.** The walk identifies a cite
by its TOKEN, and a token is not unique inside a card. Where the same
in-scope token sits at two or more occurrences, those occurrences share
one history and no walk can anchor them apart, even in principle:
token-exactness does not help, because the token genuinely WAS present
at the earlier commit, at the other occurrence. So count the occurrences
before walking, and decline the token outright when there is more than
one — a residue row, never a rewrite. The passes manufacture this shape
themselves: neighbouring cites drift by the same amount, so a pass
repairs them together and lands one on a number another already held.
Measured on this deck 2026-09-14: 63 open cards hold an in-scope token
at two or more occurrences, benign only while both occurrences still
mean the same line.

**A cite that already resolves at HEAD is not a repair candidate.**
Cheap, and worth running first: if HEAD holds at the cited line the
symbol the card's own prose names, the number is correct and no anchor
can say otherwise. That would have stopped all three false repairs this
rule was written for. It is belt-and-braces rather than the fix — it
silences the symptom for cites that happen to be right and does nothing
for one that is genuinely defunct and anchored on a neighbour's history.

**A commit can hand the token from one cite to another.** The turn finds
the commit that wrote a number only while one cite at a time holds the
token. A renumbering pass breaks that whenever two cites of one card sit
exactly one shift apart: one commit moves cite B off `N` and cite A onto
it, so the token is present on both sides of the commit that wrote A's
number, never turns there, and the walk takes B's older turn. B's line
at that commit is substantial and unique in HEAD, so the recipe proposes
moving A onto B's code — a number the card already holds for B — past
every per-cite guard: the token occurs once, the anchor is not trivial,
the match is unique. So where the token is on BOTH sides of a commit,
compare its SLOT before and after: its line with cite numbers masked
(`path:#`), plus its place among that line's cites. The same slot on
both sides is one cite keeping its number. A different slot is a
hand-off, and that commit wrote this cite's number, when the slot
holding it held another number before, or the slot that held it holds
another number after: anchor there, as at a turn. The place belongs to
the slot because two cites sharing a line hand off too, and their line
with its numbers masked reads the same before and after.

A slot that changed beyond its numbers on both sides — the old one gone
after the commit, the new one absent before it — is a reworded line, and
the token was kept: keep walking. Taking that commit would anchor on the
reword's tree, where a number that had already rotted reads `current`.
Declining it would be honest and, where it was measured, wrong: replayed
over this deck's open and active cards on 2026-11-20, one of 568
single-occurrence cites crossed such a commit, and it was a prose edit
that kept its number.

Measured on this deck 2026-11-16: a pass committed 171 repairs, one
uniform shift in one file, and its closing re-run proposed two more, both
this shape and both false. The 2026-11-20 replay found those two and no
other cite whose anchor a hand-off moves, and 65 of the 754 cites on
those cards share their line with a cite of the same file. By then the
file had grown again, so neither cite resolved at HEAD: the bare token
walk would have proposed both moves in the next pass's FIRST round,
where nothing sets them apart from a real repair and the
already-resolves-at-HEAD check above no longer reaches them.

**Why not the creating commit.** It is the same commit for a cite no
pass has ever rewritten, so the walk subsumes that older rule rather
than replacing it — but a repair pass rewrites the number, which is its
whole job, and from then on the creating commit resolves whatever
unrelated code sat at that offset when the card was filed. The recipe
below then finds that text elsewhere in HEAD and moves the cite onto
it, passing the uniqueness guard because the wrong anchor is genuinely
unique. Measured on this project's deck one week after its first repair
pass: of 850 open-card cites, the creating-commit anchor would have
moved 165 that were correct. Repair passes recur, so second passes are
the normal case; an anchor that is right only on a virgin deck is right
only once.

**A neighbouring commit can own the number.** The walk finds the commit
that WROTE a number, and every rule here reads that commit's tree as the
one the number was COUNTED on. On a branch several agents commit to in
parallel, the two part in both directions: an author counts against a
working tree holding a parallel change to the cited file and commits the
card before that change lands (a later tree), or counts first and
commits the card on top of a parallel change that landed in between (an
earlier tree). The anchor commit then holds different code at the cited
number than the author read. The recipe finds that line uniquely in HEAD
and moves a correct cite past every guard it has — the anchor is
substantial, the match unique, and the closing re-run sees a first-round
proposal — and once the move is applied, the pass's own commit becomes
the cite's anchor, so every later pass tracks the wrong line faithfully.
The "already resolves at HEAD" check above holds such a cite only while
HEAD still has the named symbol at the cited number: a later-tree cite
until a later change moves the line at its number, never an earlier-tree
one.

So when Deciding (below) finds a cite defunct, before relocating it,
list `git log --format='%H %ct' -- <path>` and keep the commits to the
cited file, other than the anchor commit, whose committer time is within
ten minutes of the anchor's, on either side. For each, ask whether it
changed the line at the cited number — whether `<commit>^:<path>` and
`<commit>:<path>` hold different text there. None did → the anchor
stands. One did → the cite has two readings: the anchor commit's line,
and the line at that number in the tree on the commit's other side —
`<commit>:<path>` for a commit after the anchor, `<commit>^:<path>` for
one before it. Each further such commit adds a reading. Read the
sentence the cite sits in, with the cites beside it, and ask which
reading's line the prose names:

- **Exactly one** → that line is the anchor: decide and relocate with
  it as below. Where it is the neighbour's line and HEAD still holds it
  at the cited number, the cite is right as it stands — the author
  counted against the neighbour's tree — so leave the number alone.
- **Both, or neither** → DECLINE as `anchor tree ambiguous`, reported
  like every other decline. Never take the reading that relocates more
  cleanly: both relocate uniquely, which is the defect.

The prose read comes first, and HEAD holding the neighbour's line is no
verdict without it. Where the author counted on the anchor tree, the
neighbour's change rotted the cite, and HEAD holds the neighbour's line
at that number until a later change moves it; read alone, that would
certify the rot as `current`, in silence.

Measured on this deck 2026-11-09: two cards, five cites. One card's
numbers fit a commit to the cited file that landed 400 s after the card;
the other's fit the tree before one that landed 37 s ahead of it.
Replayed on the tree each author counted on, where every cite is
correct by construction, the recipe moves all five — onto a guard and a
comment inside the handlers the prose named, and onto `print` calls six
lines above the code it named — and every anchored pass since
2026-08-10 had tracked those three `print` lines. Ten minutes covers
both. A window flags candidates, not misreads: over that pass's
repaired and declined cites it flagged 23, among them the 2 misreads
and 9 repairs that were counted on the anchor tree and correct, and
only the prose tells those apart. The cost is reading about two dozen
sentences a pass, in a recipe executed by an agent that reads cards
anyway.

Two shapes stay out of reach. A misread an earlier pass already applied
has that pass's commit as its anchor, counted correctly on its own tree:
anchor and HEAD agree on the wrong line, and only a re-read of the prose
finds it. And an earlier-tree cite reads `current` until a later change
moves the line at its number, because the anchor's line is what HEAD
holds there; the rule catches it on the first pass after that.

**Deciding.** Test the anchor line BEFORE comparing it. A blank, a bare
brace, or anything under roughly 12 characters matches everywhere, so
re-finding it at the cited offset is no more evidence that the cite is
current than it is evidence of where the cite should move: the verdict
is a DECLINE, reported, never `current`. Only a non-trivial anchor is
compared — anchor text ≠ the text at that line in HEAD → defunct. Then
look for the anchor text in HEAD and rewrite the number only when the
match is UNIQUE — one copy in HEAD, and one at the anchor commit — or
when exactly one of the HEAD copies sits in the definition the anchor
line sat in (below); the line is already known substantial, because the
refusal above ran first. That guard is what makes the repair safe to
apply unattended — on the pass that produced this rule it repaired 388
cites across 113 cards and declined 279 rather than guess.

**One predicate, both directions.** The non-triviality test shipped on
the relocate step alone, and the asymmetry is the whole defect: a line
too weak to move a cite by one line was strong enough to certify it for
another pass. Nothing surfaced that, because a `current` verdict is
silence — no decline line, no residue row — and a blank anchor cannot
decay, so it freezes an author's original typo into a permanent
`current`. Measured on this deck 2026-09-14: 46 of 413 `current`
verdicts (11%), over 28 open cards, rested on such a line. One had
passed three consecutive anchored passes while missing the function its
card named by 910 lines, having never named it correctly at all.

**A definition is identified by its name, not by its parameter list.**
Exact full-line equality makes the anchor LINE the unit of identity. That
is right for a statement inside a body, where the line is all the card
ever meant, and wrong for a `def` or `class` line, where the card means
the DEFINITION and the line is only how it announced itself on the day
the cite was written. Append a keyword-only parameter, widen a return
annotation, reflow the argument list across two lines — the function is
still there, still uniquely named, still one grep away, and the exact
test reports `anchor text absent` and declines. It declines again on the
next pass, and on every pass after, because nothing about the situation
changes. So when the anchor is a definition line and its exact text is
absent from HEAD, retry on a unique `def <name>(` / `class <name>(`
match. Only the identity claim moves, from "this line" to "this
definition"; the refusal to guess does not, and two constraints hold it
there:

- **Two or more definitions of that name is an ambiguous match —
  DECLINE.** An overload in a mirror tree, a method and a module-level
  function sharing a name: the card's prose disambiguates, the matcher
  cannot. Nearest-match is no more available to this rule than to the
  exact one.
- **The pair check still decides.** The name rule feeds the endpoint
  mapper and nothing else. A range whose start relocates by name while
  its end sits unmoved is the same wreck the pair guard above refuses,
  and it is refused there.

Measured on this deck 2026-09-14: 12 declines over 9 open cards were
def/class anchors a unique-name match locates, and ONE refactor produced
most of them — five install-time writers gained `*, probe: bool = False`
in a single commit, so every card citing any of them lost its anchor at
once. Signature drift arrives in families, so this class does not
trickle in, it lands in batches, which is what makes a per-pass judgement
call the wrong place for it.

**A repeated statement is identified by the definition it sits in.** The
exact rule declines any anchor text HEAD holds more than once, and a
statement that repeats in a file usually repeats in different functions:
a guard two sibling predicates share, the `now = _utc_now_iso()` stamp in
every verb that writes a timestamp, the round trip that writes a card
back in each command that rewrites one. The anchor tree says which
definition the cited copy sat in, and HEAD says which definition each
copy sits in now. Both are names read off the code, the kind of identity
the name rule above already trusts, not a guess. So a statement is its
text plus the definition it sits in. When a `.py` file holds the anchor
text two or more times in HEAD or at the anchor commit (below), read the
enclosing `def`/`class` chain of the anchor line at the anchor commit and
of each hit in HEAD, as dotted names outermost first
(`_merge_claude_settings._ensure_backup`), and keep the hits whose chain
equals the anchor's. Exactly one left → relocate there. Everything else
is still an ambiguous match, and DECLINES:

- **No enclosing definition.** A line at module level has no name to be
  told apart by.
- **None left.** No copy sits in the anchor's definition: it was renamed,
  the statement moved out of it, or its own copy was rewritten and the
  copy left is a sibling's (below). Each is a reader's call.
- **Several left.** Copies inside one definition — the `return False`
  after each guard of one predicate — are as alike to this rule as to the
  exact one.

Read the chain with `ast`: the `def`/`class` nodes whose span holds the
line (`lineno < N <= end_lineno`), in `lineno` order, so a `def` line
belongs to its parent the way a statement does. A file that does not
parse on either side names no chain, and the cite declines. Over the
2026-12-14 declines below, an indentation scan that takes only
`def`/`class` lines named the same chain as `ast` for every Python
anchor, while one that reads any less-indented line as a block opener
lost 8 placements to multi-line strings at column 0.

The rule chooses among exact matches and relaxes nothing else. A hit is
still a whole-line match, a range still goes through step 1's pair check,
and a definition name the name rule finds twice still declines: telling
same-named definitions apart by their parents would stack a second
relaxation on the first, and nothing has measured it.

Measured on this deck 2026-12-14, after that day's pass committed its 78
repairs: 71 ambiguous-match declines in 50 cards (44 ranges, 27 single
lines), every card decision-gated, a median 144 days after the number
was written. The enclosing definition places 49 of them in 35 cards.
Of those, 48 land in the function the card's prose names; the 49th
follows a number miscounted at filing, which no anchor rule catches,
because every one follows the number rather than the prose. 19 stay
ambiguous (copies inside one definition, or at module level), and 3 are
not Python.

**Copies count at the anchor commit too.** The tie-break runs when the
anchor text has two or more copies in HEAD or at the anchor commit, not
only when HEAD holds two. A line the anchor tree held twice never had an
identity apart from its definition: on the day the number was written,
its text could not say which copy the card meant, and a lone copy left in
HEAD says no more. Counted in HEAD alone, the rule never sees the shape
where the cited definition rewrites its own copy while a sibling's
survives. HEAD then holds one copy, the match reads as unique, and the
cite moves into the sibling past every guard — the anchor is
substantial, the match unique, and the closing re-run sees a first-round
proposal like any other. Once the move is applied, the pass's own commit
is the cite's anchor, anchor and HEAD agree on the sibling, and no later
pass can tell. Counted in both trees, the lone copy is a hit like any
other: it relocates only when its chain is the anchor line's, so a copy
in another definition leaves none and DECLINES. Where no chain can be
read — a module-level line, a non-Python file — nothing tells the copies
apart, so a line the anchor tree held twice declines whatever HEAD holds.

A line unique at the anchor commit stays out of the rule and relocates on
a unique HEAD match with its chain unread. There the surviving copy is
usually the cited statement wherever it now sits, so a renamed function
or a statement extracted into a helper still carries its cite. Refusing
every unique match whose chain differs from the anchor line's would
decline those too; the anchor tree is what tells the two shapes apart.
The trigger's cost is the cases it cannot settle: a definition renamed
while its sibling's copy went away leaves no copy in the anchor's chain,
and a line held twice where no chain can be read has none to compare, so
both decline where they used to relocate, and a reader places them from
the card's prose. The name rule still counts in HEAD alone: a definition
whose exact text is gone relocates on a unique `def <name>(` even where
the anchor tree held two definitions of that name, so the same shape
would move a definition cite onto its namesake. Nothing has measured it:
on 2026-12-14 the name rule reached one cite on this deck, and its
anchor tree held the name once.

The live instance, 2026-12-14: a card cites a sister call site, the
`if pattern.search(text):` guard of `_write_skills_source`, written when
`_append_marker_block` held the same guard. `_write_skills_source` later
rewrote its copy, so HEAD holds the guard once, inside
`_append_marker_block` — the call site the card contrasts the sister
with. Counted in HEAD alone, the recipe mapped the range's start there,
and only its other endpoint, whose text is gone, held the range back.
Replayed that day over the open and active cards with a simplified walk
(token-exact, no hand-off or neighbour window), 159 defunct endpoints had
a unique match in HEAD, and the anchor tree held the line twice or more
for one of them, this one. The trigger turns no other relocation on this
deck into a decline.

**Two cheaper tie-breaks were rejected.** The copy NEAREST the old
number: in a file that grew, the old number is a stale coordinate, and
the nearest copy is whichever one now sits closest to it, usually the
topmost — right on the live instance below by order alone, and wrong as
soon as a sibling lands above the cited definition. A LINE DIFF from the
anchor tree (`git diff --histogram`): it aligns text, not
definitions, so a sibling added later with the same tail draws the cited
line into itself. The diff agreed with the enclosing rule on 48 of the 49
placements, and the one disagreement is a live instance it gets wrong. A
card cites the `if waiting_impedes(card):` guard of `card_is_ready` at a
number written on 2026-05-27, now 1,660 lines above it. HEAD holds the
guard in `card_is_ready` and in `card_is_workable_for_scheduler`, a
sibling added later that repeats its tail, and the diff maps the cite
into the sibling. Neither tie-break is an identity claim, and both always
return an answer, so neither can say when it is wrong.

The relaxation stops at the enclosing definition. Whitespace
normalization and similarity ratios would have reached 16 further cites
in the 2026-09-14 round and rest on a tuned threshold rather than on an
identity claim; a wrong relocation is worse than a decline, and a
threshold cannot say which it produced. Non-Python definition forms —
TypeScript `function` and `const … =>`, shell functions — stay out of
both rules until a measurement asks for them.

**The residue is output, not silence.** The declines split seven ways
and each is reported for a human read:

| Decline | What it usually means |
|---|---|
| ambiguous occurrence (>1 in the card) | the same cite token sits at two or more in-scope occurrences of one card, so the history walk cannot tell which occurrence it is anchoring; only the card's prose says what each one meant |
| trivial anchor, verdict undecidable | the anchor line is a blank, a bare brace, or under ~12 characters, so matching it at the cited offset is no evidence the cite is current and finding it elsewhere is no evidence of where it went; a reader must re-derive the address from the card's prose |
| anchor tree ambiguous | a commit to the cited file within ten minutes of the anchor commit changed the line at the cited number, so the author may have counted on that commit's side of it, and the card's prose names both readings' lines or neither; a reader must say from the card which line it meant, since each reading relocates uniquely and only one is right |
| ambiguous match (>1 copy in HEAD or at the anchor commit) | the anchor text sits two or more times in HEAD, or sat two or more times at the anchor commit, and its definition does not single out one copy — an anchor at module level or in a non-Python file, no copy left inside the anchor's definition (a lone HEAD copy in a sibling definition among them), or several inside one definition — or a definition name HEAD holds more than once: an overload in a mirror tree, a method beside a module-level function; the card's surrounding text disambiguates, the matcher cannot |
| anchor text absent | neither the anchor text nor — for a definition line — a unique `def`/`class` of that name is anywhere in HEAD; the code may have been refactored away, but it may equally have been renamed or split, so re-read the card before reading the decline as evidence the defect is gone, and close it per the core skill only if a refactor did fix it |
| incoherent range pair | the two endpoints no longer bound a block — one half-moved by this pass, or a range that arrived already broken; a reader must re-derive the block from the card's prose |
| retired occurrence (re-run before the commit) | a second-round proposal on a cite this pass itself wrote, made while the rewrite was still uncommitted: the walk cannot see the rewrite, so it anchored on the last commit that carried the number — a different cite's, which an earlier pass moved off it, or which this pass moves off it in the same rewrite (a hand-off, which step 2's slot comparison follows once the rewrite is committed). The cite is not defunct and the proposal is not a repair; apply nothing that round proposed, commit, and re-run. A committed re-run that still proposes one is a recipe defect to file, not this row |

A pass that printed only the cites it could auto-repair would report a
shrinking problem while the unmappable majority rotted unseen — the
same fail-open shape as the bounds test it replaced. Expect the first
pass after a widened decline to report MORE residue than the one before
it, and read that as accounting caught up rather than as a regression:
moving the trivial-anchor test ahead of the comparison reclassified 46
cites on this deck from a silent `current` into the table above, none of
which the pass before it had been entitled to certify.

**Close the step by committing, then re-running it.** Commit the
rewrites, then run the decision phase again over the cards just written
and assert it proposes ZERO further repairs. A correctly repaired deck
is a fixed point, so any second-round proposal is the pass repairing
its own output — and the per-cite rules cannot catch that, because each
such proposal is individually well-formed: a real anchor, a unique
match, a confident rewrite onto the wrong line. The colliding-anchor
class above was found by exactly this re-run and by nothing else; a
pass that had followed the recipe as written would have reported three
successful repairs and left no trace of the three correct cites it
moved. Treat a non-empty second round as a defect in the recipe to be
filed, not as more work to apply.

**The commit comes first because the walk reads history.** Its input is
`git log`, so a rewrite still uncommitted in the working tree is
invisible to it. For a cite the pass has just written, the newest
absent-to-present turn is then one from BEFORE this pass — on a
renumbering pass, routinely a RETIRED occurrence: the number the card
carried for a different cite until an earlier pass moved that cite
elsewhere. The walk anchors the fresh cite on the retired occurrence's
text, finds that text uniquely in HEAD, and proposes moving a correct
cite onto it. Neither occurrence guard above sees it — presence is set
membership already, and the token occurs once in the card — because
the colliding occurrence is in the card's PAST, where no count of
current occurrences reaches. Measured on this deck 2026-09-21: one pass
re-ran over its identical 269 repairs twice, and proposed 3 further
repairs before its commit, all three false, and 0 after it. So the
re-run reads only committed history: a local commit is what it waits
for, and pushing can wait for the verdict. The commit is necessary, not
sufficient — the pass's own commit can hand a number between two of its
cites, and only step 2's slot comparison follows the number there; on
2026-11-16 a committed re-run still proposed two false moves of that
shape. A pass that cannot commit yet — another agent holds the shared
index — commits the rewrites in a throwaway worktree and re-runs there,
or holds the step open until its own commit lands. It never re-runs over
the working tree, and it applies nothing such a run proposes (the
retired-occurrence row above). Reading the working-tree README as the
walk's newest version would spare the commit, but it would anchor cites
on edits nobody has committed and redefine the walk every other rule
here is built on, where the ordering costs one sentence.

## Tag sweeps

A predicate that *under*-fires is dangerous in a way an over-firing
one is not, because the curated grouping it removes is unrecoverable
and unflagged. Three rules keep the sweep safe.

**The action on a non-firing row is `report`, never `strip`.** Print
the card, the row, and what could not be confirmed; leave the
frontmatter alone. This is the rule that bounds the other two: get
them wrong and a pass emits a wrong line of output instead of deleting
curated data. Strip a tag only as a deliberate per-card judgment,
recorded as such — never as the mechanical consequence of a predicate
that did not fire.

**Score each tag against its own row, never against a house rule.**
The title / H1 / first ~2500 chars of body in `Skill(card-schema)`'s
tag criteria is the *default* surface; individual rows widen or
replace it, so applying the default window to a row that widened it
scores correct cards as mistagged.

**A `judgment` row is not evaluable, and non-firing is not failure.**
The `check` column splits the table. `state` rows (`bug`, `epic`,
`unverified`) are satisfied out of frontmatter, edges, and files, so
they can be scored outright. `judgment` rows (`story`,
`documentation`, `test`, `api-contract`, `infra`, `meta-fix`) turn on
what the card means; the patterns printed in those rows are
recognition aids, and there is nothing to grep that decides
membership. Leave a judgment row unless the card plainly *contradicts*
it — a `story`-tagged card that is transparently a defect finding,
say, or one carrying `bug` as well (those two rows are disjoint, so
that pair is always a real finding).

`meta-fix` is the cautionary example rather than the evaluable one.
Twice it was written as a literal-plus-edge test and twice a sweep
measured most of the tagged population as mistagged; the cards it
failed were the umbrellas the tag exists to group, because an umbrella
acquires a literal or a wired roster incidentally and often late. See
`Skill(card-schema)`'s `reference.md` § "Why rows split into `state`
and `judgment`" for the three measurements.

## Quality-pass `--llm` flag

The optional `--llm` flag on `goc quality-pass` is a hook for a
Sonnet-batched pass that extends the audit to summary quality +
per-DoD-item issues. Currently a stub. The regex-only mode is
sufficient as the always-on baseline; the batched LLM pass is a
nice-to-have, not load-bearing.

## Example Step 4 output

```
heuristic-driven-eta: tags=[unverified] gate=none created 2026-01-15 (107d) → Skill(advance-card) → disproved (3 rounds without reproduction)
flaky-retry-window: tags=[unverified] gate=decision created 2026-01-02 (120d), recipe refutes it → Staleness re-check entry, summary corrected, gate and tags kept → for a human to retire
auth-cookie-expires-too-soon: body cites auth/cookie.ts:84 (file ends at L72) → updated citation to auth/cookie.ts:67
schultz-eligibility-trace-doc-drift: missing summary → wrote ≤3-sentence summary into frontmatter
operating-amplitude-followup-12: tag=plasticity but no plasticity-class predicate fires → reported (tag kept; disposition is a reader's call)
research-front-emerging-clusters: 6 cards coalescing around <topic>, no canonical tag → Skill(create-card) <new-tag-pr-card>
```

## Step 4.5 scope notes

The park-or-disprove rule applies to **structural** candidates only —
the kind project-local pattern-discovery passes produce. Hygiene
findings (stale parks, defunct cites, missing summaries,
orphaned-edge sub-checks) keep their mechanical-apply path — they're
applied directly in Step 2 and need no Step 4.5 audit. A
predicate-failing tag is the exception in the other direction: it is
reported in Step 2 output and edits nothing, so it needs no
disposition either.

The rule applies even when the round produces confirmed hygiene
edits. The "zero applied → ≥1 disposition" rule is the
_minimum_; this is the _maximum-amnesia bound_.

The only escape valve: a candidate that's clearly noise (the
file:line doesn't exist; the predicate that surfaced it has since
fired correctly elsewhere) AND has no underlying substance can be
silently dropped.
