---
id: docs
title: Documentation standard plugin (luismc-docs)
apps: [luismc-docs]
topics: [docs, hooks]
status: live
version: 1.21.0
owner: agents
type: reference
code:
  - claude/plugins/docs/**
  - claude/plugins/docs/tests/test_ds_enforcement.py
last_verified: 2026-11-29
---
# Documentation standard plugin (luismc-docs)

The normative rules are in [DOCSPEC](../../../claude/plugins/docs/references/docspec.md). This page says what the plugin does and how it is proven. It does not copy the rules.

## 1. In one paragraph

`luismc-docs` puts a project's documents where each reader expects them and keeps them true to the code. It lays out `docs/`. It builds an offline site with search. It folds one-line change notes into one version per release. It checks links, `Source:` lines and freshness. It warns the coding agent when code changed without its docs. It also holds the project record and artifacts (see [Project artifacts](../artifacts/spec.md)) and the `spec-new` and `spec-check` skills (see [Spec authoring and checking](../specs/spec.md)).

## 2. Why

Documents scatter and go stale. They pile up as briefs and reports that nobody rereads. A person cannot tell which page is true. DOCSPEC (sections 0.1 and 2) sets the layout and the checks. The plugin makes them mechanical.

Goals: one layout for every project, no server to browse it, checks that a gate can enforce, and nothing specific to one project.

Non-goals: the content of a project's docs, publishing to a web host, and how work is delivered.

## 3. How it works

```mermaid
flowchart LR
  setup[docs_setup.py<br/>init, migrate, move-record] --> docs[(docs/)]
  docs --> index[docs_index.py build]
  index --> site[docs/index.html<br/>_site, llms.txt, feature index]
  branch[Branch with a change] --> note[docs_fold.py note]
  note --> fold[docs_fold.py fold<br/>one version per release]
  fold --> docs
  docs --> check[docs_check.py]
  code[(Code)] --> check
  check --> gate{errors?}
  hooks[SessionStart and Stop hooks] -.->|remind, warn only| agent[Coding agent]
```

1. `docs-setup` lays out a new repo, or moves an existing one with `git mv` (dry run first).
2. The agent writes feature specs with `feature-spec-new`.
3. `docs-index` builds the site and the generated files.
4. `docs-note` adds one change note per task. The release fold turns the notes into a version row.
5. `docs-check` runs on every branch gate. The hooks only remind.

`docs-setup` and `design-system-setup` follow the setup pattern (plan first, do the work after a yes, one line per step, a summary with Done, Left for you and What you can do now, safe to run again). See [the setup skills guide](../../guides/setup-skills.md) for a flow of each.

Skills: `docs-setup`, `feature-spec-new`, `docs-index`, `docs-check`, `docs-note`. Scripts: `docs_setup.py`, `docs_index.py`, `docs_fold.py`, `docs_check.py`, `docs_work.py`, `docs_lib.py`, `hook_stop_docs.py`, `hook_session_start_docs.py`.

## 5. Functional requirements

**R5.1** — `docs_setup.py migrate` prints a plan and changes nothing unless `--apply` is given. With `--apply`, it moves files with `git mv`, rewrites relative links and never deletes a file (DOCSPEC R9.1 to R9.3).

**R5.2** — `docs_setup.py migrate` run twice changes nothing the second time. A move whose target exists is skipped and kept (DOCSPEC R9.3).

**R5.3** — `docs_setup.py init` creates the layout in a repository that has none. It never overwrites a file (DOCSPEC R9.7).

**R5.4** — `docs_setup.py move-record` moves the artifacts record to `record_dir` and points the artifacts plugin at it (DOCSPEC R9.6).

**R5.5** — `docs_index.py build` writes `docs/index.html`, one page per lasting doc, `features/index.md`, `decisions.md`, `docs-map.json` and `llms.txt`. The output is deterministic. It opens from `file://` (DOCSPEC R6.1 to R6.3).

**R5.6** — `docs_index.py build` does not index `docs/work/`, `docs/_site/` or change notes (DOCSPEC R6.7).

**R5.7** — `docs_index.py check` reports a stale generated file (DOCSPEC R6.3).

**R5.8** — `docs_fold.py note` refuses an unknown doc, a duplicate and a multi-line note (DOCSPEC R7.1, R7.2).

**R5.9** — `docs_fold.py fold` bumps each doc's version once per release, using the highest change. It writes one version row and deletes the folded notes. `--dry-run` changes nothing (DOCSPEC R7.3, R7.4).

**R5.23** — After a real fold (not `--dry-run`, no error), `docs_fold.py fold` runs `project_artifacts.py pending --json`. If Full Progress is listed, it prints the publish steps (settle, `pending --json --refresh`, publish, `mark-published`, commit). A failed check stays quiet and never fails the fold (DS252).

**R5.9a** — A doc with a `**Version:** X.Y.Z` line and no `version:` front matter is folded in place. The fold bumps that line, adds a row only to an existing `## Versions` or `## Change log` table, and adds no front matter. A doc with both a front matter `version:` and a `**Version:**` line is refused. Test: `claude/plugins/docs/tests/test_dl243_version_line.py`.

**R5.10** — `docs_check.py` reports layout, front matter, link, image, `Source:`, test-path, version-table, generated-file, map and `docs/work/` findings. It exits 1 on any error (DOCSPEC R8.1).

**R5.11** — `docs_check.py` warns on stale or missing `last_verified`, code newer than its doc, and a spec with no diagram. `--strict` turns warnings into failures (DOCSPEC R8.2).

**R5.11a** — The "code newer than its doc" warning (T2) gives the same result on a developer machine, in CI and on a pull request merge ref. It compares UTC dates of the last non-merge commit for the code and for the doc, so a commit's time zone and a merge commit dated "now" change nothing. On a shallow clone the dates are wrong, so T2 is skipped and one info line goes to stderr; fetch full history to run it.

**R5.11b** — `docs_fold.py note` sets the doc's `last_verified` to today, because a change note says the author checked the doc. That clears T2 for a change that touched only shared code. Proof: `claude/plugins/docs/tests/test_dl421_dl422.py`.

**R5.12** — `docs_work.py guard` exits 1 when a branch adds files under `docs/work/`. `strip` and `summaries` serve the join step (DOCSPEC R10.2, R10.3). `strip --apply` deletes `docs/work/` from the working tree and prints the `git commit` command; it never commits (owner decision C4). `docs_check.py` runs the same guard (W1) only at the ready-PR gate: `--ready`, `DOCS_GATE=ready`, or a GitHub pull request that is not a draft.

**R5.13** — The Stop hook prints a warning, never a block, when mapped code changed without docs. The SessionStart hook adds the docs rule. Both do nothing without `docs/docs.json`. Both fail open on error (DOCSPEC R8.7).

**R5.14** — `design_system.py components` copies the opt-in React and TypeScript templates (`DatePicker`, `TimePicker` with units `h`, `hm` or `hms`, `NumberKeypad`) with their unit tests, never overwrites a file, and adds one numbered section per component to `next-version/components.md` with one `CHANGES.md` entry. It adds each component's words to the "Component words" table of `content.md`, with no duplicates. A rerun adds nothing. The gallery draws the three components. The templates use tokens only, and their tests pass and typecheck in a fresh project (DOCSPEC R15.10).

**R5.15** — The design-system starter has rule UX-56: dates use the date picker, times the time picker, and the number keypad only counts, measures and codes; never a native date, time or number input. The enforcement kit has a raw-inputs guard that fails on `type="date"`, `"time"`, `"datetime-local"` and `"number"` and honours its known list (DOCSPEC R15.11).

**R5.16** — Every page the plugin generates shows `luismc-docs X.Y.Z` in the top right of its header with a flag: green `latest`, amber `update: X.Y.Z` when a newer version is published, or neutral `latest: unknown`. The state is judged at build time from the local marketplace clone (`~/.claude/plugins/marketplaces/<name>/`); the network is never read. One module, `gen_badge.py`, serves every renderer: the site (`docs/index.html` and `_site`), the design-system gallery and the record pages. `features/index.md`, `decisions.md` and `llms.txt` get one header line, `Generated by luismc-docs X.Y.Z (state)`. The freshness checks (`docs_index.py check`, `docs_check.py` G1, and the record's INV-3) ignore that line and the flag, so a build with a clone and one without agree. A feature spec made from the template gets `generator: luismc-docs X.Y.Z`; an existing spec is never rewritten.

**R5.17** — Every generated page uses the default page, surface, ink and line colours of `design/default-design.css`, in light and dark. A project's `design.css` may change accents only: its `--paper`, `--surface`, `--surface-2`, `--ink`, `--ink-muted`, `--rule`, `--rule-strong` and size tokens are dropped when the page is drawn, and the token check warns that they are ignored. The site and the gallery use the same page colours.

**R5.18** — Font sizes in the plugin's pages are 0.81 times the original ones (DL239 took 0.9, DS289 another 0.9, so the pages read as they did at 90% browser zoom): the body base is 12.96px, the root `html` is `font-size: 90%` so every `rem` size scales too (DL239 scaled only the body, which `rem` sizes ignore), and px and `clamp()` sizes are scaled. Pages drawn in a project's design-system gallery keep that project's own size tokens.

**R5.19** — The React and TypeScript picker templates (`DatePicker`, `TimePicker`, `NumberKeypad`, their logic files, tests and `test-dom.ts`) compile with `tsc --noEmit` under `strict`, `exactOptionalPropertyTypes`, `noUncheckedIndexedAccess`, `noImplicitOverride` and `noPropertyAccessFromIndexSignature`, and pass typescript-eslint `recommendedTypeChecked` and react-hooks `recommended` with `reportUnusedDisableDirectives` on. They carry no `eslint-disable` for `react-hooks/exhaustive-deps`. Behaviour and rendered output are unchanged (DL331).

**R5.20** — The design-system starter holds the default for install and update windows (DU13, owner decision 18 Nov): rules UX-62 to UX-65, a component "Update window" (35) and a component "Installer artwork" (36), both citing the rules. The templates are in `templates/design-system/components/windows-installer/`: a Node script that reads the token file and writes the two WixUI bitmaps (493x58 and 493x312, token colours only), a WiX snippet that wires them, and a PowerShell update window with a `-LayoutCheck` switch that exits non-zero when a control is clipped or a button is off-window at 100%, 150% and 200% text scale. The update template has no message box and no fixed pixel height on content controls. The `design-system-setup` skill names this default where it lists what the starter holds. The gallery draws both components.

**R5.23a** — The design-system templates hold the lifecycle parts (React `UpdateBanner`, `UpdatesCard`, `UpdateHistory`, `RemoteUpdate`, `RemoveDialog`, `FleetRows`; Rust question window and tray menu models) and guards: the DS234 guards A to E (rendered layout at 360, 393, 1300 and 1800 px with focus glow counted, no raw px in margin, padding or gap, one component per layout role, dated `none yet`, a spec that cites a rule names its test) and the lifecycle guards LC-22, LC-23, LC-24, LC-30 and LC-34 (DOCSPEC R15.22 to R15.24; LC-34 with UX-69: a notification has no action buttons).

## 6. Non-functional requirements

**R5.21** — `schemas/lifecycle.schema.json` and the starter `templates/design-system/lifecycle/` (`lifecycle.json`, `words.json`) hold the install, update and remove contract of a project with a local app (DOCSPEC R15.13, R15.14). `lifecycle_check.py validate` runs LC-1; `lifecycle_check.py setup --local-app yes` writes the starter into `next-version/` once and never overwrites; with `no` it writes nothing. The `design-system-setup` skill asks whether the project has a local app and runs it.

**R5.22** — The words-lint guard templates (`words-lint-typescript-vitest`, `words-lint-rust`, `words-lint-go`, `words-lint-python`) check LC-2 and LC-31 against the project's words table (DOCSPEC R15.15).

**R5.24** — `design_system.py verify` and the guard templates block from adoption (DOCSPEC R15.25): a numbered version without a complete `approvals.json` record (DS7), an enforced version without an implementation approval (DS8), and a gallery whose source stamp is stale (DS9; an error on a release branch or with `--release` or `DESIGN_GATE=release`, a warning on a task branch). A project's own generator keeps the same stamp or sets `design_gallery_digest_command` in `docs.json`. `approve-implementation vN --as-live --evidence TEXT` records a version that is already live. Each message names its fix command.

**R5.25** — The wizard behaviour guard (`wizard-behaviour.ts`) has the rule `step-bar-more-for-one`: a step bar that collapses steps never says "+ 1 more" for a single hidden step, because the one step fits where the label sits. The driver reads `stepBar: { hidden, moreLabel }` from the DOM; "+ 2 more" and up pass. The harness self-test plants the breach (DS244).

**R5.26** — `design_system.py visuals` prints, for each UX or CORE rule a feature spec cites with no existing test on its line or on a `Proof:` line, the line to add: `Proof: UX-n <test path>`. It is the same check as the citation guard, so the author fixes it before CI does. Proof: `claude/plugins/docs/tests/test_dl421_dl422.py`.

**R5.27** — Implements DL-128 for `docs_fold.py` (DS274). The record is `<record_dir>/registry.json` (default `docs/project`, ARTIFACTSPEC R4.37). `pending` is unchanged. Tests: `claude/plugins/docs/tests/test_ds274_fold_release.py`.

**R6.1** — The scripts use only the Python standard library and run on Python 3.9 or later (DOCSPEC R12.4).

**R6.2** — The checks read Markdown, JSON, git and named paths only. They run a project command only for `generated_reference` (DOCSPEC R8.4).

## 7. Design

```mermaid
flowchart TB
  lib[docs_lib.py<br/>front matter, links, globs, config] --> setup[docs_setup.py]
  lib --> index[docs_index.py]
  lib --> fold[docs_fold.py]
  lib --> check[docs_check.py]
  lib --> work[docs_work.py]
  index --> check
  lib --> hs[hook_stop_docs.py]
  lib --> hss[hook_session_start_docs.py]
  hooks[hooks/hooks.json] --> hs
  hooks --> hss
  tpl[templates/] --> setup
  vendor[vendor/mermaid.min.js] --> index
```

Settings live in the project's `docs/docs.json` (DOCSPEC R12.3). The plugin works without the delivery or artifacts plugins (DOCSPEC R12.2). Mermaid 11.4.1 is committed, so diagrams render offline.

## 8. Failure modes

- Hooks fail open. An error or a missing `docs/docs.json` means no output. The gate blocks, not the hook.
- `docs_check.py` fails closed: any error exits 1.
- Missing Mermaid copy: a block shows as readable source, with a note.
- A move collision: the file is kept. The run exits 2.

## 9. How it is proven

| Requirement | Test |
|---|---|
| R5.1, R5.2, R5.3, R5.4 | `claude/plugins/docs/tests/test_setup.py` |
| R5.5, R5.6, R5.7 | `claude/plugins/docs/tests/test_index.py` |
| R5.8, R5.9 | `claude/plugins/docs/tests/test_fold.py` |
| R5.23 | `claude/plugins/docs/tests/test_ds252_fold_stale_notice.py` |
| R5.27 | `claude/plugins/docs/tests/test_ds274_fold_release.py` |
| R5.10, R5.11 | `claude/plugins/docs/tests/test_check.py` |
| R5.12 | `claude/plugins/docs/tests/test_work.py`, `claude/plugins/docs/tests/test_ds193_strip.py`, `claude/plugins/docs/tests/test_check.py` |
| R5.13 | `claude/plugins/docs/tests/test_hooks.py` |
| R5.14 | `claude/plugins/docs/tests/test_components.py`, `claude/plugins/docs/tests/test_ds_guard_templates.py` |
| R5.15 | `claude/plugins/docs/tests/test_components.py`, `claude/plugins/docs/tests/test_ds_guard_templates.py` |
| R5.16, R5.17, R5.18 | `claude/plugins/docs/tests/test_dl239_badge_colour_fonts.py` |
| R5.19 | `claude/plugins/docs/tests/test_dl331_picker_strict.py` |
| R5.20 | `claude/plugins/docs/tests/test_du13_install_update.py`, `claude/plugins/docs/tests/test_design_system.py` |
| R5.21, R5.22 | `claude/plugins/docs/tests/test_ds235a_lifecycle_contract.py` |
| R5.23a | `claude/plugins/docs/tests/test_ds235b_guards.py`, `claude/plugins/docs/tests/test_ds235b_parts.py` |
| R5.24 | `claude/plugins/docs/tests/test_design_system.py`, `claude/plugins/docs/tests/test_ds_guard_templates.py` |
| R6.1, R6.2 | `claude/plugins/docs/tests/test_lib.py` |

Run: `python3 -I -m unittest discover -s claude/plugins/docs/tests`.

## 10. Decisions

| ID | Question | Chosen | Date |
|---|---|---|---|
| 0001-docs-rewrite | Rewrite every doc to DOCSPEC? | Yes, requirement IDs kept | 2026-10-31 |

The standard's own decision table is DOCSPEC D1 to D15.

## 11. Not built yet

NOT YET IMPLEMENTED: U1 as an error (it is a warning until the owner decides). `test_lib.py` proves R6.1 and R6.2 only in part. No test checks the Python 3.9 floor.

## 12. Code map

Source: claude/plugins/docs/references/docspec.md
Source: claude/plugins/docs/scripts/docs_setup.py
Source: claude/plugins/docs/scripts/docs_index.py
Source: claude/plugins/docs/scripts/docs_fold.py
Source: claude/plugins/docs/scripts/docs_check.py
Source: claude/plugins/docs/scripts/docs_work.py
Source: claude/plugins/docs/scripts/docs_lib.py
Source: claude/plugins/docs/scripts/hook_stop_docs.py
Source: claude/plugins/docs/scripts/hook_session_start_docs.py
Source: claude/plugins/docs/hooks/hooks.json
Source: claude/plugins/docs/templates/feature-spec.md

## Versions

Written by the release fold. Do not edit by hand.

| Version | Date | Release | What changed | Tasks |
|---|---|---|---|---|
| 1.21.0 | 2026-11-29 | RELEASE-216 | docs_fold.py is the one change-note tool: it gains check, and fold and pending take --shipped or --config for shipped spec and plugin notes (D357). The fold keeps the newest 20 change-log or Versions rows and moves the oldest to a history file beside the doc (D360, DOCSPEC R7.7). | DS333 |
| 1.20.0 | 2026-11-29 | RELEASE-215 | The docs hook scripts are renamed to hook_stop_docs.py and hook_session_start_docs.py (D355). A replaced doc is deleted, not archived (D364): setup no longer creates or fills docs/archive/, and a design-system version deleted with `retired` in approvals.json is not a gap. An existing docs/archive/ still passes the check. | DS330 |
| 1.19.2 | 2026-11-29 | RELEASE-213 | R5.27 cites DL-128 and names record_dir; the summary drops the old plugin names. | DS324 |
| 1.19.1 | 2026-11-27 | RELEASE-211 | Test paths only: the tests that lived in tools/ now sit in their plugin's tests/ folder (DS307). No requirement changes. | DS307 |
| 1.19.0 | 2026-11-27 | RELEASE-210 | docs_work.py strip --apply deletes docs/work/ and prints the git commit command instead of committing (owner C4); docs_check.py runs W1 only at the ready-PR gate (R5.12). The second R5.23 is R5.23a. The vitest shim moves to claude/plugins/docs/tests/fixtures/ (S3). | DS304 |
| 1.18.0 | 2026-11-27 | RELEASE-208 | Fonts in every page the docs plugin renders are 90% of the DL239 sizes; the root now carries the scale, so rem sizes shrink too (R5.18). | DS289 |
| 1.17.1 | 2026-11-26 | RELEASE-203 | The artifacts spec gains R5.41a and R5.42c: a Running or Waiting release has phases or a --no-phases reason. | DS278 |
| 1.17.0 | 2026-11-26 | RELEASE-202 | R5.27: fold --release folds only the notes of that release's tasks; --all folds every note (DL-128). | DS274 |
| 1.16.2 | 2026-11-26 | RELEASE-199 | The lifecycle schema and template allow `inputs` on each target and a `no_target` list (DL-125). | DS269 |
| 1.16.1 | 2026-11-26 | RELEASE-200 | The rule hook marks delivery per repository, so worktrees do not repeat it. | DS271 |
| 1.16.0 | 2026-11-26 | RELEASE-194 | Full Progress shows a CI waste badge from the CI runs file (R5.34 of the artifacts feature). | DS258 |
| 1.15.2 | 2026-11-26 | RELEASE-193 | Full Progress agents badge splits running and total agents into local and cloud.<br>CI badge counts fixed failures apart. | DS265, DS266 |
| 1.15.1 | 2026-11-26 | RELEASE-184 | R1 lists DL-50 and DL-51 as removed delivery rule IDs. | DL418 |
| 1.15.0 | 2026-11-26 | RELEASE-191 | The docs plugin renders Full Progress section 0 as status badges plus a generated What is happening list (artifactspec R5.61 to R5.63). | DL429 |
| 1.14.1 | 2026-11-26 | RELEASE-190 | R1 skips pinned tool checkouts, agent worktrees and the .delivery state. Touches claude/plugins/docs/.claude-plugin/plugin.json. | DL430 |
| 1.14.0 | 2026-11-26 | RELEASE-189 | Full Progress shows the release tree and table whenever any release is open. Touches claude/plugins/docs/.claude-plugin/plugin.json. | DL428 |
| 1.13.0 | 2026-11-26 | RELEASE-187 | note sets last_verified (R5.11b); visuals prints missing Proof lines (R5.26). | DL420 |
| 1.12.1 | 2026-11-26 | RELEASE-183 | DS256: ARTIFACTSPEC adds R5.55 to R5.58 for the release tree (a PR carries its releases). | DS256 |
| 1.12.0 | 2026-11-25 | RELEASE-182 | The wizard behaviour guard adds step-bar-more-for-one: a step bar never says "+ 1 more" for one hidden step (R5.25). | DS244 |
| 1.11.0 | 2026-11-25 | RELEASE-180 | A real release fold prints the Full Progress publish steps when the page changed since its last publish. | DS252 |

Older rows are in [history.md](history.md).
