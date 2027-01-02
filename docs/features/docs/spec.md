---
id: docs
title: Documentation standard plugin (luismc-docs)
apps: [luismc-docs]
topics: [docs, hooks]
status: live
version: 1.25.3
owner: agents
type: reference
code:
  - claude/plugins/docs/**
  - claude/plugins/docs/tests/test_ds_enforcement.py
last_verified: 2027-01-02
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

**R5.1** — Implements DOCSPEC R9.1 to R9.3 (`docs_setup.py migrate`).

**R5.2** — Implements DOCSPEC R9.3 (a second `migrate` changes nothing).

**R5.3** — Implements DOCSPEC R9.7 (`docs_setup.py init`).

**R5.4** — Implements DOCSPEC R9.6 (`docs_setup.py move-record`).

**R5.5** — Implements DOCSPEC R6.1 to R6.3 (`docs_index.py build`). The output is deterministic.

**R5.6** — Implements DOCSPEC R6.7.

**R5.7** — Implements DOCSPEC R6.3 for `docs_index.py check`, which reports a stale generated file.

**R5.8** — Implements DOCSPEC R7.1 and R7.2 for `docs_fold.py note`. It refuses an unknown doc, a duplicate and a multi-line note.

**R5.9** — Implements DOCSPEC R7.3 and R7.4 for `docs_fold.py fold`.

**R5.23** — After a real fold (not `--dry-run`, no error), `docs_fold.py fold` runs `project_artifacts.py pending --json`. If Full Progress is listed, it prints the publish steps (settle, `pending --json --refresh`, publish, `mark-published`, commit). A failed check stays quiet and never fails the fold (DS252).

**R5.9a** — Implements DOCSPEC R7.8. Test: `claude/plugins/docs/tests/test_dl243_version_line.py`.

**R5.10** — Implements DOCSPEC R8.1 (`docs_check.py`).

**R5.11** — Implements DOCSPEC R8.2 (`docs_check.py` warnings, `--strict`).

**R5.11a** — The "code newer than its doc" warning (T2) gives the same result on a developer machine, in CI and on a pull request merge ref. It compares UTC dates of the last non-merge commit for the code and for the doc, so a commit's time zone and a merge commit dated "now" change nothing. On a shallow clone the dates are wrong, so T2 is skipped and one info line goes to stderr; fetch full history to run it.

**R5.11b** — Implements DOCSPEC R7.9. Proof: `claude/plugins/docs/tests/test_dl421_dl422.py`.

**R5.12** — Implements DOCSPEC R10.2 and R10.3 (`docs_work.py guard`, `strip`, `summaries`; owner decision C4).

**R5.13** — Implements DOCSPEC R8.7 (`hook_stop_docs.py`, `hook_session_start_docs.py`).

**R5.14** — Implements DOCSPEC R15.10 (`design_system.py components`). The templates' tests pass and typecheck in a fresh project.

**R5.15** — Implements DOCSPEC R15.11 (starter rule UX-56 and the raw-inputs guard).

**R5.16** — Every page the plugin generates shows `luismc-docs X.Y.Z` in the top right of its header with a flag: green `latest`, amber `update: X.Y.Z` when a newer version is published, or neutral `latest: unknown`. The state is judged at build time from the local marketplace clone (`~/.claude/plugins/marketplaces/<name>/`); the network is never read. One module, `gen_badge.py`, serves every renderer: the site (`docs/index.html` and `_site`), the design-system gallery and the record pages. `features/index.md`, `decisions.md` and `llms.txt` get one header line, `Generated by luismc-docs X.Y.Z (state)`. The freshness checks (`docs_index.py check`, `docs_check.py` G1, and the record's INV-3) ignore that line and the flag, so a build with a clone and one without agree. A feature spec made from the template gets `generator: luismc-docs X.Y.Z`; an existing spec is never rewritten.

**R5.17** — Every generated page uses the default page, surface, ink and line colours of `design/default-design.css`, in light and dark. A project's `design.css` may change accents only: its `--paper`, `--surface`, `--surface-2`, `--ink`, `--ink-muted`, `--rule`, `--rule-strong` and size tokens are dropped when the page is drawn, and the token check warns that they are ignored. The site and the gallery use the same page colours.

**R5.18** — Font sizes in the plugin's pages are 0.81 times the original ones (DL239 took 0.9, DS289 another 0.9, so the pages read as they did at 90% browser zoom): the body base is 12.96px, the root `html` is `font-size: 90%` so every `rem` size scales too (DL239 scaled only the body, which `rem` sizes ignore), and px and `clamp()` sizes are scaled. Pages drawn in a project's design-system gallery keep that project's own size tokens.

**R5.19** — The React and TypeScript picker templates (`DatePicker`, `TimePicker`, `NumberKeypad`, their logic files, tests and `test-dom.ts`) compile with `tsc --noEmit` under `strict`, `exactOptionalPropertyTypes`, `noUncheckedIndexedAccess`, `noImplicitOverride` and `noPropertyAccessFromIndexSignature`, and pass typescript-eslint `recommendedTypeChecked` and react-hooks `recommended` with `reportUnusedDisableDirectives` on. They carry no `eslint-disable` for `react-hooks/exhaustive-deps`. Behaviour and rendered output are unchanged (DL331).

**R5.20** — The design-system starter holds the default for install and update windows (DU13, owner decision 18 Nov): rules UX-62 to UX-65, a component "Update window" (35) and a component "Installer artwork" (36), both citing the rules. The templates are in `templates/design-system/components/windows-installer/`: a Node script that reads the token file and writes the two WixUI bitmaps (493x58 and 493x312, token colours only), a WiX snippet that wires them, and a PowerShell update window with a `-LayoutCheck` switch that exits non-zero when a control is clipped or a button is off-window at 100%, 150% and 200% text scale. The update template has no message box and no fixed pixel height on content controls. The `design-system-setup` skill names this default where it lists what the starter holds. The gallery draws both components.

**R5.23a** — Implements DOCSPEC R15.22 to R15.24 (lifecycle parts, DS234 guards A to E, lifecycle guards; LC-34 with UX-69: a notification has no action buttons).

## 6. Non-functional requirements

**R5.21** — Implements DOCSPEC R15.13 and R15.14. `lifecycle_check.py validate` runs LC-1. `lifecycle_check.py setup --local-app yes` writes the starter into `next-version/` once and never overwrites; with `no` it writes nothing. The `design-system-setup` skill asks whether the project has a local app and runs it.

**R5.22** — Implements DOCSPEC R15.15 (the words-lint guard templates).

**R5.24** — Implements DOCSPEC R15.25 (`design_system.py verify` and the guard templates).

**R5.25** — The wizard behaviour guard (`wizard-behaviour.ts`) has the rule `step-bar-more-for-one`: a step bar that collapses steps never says "+ 1 more" for a single hidden step, because the one step fits where the label sits. The driver reads `stepBar: { hidden, moreLabel }` from the DOM; "+ 2 more" and up pass. The harness self-test plants the breach (DS244).

**R5.26** — `design_system.py visuals` prints, for each UX or CORE rule a feature spec cites with no existing test on its line or on a `Proof:` line, the line to add: `Proof: UX-n <test path>`. It is the same check as the citation guard, so the author fixes it before CI does. Proof: `claude/plugins/docs/tests/test_dl421_dl422.py`.

**R5.27** — Implements DL-128 for `docs_fold.py` (DS274). The record is `<record_dir>/registry.json` (default `docs/project`, ARTIFACTSPEC R4.37). `pending` is unchanged. Tests: `claude/plugins/docs/tests/test_ds274_fold_release.py`.

**R5.28** — `docs_fold.py note` runs the docs index build (`docs_index.py build`) in the same working tree after it writes the note (DL452, D407). A note sets `last_verified`, which `features/index.md` shows, so the build keeps it fresh. `project_artifacts.py` does the same after any command that wrote files, when a generated file would change: `edit-content`, `decisions-migrate` and any other writer whose change makes `docs/architecture/decisions.md` or another generated file stale. Each prints one line saying the index was rebuilt. A failed build keeps the writer's change, prints the error and exits 1. The note `run docs_index.py build: ...` stays only where no rebuild is possible: the project has no `docs/docs.json`, or `docs_index.py` cannot be loaded. The line then names that reason. Nothing is committed or pushed.

**R5.29** — `docs/docs.json` has a schema (DL500): `references/docs-config-schema.json`. Every key declares its default there (`schema` 1, `apps` and `topics` `[]`, `record_dir` `docs/project`, `default_branch` `main`, `stale_days` 90, `binding` the three binding folders, `generated_reference` and `code_roots` `[]`). The same file holds the defaults of `.claude/artifacts.json` and of the change-note config read by `docs_fold.py`. `docs_lib.py` keeps its constants; a test fails when the two differ. Proof: `test_docs_json_defaults_match_code`, `test_docs_json_every_key_has_a_default`, `test_artifacts_json_and_change_notes_defaults_match_code`, `test_docs_json_keys_read_by_scripts_have_a_schema_entry` in `claude/plugins/docs/tests/test_dl500_schema_defaults.py`.

**R5.30** — The docs plugin's host calls go through `forge.py` (DL509, D391 stage 3 piece C6). `ci_live.py` (live CI runs), `hook_session_start_artifacts.py` (the pull request catch-up) and `hook_post_tool_use.py` (`watched_task_id`, the head of a watched run) read the host with the neutral functions of the docs copy of `forge.py` and take an optional `adapter` for tests. What they store and say does not change. `pr_links.py` runs no host command. Command-text matching stays in the hooks (piece D). Proof: `test_fake_adapter_gives_what_gh_json_gave` in `claude/plugins/docs/tests/test_ds295_live_ci.py`, and `SessionStart`, `Watched` in `claude/plugins/docs/tests/test_dl509_forge_hooks.py`.

**R5.31** — Implements DOCSPEC R8.1 and R2.5 (DL623). `docs_check.py` groups its text output by severity and code, shows the first 5 of each with a count, and writes the full list to `docs/_site/check-report.txt`. `--full` prints all lines and `--json` is always complete. `docs_index.py check` (G1) covers `docs/index.html` too, leaving out its date-driven "stale" marks. Every generated file is written with LF on every OS.

**R5.32** — Implements DOCSPEC R8.12 (DL624). `spec_get.py [SPEC] <ID>` prints one requirement, a delivery rule (`DL-12`) or a section (`§9`) from the shipped specs, the feature specs and `docs/architecture/`. An ID that several specs define, with no spec named, lists the specs and exits 2.

**R5.33** — Implements DOCSPEC R8.9 and R8.10 (DL624). `docs_check.py` warns (Q1) for a requirement that no test names, and (B1 to B4) when `CLAUDE.md`, `AGENTS.md`, a `SKILL.md`, the skill descriptions of a plugin or the text loaded with `@` imports is over its `context_budget` limit. Both are warnings only.

**R5.34** — Implements DOCSPEC R7.10 (DL624). `docs_check.py` warns (A1) for a change note with `change: major` that has no `approved_by`, `approved_on` and `evidence`. `"owner_approval": "error"` in `docs/docs.json` makes it an error.

**R6.1** — Implements DOCSPEC R12.4.

**R6.2** — Implements DOCSPEC R8.4.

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
| R5.28 | `claude/plugins/docs/tests/test_dl452_index_fresh.py` |
| R5.29 | `claude/plugins/docs/tests/test_dl500_schema_defaults.py` |
| R5.30 | `claude/plugins/docs/tests/test_ds295_live_ci.py`, `claude/plugins/docs/tests/test_dl509_forge_hooks.py` |
| R5.31 | `claude/plugins/docs/tests/test_dl623_check_output.py` |
| R5.32, R5.33, R5.34 | `claude/plugins/docs/tests/test_dl624_reqs_budget.py` |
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
| 1.25.3 | 2027-01-02 | RELEASE-266 | ARTIFACTSPEC R8.19: a late row keeps its status and Full Progress marks it late; Needs you is set only with a reason. | DL579 |
| 1.25.2 | 2026-12-17 | RELEASE-261 | ARTIFACTSPEC R8.19: overdue rows warn or block at Expected plus 5 minutes and move to Needs you at plus 10 minutes. | DL565 |
| 1.25.1 | 2026-12-17 | RELEASE-257 | project_artifacts.py sends errors, refusals and notes to stderr only; the contract is artifacts spec R6.7. | DL555 |
| 1.25.0 | 2026-12-16 | RELEASE-256 | The design-system template gains generic starter parts (components 42 to 51) and UX-70 to UX-80, and the gallery draws them. | DS346 |
| 1.24.1 | 2026-12-10 | RELEASE-253 | docs_fold.py check --staged judges a merge of the default branch against MERGE_HEAD, so the default branch's fold edits no longer block the merge commit of a release branch (delivery R5.363). | DL543 |
| 1.24.0 | 2026-12-10 | RELEASE-252 | Full Progress marks a stale CI snapshot, ends a running run's elapsed at the fetch, shows on hold for an On hold release or task, names the release on its CI table, and progress-branch refreshes CI when due (ARTIFACTSPEC R5.71 to R5.75). | DS360 |
| 1.23.5 | 2026-12-10 | RELEASE-250 | The docs plugin accepts waits_on project (ARTIFACTSPEC R5.34b). | DL536 |
| 1.23.4 | 2026-12-10 | RELEASE-248 | The progress branch has one writer at a time; behaviour is specified in the artifacts feature, R5.55. | DS358 |
| 1.23.3 | 2026-12-09 | RELEASE-247 | Full Progress md and html use one counter list and one last-update clock (see the artifacts spec R5.54a).<br>mark-deleted retires the old claude.ai Full Progress page when the progress branch is on (DS357). | DS354, DS357 |
| 1.23.2 | 2026-12-09 | RELEASE-245 | The docs plugin post-tool hook reads host command words from adapters/<service>/commands.json through an equal copy of adapter_commands.py (delivery R5.301). Behaviour is unchanged. | DL521 |
| 1.23.1 | 2026-12-09 | T-2026-12-09-06 | The docs hooks ci_live, session start and post tool use read the host through the neutral forge functions (R5.30). | DL509 |
| 1.23.0 | 2026-12-09 | RELEASE-242 | New docs-config-schema.json: defaults of docs.json, artifacts.json and the change-note config, kept equal to the code by a test (R5.29). | DL500 |
| 1.22.2 | 2026-12-09 | RELEASE-240 | The plugin carries a copy of forge.py, kept equal to the delivery plugin's copy by a test. No script uses it yet.<br>The Full Progress publisher hook writes the progress branch once the record has settled (see features/artifacts R5.51).<br>The docs plugin groups tasks for both Full Progress pages with one shared function (progress_groups.py); see artifacts R5.51. | DL490, DL491, DL496 |
| 1.22.1 | 2026-12-08 | RELEASE-236 | New release phase install after merge, in set-task-status --phase and the timeline (R5.50 of the artifacts spec). | DL481 |
| 1.22.0 | 2026-12-08 | T-2026-12-08-09 | New scripts progress_md.py and progress_branch.py; the Stop hook asks for no claude.ai publish when progress_branch.enabled is true; skill full-progress-artifact-new sets up the progress branch. | DL476 |
| 1.21.6 | 2026-12-08 | RELEASE-233 | Shorter static session text (DL475); rules keep their meaning. | DL475 |
| 1.21.5 | 2026-12-08 | RELEASE-231 | The Full Progress publisher no longer republishes on its own registry write. | DL470 |
| 1.21.4 | 2026-12-08 | RELEASE-230 | Skill descriptions and the SessionStart rule are shorter; no behaviour change. | DL467 |
| 1.21.3 | 2026-12-08 | RELEASE-228 | Full Progress is published by a plugin module; the fail-safe is 24 hours (see the artifacts spec R5.19). | DL463 |
| 1.21.2 | 2026-12-08 | RELEASE-229 | set-task-status --release none and --merge-into for a release merged into another (artifacts spec R5.20). | DL465 |

Older rows are in [history.md](history.md).
