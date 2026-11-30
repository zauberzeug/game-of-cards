---
title: unparseable-config-yaml-is-silently-ignored-and-auto-commit-turns-back-on
summary: "load_deck_config() turned any parse failure of .game-of-cards/config.yaml into {} without a word, so a file the vendored parser rejects (a leading --- marker, a folded > scalar — both valid YAML) silently restored every default: auto_commit: false started committing, closure_on_integration: true was switched off, goc attest reported that no closure checks were configured, a linked worktree lost its shared deck and goc upgrade vendored skills into a plugin-mode repo. Fixed: an unreadable or non-mapping config raises DeckConfigError naming the file, line and reason, and goc refuses every verb with it (exit 2) before anything is written."
status: done
stage: null
contribution: high
created: "2026-11-30T01:05:56Z"
closed_at: "2026-11-30T05:04:15Z"
human_gate: none
advances: []
advanced_by: []
tags: [bug, api-contract]
definition_of_done: |
  - [x] TDD: reproduce.py writes the shipped config template with a leading `---` and `workflow.auto_commit: false` into a scratch git deck, then shows `load_deck_config()` returning `{}`, `goc status <t> active` committing, and `goc attest` reporting empty check lists. It exits 1 before the fix (drop `unverified` then), or the recipe disproves the hypothesis and the card flips to `disproved`.
  - [x] TDD: a config.yaml the parser rejects is reported (file, line, reason) instead of being replaced by defaults, on every verb whose behaviour it changes (auto-commit, closure_on_integration, attest, worktree_deck)
  - [x] PROCESS: `uv run python -m unittest discover -s tests` and `uv run goc validate` pass
worker: {who: "claude[bot]", where: main}
---

# An unparseable config.yaml is silently ignored and auto-commit turns back on

## Location

As filed, before the fix (§ Fix names the functions that replace this code):

- `goc/engine.py:6427-6431` (`load_deck_config`, defined at `goc/engine.py:6416`).
- Consumers of the `{}` it returns: `goc/engine.py:6232` (auto-commit),
  `goc/engine.py:6253` (closure_on_integration), and the attest refusal at
  `goc/engine.py:6863`. `_shared_deck_request` (`goc/engine.py:134-139`)
  swallows the same error for `worktree_deck: shared`.

## Hypothesis (verbatim quote)

```python
            try:
                data = yaml.safe_load(path.read_text())
            except Exception:
                return {}
            return data if isinstance(data, dict) else {}
```

The comment above it calls this deliberate: "A parse error is likewise
coerced to {} so a malformed config surfaces as "no config" rather than a raw
traceback." But "no config" is not inert. Each consumer applies its own
default. `_coerce_config_bool(workflow.get("auto_commit"), default=True)` turns
auto-commit back on, `closure_on_integration` falls back to off, and attest
finds both check lists empty. Nothing is printed.

`yaml` here is the vendored `yaml_lite`, which rejects valid YAML outside its
subset. Confirmed in isolation on `3edc7e7e`: a config starting with `---`
raises `ParseError: line 1: '---' is not a valid 'key: value' mapping entry`.
A folded `description: >` in a `layer_2_project_dod` entry raises
`ParseError: line 6: folded scalars (>) not supported`. A strict YAML parser
accepts both files.

## Why it matters

Take a user who turned auto-commit off or closure_on_integration on, and
then edited config.yaml in a way the vendored parser rejects. They get the
opposite behaviour with no signal. `goc validate` stays green. The attest
refusal says the check lists are empty, which points away from the parse
error. The closed card
[load-deck-config-crashes-on-non-mapping-config-yaml](../load-deck-config-crashes-on-non-mapping-config-yaml/)
introduced the swallow to stop tracebacks and did not weigh what the
defaults do downstream. Related:
[misspelled-workflow-config-boolean-silently-turns-the-feature-on](../misspelled-workflow-config-boolean-silently-turns-the-feature-on/)
(one key misread, where here the whole file is lost) and
[unguarded-loader-callsites-keep-spawning-non-dict-shape-guard-fixes](../unguarded-loader-callsites-keep-spawning-non-dict-shape-guard-fixes/)
(its Approach A, a warning loader, would cover this callsite).

## Verification

`reproduce.py` runs the recipe below in a scratch git deck against the
checked-out engine, with a control. Before the fix it exits 1:
`load_deck_config()` returned `{}`, `goc status alpha-card active` exited 0
and committed (1 → 2 commits) with nothing on stderr, and `goc attest`
reported "no closure checks configured" for a file that configures three.
The control, the same config without `---`, printed the "auto_commit is
disabled" note and made no commit. After the fix it exits 0.

## Fix

`_read_config_file` is now the one reader of a config.yaml. It raises
`DeckConfigError` naming the file, the parser's line and the reason when the
file does not parse, does not decode, or parses to something other than a
mapping. An empty or comment-only file still reads as `{}`.
`load_deck_config` and the shared-deck opt-in (`_shared_deck_request`) both
go through it.

- `cli()` asks `_unreadable_config_error()` before any verb runs and
  refuses with exit 2 (`refuse_unreadable_config`). It cannot refuse later:
  a mutating verb reads `auto_commit` only after its write, so failing there
  would leave the card changed and uncommitted. The read views are refused
  too. In a linked worktree every verb resolves its deck through the file,
  and one refusal point needs no list of exempt verbs to drift. This mirrors
  the dual-tree refusal. `goc --help` still runs, because argparse answers it
  first.
- Roots are resolved on import, where raising would make every command a
  traceback. So `_import_time_project_roots` falls back to the plain walk
  and keeps the error, and `cli()` refuses on it. That covers a linked
  worktree whose primary config, the one deciding `worktree_deck: shared`,
  does not parse.
- The console script (`goc.cli.main`) catches `DeckConfigError` too, for
  `goc install` / `goc upgrade`, which bypass `cli()`. `goc upgrade` reads
  `skills_source` there. Before the fix it fell back to `auto` and vendored
  `.claude/skills/` into a plugin-mode repo.
- A non-mapping config used to be coerced to `{}` by
  [load-deck-config-crashes-on-non-mapping-config-yaml](../load-deck-config-crashes-on-non-mapping-config-yaml/).
  It now raises the same error. A scalar config was already a parse error,
  and a list config loses every setting just the same.
- The hooks keep their own text reader and still never fail. For the
  unparseable shapes the agreement test pins, they resolve no shared deck,
  which is the engine's import-time fallback.

Regression tests: `tests/test_unreadable_config_is_refused.py` covers the
claim, `done` under `closure_on_integration`, attest, the linked worktree,
the read views and `validate`, a non-mapping file, `upgrade`, and an empty
config as the control. `tests/test_load_deck_config_non_mapping.py` and the
hook agreement test in `tests/test_project_root_from_subdirectory.py` now
pin the raise.

## Falsification recipe

1. In a scratch git repo, copy `goc/templates/game_of_cards/config.yaml` to
   `.game-of-cards/config.yaml`, set `workflow.auto_commit: false`, and
   prepend a `---` line.
2. `goc new alpha-card --gate none --summary x`, author it, then
   `goc status alpha-card active`. The hypothesis holds if a commit is made
   and no message names config.yaml.
3. `goc attest alpha-card --non-interactive`. It holds if attest reports
   empty check lists.
4. Control: drop the `---` line. The "auto_commit is disabled" note appears
   and no commit is made.

If step 2 prints a parse warning or makes no commit, flip the card to
`disproved`.
