
## 2026-07-26T08:25:00Z — Seventh instance connected (audit-deck round)

An audit pass on the same day this card was filed surfaced instance seven and
connected it here rather than filing a duplicate root:
[ci-workflow-header-miscounts-skill-templates-and-cites-a-nonexistent-card](../ci-workflow-header-miscounts-skill-templates-and-cites-a-nonexistent-card/)
(open, `contribution: low`, `human_gate: session`). Two of the shapes this card
enumerates, in one eleven-line comment block: a bare count in prose ("All 11
skill templates" — `ls -1d goc/templates/skills/*/ | wc -l` returns 18) and a
forward-looking promise naming `goc-install-command-scaffolds-repo`, a card title
that has never existed.

Body amended in place (dashboard rule): instance table extended, count corrected
six → seven, and a paragraph added on what the new instance changes.

**The substantive addition is a surface-coverage gap, not just a tally.** Option A
enumerates the doc surfaces to sweep — `AGENTS.md`, `goc.md`, `README.md`,
`ABOUT.md`, `CONTRIBUTING.md`, `DECK_LOCATION.md`, `PERSONAS.md`, `site/`, the
plugin READMEs, the skill bodies. Instance seven lives in a
`.github/workflows/*.yml` header comment, which is on none of them. Whichever
option is adopted, the surface definition needs to cover tree-restating prose
wherever it lives — workflow headers, module docstrings, config comments — not
only the `.md` set. No decision is recorded here; that remains the human's pick.

## 2026-07-26T08:22:29Z — Eighth instance connected (pull-card round)

A pull-card session closed
[openclaw-verb-mirror-comment-names-click-in-an-argparse-cli](../openclaw-verb-mirror-comment-names-click-in-an-argparse-cli/)
and connected it here rather than filing a duplicate root. Same cycle as the
other seven: a claim that restated tree state, unguarded, caught only after it
had rotted, fixed with a bespoke guard class
(`CliFrameworkPointerAccuracyTest`) in `tests/test_guidance_accuracy.py`.

Body amended in place (dashboard rule): instance table extended, counts moved
seven → eight instances and six → seven guard classes, and a paragraph added on
what the new instance changes.

**The substantive addition is that per-surface guarding is the wrong unit.** The
eighth instance's stale claim was not a new falsehood — it was *the same
falsehood the second instance already guarded*: that goc's CLI is built with
click. `AgentsArchitectureAccuracyTest` pinned that in `AGENTS.md` and
`goc/cli.py` on 2026-05-27; the identical assertion sat unguarded in
`openclaw-plugin/index.ts` for two more months, and the guard written today
(like every predecessor) again covers exactly one file. This sharpens Option B:
its cheap first cut may be "every fact a guard already pins, pin everywhere it
is asserted" — grep the claim text across all tracked surfaces at guard-writing
time, rather than inferring a general lint shape. It also extends the
surface-class list instance seven started: after `.github/workflows/` headers,
now TypeScript source comments.

No decision is recorded here; that remains the human's pick.

## 2026-07-27 — Deck hygiene: instance roster wired as edges

`Skill(refine-deck)`'s orphaned-dependency sub-check 2 surfaced this card as a
`meta-fix` umbrella carrying zero relationship edges while its body declares an
eight-card instance roster. The `meta-fix` predicate fires (literal in title,
summary and body), so the disposition is "wire the family", not "strip the
tag".

All eight roster entries are now `advanced_by` edges on this card (symmetric
`advances` written on each instance by `goc advance`), matching the wired shape
of the sibling umbrella
[unguarded-loader-callsites-keep-spawning-non-dict-shape-guard-fixes](../unguarded-loader-callsites-keep-spawning-non-dict-shape-guard-fixes/),
which carries six closed instances plus one open one on the same field. Seven
of the eight here are closed; the roster is deck-as-record evidence that the
shape recurs, and closed endpoints are first-class per the deck's
scheduler-vs-record rule.

The one open endpoint,
[ci-workflow-header-miscounts-skill-templates-and-cites-a-nonexistent-card](../ci-workflow-header-miscounts-skill-templates-and-cites-a-nonexistent-card/),
now shows as a live dependency (⏳ is advisory, not a pull block). No claim in
the body changed and no decision was recorded — the scope question in
`## Decision required` is still the human's pick.

## 2026-07-27T04:47:12Z — Ninth instance connected: prose restating prose

Wired [story-tag-predicate-fails-on-two-thirds-of-the-cards-carrying-it](../story-tag-predicate-fails-on-two-thirds-of-the-cards-carrying-it/)
in as `advanced_by` and recorded it in the instance table. Connected rather than
filed as a new root: same root cause (opt-in-per-claim guarding, nothing sweeps
for unguarded restatements), so per `Skill(create-card)` Step 2 it is supporting
evidence on this card, not a second umbrella.

What it adds beyond a tally:

- **A third axis.** The body previously drew the line at *prose restating tree
  state*, explicitly excluding the code-duplicates-code family. This instance is
  prose restating *prose* — `Skill(refine-deck)` re-specifying a rule
  `Skill(card-schema)` owns. Same root cause, but Option A's derive-from-tree
  technique cannot reach it: there is no tree to derive from, only two paragraphs
  whose meanings must agree.
- **Rot introduced by the repair.** The restatement went stale on 2026-07-08,
  when the `meta-fix` predicate card widened the rule at its source and left the
  copy untouched. Nineteen days unguarded. The eighth instance showed a guarded
  claim with an unguarded copy elsewhere; this one shows the fix itself
  manufacturing the divergence — a strictly stronger argument for Option B's
  claim-keyed guarding.
- **The operative copy was the stale one.** refine-deck is the skill that
  *executes* the tag rule on every hygiene pass, so the wrong copy outranked the
  right one in practice: an agent following it would have stripped `story` from
  67 of 102 cards.

No guard was added, and the table row says so. The repair was structural — stop
restating, point at the owner — which is the only general answer available for
this axis. Recording it as an empty guard cell rather than a silent omission so
the eventual scope decision sees that "add a guard" was not on the menu here.

## 2026-07-30 — Eleventh instance wired; table was a row behind its own edge list

An audit pass filed
[openclaw-plugin-manifest-config-options-do-not-behave-as-documented](../openclaw-plugin-manifest-config-options-do-not-behave-as-documented/)
and connected it here (`advances` edge, the convention the other ten instances
use). Both of its findings are this family's shape — a declaration that
misdescribes the code, unguarded — but on a surface none of the previous ten
touched: a **machine-readable manifest** (`openclaw-plugin/openclaw.plugin.json`'s
`configSchema`), not prose.

Two things recorded in the dashboard above:

- **It widens the surface class a fourth time, and in the opposite direction from
  the ninth.** The ninth bounded Option A from above: prose restating prose has no
  tree to derive from, so no lint can reach it. This one shows the technique
  reaching *further* than the catalogued surfaces — "every `configSchema` key is
  referenced by a consumer" and "every declared `default` matches the runtime
  gate" are both cheap tree-derived predicates. The scope decision should name
  structured-config declarations explicitly; a sweep scoped to `.md` files,
  comments, docstrings and workflow headers misses them entirely.
- **The instance table had drifted from `advanced_by`.** The tenth instance
  ([card-schema-reference-links-to-a-deck-card-no-consumer-repo-has](../card-schema-reference-links-to-a-deck-card-no-consumer-repo-has/),
  closed 2026-07-29) had its edge but no table row and no prose. Added, along with
  the guard it shipped (`test_no_shipped_skill_body_links_into_a_deck`, in its own
  file rather than `test_guidance_accuracy.py`). The stale counts elsewhere in the
  body ("Seven guard classes", "Nine instances") were rewritten in place to match.
  Worth noting against this card's own thesis: the instance list is itself a
  hand-maintained restatement of `advanced_by`, and it rotted within a day.

## 2026-08-01 — twelfth instance connected: public website, external ground truth

- **Instance**: `llms-txt-still-presents-the-clawhub-install-as-unpublished`
  (closed 2026-08-01). `advances` edge wired; table row and prose added; the
  summary's "Eleventh"/"nine guard classes, plus one more in its own file" and
  the body's "Nine guard classes now live in that file (a tenth guard got its
  own file)" / "Eleven instances" rewritten in place to match.
