# DOCSPEC — Documentation Standard

**Status:** Normative
**Version:** 1.15.0
**Applies to:** every project that keeps its documentation with the `luismc-docs` plugin
**Audience:** Claude Code sessions and people working in those projects, and the implementers of `luismc-docs`
**Owner:** Luis Carvalho
**Last reviewed:** 2026-10-31

---

## At a glance

### In one paragraph

DOCSPEC says where a project's documents live and how they stay true to the code. Lasting docs sit in `docs/`, in folders split by reader question. Each feature has one spec with front matter. A script builds an offline site and a feature index from that front matter. Branches add change notes, and the release folds them into one version per doc. Checks and hooks warn when code changes without its doc. Briefs and reports stay on agent branches.

### Why

**Problem.** Docs scatter, go stale, and pile up as briefs and reports nobody reads again. Readers cannot tell which page is true.

**Goals.**

- Each kind of doc has one home, chosen by the reader's question.
- Feature specs have one shape and drive a browsable index.
- Versions and change history are kept without hand edits.
- Checks keep a doc true to the code.
- An existing repository can move to the standard.

**Non-goals.** It does not define the content of a project's docs, the artifacts record (ARTIFACTSPEC), or how work is delivered (DELIVERYSPEC). It does not publish docs to a web host.

### How it works

```mermaid
flowchart LR
    DJ[docs.json settings] --> IDX[index build]
    FS[feature specs] --> IDX
    IDX --> SITE[docs/index.html and _site]
    IDX --> GEN[feature index, decisions list, docs map, llms.txt]
    FS --> CHK[docs_check.py]
    GEN --> CHK
    BR[branch change notes] --> FOLD[release fold]
    FOLD --> FS
    CHK --> GATE[gate on pull request]
    HK[Stop and SessionStart hooks] --> CHK
```

1. Settings in `docs.json` name the apps, topics and code roots.
2. Each feature spec carries front matter and a code list.
3. `docs_index.py build` writes the site, the feature index and the other generated files.
4. `docs_check.py` runs the checks: layout, front matter, links, sources, versions, freshness and the code-to-doc map.
5. A branch that changes a binding doc adds a change note. `docs_fold.py fold` turns the notes into one version row per doc.
6. The Stop hook warns when mapped code changed without its doc. The SessionStart hook adds the rule to the agent's context.

---

## 0. How to use this document

### 0.1 What this document is

A project's documents answer different questions for different readers: what is this, what does feature X do, what are the UX rules, how is it built, how do I run it, what is the value. Without a standard, docs scatter, go stale, and pile up as agent briefs and reports nobody reads again.

This specification defines:

- where each kind of document lives;
- what a feature spec contains;
- how the docs are browsed offline;
- how versions and change history are kept;
- which checks keep a doc true to the code;
- how an existing repository moves to the standard.

An implementer can build `luismc-docs` from it. A reviewer can check a project against it with `docs_check.py`.

**What this document is not:** it does not define the content of a project's docs, the artifacts record (ARTIFACTSPEC), or how work is delivered (DELIVERYSPEC).

### 0.2 Reading order

1. §1 scope and definitions, §2 the layout.
2. §4 feature specs and §3 the overview.
3. §6 the index, §7 versions, §8 the checks.
4. §9 moving an existing repository, §10 temporary documents.
5. §15 the design system.
6. §13 test gate and §14 conformance gate.

### 0.3 Requirement language

**MUST** and **MUST NOT** are binding. **SHOULD** and **SHOULD NOT** may be broken only with a recorded reason. **MAY** is optional.

Requirements are numbered `R<section>.<n>`. Each can be cited alone. Numbering is append-only: a retired number is never reused, and sections are never renumbered to close a gap.

---

## Decision record

These are the owner's choices of 31 October 2026, from the documentation standard artifact (DOC1). Each row names the sections or requirements that carry the choice.

| # | Question | Resolution | Consequence |
|---|---|---|---|
| D1 | How are the folders under `docs/` split? | By reader question; each page tags its Diataxis type. | §2, R4.2 |
| D2 | How are docs browsed? | A plugin script renders a static site and `docs/index.html`; no server. | §6 |
| D3 | What shape has the overview? | Five fixed pages, arc42-light. | §3 |
| D4 | How are feature specs written and indexed? | One folder per feature; front matter drives the index by app and topic. | §4 |
| D5 | How do docs carry versions? | Change notes folded at release; one version per release. | §7 |
| D6 | How do docs stay true to the code? | A code-to-doc map plus executable checks. | §8 |
| D7 | Who writes docs and what checks them? | The coding agent writes; hooks remind; the gate enforces. | §8.2 |
| D8 | Where are decisions recorded? | `decisions.json` per feature, MADR for cross-cutting choices; one generated list. | §11.1 |
| D9 | Where do briefs, reports and working notes live? | Branch-only under `docs/work/`, never on the default branch. | §10 |
| D10 | Where do UX rules live? | Only in the design system; feature specs show screens and cite rule IDs. | §11.2 |
| D11 | How are diagrams and images kept? | Mermaid in Markdown; images as files next to the spec. | §11.3 |
| D12 | Where does the standard live? | The plugin `luismc-docs` with this specification. | §12 |
| D13 | How do existing repos move? | One scripted move, then content as touched. | §9 |
| D14 | Where does the artifacts record live? | `docs/project/` (the `record_dir` setting; `move-record` moves it). | R2.4, R9.6 |
| D15 | Is every doc rewritten after the move? | A full rewrite to the new templates is planned as a follow-up, not part of the move. | R9.5 |
| D16 | Does the standard define the design system's layout and approval? | Yes: numbered read-only versions, one `next-version` draft, owner approval recorded by a promotion tool, guard templates per stack (owner D71, 1 Nov 2026). | §15 |

