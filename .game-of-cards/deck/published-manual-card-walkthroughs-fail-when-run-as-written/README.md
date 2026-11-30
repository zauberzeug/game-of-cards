---
title: published-manual-card-walkthroughs-fail-when-run-as-written
summary: "RESOLVED (2026-11-30): four published pages walked a human through goc commands the CLI refuses — ABOUT.md's `goc new \"card title\"` failed the title rule, and the new → claim → close blocks in CONTRIBUTING.md, goc.md and site/llms.txt stalled twice, on the summary the claim requires and the default decision gate the close refuses, after two engine fixes swept no page. The pages now file with `--gate none --summary` and name both preconditions, `goc new` without `--summary` says to add the `summary:` line, and tests/test_published_walkthroughs_run_as_written.py runs every documented `goc new` example and card-filing block from a globbed page set in a scratch deck."
status: done
stage: null
contribution: high
created: "2026-11-30T00:56:24Z"
closed_at: "2026-11-30T04:41:25Z"
human_gate: none
advances:
  - doc-accuracy-guards-are-opt-in-per-claim-and-new-doc-facts-keep-missing-them
advanced_by: []
tags: [bug, documentation, test]
definition_of_done: |
  - [x] TDD: reproduce.py exits zero (no quoted `goc new` example on a published page and no new → claim → close block is refused when run as written)
  - [x] MECHANICAL: `ABOUT.md` § Contributing gives a lower-kebab title in its `goc new` example
  - [x] MECHANICAL: the lifecycle blocks in `CONTRIBUTING.md`, `goc.md` and `site/llms.txt` file the card with the flags the claim and the close need (`--summary`, `--gate none`), or add the step that lowers the gate; `goc.md`'s "By hand" bullet and its `goc done` row name the gate precondition beside the DoD one
  - [x] MECHANICAL: `goc new` run without `--summary` ends with a hint that names the `summary:` line the claim and `goc publish` refuse without
  - [x] TDD: a test under `tests/` extracts the commands from the published pages (not a restated copy) and runs them in a scratch deck; fed the pre-fix pages verbatim, it reports all seven refusals
  - [x] PROCESS: `uv run python -m unittest discover -s tests` and `uv run goc validate` pass
worker: {who: "claude[bot]", where: main}
---

# Published manual card walkthroughs fail when run as written

## Location (as filed, on `3edc7e7e`)

- `ABOUT.md:94`, § Contributing, served at `/about/` and `/ABOUT.md`:
  "If you want to propose new work, run `uv run goc new "card title"` to
  scaffold the card directory."
- `CONTRIBUTING.md:67-69`, § Working with the deck (GitHub's contributor
  on-ramp):

  ```bash
  uv run goc new "my-card-title"        # file a new card
  uv run goc status my-card-title active  # claim it
  uv run goc done my-card-title         # close (after DoD ticks)
  ```

- `goc.md:285-288`, § Daily commands, served at `/goc/`: the same three verbs
  on `rename-the-button-to-export`. `goc.md:76` says the scaffold carries "a
  placeholder Definition of Done that `goc done` will refuse to close until
  you fill it in", and `goc.md:302` describes `goc done <title>` as "Close a
  card after every Definition-of-Done checkbox is ticked."
- `site/llms.txt:129-131`, § Daily commands, served at `/llms.txt`:

  ```bash
  goc new rename-the-button  # scaffold a new card
  goc status <title> active  # claim a card
  goc done <title>           # close after all DoD boxes are ticked
  ```

- The engine side of the contract. `goc/engine.py:4705` defaults `goc new
  --gate` to `schema.human_gate_default`, which `goc/schema.yaml:27` sets to
  `decision`. `goc/engine.py:7105-7109` makes `goc status <title> active`
  refuse a draft without a summary (`summary_release_error`).
  `goc/engine.py:5660` makes `goc done` refuse any `human_gate` other than
  `none`. The next-step hint `goc new` prints, `goc/engine.py:7376-7380`,
  says to "fill the body and DoD" and keep the generated frontmatter; the
  scaffold it just wrote has no `summary:` key to keep.

## What was broken

The pages restated the CLI's contract by hand, and nothing ran them. They
failed in two ways.