- **Why it is not a duplicate**: the finding is a *forward-looking promise* —
  the exact claim shape this card's taxonomy already enumerates — so it belongs
  under this root rather than as a new meta-fix. Surfaced by a `pull-card`
  session on an empty ready queue; the Stop-hook pattern check routed it here
  via dedup rather than a fresh umbrella.
- **What it adds**: a fifth surface class (the public website, `site/llms.txt`)
  and the first claim whose ground truth is *outside the tree* — "is this
  package published on ClawHub?" is answerable only by an external registry, so
  no derive-from-tree guard can pin it. The repair's workaround generalizes and
  is written up in the body: guard the agreement among N in-repo restatements
  instead of the fact itself, which is fully tree-derived and would have failed
  the day the surfaces diverged.
- **No decision recorded** — the gate stays `decision`; this entry adds evidence
  to the scope question (which surfaces count), not an answer to it.

## 2026-09-07 — eighteenth instance connected: a shipped `--help` string

- **Instance**:
  `migrate-list-style-help-promises-key-order-normalisation-the-emitter-never-does`
  (closed 2026-09-07). `advances` edge wired; table row added; the count
  sentence rewritten in place against `advanced_by`.
- **Why it is not a duplicate**: the shape is exactly this card's — a prose
  restatement of code behaviour (`goc migrate-list-style --help` and the
  command docstring enumerating what `emit_frontmatter` normalises), rotted,
  caught by an audit pass rather than CI, repaired by adding one more per-claim
  guard in its own file. Surfaced by a `pull-card` session on an empty ready
  queue; the Stop-hook pattern check routed it here via dedup.
- **What it adds**: a sixth surface class — the **shipped `--help` output**,
  which argparse renders before any card or tree is read, so a derive-from-tree
  guard cannot be evaluated at render time and has to run as a test instead. It
  is also the sharpest instance yet of the failure mode the thirteenth first
  showed: the false clause was written *by an earlier instance's own repair*.
  The predecessor card
  [migrate-list-style-reports-and-rewrites-far-more-than-list-style](../migrate-list-style-reports-and-rewrites-far-more-than-list-style/)
  widened the same string from "four relation fields" to "everything
  emit_frontmatter owns" and hand-enumerated that set, adding `key order` — a
  member the emitter never had. Both a per-surface sweep and per-claim pinning
  would have passed: the string was freshly written and correct about
  everything else. Only deriving the enumeration from the emitter, or testing
  each listed member against it, reaches it — a datum for Option B's unit.