---

## 1. Scope

### 1.1 Definitions

| Term | Meaning |
|---|---|
| lasting doc | A Markdown file under `docs/` outside `docs/work/`. It lives on the default branch. |
| temporary doc | An agent brief, report, prompt or scratch note under `docs/work/`. It lives only on an agent branch. |
| binding doc | A doc the code must meet: feature specs, architecture specs, design-system version files. Only binding docs carry a version (R7.5). |
| feature | A user-visible capability with its own folder `docs/features/<feature>/`. |
| feature spec | `docs/features/<feature>/spec.md`. |
| shipped spec | A normative spec a plugin ships in its `references/` folder, such as this one or ARTIFACTSPEC. It lives under `claude/plugins/`, not `docs/`. |
| artifacts record | Everything in the record folder of ARTIFACTSPEC section 4.11 (its "record"). |
| change note | A file that records one change to one binding doc, shipped spec or plugin. A branch writes it; the fold folds it (R7.1). |
| fold | The step on the default branch, after a release merges, that turns change notes into one version per doc (R7.1). |
| generated file | A file in the list of R2.5. Nobody edits it by hand. |
| docs map | `docs/docs-map.json`: code globs mapped to the docs that describe them. |
| the scripts | The Python scripts in the plugin's `scripts/` folder. |

### 1.2 In scope

- the layout of `docs/`;
- the feature spec template and front matter;
- the browsable index;
- versions and change notes;
- the checks and hooks;
- moving an existing repository;
- the rule for temporary documents.

### 1.3 Out of scope

- the content of a project's documents;
- publishing docs to a web host;
- spelling and style checks (a project MAY add its own).

---

## 2. Layout

### 2.1 Folders

```
<repo>/
├── README.md        what this repo is; links to docs/index.html
├── AGENTS.md        standing rules for every agent
└── docs/
    ├── index.html   generated; opens from file://
    ├── llms.txt     generated map of the docs for agents
    ├── docs.json    the project's docs settings
    ├── docs-map.json  generated
    ├── README.md    how the docs are kept
    ├── overview/    README, apps, system, glossary, quality
    ├── features/    index.md (generated) and one folder per feature
    ├── design-system/
    ├── architecture/   decisions/ (MADR), decisions.md (generated), cross-cutting specs
    ├── guides/      setup, runbooks/, how-to guides
    ├── reference/   generated
    ├── project/     the artifacts record
    ├── _site/       generated, git-ignored
    └── work/        branch-only
```

- **R2.1** — Every lasting doc lives under `docs/`. A project that follows this standard MUST have `docs/docs.json`, `docs/README.md`, the five overview pages (R3.1) and `AGENTS.md`. `docs_check.py` reports each missing file (L1).
- **R2.2** — Lasting docs MUST live in the folder that answers their reader's question (§2.1). A doc about one feature goes in that feature's folder. A rule that spans features goes in `architecture/`. A task a person performs goes in `guides/`.
- **R2.3** — Every lasting page SHOULD carry its Diataxis type (`tutorial`, `how-to`, `reference` or `explanation`) in the front matter key `type`. Feature specs MUST (R4.2).
- **R2.4** — The artifacts record lives in the record folder that ARTIFACTSPEC resolves (its section 4.11, the record folder, gives the lookup order and the defaults). When both `record_dir` in `docs/docs.json` and the artifacts plugin's `record_dir` setting are set, they MUST name the same folder. `docs_setup.py move-record` moves the record and sets both settings.
- **R2.5** — The generated files are:
  - `docs/index.html`
  - `docs/llms.txt`
  - `docs/features/index.md`
  - `docs/architecture/decisions.md`
  - `docs/docs-map.json`
  - everything in `docs/reference/` that a `generated_reference` entry names
  - `docs/_site/`

  Nobody edits them by hand. `docs_check.py` fails a stale one (G1, G2). A branch that changes the docs runs `docs_index.py build` and commits the generated files with its change, except `docs/_site/` (R2.6).
- **R2.6** — `docs/_site/` MUST be git-ignored. `docs/index.html` is committed and links into `_site/`. When `_site/` is missing, its search says to run `docs_index.py build`.
- **R2.7** — A replaced doc is deleted, not archived. Git history keeps the old text. No doc moves to `docs/archive/`. A project that still has `docs/archive/` passes the checks; nothing there is binding and nobody cites it as a rule.

---

## 3. Overview

- **R3.1** — `docs/overview/` MUST hold exactly these pages. A project MAY add pages. It MUST NOT drop these five.

  | Page | Content |
  |---|---|
  | `README.md` | mission, users, why, what it is not |
  | `apps.md` | one section per app, linked to its features |
  | `system.md` | a C4 context diagram and a container diagram in Mermaid, and the main data flows |
  | `glossary.md` | one term, one meaning; the words users may see |
  | `quality.md` | quality goals, constraints, risks |
- **R3.2** — The app names in `apps.md` MUST be the values of `apps` in `docs/docs.json` (R4.4).
- **R3.3** — The overview MUST NOT repeat a feature's content. It links to the feature spec.

---

## 4. Feature specs

### 4.1 Folder and file