1. **The `ABOUT.md` example was refused at the first command.** `goc new`
   matches the title against `title_pattern: "^[a-z0-9][a-z0-9-]*[a-z0-9]$"`
   (`goc/schema.yaml:22`), so `"card title"` exits 2 before any card exists.
   This is the example
   [manual-new-examples-use-invalid-card-titles](../manual-new-examples-use-invalid-card-titles/)
   listed as `README.md:116` and closed on 2026-05-05. That morning
   `e6dece2e` (the README redesign) moved the sentence from `README.md` into
   the new `ABOUT.md`. The fix that evening, `2b40e9c7`, edited only
   `goc.md`. The closed card's ticked "focused docs regression" is its own
   `reproduce.py`, which no test runs. The same redesign commit re-pointed
   that script's file list from `docs/cli.md` to `goc.md` and left `ABOUT.md`
   off it, so the guard lost sight of the sentence in the commit that moved
   it, and it has printed `invalid_doc_examples=0` ever since. Its runtime
   half has gone vacuous too. It runs `goc new "rename the button"` in an
   empty temp dir, which now exits 2 with "no Game of Cards deck found"
   rather than with the title error.

2. **The new → claim → close blocks stalled twice on the card `goc new`
   scaffolds.** A plain `goc new <slug>` writes `human_gate: decision` (the
   schema default), `draft: true` and no `summary:` key. Then:
   - **The claim refuses.** `goc status <slug> active` clears the draft
     flag, and since `cf12dd7b` (2026-10-06,
     [draft-clearing-verbs-release-summary-less-cards-into-a-validate-red-deck](../draft-clearing-verbs-release-summary-less-cards-into-a-validate-red-deck/))
     a draft-clearing verb refuses a card without a summary.
   - **The close refuses.** Since `2560e7e8` (2026-05-30,
     [goc-done-marks-cards-done-without-clearing-or-checking-human-gate](../goc-done-marks-cards-done-without-clearing-or-checking-human-gate/))
     `goc done` refuses any gate other than `none`.

   No page named either precondition. `site/llms.txt` said "close after all
   DoD boxes are ticked". `goc.md:302` said "Close a card after every
   Definition-of-Done checkbox is ticked". `goc.md:76` named the
   placeholder DoD as the thing `goc done` refuses on. For a card filed the
   way these pages filed it, all three statements were false. The blocks were
   right when they were written in May. Each of the two engine fixes
   tightened a verb without sweeping the pages that walk through it.

Between the first and second commands, the reader's only instruction was the
`goc new` hint. It said to fill the body and the DoD. It did not mention
the summary.

## Empirical evidence

`reproduce.py` reads the commands from the pages and binds `<title>` to the
slug in the block's own `goc new` line. It runs them in page order in a
scratch deck and does only what the pages and the hint ask in between: after
`goc new` it fills the body and the DoD, and before `goc done` it ticks every
box. A control lifecycle filed with `--gate none --summary` completes, so the
harness is sound. Output on `3edc7e7e`:

```text
control: goc new --gate none --summary ... -> status active -> done completes

1. quoted goc new examples
  ABOUT.md:94: goc new 'card title' -> exit 2 REFUSED
      ERROR: title 'card title' does not match '^[a-z0-9][a-z0-9-]*[a-z0-9]$'

2. documented lifecycles, run as written
  CONTRIBUTING.md:67: goc new my-card-title -> exit 0 ok
  CONTRIBUTING.md:68: goc status my-card-title active -> exit 2 REFUSED
      ERROR: my-card-title: summary: missing — required on published cards. Releasing the card from draft would leave `goc validate` red — add a one-line `summary:` (what + why) to the frontmatter first.
  CONTRIBUTING.md:69: goc done my-card-title -> exit 2 REFUSED
      ERROR: my-card-title: human_gate is 'decision'; run `goc decide my-card-title --decision <choice> --because <reason>` to lower the gate before closing.
  goc.md:285: goc new rename-the-button-to-export -> exit 0 ok
  goc.md:286: goc status rename-the-button-to-export active -> exit 2 REFUSED
      ERROR: rename-the-button-to-export: summary: missing — required on published cards. Releasing the card from draft would leave `goc validate` red — add a one-line `summary:` (what + why) to the frontmatter first.
  goc.md:288: goc done rename-the-button-to-export -> exit 2 REFUSED
      ERROR: rename-the-button-to-export: human_gate is 'decision'; run `goc decide rename-the-button-to-export --decision <choice> --because <reason>` to lower the gate before closing.
  site/llms.txt:129: goc new rename-the-button -> exit 0 ok
  site/llms.txt:130: goc status rename-the-button active -> exit 2 REFUSED
      ERROR: rename-the-button: summary: missing — required on published cards. Releasing the card from draft would leave `goc validate` red — add a one-line `summary:` (what + why) to the frontmatter first.
  site/llms.txt:131: goc done rename-the-button -> exit 2 REFUSED
      ERROR: rename-the-button: human_gate is 'decision'; run `goc decide rename-the-button --decision <choice> --because <reason>` to lower the gate before closing.

DEFECT: 7 documented goc command(s) refused
exit=1
```