- **Table drift recorded**: `advanced_by` held 17 edges against 14 table rows
  before this entry. Named in the body rather than silently reconciled; filling
  the three missing rows needs each instance's guard class, which is that
  card's own work.
- **No decision recorded** — the gate stays `decision`; this entry adds evidence
  to the scope question, not an answer to it.

## 2026-09-21 — twenty-third instance connected: the contributor on-ramp

- **Instance**:
  `contributor-guide-sends-readers-to-a-conventions-file-that-holds-no-conventions`
  (closed 2026-09-21). `advances` edge wired; table row added
  (`ContributorGuideAccuracyTest`); the count sentence rewritten in place
  against `advanced_by`, and the two guard-class counts corrected — they said
  nine in-file and two own-file while the tree carried eleven and four.
- **Why it is not a duplicate**: same shape — seven groups of prose restating
  tree state (a file count, a directory roster, a manifest list, a hook-id
  list, a quote convention, a refresh mechanism, a conventions pointer), all
  seven rotted, none guarded, caught by an audit pass rather than CI.
- **What it adds**: the first *reader-facing on-ramp* surface. Every earlier
  instance rotted where an agent or an existing contributor could route around
  it; this one rots on the file GitHub links from the issue form, the
  pull-request form and the repository sidebar — the first file an outside
  contributor opens, and the audience the project says it wants but does not
  have yet. Two commits had touched it in four months, one of them scoped to a
  single section.
- **A datum for the scope question**: this is the cheapest instance yet for
  Option A. Five of the seven groups are one-line tree derivations, and the
  sixth — the conventions pointer — turned out to be mechanical too once
  restated as *does every document this guide links to have prose on the page*,
  which catches the `@AGENTS.md` shim without knowing anything about that shim.
  Only the seventh, how the guide chooses to *describe* AGENTS.md, needs a
  human. So the "prose restating prose is unreachable" bound the ninth instance
  set is narrower than it looked: a pointer claim looks like prose and grades
  like a tree fact.
- **Table drift recorded**: `advanced_by` held 23 edges against 15 table rows
  before this entry, 16 after. Seven instances still carry the edge and no row;
  named in the body rather than silently reconciled, since filling each row
  needs that instance's guard class.
- **No decision recorded** — the gate stays `decision`; this entry adds evidence
  to the scope question, not an answer to it.

## 2026-10-03 — twenty-fifth instance connected: a guard that required the false clause

- **Instance**:
  `install-docs-still-describe-the-pre-plugin-install-model-and-a-removed-no-harness-flag`
  (closed 2026-10-03). `advances` edge wired, table row added
  (`InstallDocClaimsTest`, own file), count sentence rewritten in place against
  `advanced_by` (25 edges, 19 rows, gap still six).
- **Why it is not a duplicate**: same shape. Three reader-facing pages restated
  the install model (a flag set and what each flag writes). That model changed
  on 2026-05-07, and the pages kept the old one for five months: a removed
  `--no-harness`, `--agents claude` vendoring skills, and OpenCode routed to
  installs that vendor none.
- **What it adds**: the first instance where a guard *protected* the false
  claim. `test_claude_skill_count_matches_payload`, which the body cites as a
  model derive-from-tree guard, matched the goc.md count with a regex that also
  required the clause beside it verbatim. That clause was already false when
  the guard was written on 2026-07-26, so correcting the page would have
  failed CI.
- **A datum for the scope question**: a cheap, decidable rule falls out — a
  guard's pattern holds only the value it derives, and any other literal text
  in it is an unchecked claim that the guard defends against correction. The
  instance also shows the run-it technique reaching descriptions, not just
  recipes: "flag X writes Y" is checked by installing with X. And it shows a
  precise claim-keyed sweep (Option B) for one claim shape: every
  `goc install` / `goc upgrade` flag named in any doc or shipped template must
  appear in that verb's `--help` usage.
- **No decision recorded** — the gate stays `decision`; this entry adds evidence
  to the scope question, not an answer to it.

## 2026-10-04 — twenty-sixth and twenty-seventh instances connected: a page faithful to a wrong decision record

- **Instances**:
  `deck-location-doc-says-claims-push-by-default-and-last-writer-wins`
  (closed 2026-10-04) and
  `deck-skill-promises-git-merge-settles-claim-races-the-default-config-never-detects`
  (filed open the same day from its claim-keyed sweep). Both `advances` edges
  wired, table rows added (`DeckLocationClaimRowsTest`, own file; *none yet —
  open*), count sentence rewritten in place against `advanced_by` (27 edges,
  21 rows, gap still six).
- **Why they are not duplicates**: same shape. Reader-facing pages restated
  the claim protocol with a default push and a race resolution the engine does
  not perform.