- **R4.1** — Each feature MUST have the folder `docs/features/<feature>/` with `spec.md`. Its images go in `images/`, diagrams too big for Mermaid in `diagrams/`, and its change notes in `changes/` (R7.1). The folder name is lower-case words joined by hyphens. It never changes.
- **R4.2** — `spec.md` MUST start with front matter that holds these keys:

  - `id` (equal to the folder name)
  - `title`
  - `apps`
  - `topics`
  - `status`, the spec status (`proposed`, `building`, `live` or `retired`). It is not a task status of ARTIFACTSPEC.
  - `version` (x.y.z)
  - `owner` (`owner` or `agents`)
  - `type` (a Diataxis type)
  - `code` (a list of globs; MAY be empty for a feature with no code yet)

  It SHOULD also carry `design_system` (rule IDs cited), `last_verified` (a date) and `artifact` (the feature artifact's file name). `docs_check.py` reports a missing or invalid key (F1).
- **R4.3** — `status: live` means the code has shipped and the checks pass. `building` marks unfinished parts `NOT YET IMPLEMENTED`. `retired` means the feature is gone; the spec is then deleted (R2.7).
- **R4.4** — The values of `apps` and `topics` MUST come from the lists in `docs/docs.json` when those lists are not empty. A feature that two apps use lists both, and the index shows it under both.
- **R4.5** — Retired: merged into R2.5.

### 4.2 Template

- **R4.6** — A spec SHOULD follow `templates/feature-spec.md`. Its sections are:

  1. in one paragraph
  2. why (problem, users, goals, non-goals)
  3. how it works (a flow diagram and the steps in words)
  4. screens and states
  5. functional requirements
  6. non-functional requirements
  7. design
  8. failure modes
  9. how it is proven
  10. decisions
  11. not built yet
  12. code map

  Then comes `## Versions`. Sections 1 to 4 are for every reader (product, design, UX). Sections 5 to 12 are for engineers. Delete a section that does not apply.
- **R4.7** — Every functional or non-functional requirement MUST carry an ID `R<section>.<n>` and be testable. Section 9 maps each ID to the test that proves it; `docs_check.py` reports a test path that does not exist (S2).
- **R4.8** — Every spec SHOULD have at least one Mermaid diagram or image; `docs_check.py` warns when it has none (D1). Every image MUST have alt text (K2).
- **R4.9** — Section 12 lists `Source: <path>` lines, one per file to keep in step. A `Source:` path that does not exist is an error (S1).
- **R4.10** — Retired: merged into R10.4.

---

## 5. The other folders

- **R5.1** — `architecture/` holds binding cross-cutting specs (data model, security, platform). Each has front matter (`id`, `title`, `version`, `owner`, `code`) and a `## Versions` table that the fold writes. Decision records live in `architecture/decisions/` (R11.1).
- **R5.2** — `guides/` holds how-to pages and `runbooks/` (install, release, restore, incident). 
- **R5.3** — `reference/` holds facts that a tool can produce (API, CLI help, config keys, environment variables, schema). A page there MUST be generated by a command listed in `generated_reference` in `docs/docs.json`. `docs_check.py` runs the command and fails when the output differs from the committed copy (G2).
- **R5.4** — Retired: merged into R11.2 and §15.

---

## 6. Index and browsing

### 6.1 The index script

- **R6.1** — `docs_index.py build` MUST write `docs/index.html` and one HTML page per lasting doc in `docs/_site/`, using only the Python standard library. The result MUST work when opened from `file://`: no server, no `fetch`. A script tag loads the search data.
- **R6.2** — The home page MUST offer:

  - search over title, path and text
  - a link to the overview
  - the feature index by app and by topic
  - the list of all pages
  - the gaps list (R6.4)
- **R6.3** — `docs_index.py build` MUST also write the generated files of R2.5. `docs/features/index.md` lists the features by app, by topic and by status. `docs/architecture/decisions.md` lists the decisions (R11.1). `docs/docs-map.json` maps code globs to docs. `docs/llms.txt` is a map of the docs for agents.

  `docs_index.py check` exits 1 when a committed generated file differs from what a build would write.
- **R6.4** — The gaps list MUST name:

  - feature folders without `spec.md`
  - specs without front matter, apps, topics or an owner
  - specs without a diagram or image
  - apps that no spec lists
  - missing overview pages

  The home page shows a feature as stale when its `last_verified` is missing or older than `stale_days` (default 90).
- **R6.5** — Mermaid blocks render as diagrams offline. The plugin ships a committed copy of Mermaid 11.4.1 (`vendor/mermaid.min.js`, MIT, with `vendor/LICENSE-mermaid` and `vendor/README.md` naming version and source). `docs_index.py build` uses it by default and copies it to `docs/_site/vendor/`. Overrides, in order: `--mermaid PATH`, `DOCS_MERMAID_JS`, a copy already in `docs/_site/vendor/` (for example from `docs_index.py fetch-mermaid`, which downloads the pinned version). If no copy is found, a block shows as readable source with a note. Pages set the diagram theme from the reader's light or dark preference.
- **R6.6** — Relative links between docs MUST work in the built site. A `.md` link becomes the page's `.html`. An asset is copied next to the page. A link outside `docs/` is left as written.
- **R6.7** — `docs/work/`, `docs/_site/` and change notes MUST NOT be indexed.

---

## 7. Versions and change notes

- **R7.1** — A branch MUST NOT edit a version or a change log: a binding doc's `version` or `## Versions` table, a shipped spec's `**Version:**` line or change log, or a plugin's `"version"`. It adds one change note instead, and only the fold writes versions. There are two kinds of note. One tool, `docs_fold.py`, checks and folds both (D357):

  - a doc note, for a feature spec or another binding doc under `docs/`: `docs/features/<feature>/changes/<task>.md`, or `docs/<area>/changes/<doc>/<task>.md` for another binding doc. `docs_fold.py note` writes it and `docs_fold.py fold` folds it (R7.4).
  - a spec or plugin note, for a shipped spec or a plugin's `plugin.json`: one file in the notes folder of the project's `change-notes.json` (this repository: `docs/architecture/changes/`), with front matter `spec:` or `plugin:` (the path), `change:` and `task:`. `docs_fold.py fold --config <change-notes.json>` folds it, and `docs_fold.py check --config <change-notes.json>` refuses a version or change-log edit (D357). `change_notes.py` is a thin caller of `docs_fold.py` with the same command line; a project copy that finds no `docs_fold.py` runs its own code. A change to a plugin's files needs a note that names its `plugin.json`.

  Both folds run on the default branch after the merge, never on a task branch (owner decision C9). The version rule of R7.3 applies to both kinds.
- **R7.2** — A note has front matter `change` (`patch`, `minor` or `major`), optional `breaking: true` (which means major), optional `section`, and `task`. Its body is one line: what changed, in which section, and the decision or reason. There is one note per task per doc.
- **R7.3** — The version rule applies per release. The highest note wins:

  - major when a note is breaking
  - minor when any note adds or changes behaviour
  - patch for wording and fixes to the doc only
- **R7.4** — `docs_fold.py fold --release RELEASE-n` (a release task of ARTIFACTSPEC section 5.7) MUST do this for each doc with notes:

  - bump `version` in the front matter once
  - write one row at the top of the doc's `## Versions` table (version, date, release, the notes as lines, the task IDs)
  - delete the folded notes

  `--dry-run` prints the plan and changes nothing. A note that names a doc that does not exist is an error. The script keeps that note. The fold runs on the default branch after the release merges (R7.1).
- **R7.5** — Only binding docs carry a version. Guides, runbooks and the overview do not. Git is their history.
- **R7.6** — `docs_check.py` fails a binding doc whose front matter version differs from the top row of its table (V1). `docs_fold.py pending` and `docs_fold.py pending --config <change-notes.json>` (or `change_notes.py pending`) both exit 1 while notes wait. The default branch runs both after the fold.
- **R7.7** — A change log or `## Versions` table keeps its newest 20 rows (owner decision D360). When a fold would leave more, it moves the oldest rows to a history file beside the doc: `history.md` in the feature folder for a feature spec, `<spec-name>.history.md` for a shipped spec or another binding doc. The history file lists the rows newest first, and a later fold adds its rows on top. In a shipped spec's change log a row is one `**X.Y.Z ...**` entry, and any text below the oldest entry in that section moves with it. No row is lost or reworded. The fold leaves one line under the table or change log that links the history file: `Older rows are in [history.md](history.md).` or `Older entries are in [<spec-name>.history.md](<spec-name>.history.md).` A history file is not a binding doc. `docs_check.py` accepts it and the link line, and skips it for R1. `spec_check.py` skips it. A project copy of `change_notes.py` that runs alone (R7.1) does not move rows.
- **R7.8** — A doc with a `**Version:** X.Y.Z` line and no `version:` front matter MUST be folded in place. The fold bumps that line, adds a row only to an existing `## Versions` or `## Change log` table, and adds no front matter. A doc with both a front matter `version:` and a `**Version:**` line MUST be refused.
- **R7.9** — `docs_fold.py note` MUST set the doc's `last_verified` to today, because a change note says the author checked the doc. That clears the T2 warning (R8.2) for a change that touched only shared code.
- **R7.10** — A change note with `change: major` SHOULD carry the owner's approval in its front matter: `approved_by`, `approved_on` (`YYYY-MM-DD`) and `evidence` (where the owner said yes). `docs_check.py` warns (A1) when one is missing. `"owner_approval": "error"` in `docs/docs.json` makes it an error. An agent never writes an approval the owner did not give.

---

## 8. Keeping docs true

### 8.1 Checks

- **R8.1** — `docs_check.py` MUST run these checks and exit 1 on any error:

  | Code | Check |
  |---|---|
  | L1 | layout |
  | F1 | feature front matter |
  | K1 | every relative link and anchor resolves |
  | K2 | every image has alt text |
  | S1 | every `Source:` path exists |
  | S2 | every test path in a "How it is proven" table exists |
  | V1 | version table equals front matter |
  | G1 | generated files are fresh |
  | G2 | generated reference equals the committed copy |
  | M1 | mapped code changed without a doc |
  | W1 | files added under `docs/work/`; only at the ready-PR gate (R10.2) |
  | R1 | a project that uses delivery cites a removed delivery rule ID |
- **R8.2** — `docs_check.py` MUST warn (T1, T2, D1, U1) in these cases:

  - a feature's `last_verified` is missing or older than `stale_days`
  - the latest commit to the feature's `code` globs is newer than the doc's last commit or `last_verified`
  - a spec has no diagram

  `--strict` turns warnings into failures.
- **R8.3** — A project SHOULD list every code folder it wants mapped in `code_roots`; M1 then warns about changed code under a root that no spec maps.
- **R8.4** — The checks MUST be stack-neutral. They read Markdown, JSON, git and the paths named in the docs. They run the project's own commands only for `generated_reference`.

### 8.2 People, agents and hooks

- **R8.5** — The coding agent that changes behaviour writes the docs in the same branch. Every agent brief SHOULD carry a `docs:` line that names the docs the task updates.
- **R8.6** — The map check (M1) MUST fail a branch whose changed files match a docs-map glob. It passes the branch if any one of these holds:

  - the branch also changes the mapped doc
  - the branch adds a change note for the doc
  - a commit message on the branch has a line `Docs: none, <reason>`
- **R8.7** — The docs Stop hook (`hook_stop_docs.py`) MUST run the map check at the end of a turn and, when it fails, print a warning (`systemMessage`) that names the docs. It MUST NOT block. The plugin's other Stop hook is ARTIFACTSPEC's (its sections 8.2 and 8.7). The docs SessionStart hook (`hook_session_start_docs.py`) MUST add the documentation rule to the agent's context. Both hooks do nothing in a repository without `docs/docs.json`, and both fail open on any error.
- **R8.8** — The owner reviews decisions and design-system versions, not every doc.
- **R8.9** — `docs_check.py` MUST warn (Q1) for a requirement that no test names: its ID is in no row of the doc's "How it is proven" table that lists an existing test path, and in no test file that the table or the doc's `code:` globs name. A retired requirement is skipped.
- **R8.10** — `docs_check.py` MUST warn on a context budget breach (B1 to B4): `CLAUDE.md` or `AGENTS.md` lines, `SKILL.md` lines, the skill descriptions of one plugin added up, and the text `CLAUDE.md` and `AGENTS.md` load with their `@` imports. The limits are the `context_budget` keys of `docs/docs.json`. A breach is never an error.
- **R8.11** — `docs_check.py` MUST group its text output by severity and code, show the first 5 of each group with a count, and write the full list to `docs/_site/check-report.txt`. `--full` prints every line. `--json` is always complete.
- **R8.12** — `spec_get.py [SPEC] <ID>` MUST print one requirement (or one section, `§9`) of a spec, so an agent need not read the whole spec. When several specs define the ID and none is named, it prints the names and exits 2.

---

## 9. Existing repositories

- **R9.1** — `docs_setup.py migrate` MUST be a dry run by default. It prints the plan (old path, new path, why, and whether the target is a guess) and changes nothing. `--apply` makes the changes. `--map OLD=NEW` overrides one target.
- **R9.2** — With `--apply`, the script MUST do these steps:

  1. Move files with `git mv`, which keeps history (`os.rename` outside git).
  2. Rewrite every relative link in the Markdown and HTML files under `docs/` and in the root `README.md`, `AGENTS.md` and `CLAUDE.md`, so each still resolves.
  3. Add front matter stubs to moved feature specs.
  4. Create what the layout lacks (R2.1).
- **R9.3** — The script MUST NOT delete a file. It skips a move whose target exists, reports it, and exits 2. A second run changes nothing.
- **R9.4** — The script MUST NOT move `docs/work/`. It reports what is there. The artifacts record under `docs/work/artifacts` or `docs/artifacts` moves to `record_dir`. `docs/work/agents/BRIEF.md` moves to `AGENTS.md`.
- **R9.5** — The move is mechanical. Content work follows as tasks over normal work, and the gaps list (R6.4) tracks it. Content work includes:

  - splitting app design specs into feature specs
  - writing the overview
  - promoting the lasting content of retired artifacts

  A full rewrite of every doc to the templates is planned separately (D15).
- **R9.6** — `docs_setup.py move-record` MUST move the record to `record_dir`, set `record_dir` in `.claude/artifacts.json`, never overwrite an existing file, and be a dry run unless `--apply` is given.
- **R9.7** — `docs_setup.py init` MUST create the layout in a repository that has none, never over an existing file, and ignore `docs/_site/`.
- **R9.8** — A migration SHOULD run between trains so no branch is in flight.

---

## 10. Temporary documents

- **R10.1** — Agent briefs, reports, prompts and scratch notes MUST live under `docs/work/` on the agent's branch, for example `docs/work/reports/<task>.md`. They MUST NOT reach the default branch.
- **R10.2** — `docs_work.py guard --base <ref>` MUST exit 1 when the branch adds a file under `docs/work/`. The gate runs it on a ready pull request to the default branch (W1). `docs_check.py` runs W1 only there: with `--ready`, with `DOCS_GATE=ready`, or in a CI run for a pull request that is not a draft (GitHub Actions: a `pull_request` run). On an agent branch a report under `docs/work/` passes `docs_check.py`.
- **R10.3** — The join step MUST run `docs_work.py strip --apply` on the joined head, then the `git commit` command it prints, and put each report's summary line (`docs_work.py summaries`) into the release pull request body. `strip --apply` deletes `docs/work/` from the working tree only. Like every script and hook of the plugin, it writes no git state.
- **R10.4** — A feature artifact holds work and decisions in flight. The feature spec says how the feature works now. A finding or measurement worth keeping MUST be promoted into a lasting doc in the same branch before the join.
- **R10.5** — Standing rules are not temporary. They live in `AGENTS.md`, which `CLAUDE.md` imports.

A CI service other than GitHub Actions meets the same rule through its own adapter.

---

## 11. Decisions, the design system and diagrams

### 11.1 Decisions

- **R11.1** — A decision about one feature is kept in that feature's `decisions.json` in the record. It is copied into the spec's Decisions table when decided. A choice that spans features is a MADR file `docs/architecture/decisions/NNNN-title.md` (`templates/madr.md`). A superseded one links to its replacement. `docs/architecture/decisions.md` is generated and lists both.

### 11.2 Design system

- **R11.2** — UX rules, tokens, components and patterns MUST live only in `docs/design-system/`. A feature spec shows its screens and states. It cites rules by ID and does not copy them. `docs_check.py` warns (U1) on rule-like text (must, never, always, should next to a UI term) in a screens section, unless the line cites a design-system ID or carries `<!-- ux-ok -->` (U1). **U1 is a warning for now; it becomes an error later (owner decision, 31 Oct 2026).** Keep `<!-- ux-ok -->` on lines that are allowed.
- **R11.3** — The words users see (labels, messages) live in the design system's content rules or in the glossary.

### 11.3 Diagrams

- **R11.4** — Flows, sequences, states and C4-style diagrams are Mermaid code blocks in the Markdown. Screenshots and mocks are image files next to the spec. Each has alt text.

---

## 12. Packaging

- **R12.1** — The standard ships as the plugin `luismc-docs`. The plugin ships this specification, ARTIFACTSPEC, and the skills, scripts, hooks and templates listed in its `README.md`.
- **R12.2** — The plugin MUST work in a project without the delivery or artifacts plugins. The other plugins point to it for docs rules. They SHOULD NOT restate those rules.
- **R12.3** — `docs.json` keys: `apps`, `topics`, `record_dir`, `default_branch`, `stale_days`, `binding` (folders whose docs are binding), `code_roots` and `generated_reference` (a list of `{name, command, output}`).
- **R12.4** — The scripts MUST use only the Python standard library and run on Python 3.9 or later.

---

## 13. Test gate

- **R13.1** — Every script has tests in `tests/`: `test_lib.py`, `test_setup.py`, `test_index.py`, `test_fold.py`, `test_check.py`, `test_work.py`, `test_hooks.py` and `test_design_system.py`. Run them with `python3 -I -m unittest discover -s claude/plugins/docs/tests`.
- **R13.2** — The tests cover each requirement that a script implements:

  | Requirements | Test files |
  |---|---|
  | R2.1, R2.5, R6.3 | `test_index.py`, `test_check.py` |
  | R2.3 (advice: F1 checks feature specs only) | `test_check.py` |
  | R4.2 | `test_check.py` |
  | R6.1 to R6.7 | `test_index.py` |
  | R7.1 to R7.6 | `test_fold.py` |
  | R8.1 to R8.7 | `test_check.py`, `test_hooks.py` |
  | R8.9 to R8.12, R7.10 | `test_dl623_check_output.py`, `test_dl624_reqs_budget.py` |
  | R9.1 to R9.7 | `test_setup.py` |
  | R10.2, R10.3 | `test_work.py`, `test_ds193_strip.py`, `test_check.py` |
  | R15.1 to R15.7b | `test_design_system.py` |
  | R15.9 | `claude/plugins/docs/tests/test_ds_enforcement.py` |
  | R15.10 | `test_components.py`, `claude/plugins/docs/tests/test_ds_guard_templates.py` |
  | R15.11 | `test_components.py`, `claude/plugins/docs/tests/test_ds_guard_templates.py` |
  | R15.12 | `test_design_system.py` |
  | R15.22 to R15.24 | `test_ds235b_guards.py`, `test_ds235b_parts.py` |
  | R15.25 | `test_design_system.py`, `claude/plugins/docs/tests/test_ds_guard_templates.py` |
- **R13.3** — This specification MUST pass `python3 claude/plugins/docs/skills/spec-check/assets/spec_check.py claude/plugins/docs/references/docspec.md`.

---

## 14. Conformance gate

- **R14.1** — A project conforms when both commands exit 0 on its branch: `python3 <plugin>/scripts/docs_check.py --base <default branch>` and `python3 <plugin>/scripts/docs_index.py check`.
- **R14.2** — A project records the DOCSPEC version it follows in `docs/docs.json`, under the key `docspec`.

---

## 15. The design system

The design system is the one home of a project's UX rules, tokens, components and words (R11.2, R11.3). This section fixes how it is laid out, versioned and approved, so every project keeps it the same way. The skill `design-system-setup` and the script `design_system.py` build and keep it.

- **R15.1** — `docs/design-system/` MUST hold only `README.md`, `approvals.json` and version folders. A version folder is `v` and a whole number from 1 (`v1`, `v2` ...), numbered without a gap, or the single draft `next-version`. An old version may be deleted (R2.7) when its entry in `approvals.json` gets `"retired"` with the date; a missing number is not a gap then. A version moved to `docs/archive/design-system-vN/` before this rule is not a gap either. `design_system.py init` creates the layout from `templates/design-system/` and never overwrites a file.
- **R15.2** — Every version folder MUST hold `README.md` (status and what the version is), `CHANGES.md` (the change list from the version before, entries `- C<n>: ...`), `ux-rules.md` (numbered rules with IDs `UX-<n>`, each naming its guard), `components.md` (numbered sections), `tokens.md` (colour, type, spacing), `content.md` (the words users see and the retired words, R11.3) and `review-visuals/index.html` (an offline gallery the owner reviews, built by `design_system.py visuals`, loading nothing from the network). A folder is self-contained: it links only inside itself and to the management README. The root `README.md` MUST state what lives there, the order of work (R15.3) and the promotion steps (R15.4).
- **R15.2a** — The gallery MUST draw the design, not only print the Markdown. It reads `tokens.md` and `components.md` as they are and draws: colour swatches, type, spacing, radius and shadow samples, and one sample for every numbered component section (a section named like the starter's has its own drawing; a rule section such as "Shared component rules" is drawn as a short annotated sample of what the rules govern). A section with no drawing, for example one a project added, MUST be listed under "Not drawn" by name. Light and dark samples sit side by side when `tokens.md` has dark values; otherwise only light is drawn and the page says no dark values were found. A token a sample needs that is missing or not a plain value (a name instead of a hex colour, an unparsable size) is drawn with a neutral fallback and a visible "token missing: <name>" label, and every gap is listed at the top of the gallery. Contrast uses WCAG 2.2 AA (4.5:1 for text, 3:1 for large text and UI parts), computed from relative luminance, and each text and background pair, and each component's text on its fill, shows its ratio and a pass or FAIL word. The text sections (Version, Changes, Rules, Components, Tokens, Words) stay below the drawn samples. The page uses no script, no font file and no network.
- **R15.3** — Order of work: the highest numbered folder is the version every app follows and the guard tests enforce (until `v1` exists, `next-version`). Every design change, even a typo, goes into `next-version`. UI work for a new version starts only after the owner approves the version and an audit of the apps, and then approves the implementation (`approve-implementation`). UI fixes that restore what the current version promises are allowed at any time. Code and comments cite rules by ID without a version or path.
- **R15.4** — Only the owner approves a version and its implementation. `design_system.py promote` turns `next-version` into the next numbered folder only with a recorded approval (`--approved-by`, `--approved-on`, `--evidence`) and a `CHANGES.md` entry; it writes the approval line into the new folder's `README.md`, records it in `approvals.json` with a digest of the folder, and recreates `next-version` as a full copy. It is a dry run until `--apply`.
- **R15.5** — A numbered version is read-only once approved: `promote` removes write permission and the recorded digest (sha256 over the sorted `path hash` lines of every file, line endings normalised, the one-time folders `audit/` and `visual/` left out) lets any later edit be detected. `audit/` (what each app must change) and `visual/` (real screenshots after the implementation is live) MAY each be added once afterwards. A link-only edit (only link targets change: markdown links, `<a href>` and backticked repo paths, each new target an existing file) is allowed after files move; `design_system.py relink vN --apply` checks it and records the new digest and a `relinked` list in `approvals.json`, and DS2 and the freeze guard accept it.
- **R15.6** — The project MUST have guard tests, from `templates/design-system/guards/<stack>/` (`design_system.py guards --stack`; at least `typescript-vitest`), that prove: the layout (R15.1, R15.2); the freeze (the digest matches `approvals.json`, and the branch changes no numbered folder against its base); and that the apps follow the enforced version (no retired word as UI text, a well formed rule table whose guards exist, every cited rule ID exists, tokens instead of raw colours). Templates hold structure and a starter set of generic, project-neutral rules, never one project's rules.
- **R15.7** — `docs_check.py` MUST warn (never error) with these codes: DS1 README missing or without an order of work; DS2 a numbered version without a recorded approval (the same finding that fails `design_system.py verify` as DS7; R15.25 owns the rule), edited after its digest, or changed by the branch; DS3 a folder or file outside the layout, a gap in numbering, a missing version file; DS4 a gallery missing or older than its version's files; DS5 a duplicate rule ID; DS6 `next-version/ux-rules.md` without the Core UX Principles CORE-1 to CORE-7 (R15.12). It reports nothing in a repo with no design system yet.
- **R15.7a** — A gallery carries `<!-- gallery-script: N -->` beside its source digest, where N is `GALLERY_SCRIPT_VERSION` in `design_system.py`, raised whenever the drawing changes. For `next-version`, a missing or older stamp is DS4 (on a branch other than the default branch, a stale `next-version` gallery is information only: the join rebuilds it) ("built by an older gallery script, run design_system.py visuals"). A numbered version is frozen and is never rebuilt: an older stamp there is information only (`design_system.py status`), never DS2 and never a request to rebuild. The stamp sits in the gallery, so a frozen version's digest does not change.
- **R15.7b** — The docs plugin rebuilds a stale `next-version` gallery by itself: `design_system.py refresh_draft_gallery` runs at SessionStart and at Stop, and rebuilds when the state is missing, source or script. It prints one line that names the reason. It never rebuilds a numbered version, does nothing without `docs/docs.json` or `next-version/ux-rules.md`, fails open, and never commits. Running `design_system.py visuals` by hand still works.
- **R15.8** — A project moving its design system to `docs/design-system/` from another path rewrites every link and guard path in one task, keeps its numbered folders and their approval lines, and runs `design_system.py check` afterwards. The approval record for versions approved before the move is added to `approvals.json` by hand with the original date and evidence.
- **R15.9** — The enforcement kit (`design_system.py guards --stack typescript-vitest-kit`: a no-app-CSS scan, a DOM layout check and a wizard behaviour harness, TypeScript and Vitest only) is optional; `design-system-setup` offers it by default to a project that has a numbered version, and the owner may decline. Where it is installed, its known-breach lists only shrink: a change that adds an entry or raises a count outside the change that installs the list MUST fail a guard (DELIVERYSPEC DL-92). The wizard harness requires ten states (loading, first run, planning, ready to review, running, paused, stopped, failed, done, done after reload); a project may add states and MUST NOT drop one. `design_system.py brief` writes the UI brief checklist as a marked block into `AGENTS.md` and the pull request template and refreshes it on a rerun.
- **R15.10** — Shared component templates are opt-in. `design_system.py components` (stack `react-typescript`: `DatePicker`, `TimePicker` with units `h`, `hm` or `hms`, and `NumberKeypad`) copies the chosen components, their logic, their CSS and their unit tests into the project (default `src/ui/pickers`, never overwriting a file) and adds one numbered section per component to `next-version/components.md`, before "How to add a component", with one `CHANGES.md` entry. It also adds each component's words to a "Component words" table in `next-version/content.md`, skipping a word that is already in a table of that file. A rerun adds nothing. The offline gallery draws each component (the time picker in `h`, `hm` and `hms`). A template is built from design tokens only (no raw colour or size), names every control, works from the keyboard (arrow keys in a grid, Enter, Escape), shows a focus ring on keyboard focus and keeps every touch target at `--ds-target-min` or more. Dates use the date picker and times and durations the time picker; the keypad is for counts, measures and codes. `design-system-setup` offers them only when the owner asks or the project's screens enter dates, times or numbers; the owner may decline.
- **R15.11** — An app uses the components of R15.10 for dates, times and numbers and never a native date, time or number input (starter rule UX-56). The enforcement kit's raw-inputs guard (`raw-inputs-scan.ts`, `raw-inputs.test.ts`, `raw-inputs.known.json`) MUST fail on `type="date"`, `type="time"`, `type="datetime-local"` or `type="number"` in the scanned app and shared UI files, test files excepted. Its known list only shrinks, as R15.9 says. Each component template section cites UX-56.
- **R15.12** — Every design system carries the Core UX Principles, seven binding rules `CORE-1` to `CORE-7` at the top of `ux-rules.md`, before the starter rules. They are not starter items and are never deleted; starter rules that detail one say "Details CORE-n". A UI brief and a PR body cite the CORE IDs they checked. `docs_check.py` warns (DS6) when `next-version/ux-rules.md` lacks any of them. Proof: `test_design_system.py`.
- **R15.13** — A project with a local app keeps `docs/design-system/vN/lifecycle.json` (and its draft in `next-version/`), the project file of the install, update and remove contract (`docs/architecture/lifecycle-contract.md`). It is checked against `claude/plugins/docs/schemas/lifecycle.schema.json` (LC-1) and has the keys `schema`, `product`, `targets`, `paths`, `flows`, `defaults`, `words`, `keep_on_remove` and `test_interface`. A flow state or transition outside the contract's state lists, a missing `targets`, a missing `keep_on_remove`, an unknown target OS and a banned word in `words` are errors. `design-system-setup` writes the starter (`templates/design-system/lifecycle/`) only after the owner says the project has a local app; promotion copies the file with the other version files. Proof: `test_ds235a_lifecycle_contract.py`.
- **R15.14** — The words table in `lifecycle.json` holds every word of the install, update and remove windows, per state, and `words.json` in the starter is its default. These words are banned: OK, Yes, No, Install now, Later, daemon, binary, payload. A project may add words to the table and add to the banned list; it may not remove a default entry. Proof: `test_ds235a_lifecycle_contract.py`.
- **R15.15** — Words lint guards LC-2 (every lifecycle UI string is a value of the words table, and no banned word is in it) and LC-31 (notices are plain: no error code, no HTTP status, no doubled punctuation). Templates in `templates/design-system/guards/`: `words-lint-typescript-vitest`, `words-lint-rust`, `words-lint-go` and `words-lint-python` (language-free: WiX `.wxl` and plain string files). Each has self-tests for every banned case. Proof: `test_ds235a_lifecycle_contract.py`.
- **R15.22** — The lifecycle parts are shared templates in `templates/design-system/parts/` (DS235). React (`react-typescript/`): `UpdateBanner` (ready, running, done, failed), `UpdatesCard` (two policies, Automatic when idle and Ask first; optional time window; channel; wait for running work; last check; admin lock with who set it), `UpdateHistory` (rows from audit events), `RemoteUpdate` (phone, 360 to 393 px), `RemoveDialog` (Remove disabled until Keep my data or Delete my data too is chosen; names size and path) and `FleetRows` (Up to date, Waiting, Needs you), with the layout role components, one stylesheet and one fixture app per part that renders every state. Rust (`rust/`): one native question window model that sizes to its content for update progress and remove, and a tray menu model that only notifies. A part is built from design tokens only (`var(--ds-*)` for every colour, font and space) and takes its words from the lifecycle words table (`templates/design-system/lifecycle/words.json`). Starter rules UX-66 to UX-68 and components 37 to 41 cite them.
- **R15.23** — The design-system guards of DS234 are in `templates/design-system/guards/design-guards/` (Node, no build step). They MUST: (A) `rendered-layout.mjs`: load each page at 360, 393, 1300 and 1800 px and fail when an element box overlaps a neighbour, counting focus outline, glow and box-shadow with each focusable field focused, or when the gap between `data-ds-section` elements differs from the section token (default `--ds-space-6`); (B) `spacing-tokens.mjs`: fail on a fixed px or rem in margin, padding or gap outside the token files; (C) `layout-roles.mjs`: fail unless the design system names one component per layout role (page sections, card grid, form) and fail a page whose top level uses a plain gap instead; (D) `none-yet.mjs`: fail a rule whose guard is `none yet` without a date, or whose date is older than `none_yet_days` (default 30, from `tools/design-guards.json`); (E) `citation-test.mjs`: fail a feature spec that cites a UX or CORE rule and names no test file that exists.
- **R15.24** — The lifecycle guards are in `templates/design-system/guards/lifecycle/`. LC-22 (`tray-modal.mjs`): the tray code has no modal, message box or Yes/No dialog, and a notice window of 24 hours. LC-23 (`parts-tokens.mjs`): a part uses the shared part class and tokens only. LC-24 and LC-30 (`states-render.mjs`, and the fixed-size scan of `tray-modal.mjs`): every update state and every question window renders without clipping or overlap at 100%, 150% and 200% text scale and at 360 px, and no window has a fixed size. Each guard passes a clean fixture and fails a broken one. Proof: `test_ds235b_guards.py`, `test_ds235b_parts.py`.
- **R15.25** — Three design-system rules are checks, not habit, and they block from adoption. `design_system.py verify` (exit 1 on an error) and the guard templates (`design-system-freeze.test.ts`, `design-system-gallery.test.ts`) fail: (a) a numbered version folder with no `approvals.json` entry carrying `approved.by`, `approved.date`, `approved.evidence` and `digest` (DS7, on every branch; `docs_check.py` shows the same finding as the DS2 warning of R15.7); (b) an enforced (highest numbered) version with no `implementation` approval (DS8); (c) a gallery whose `<!-- source-digest: X -->` stamp differs from the fresh digest of the version's md files (DS9). DS9 fails on a release branch (a name starting `release`, or the default branch) and when `--release` or `DESIGN_GATE=release` is given (the ready pull request to the default branch); on a task branch it only warns, as the join rebuilds the gallery. A project with its own gallery generator keeps the same stamp, or names a command in `docs.json` (`design_gallery_digest_command`; the guard test reads `DESIGN_GALLERY_DIGEST_CMD`) that prints the digest the gallery must carry. Every message names its fix command. A project whose enforced version is already live runs once `design_system.py approve-implementation vN --as-live --evidence TEXT --apply`, which records `implementation` with `as_live: true` and today's date. Proof: `test_design_system.py`, `claude/plugins/docs/tests/test_ds_guard_templates.py`.
