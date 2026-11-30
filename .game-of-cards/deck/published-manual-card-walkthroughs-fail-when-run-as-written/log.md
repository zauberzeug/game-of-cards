## 2026-11-30T00:59:38Z — Filed by audit-deck

Found while checking contributor-facing docs against the CLI. `ABOUT.md:94`
still carries the `goc new "card title"` example that
[manual-new-examples-use-invalid-card-titles](../manual-new-examples-use-invalid-card-titles/)
closed against. The sweep for the same shape found no other quoted
`goc new` example. Running the new → claim → close blocks of
`CONTRIBUTING.md`, `goc.md` and `site/llms.txt` found the two stalls.

- Evidence: `reproduce.py` exits 1 with seven refused commands on
  `3edc7e7e`. A control lifecycle filed with `--gate none --summary`
  completes. Against a scratch copy of the pages with both fix shapes applied,
  the script exits 0.
- History: the title example moved `README.md` → `ABOUT.md` in `e6dece2e`
  the morning of 2026-05-05, and the closing fix `2b40e9c7` edited only
  `goc.md`. The close step broke on 2026-05-30 (`2560e7e8`). The claim step
  broke on 2026-10-06 (`cf12dd7b`).
- Gate `none`: the refusals are recorded decisions on two closed cards, so
  the fix is on the pages and in the `goc new` hint, not in the verbs.
- Wired: advances
  [doc-accuracy-guards-are-opt-in-per-claim-and-new-doc-facts-keep-missing-them](../doc-accuracy-guards-are-opt-in-per-claim-and-new-doc-facts-keep-missing-them/)
  as its fortieth instance. A forward pointer was added to the closed card.
- Dedup: no open, done or disproved card covers `ABOUT.md`'s `goc new`
  example after its closure, or any of the three lifecycle blocks.
  `ContributorGuideAccuracyTest` guards seven other `CONTRIBUTING.md` claims
  but not its deck walkthrough.

## 2026-11-30T04:41:16Z — Closure

- **What changed**: the pages, not the verbs (both refusals are recorded
  decisions). `ABOUT.md` § Contributing, `CONTRIBUTING.md` § Working with the
  deck, `goc.md` ("By hand" bullet, § Daily commands block, the `new` /
  `status` / `done` rows) and `site/llms.txt` § Daily commands now file with
  `--gate none --summary "..."` and name the summary and gate preconditions.
  `goc/engine.py` `_cmd_new`: without `--summary` the hint says to add a
  one-line `summary:` and names `goc status <title> active`, `goc publish` and
  `goc done` as refusing the draft without one (all three do; the card named
  two). Guard: `tests/test_published_walkthroughs_run_as_written.py`.
- **Verification**: `reproduce.py` exits 0 ("ok: every documented goc command
  runs as written"; it exited 1 with seven refusals at filing). The guard ran
  22 live-page commands (3 card-filing blocks, 3 inline `goc new` examples)
  with 0 refusals, and 7 of 7 refusals on the verbatim pre-fix fixture. Three
  ad-hoc mutations of the live pages were each caught: an uppercase title, a
  dropped `--summary` and a dropped `--gate none`.
- **Audit**: no rubric configured; mechanical fix
- **Project impact**: the served copies of `ABOUT.md`, `goc.md` and
  `/llms.txt` update only on a human push or a manual Pages dispatch while
  [website-never-redeploys-after-bot-pushes-so-doc-fixes-stay-unpublished](../website-never-redeploys-after-bot-pushes-so-doc-fixes-stay-unpublished/)
  is open. `CONTRIBUTING.md` is live on GitHub as soon as it is pushed.
- **Tests**: 1544 passed / 0 failed (`uv run python -m unittest discover -s tests`);
  `uv run goc validate` exit 0.
- **Records updated**: the closed predecessor
  [manual-new-examples-use-invalid-card-titles](../manual-new-examples-use-invalid-card-titles/)'s
  post-close section now records the fix and the replacement guard. The
  umbrella's instance row names the guard, with a journal entry there.
- **Left as found**: the closed predecessor's own `reproduce.py` (stale file
  list, vacuous runtime half) is now redundant. The new test is the guard.

## Closure verification (2026-11-30T04:41:23Z)

### Layer-3 (GoC DoD)

- [x] advanced-by-closed — no advanced_by edges
- [x] dod-100-percent — 6/6 ticked
- [x] log-md-closure-entry — '## 2026-11-30T04:41:16Z — Closure' present