- **What it adds**: the first instance whose false claim was faithful to the
  source it cited. The recorded decision on
  `design-claim-protocol-with-branch-and-author-metadata` says last-writer-wins,
  and the same card's DoD shipped first-writer-wins. Citing a decision does not
  check a claim; only the implementation can.
- **A datum for the scope question**: a page that documents a known,
  decision-gated defect needs its guard in both directions. The new guard
  checks the page against live observations and against every observation
  flipped, so the card that closes the identical-claim hole turns it red until
  the page stops describing the hole.
- **No decision recorded** — the gate stays `decision`; this entry adds evidence
  to the scope question, not an answer to it.

## 2026-10-04 — twenty-seventh instance closed: a pointer a shipped surface cannot follow

- **Instance**:
  `deck-skill-promises-git-merge-settles-claim-races-the-default-config-never-detects`
  (closed 2026-10-04). Its row now names `ClaimRaceReassuranceTest` (own file,
  `tests/test_claim_race_reassurance.py`); the count sentence is unchanged
  (27 edges, 21 rows, gap still six).
- **What it adds**: the first guard written as a claim-keyed sweep from the
  start. It reads every tracked file outside the deck and the tests while a
  scratch-remote claim shows the default does not push, so the five mirror
  trees and the plugin payloads are covered without being listed.