The reproducer was also run against a scratch copy of the pages with both
fix shapes applied: `--gate none --summary` at filing (`ABOUT.md`,
`CONTRIBUTING.md`, `site/llms.txt`), and a summary plus a `goc decide` step
before `goc done` (`goc.md`). It printed `ok: every documented goc command
runs as written` and exited 0. So it does not depend on which shape the fix
takes.

After the fix, on the closing commit, the same script prints `ok: every
documented goc command runs as written` and exits 0. The new test runs 22
commands from the live pages (three card-filing blocks and three inline
`goc new` examples) with no refusal. Fed the four pre-fix sections verbatim,
it reports the seven refusals above, each for the reason shown.

## Why it matters

These are the pages for someone working the deck *by hand*.
`site/llms.txt` is what crawlers and agents fetch as the project summary.
`goc.md` is the CLI reference. `CONTRIBUTING.md` is the guide GitHub shows
outside contributors. `ABOUT.md` ends with this repo's contribution path.
Every refusal message is actionable, so a careful reader recovers. But a
page whose only job is to show the sequence teaches one that fails at two
of its three steps, and the `ABOUT.md` command fails at its first.

The rot also came from the engine side. Neither of the two engine fixes
touched these pages, and until this card nothing in the suite executed a
documented command, so the next verb to tighten would have broken the
walkthroughs the same way. This is the doc-accuracy family's shape, and this card advances
its umbrella,
[doc-accuracy-guards-are-opt-in-per-claim-and-new-doc-facts-keep-missing-them](../doc-accuracy-guards-are-opt-in-per-claim-and-new-doc-facts-keep-missing-them/).
That card's `log.md` records what this instance adds to its scope question.

A fix pushed by the bot will not reach the served pages while
[website-never-redeploys-after-bot-pushes-so-doc-fixes-stay-unpublished](../website-never-redeploys-after-bot-pushes-so-doc-fixes-stay-unpublished/)
is open. A human push or a manual Pages dispatch publishes it.

## Fix (applied)

The refusals are recorded decisions (the two cards linked above), so the
pages changed, not the verbs:

- `ABOUT.md` § Contributing: `uv run goc new my-card-title --gate none
  --summary "what + why"`, then one sentence: titles are lower-kebab-case,
  the claim refuses a card with no summary, `goc done` refuses one left at
  the default `decision` gate, and `--gate none` is dropped only when a
  maintainer should decide first.
- `CONTRIBUTING.md` § Working with the deck, `goc.md` § Daily commands and
  `site/llms.txt` § Daily commands: the block files with `--gate none
  --summary "..."`. A paragraph under the `CONTRIBUTING.md` and `llms.txt`
  blocks names both preconditions and the `goc decide` line that lowers a
  default gate. A card the reader files in order to work on it needs no
  human gate.
- `goc.md`: the "By hand" bullet files with both flags and says what the
  claim and the close each need. The `goc done` row names the gate beside
  the DoD. The `goc new` row names `--summary` and the `decision` default,
  and the `goc status` row says that claiming a draft needs its summary.
- `goc/engine.py` (`_cmd_new`): run without `--summary`, the hint says to
  add a one-line `summary:` and names `goc status <title> active`, `goc
  publish` and `goc done` as the verbs that refuse the draft without one.
  With `--summary` it is unchanged.
- Guard: `tests/test_published_walkthroughs_run_as_written.py`.
  `PublishedWalkthroughsRunAsWrittenTest` globs root-level markdown and
  `site/` (no hand-kept page list) and parses every inline `goc new <title>`
  example and every code block that files a card, markdown or HTML. It runs
  them in a scratch deck, doing only what the pages and the hint ask in
  between. Its second test feeds the pre-fix sections verbatim and requires
  the seven refusals, so the extraction cannot go quiet unnoticed.
  `GocNewSummaryHintTest` reads the verbs off the hint, checks that each one
  refuses the summary-less draft, and checks that adding the line as the hint
  says makes the claim succeed.

Out of scope: the `deck/` abbreviation in the same `ABOUT.md` paragraph. It
belongs to the open decision on
[shipped-docs-abbreviate-the-deck-path-to-a-root-install-no-longer-creates](../shipped-docs-abbreviate-the-deck-path-to-a-root-install-no-longer-creates/).
