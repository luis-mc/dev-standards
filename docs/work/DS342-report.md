# DS342 report: one home per rule, artifacts feature spec

Status: done. ARTIFACTSPEC is the home of each rule (D359, D382).

## Applied

Files: `claude/plugins/docs/references/artifactspec.md`, `docs/features/artifacts/spec.md`,
`docs/architecture/changes/DS342-one-home-artifacts.md` (minor, names the docs `plugin.json`),
`docs/features/artifacts/changes/DS342.md` (from `docs_fold.py note`, patch).

ARTIFACTSPEC changes (same IDs unless marked new):

- R4.13: the read-only `gh` calls are `pr list`, `pr view`, `run list` and `run view` (from the code: `ci_live.py`, `hook_session_start_artifacts.py`, `hook_post_tool_use.py`). RX-S6.
- R5.11: `design set` and `check` refuse a `design.css` that lacks an accent token or its dark value, and name it (from f/art R5.11d).
- R5.29: every HTML page the plugin writes declares UTF-8 in its first 1024 bytes; the host keeps the tag (from f/art R5.17a).
- R5.37: the RELEASE-n lede warning, its text, and `render` printing it (from f/art R5.37a).
- R9.7: `CLAUDE_ARTIFACTS_NO_OPEN`, the three `--local` folder forms, no nested `full-progress/full-progress`, the command prints the folder (from f/art R5.9a).
- R5.55: `--pr` takes `N` or `#N`; an empty value clears a field (from f/art R5.26; the code's help says `""` clears).
- R5.56: the timeline and the table are sorted by Live ETA; a dependency comes first on a tie (from f/art R5.27).
- R5.58: the 4px left bar and the page font (from f/art R5.28; `render_artifacts.py:1789` draws `width="4"`).
- New R5.68, R5.69, R5.70: live CI runs, the release row runs, the task row runs (from f/art R5.39 to R5.41). RX-S6.
- New R6.16: default Expected by task type (from f/art R5.24; minutes match `DEFAULT_ETA_MINUTES`). RX-S6.
- R13.3: CI runs `project_artifacts.py check --no-render` on this repository's record, every invariant except INV-3 (D381). Rule only; the flag and the CI step are another task's.
- R9.13 already held the turn-end clause of f/art R5.20, so only the feature row changed.

Feature rows emptied, and the ARTIFACTSPEC ID that now holds each:

| Feature row | ARTIFACTSPEC |
|---|---|
| R5.2 | INV-1 |
| R5.3 | R7.2 |
| R5.5 | R7.4 |
| R5.6 | R7.1, R7.1a |
| R5.7 | R9.5 |
| R5.8 | R9.6 |
| R5.9 | R9.7 |
| R5.9a | R9.7 (the test env var stays as repo detail) |
| R5.10 | R9.8 |
| R5.11 | R5.41 |
| R5.11a | R5.45, R5.52 |
| R5.11b | R6.6 |
| R5.11c | R9.10, R9.11, R9.12 |
| R5.11d | R5.11 |
| R5.12 | R4.31 to R4.36 |
| R5.17a | R5.27, R5.29 |
| R5.37a | R5.37 |
| R5.20 | R9.13 |
| R5.24 | R6.16 |
| R5.26 | R5.55, R5.60 |
| R5.27 | R5.56 |
| R5.28 | R5.57, R5.58, R5.43 |
| R5.29 | R5.59 |
| R5.30 | R5.60 |
| R5.31 | R5.61 |
| R5.32 | R5.62 |
| R5.33 | R5.63 |
| R5.34 | R5.64 |
| R5.35 | R5.65 |
| R5.36 | R5.66 |
| R5.37 | R5.41a |
| R5.38 | R5.42c |
| R5.39 | R5.68 |
| R5.40 | R5.69 |
| R5.41 | R5.70 |
| R6.1 | R4.13 |
| R6.5 | R5.13 |

## Not applied

- R5.1 (one Full Progress; the first feature creates it): ARTIFACTSPEC has it only spread over §4.2 and the `feature-new` row of §7. No single row to cite. Left as is.
- R5.13 (`promote-to-spec`): only the §7 command table states it, no R-row. Left as is.
- R5.15 (`pending --refresh` renders first; the refusal names `render`): no ARTIFACTSPEC row says "renders first". Left as is; a candidate clause for R9.8 or R9.11.
- R5.16: a rule about this plugin's own `task-status-update` skill text. Stays (the phase names are in R5.40).
- R5.17 (generator badge, 0.9x fonts, latest flag outside INV-3): no ARTIFACTSPEC row found for the badge. Left as is.
- R5.25: already a citation of R8.19 with one line about `overdue-sweep`, which R8.19 names. Left as is.
- R6.2: DOCSPEC R12.4 and ARTIFACTSPEC §3.1 give two Python floors (RX-C6, owner decision). Left as is.
- R6.3, R6.4, R6.6: R6.3 partly matches R8.1/R8.2 and the §8.1 table, but "the watched head, not the checkout" is not stated there; R6.4 says "every hook" fails open, while R8.2 covers the after-command hook only; R6.6 (project zone, named on the page) is close to R5.5 but not the same text. No time left to pair them safely.
- R5.36 against R5.66 and R5.65: the feature row said "The render itself never runs git"; R5.65 says the render never runs git; R5.66 says `render` reads `git config --get`. The code reads `git config` (RX-C3). I made R5.36 a citation of R5.66, which matches the code, and did not touch the R5.65 sentence (not mine to reword; owner reads RX-C3).
- R5.58 says the figure is at most 880 wide; R5.43 says the `viewBox` is at least 960 units. Both were already in ARTIFACTSPEC. Not changed.

## Not mine

None.

## Tests run

- `spec_check.py` on ARTIFACTSPEC: 0 errors, 1 warning (the warning was there before).
- `docs_check.py`: 0 errors, 0 warnings.
- `change_notes.py check --config tools/change-notes.json`: ok.
- `tools/plugin_smoke.py`: 6 plugins, 0 failed.
- `ci_areas.py --branch-advice`: light.
- The spec-lint suites for the docs and artifacts areas, run as spec-lint runs them (`python3 -I`, `--no-mutants` where a suite takes it): `test_render_artifacts`, `test_project_artifacts`, `test_project_artifacts_hooks`, `test_artifacts_ar59/60/63/66/67`, `dp7`, `ds219`, `ds256`, `dl429`, `ds258`, `ds272`, `ds278`, `dl173`, `dl251`, `dl259`, `dl260`, `dl264`, `dl269`, `test_spec_check`: all exit 0. Also passed: three project-setup suites that were in the same block of the workflow.
- `test_ds295_live_ci.py` (not in spec-lint): exit 1 under `-I` (it imports a sibling test module), 9 tests OK without `-I`.
- Not run: mutation passes, Docker, branch CI (the advice says light).

Time box: the remaining rows (R5.1, R5.13, R5.15, R5.17, R6.2, R6.3, R6.4, R6.6) are listed under Not applied.

READY