- **A datum for the scope question**: "point, don't restate" (the ninth
  instance's lesson) meets a wall when the owning document does not ship.
  `DECK_LOCATION.md` lives at this repo's root, so a shipped skill citing it by
  filename dangles in every consuming repo; the fix used an absolute URL, and
  the size-capped skill core reached it through its `reference.md` sibling.
  The rendered site has a narrower version of the same gap: `pages.yml`
  rewrites a fixed list of repo-relative links, so `ABOUT.md` needed the
  absolute URL too.
- **No decision recorded** — the gate stays `decision`; this entry adds evidence
  to the scope question, not an answer to it.

## 2026-10-04 — twenty-eighth instance connected: pre-package residue in the deck skill

- **Instance**:
  `shipped-skills-still-point-at-the-deck-script-and-schema-file-goc-replaced`
  (filed open, gate none, surfaced while closing the twenty-seventh). Edge
  wired at filing; *none yet — open* row added; count sentence rewritten in
  place against `advanced_by` (28 edges, 22 rows, gap still six).
- **Why it is not a duplicate**: `shipped-docs-abbreviate-the-deck-path-to-a-root-install-no-longer-creates`
  owns the `deck/` root spelling; this card owns the files listed under that
  root, which are wrong under either spelling.
- **What it adds**: the ground truth is an install, not a file in this tree.
  Its reproduce.py runs `goc install --local-skills` into a scratch repo and
  checks the installed skills against what was written.
- **No decision recorded** — the gate stays `decision`.

## 2026-10-05 — twenty-ninth instance connected: Codex guidance that predates the Codex plugin

- **Instance**:
  `codex-install-guidance-predates-the-codex-plugin-and-its-bundled-engine`
  (filed open, gate none, by an audit-deck pass). Edge wired at filing; *none
  yet — open* row added; count sentence rewritten in place against
  `advanced_by` (29 edges, 23 rows, gap still six).
- **Why it is not a duplicate**: no card names the channel count, the
  `no plugin yet` help text, or the Codex sections of `goc.md` /
  `site/llms.txt`. `cli-reference-plugin-sections-describe-a-payload-goc-no-longer-ships`
  swept `goc.md`'s Claude Code and OpenClaw sections only.
- **What it adds**: a datum against Option D. Its stale claims are negatives
  ("no plugin yet"; three channels) that the plugin landing in the tree
  falsified. They had owners: the help text's rationale was tied to
  `publish-codex-plugin`, and the closed `claude-install-defaults-to-plugin-path`
  named a follow-up card for the day it shipped. Closing the owner revisited
  nothing, and the named follow-up was never filed. A slug requirement gives a
  promise an owner, but nothing makes closing the owner re-read the claim. A
  second datum on the same page, not filed: `PERSONAS.md:74-76` lists
  multi-human + multi-agent claim metadata as not yet shipped and cites
  `design-claim-protocol-with-branch-and-author-metadata`, closed 2026-05-09,
  as the card that covers it.
- **No decision recorded** — the gate stays `decision`.

## 2026-10-07T04:45:00Z — Instance closed: codex-install-guidance-predates-the-codex-plugin-and-its-bundled-engine

Guarded by `tests/test_delivery_channel_surfaces.py`. It derives the channel
set from the plugin payload manifests plus the PyPI package, and computes the
count word instead of writing it into a pattern. It fails when an enumerating
surface omits a channel or states another count, when a doc or help line
pairs a shipped host with "no plugin", or when a Codex run-goc section skips
the bundled helper. On the pre-fix tree (`f510cbe1`) it fires on all seven
sites. It also confirms this card's Option D datum: the "no plugin yet" promise
had owners, and closing them revisited nothing.

## 2026-10-09T04:54:45Z — Instance connected: engine comments that misstated a predicate and were copied twice

[engine-comments-claim-unflagged-placeholder-cards-count-as-drafts](../engine-comments-claim-unflagged-placeholder-cards-count-as-drafts/)
(done) adds two data points.

- **False from birth, not rotted.** Three `goc/engine.py` comments said
  `card_is_draft` also catches a card that keeps the `goc new`
  placeholders but has no draft flag. They described an earlier
  iteration of the commit that introduced the flag. `card_is_draft`'s
  own docstring, sixteen lines below one of them, stated the shipped
  rule correctly the whole time. So the shape also covers claims that
  were never true, which no "re-check when the code changes" mechanism
  would catch.
- **Copied before anyone caught it.** A regression test's docstring and a
  closed card's `reproduce.py` each restated the claim as the reason for
  their own fixtures. As with the eighth instance, a false claim reaches
  new surfaces faster than per-claim guards get added.

The fix corrected all five texts and pinned the behavior, not the prose
(`tests/test_unflagged_placeholder_scaffold_is_not_a_draft.py`). A comment
that restates a predicate's semantics is prose about code, and a
behavioral test is the closest tree-derived guard that reaches it.

## 2026-10-15T04:52:00Z — Instance closed: engine-still-names-the-deck-script-and-schema-file-goc-replaced

[engine-still-names-the-deck-script-and-schema-file-goc-replaced](../engine-still-names-the-deck-script-and-schema-file-goc-replaced/)
(done) is the twenty-eighth instance's residue, one directory over. That
repair banned `deck.py` and `SCHEMA.md` from every shipped template tree, but
two `goc/engine.py` lines kept the names. One was in the prompt
`goc quality-pass --llm` sends a model, so it was executed rather than read.
The other was a code comment. The datum for the scope question: the ban was
scoped by *where docs live*, and the prompt was doc text living in code, in
the one tree the ban skipped. The repair stopped choosing the directory. The
`retired_files` sweep now covers the whole `goc/` package, since neither name
is right in any file.

Housekeeping, not reconciled here: the README's running count ("Thirty-one
instances") and its guard table (25 rows) trail `advanced_by`, which now
lists 35 edges. The four latest connections each added an edge but no row or
paragraph.

## 2026-10-16T04:58:00Z — Two instances connected: a recipe that assumes this repo, and a manifest that kept a retired claim

- [reproduce-py-recipe-crashes-in-repos-without-a-pyproject-toml](../reproduce-py-recipe-crashes-in-repos-without-a-pyproject-toml/)
  (open). `Skill(create-card)` Step 6 ships a repo-root walk keyed on
  `pyproject.toml`. That is this repo's marker; the engine walks to
  `.game-of-cards/`. It is the fourteenth instance's surface class again: a
  procedure agents run literally, guardable only by running it against a
  fixture. It crashes in a repo without a `pyproject.toml`, and it silently
  picks the wrong root under a workspace that has one. The fact restated is
  the engine's definition of the project root, so a guard can derive it from
  `_walk_to_deck_root` rather than restate it.
- [plugin-payload-still-declares-click-and-pyyaml-dependencies-the-engine-dropped](../plugin-payload-still-declares-click-and-pyyaml-dependencies-the-engine-dropped/)
  (open). This is the third shipped surface to carry "goc needs click" after
  the second instance (`AGENTS.md`, `goc/cli.py`) and the eighth (an OpenClaw
  TypeScript comment). This time it sits in a package manifest and lockfile
  that the plugin wrapper stopped reading in May. It adds to the eighth
  instance's datum: a guard keyed to the claim reaches surfaces that a
  per-file or per-doc-set guard never scans, including machine-readable ones.

The README's running count and guard table are not reconciled here. Both
new cards name their row as a closure item, as the twenty-third through
thirtieth did.

## 2026-10-17T04:32:00Z — Instance closed: reproduce-py-recipe-crashes-in-repos-without-a-pyproject-toml

[reproduce-py-recipe-crashes-in-repos-without-a-pyproject-toml](../reproduce-py-recipe-crashes-in-repos-without-a-pyproject-toml/)
(done). `Skill(create-card)` Step 6 now walks to `.game-of-cards/`, the marker
`_walk_to_deck_root` resolves, in the code, the error message and the prose.
The guard is `tests/test_reproduce_recipe_root.py`. It runs the template's
recipe in four fixture repos (JS, Go, a repo nested in a pyproject workspace,
Python) and compares the answer with `_walk_to_deck_root` on the same
directory. It also checks that every shipped copy carries the template's
recipe. `PreFixRecipeFiresTest` feeds the old `pyproject.toml` walk through
the same check, and it misses the root in three of the four fixtures.

The datum for the scope question: this belongs to the executed class
the README records for the fourteenth, twenty-third and twenty-fourth
instances. Like them, it needed a fixture run rather than a text match.
Here the ground truth was an engine function, so the guard derives the
expected answer from the engine instead of restating it.
A procedure that restates an engine definition can be guarded at the cost of
one fixture harness. Prose that restates prose cannot.

The row is added to the guard table. The running count is still not
reconciled with `advanced_by`.

## 2026-10-17T04:50:00Z — Instance closed: plugin-payload-still-declares-click-and-pyyaml-dependencies-the-engine-dropped

[plugin-payload-still-declares-click-and-pyyaml-dependencies-the-engine-dropped](../plugin-payload-still-declares-click-and-pyyaml-dependencies-the-engine-dropped/)
(done). `claude-plugin/pyproject.toml` and `claude-plugin/uv.lock` are
deleted. Nothing read them after the wrapper dropped uv on 2026-05-09. The
guard is `tests/test_plugin_payload_dependency_manifests.py`. It derives
both sides of the claim: a payload is any tracked directory bundling
`<dir>/goc/`, the import set comes from an `ast` walk of that copy, and the
declared set from each Python manifest or lockfile the payload tracks.
`PreFixManifestFiresTest` feeds the pre-fix `pyproject.toml` (verbatim) and
`uv.lock` through the same check against the real bundled engine, and both
are flagged for click and pyyaml.

The datum for the scope question: this is the eleventh instance's
machine-readable-manifest class, carrying the eighth's claim ("goc needs
click") on a third surface. As the eleventh found, a manifest is the cheap
case for Option A, because both sides of the claim are data: the
declarations parse and so do the imports. The guard keys on the claim
(declared against imported), not on the file, so it covers every payload,
including one added later. Its one judgment call is about scope, not
technique. A lockfile's transitive pins and a build backend are
declarations too, but not claims about what the engine imports, and
counting them would turn a legitimate future manifest red. That is the
twenty-fifth instance's lesson applied in advance: the guard should check
only the claim it derives.

The row is added to the guard table, and the running count is reconciled
in place with `advanced_by`: 37 edges, 27 rows, a gap of ten. The six
rowless instances the paragraph already named are joined by four linked
between 2026-10-08 and 2026-10-14, none of whose DoDs named a row. The
frontmatter summary still narrates the instances only up to the fourteenth
and is not touched here.

## 2026-11-09T05:30:36Z — Thirty-eighth instance: an audit verdict written into AGENTS.md

[internal-project-name-keeps-reaching-cards-because-the-rule-against-it-is-unguarded](../internal-project-name-keeps-reaching-cards-because-the-rule-against-it-is-unguarded/)
(done). AGENTS.md § Card authoring rules said the no-internal-names and
quoting rules were "audited clean on 2026-07-27". That restates the deck's own
content, a tree-derived fact, and it was false on the day it was written:
three cards already named the rule's example project. Nothing pinned it. A
refine-deck pass found it, not CI. The 2026-07-27 card's scope note judged
itself "adjacent, not an eighth instance", because the *rules* carry no tree
state. That was true of the rules but not of the audit verdict it added
beside them.

The guard is `PublishedInternalNamesGuardTest` in
`tests/test_card_authoring_rules.py`. It derives the derivable part of the
claim: no file under the deck names either example AGENTS.md publishes. It
also proves its sensitivity on the pre-fix deck, which gives 16 of 16
findings.

The datum for the scope question: the rest of the claim cannot be derived.
For individual names, a guard would need a list that publishes what the rule
protects. Discussion quotes cannot be told from permitted code quotes. So the
replacement text dates the 2026-11-09 sweep as history and tells readers to
treat the unguarded rules as unaudited, instead of restating a standing
verdict. This adds a class to Option A's scope: an audit verdict in prose is a
claim about the tree. Either a guard derives it, or the doc must date it and
disclaim it, because no later reader can re-check a bare "clean".

Row added; the count is reconciled in place: 38 edges, 28 rows, the gap still
ten.

## 2026-11-20T05:10:00Z — Thirty-ninth instance: the ninth's own repair left a second stale row

[bug-tag-row-excludes-epic-though-card-schema-calls-the-axes-orthogonal](../bug-tag-row-excludes-epic-though-card-schema-calls-the-axes-orthogonal/)
(done). The card-schema tag table's `bug` row read "not `epic` and not
`story`". Its `reference.md` sibling calls `epic` orthogonal to the
bug-or-story question, in a paragraph the ninth instance's repair wrote
on 2026-07-27 (`06b1d53f`). That repair reconciled the `story` row and
left the `bug` row's clause, a leftover from the first table, where the
three tags were structural roles. A refine-deck tag sweep found it on
2026-11-16, 112 days later. CI did not.

Three datums for the scope question:

- **The ninth's lesson recurred from the ninth's own fix.** The body
  records that "the act of fixing the first assertion is what created
  the stale second one". Here the stale second assertion came from the
  same repair, within one skill: a `SKILL.md` row against its
  `reference.md` sibling. Grepping the new orthogonality claim's
  subject, the `epic` tag, across the tag table at repair time would
  have found the clause. A claim-keyed sweep (Option B) is the shape
  that does that.
- **A guard pinned the stale side.** On 2026-08-03 (`361d1d3d`)
  `tests/test_canonical_tag_rows.py` transcribed the row into a scorer
  and listed `bug carrying epic` as an offender. The guard restated the
  doc, so it inherited the doc's contradiction and made the stale
  clause load-bearing in CI. A transcribing guard is one more
  restatement and can rot like any other.
- **Prose restating prose was guardable here.** The body says "add a
  guard" is not available for this surface class, because checking it
  means comparing the meanings of two paragraphs. Here the agreement
  reduced to a lexical constraint: a delivery row must not name
  `epic`. `test_delivery_rows_leave_epic_orthogonal` pins that and
  shows it rejects the pre-fix row. The bound is narrower than the body
  states. Prose-against-prose is unguardable where the relation is
  semantic, but guardable where one paragraph's claim implies something
  the other must not say. Any option adopted should keep that sub-class
  in scope.

Row added; the count is reconciled in place: 39 edges, 29 rows, the gap
still ten.

## 2026-11-30T00:59:38Z — Fortieth instance: the engine moved under the published walkthroughs

[published-manual-card-walkthroughs-fail-when-run-as-written](../published-manual-card-walkthroughs-fail-when-run-as-written/)
(open, gate none). Four published pages walk a human through `goc` commands
the CLI refuses. `ABOUT.md:94` gives `goc new "card title"`, which fails the
title rule. The new → claim → close blocks in `CONTRIBUTING.md`, `goc.md` and
`site/llms.txt` stall twice on a default scaffold: the claim refuses the
missing summary, and the close refuses the `decision` gate. Seven documented
commands are refused in all.

Three datums for the scope question:

- **The rot came from the engine, not the page.** The blocks were true when
  written in May. `2560e7e8` (2026-05-30, done refuses a raised gate) and
  `cf12dd7b` (2026-10-06, draft-clearing verbs refuse a missing summary) each
  updated the agent-facing skill templates (`card-schema`, `create-card`) in
  the same commit and stopped there. Neither touched a human-facing page that
  walks through the verb it tightened. A claim-keyed sweep (Option B) run at
  the engine commit would have needed to key on the verb, not on a sentence.
- **`ABOUT.md` fell off a fix's file list again.** The twenty-fifth instance
  records `--no-harness` surviving five months in `ABOUT.md` because the
  card that removed it listed which docs to update, and `ABOUT.md` was not on
  the list. The same thing happened here: the closed card
  [manual-new-examples-use-invalid-card-titles](../manual-new-examples-use-invalid-card-titles/)
  listed the site as `README.md:116`, and the README redesign moved the
  sentence into the new `ABOUT.md` that morning. The same redesign commit
  re-pointed the card's guard (a card-local `reproduce.py` scanning two named
  files, run by no test) from `docs/cli.md` to `goc.md`, and left `ABOUT.md`
  off the list. The commit that moved the offender out of the guard's sight
  was the one that edited the guard. A guard keyed to a file list misses text
  that moves between files, even when the move and the guard edit share a
  commit.
- **The executed class reaches its fourth instance and its cheapest guard.**
  Like the fourteenth, twenty-third and twenty-fourth, the walkthroughs are
  instructions a reader runs. The new card's `reproduce.py` reads the
  commands out of the pages and runs them in a scratch deck. It needs no
  restated expectation: each command must simply not be refused. It was
  checked to exit 0 under two different fix shapes. The run-it technique
  needs no per-claim derivation when the claim is "this command works".

Row added; the count is reconciled in place: 40 edges, 30 rows, the gap still
ten.

## 2026-11-30T02:25:00Z — Forty-first instance: the same engine commit left an agent-facing skill prescribing the flip it refused

[refine-deck-unverified-decay-prescribes-a-disproved-flip-the-engine-refuses-on-gated-cards](../refine-deck-unverified-decay-prescribes-a-disproved-flip-the-engine-refuses-on-gated-cards/)
(open, gate none). `Skill(refine-deck)` prescribes a `disproved` flip in two
categories: in its 90-day unverified decay for a refuted or thrice-unreproduced
park, and in its stale-open category for a card whose evidence rotted. Since
`2560e7e8`, `goc status <t> disproved` refuses any card whose `human_gate` is
not `none`. Five of the eight live unverified parks and 83 of the 86
stale-open cards are gated, because `goc new` defaults to `decision`. Found
by the 2026-11-30 refine-deck pass, whose two decay candidates were both
refuted and both gated.

Three datums for the scope question:

- **The fortieth's engine commit, one surface closer in.** The fortieth
  records that `2560e7e8` and `cf12dd7b` updated the agent-facing skill
  templates and stopped short of the human-facing pages. For `2560e7e8` even
  the agent-facing sweep was partial. Among skill templates it touched
  `card-schema/SKILL.md` alone, and left two refine-deck categories
  prescribing the very flip it started refusing, for six months. A
  verb-keyed sweep at the engine commit (`disproved` across
  `goc/templates/skills/`) lists both categories' lines among its hits. The
  unit that would have caught both instances is the verb the commit
  tightened, not a page or a sentence.
- **The tool's own error message completes the rot.** This is the fifth
  instance of the executed class, after the fourteenth, twenty-third,
  twenty-fourth and fortieth. Here the stale instruction fails cleanly, and
  the harm comes after: the refusal names `goc decide`, the human's
  gate-lowering verb, as the way through. An agent that obeys the skill and
  then the error clears a human gate, which the skill's own stale-parks
  category forbids. A stale procedure combined with a helpful error message
  becomes a gate violation, and neither text is wrong on its own.
- **A latent branch is invisible until it fires.** The instruction is only
  executed when a candidate is both gated and refuted on evidence. Until
  then no run reaches the refusal, and a reader sees a plausible option
  list. The card's `reproduce.py` uses the run-it technique: it forces the
  branch in a scratch deck instead of waiting for the deck to produce the
  combination. It exits 1 today, 1 with only one section patched, and 0 with
  both.

Row added; the count is reconciled in place: 41 edges, 31 rows, the gap
still ten.

## 2026-11-30T04:38:49Z — Fortieth instance closed

[published-manual-card-walkthroughs-fail-when-run-as-written](../published-manual-card-walkthroughs-fail-when-run-as-written/)
closed with `tests/test_published_walkthroughs_run_as_written.py`; its row
now names the guard. One datum for the scope question: this guard is not keyed
to a claim. It globs root-level markdown and `site/`, parses every inline
`goc new <title>` example and every code block that files a card, and runs
them in a scratch deck. A page added later, or a verb that tightens later, is
covered without a new test. Its reach stops at that shape — a documented
command that runs in an empty deck — so prose claims stay opt-in, as the
card describes. Count unchanged: 41 edges, 31 rows, the gap still ten.

## 2026-12-07T01:40:00Z — Forty-second to forty-fourth instances: three surfaces from one audit pass

Filed by the 2026-12-07 audit-deck pass. All three are open at gate none:

- Forty-second:
  [card-schema-says-summary-is-not-validator-enforced-but-validate-requires-it](../card-schema-says-summary-is-not-validator-enforced-but-validate-requires-it/)
  (parked unverified). `Skill(card-schema)`'s `### summary` paragraph says
  "Convention, not validator-enforced". `summary_problem` has rejected blank
  and non-string summaries since `e4ec1e68` (2026-05-30), before the
  sentence was written (`6e501d2f`, 2026-07-07). It has rejected missing
  ones on published cards since `738db00a` (2026-07-23), whose repair
  updated create-card but not this paragraph.
- Forty-third:
  [attest-passes-cards-that-validate-rejects-though-docs-promise-a-schema-check](../attest-passes-cards-that-validate-rejects-though-docs-promise-a-schema-check/)
  (parked unverified). The card-schema and finish-card references list four
  GoC-wide closure checks. `_run_derived_check` implements three, and the
  shipped config lists those three. So `goc attest` passes a card
  `goc validate` rejects.
- Forty-fourth:
  [claim-push-ignores-the-tracking-branch-so-racing-claims-on-per-agent-branches-both-succeed](../claim-push-ignores-the-tracking-branch-so-racing-claims-on-per-agent-branches-both-succeed/).
  The config template and `claim_push_enabled` say a claim is pushed to the
  remote tracking branch. The engine pushes to `origin/<local branch>`. Here
  the prose names the intended contract, and the code is the side to
  change.

Three datums for the scope question:

- **A skill that contradicts itself.** The forty-second's false sentence
  shares a file with the skill's `### draft` paragraph, which states the
  rule correctly, and `reference.md` § Draft contract states it a third
  time. A guard keyed to one sentence would pin whichever statement it was
  written for. Only a check across a skill's own statements of one rule
  finds the disagreement.
- **An enumeration whose ground truth is one function.** The forty-third is
  as cheap as instances get for Option A. The layer-3 check names can be
  read off `_run_derived_check` (or a registry it would read) and compared
  with the prose list and the shipped config. Nobody wrote that comparison,
  so the fourth name has stayed aspirational since the first template.
- **A run-it guard bounded by its fixture.** The forty-fourth's claim was
  already under test. `tests/test_deck_location_claim_rows.py` and
  `tests/test_claim_race_reassurance.py` run the claim protocol on scratch
  remotes, but only with clones on `main` and a remote named `origin`. That
  is the one topology where `origin/<branch>` and the tracking branch
  coincide, so both guards pass while the documented target has never been
  the one the code uses. This is the thirteenth's lesson for executed
  guards: a guard pins what its fixture exercises, not what the sentence
  says.

Rows added; the count is reconciled in place: 44 edges, 34 rows, the gap
still ten.

## 2026-12-14T01:06:26Z — Forty-fifth instance: a repaired and guarded section kept its wrong neighbour

- Forty-fifth:
  [advance-card-guide-says-priority-flows-the-wrong-way-along-an-advances-edge](../advance-card-guide-says-priority-flows-the-wrong-way-along-an-advances-edge/).
  Item 1 of advance-card's § Edge vs tag says an `advances` edge means "the
  dependent inherits the source's priority". `compute_values` scores a card
  from the cards it advances, so the source inherits the dependent's
  priority. The sentence dates from `175058ff` (2026-05-26) and was wrong
  that day.

Two datums for the scope question:

- **The twenty-third's section, repaired around this clause.** The
  twenty-third instance fixed the epic verb in the same section, nine lines
  below, and its run-it guard (`tests/test_skill_advance_example_direction.py`)
  matches `goc advance A --by B` examples and backticked
  `` `x.advances: [y]` `` encodings. A direction stated in words fits
  neither pattern. So a section counted as repaired and guarded since
  2026-09-21 kept a false claim about the same edge. This is the
  thirteenth's lesson one level wider: a guard keyed to one claim shape
  misses the other shapes that state the same fact.
- **A second self-contradicting skill.** As with the forty-second, the
  correct statement sits in the same file: the backwards-aggregation bullet
  twenty lines further down says children inherit the epic's value. The
  fact is also cheap to derive. A two-card scratch deck and one
  `compute_values` call give the direction, which is the run-it technique
  the fourteenth and twenty-third already use.

Row added; the count is reconciled in place: 45 edges, 35 rows, the gap
still ten.
