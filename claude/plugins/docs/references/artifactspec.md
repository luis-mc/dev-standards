# ARTIFACTSPEC — Project Artifacts Specification

**Status:** Normative
**Version:** 1.42.0
**Applies to:** every project that keeps feature artifacts and a full-progress artifact with the `luismc-docs` plugin
**Audience:** Claude Code sessions in those projects, and the implementers of `luismc-docs`
**Owner:** Luis Carvalho
**Last reviewed:** 2026-10-11
**Changes in 1.3.0:** an open row's Expected can say what sets the estimate: an optional `expected_basis` (at most 80 characters, open statuses only), given with `--basis`, shown in a small muted line under the Expected value and dropped when the row goes Live, Built or Failed (R6.10, R6.11); and where the record worktree lives is a per-project setting, the environment variable `LUISMC_ARTIFACTS_WORKTREE` first, else `record_worktree` in the git-ignored `.claude/artifacts-local.json`, else the default, resolved by one function for the script and the hooks, with the old worktree removed when the setting moves (R4.24 to R4.27). Nothing is required of an existing record or project.
**Changes in 1.2.0:** the claude.ai pages that feature artifacts had before they became files are retired, not lost: their URLs move to the manifest's `retired` list, are recovered from the history of `manifest.json` when an earlier version already dropped them, are listed by `pending`, `check` and the hooks, and are deleted only with the owner's confirmation, then recorded with `mark-deleted` (R4.19 to R4.23, R8.13); and a project upgrading from an older version needs no manual step: the after-command hook delivers the rule once per session without a restart, the hooks tell the session to migrate an older record and the end-of-turn hook blocks until it has, and an older copy of the rule file is removed (R8.12, R8.14, R8.15, R10.6). The record format string stays `ARTIFACTSPEC 1.0.0`.
**Changes in 1.1.0:** the activity rule and the status `Built` (R3.2 to R3.5, R6.1, R6.9), the rule delivered at session start (R8.9, R10.4, R10.5), the end-of-turn check on background work (R8.8, R8.10), §5.4 Decisions (`decisions.json`, R5.14 to R5.26), feature artifacts as standalone HTML files in the repository that are never published (R5.27 to R5.29, R9.5), Full Progress published once per turn, at its end (R3.1, R9.1), with local-file links to the feature files (§5.5, R5.30 to R5.32), the Earlier fold for `Live` rows only (R6.3), and the end-of-turn background check armed by background agents only (R8.8). Plugin 1.1.1 made R7.1 incremental: a writing command refuses only a change that adds a finding (R7.1, R7.1a). The record format string in `manifest.json` and `registry.json` stays `ARTIFACTSPEC 1.0.0`: existing records stay valid.

---

## At a glance

### In one paragraph

ARTIFACTSPEC defines how a project shows its work to its owner. A project keeps
a record of files in `docs/artifacts/`: a manifest, a task registry and the
content of each feature. Everything the owner reads is generated from that
record: one HTML file per feature, and one full-progress artifact. It is for
Claude Code sessions in projects that use `luismc-docs`, and for the
people who build that plugin.

### Why

- **Problem.** The owner must see what is live, what is running and what needs
  them, without reading code or chat. Status typed in two places drifted within
  hours, and a note in CLAUDE.md asking to keep pages current failed (§15).
- **Goals.** One place for each task's status (§3.2). Pages that cannot
  disagree with the record. A record that survives the deletion of any
  published page. A session that cannot end its turn with the pages stale.
- **Non-goals.** Publishing by a script, cloud routines that run while no
  session does, and document kinds other than these two (§1.2).

### How it works

```mermaid
flowchart LR
    E[Event or the owner's words] --> H[Hooks: queue a suggested change]
    H --> C[Session runs a command]
    E --> C
    C --> R[(Record: manifest, registry, content)]
    R --> G[Generated HTML in docs/artifacts]
    G --> P[Session publishes Full Progress]
    P --> S[End-of-turn hook lets the turn end]
```

1. An event happens: a command the session ran, a session start, or the
   owner's words (§3.3).
2. A hook queues a suggested status change, or the session acts directly (§8).
3. The session runs a command of the script, the only writer of the record
   (§7). The script updates the registry and renders every artifact that shows
   the task. It commits nothing.
4. Once, at the end of the turn, the session publishes Full Progress with the
   Artifact tool (§9). Feature artifacts are files and are never published.
5. The end-of-turn hook lets the turn end only when the queue is empty and
   Full Progress is not pending (§8.2).

---

## 0. How to use this document

### 0.1 What this document is

A project builds many things at once. Its owner must see at any moment what
is live, what is running and what needs them, without reading code or chat.

This specification defines:

- the two kinds of project artifact that show this: feature artifacts and one
  full-progress artifact;
- the record in the project's repository that they are generated from;
- the commands and hooks that keep them current.

An implementer can build `luismc-docs` from it. A reviewer can check a
project's artifacts against it with `project-artifact-check`.

**What this document is not:** it does not define the content of a feature
(that is the feature's own business), the claude.ai Artifact service, or how a
project plans its work.

### 0.2 Reading order

1. §1 scope and definitions.
2. §4 the record: manifest, task registry, content.
3. §5 what an artifact looks like, §6 statuses and the checklist.
4. §7 commands, §8 hooks, §9 publishing and recreation.
5. §13 test gate and §14 conformance gate.

Settle §4 and §7 before writing the script. Skills and hooks call the script.
They never edit the record themselves.

### 0.3 Requirement language

**MUST** / **MUST NOT** are binding. **SHOULD** / **SHOULD NOT** may be
deviated from only with a recorded reason. **MAY** is optional.

Requirements are numbered `R<section>.<n>` and are individually citable.
Letter suffixes (`R<section>.<n>a`) mark requirements added after first
publication. Numbering is append-only: a retired number is never reused, and
sections are never renumbered to close a gap. Invariants are numbered
`INV-<n>`: a property that holds at every instant.

### 0.4 What changed in 1.1.0

**1.42.0 — 2027-01-02.**

- R4.41 to R4.43, R9.15: a command in a linked worktree uses the main checkout's record; the record lock no longer covers host calls, the publish copy or the index build, and a lock failure is loud and leaves a marker; `set-task-statuses` sets many tasks Built or Live in one locked, forward-only write; with the progress branch on, the old claude.ai page gets one pointer page.

**1.41.0 — 2027-01-02.**

- R8.19: a late row keeps its status. Full Progress marks it late from its Expected, and `overdue-sweep` only lists late rows. Needs you is set only with `--reason`, and Full Progress shows the reason. The Stop hook asks for a real status or a new Expected.

**1.40.1 — 2026-12-17.**

- R8.19: the Stop hook warns or blocks a Running or Waiting row 5 minutes past its Expected, and `overdue-sweep` moves a row 10 minutes past it to Needs you (D461, replaces 60 minutes).
- The session-start catch-up no longer queues a merge event again after the session cleared it (R8.5a). A release task, or a task riding a release that is not Live, gets Built instead of Live from a merge (R8.5b).

**1.40.0 — 2026-12-10.**

- Full Progress marks a CI snapshot older than 10 minutes as stale, ends a running run's elapsed time at the fetch, shows `on hold` in place of an On hold release's or task's Expected, and names the release on its CI table, which sits in that release's own block (new R5.71 to R5.74). `progress-branch` now refreshes the CI runs when the snapshot is due (new R5.75).

**1.39.0 — 2026-12-10.**

- `waits_on` may be `project`: a Waiting or On hold task that waits on another project. It groups with other work, never under Needs you, and its dependency reads `another project: ...` (ARTIFACTSPEC R5.34b).

**1.38.1 — 2026-12-09.**

- R4.21: mark-deleted retires the old claude.ai Full Progress page when the progress branch is on; with it off, the refusal stays.

**1.38.0 — 2026-12-09.**

- `project_artifacts.py init` and `feature-new` take `--progress-branch yes|no`; new `progress-setting` writes `progress_branch.enabled` in an existing manifest. The docs-setup and full-progress-artifact-new skills ask the question (default yes). A missing key stays off. ARTIFACTSPEC R4.13 and R4.28 name the `progress` branch as the one exception; new R4.39, R4.40.

**1.37.0 — 2026-11-30.**

- R5.68 now asks the host for CI runs and keeps the `gh` calls as the GitHub form, and section 5 says another CI service meets the rule through its own adapter.

**1.36.0 — 2026-11-29.**

- ARTIFACTSPEC takes the rules the artifacts feature spec alone stated (D359, D382): read-only `gh` calls (R4.13), a missing accent token is refused (R5.11), UTF-8 in the first 1024 bytes of every page (R5.29), the RELEASE-n lede warning (R5.37), the `--local` folder forms and `CLAUDE_ARTIFACTS_NO_OPEN` (R9.7), the `--pr` clear and tie order (R5.55, R5.56), live CI runs (new R5.68 to R5.70) and the default Expected by task type (new R6.16). R13.3 now says CI runs `check --no-render` on this repository's record (D381).

**1.35.1 — 2026-11-29.**

- The CI runs Where chip names the pool kind `Runner pool`, not `Linux pool`, because the Linux pool was removed (D367). R5.51 shows the new example.

**1.35.0 — 2026-11-29.**

- New R5.67 (D358): repository-wide decisions live in `content/project/decisions.json`, written by `export-content project` and `edit-content project`. Decision IDs are one series across the record; Full Progress and `decisions.md` list project decisions.

**1.34.1 — 2026-11-29.**

- Section 3.1 and R8.20 use the new hook file names (D355): hook_post_tool_use.py, hook_stop_artifacts.py and hook_user_prompt_submit.py.

**1.34.0 — 2026-11-29.**

- Review fixes (DS312). R3.1, R6.14, R7.6, R8.17 and R11.1 are retired into R9.1, R8.19, R4.13 and R8.2. Section 8 names every hook, with new R8.20 (turn-start hook) and R8.21 (plan-rows block). D25, Built, the record and the command table match the code, and every Verified by name exists.

**1.33.1 — 2026-11-27.**

- Test paths only: the tests that lived in `tools/` are now in their plugin's `tests/` folder. No requirement changes.

**1.33.0 — 2026-11-27.**

- R4.37 states the code's record-folder lookup order, and R4.13 and the configuration table cite it (C11). Stale lines follow the newer rule: R6.3, R5.61, R5.49 and R4.13 (C14). R8.19 owns past-due Expected: warn first, block a Running or Waiting row 60 minutes past due, and R6.14 matches (owner C12). R6.6 cites DELIVERYSPEC DL-31 for chat (C10). Copies cite R9.1, R9.10 and R4.13 (D9, D10). Running and Built are section 1.4 definitions; R3.3, R3.4 and R10.3 no longer need rule-file lines for them, and R10.3 points at the shortened rule file (E19, E20). The retired before-command script is removed and R8.16 says so (U4). The local Full Progress page fields live in .claude/artifacts-local.json (R9.7, R4.26; U11). The artifacts session hook is scripts/hook_session_start_artifacts.py (S4). D20 and D48 name their features (C26).

**1.32.0 — 2026-11-26.**

- New R5.65 (PR labels in Full Progress are links, from a provider table) and R5.66 (the manifest field `pr_links`, derived from the git remote); decision D25 (DS272).

**1.31.0 — 2026-11-26.**

- Added R5.64: the Full Progress `ci-waste` badge, built from the finished runs in the CI runs file.

**1.30.1 — 2026-11-26.**

- R5.61: the agents badge shows the ledger's agents running now and launched in all, each split into local and cloud (DS265).
- R5.61: a failed CI run that a later run of the same workflow fixed is counted apart and does not mark the CI badge as failed (DS266).

**1.30.0 — 2026-11-26.**

- Added R5.61 to R5.63: Full Progress section 0 holds status badges and a generated "What is happening" list built from the record, the ledger and the CI runs file; the At a glance block, the count tiles and the lede stay on feature artifacts only (DL429).

**1.29.0 — 2026-11-26.**

- R5.60: the release tree and table show whenever any release is open.

Older entries are in [artifactspec.history.md](artifactspec.history.md).

### 0.5 What changed in 1.2.0

Version 1.1.0 stopped publishing feature artifacts and dropped their URLs on
migration, so the old claude.ai pages stayed up, stale, and could no longer be
found from the record; and a project upgrading from 1.0.0 needed four manual
steps (restart for the rule, a writing command to migrate, delete the old rule
copy, find and delete the old pages). 1.2.0 adds:

- the `retired` and `deleted` lists in the manifest, the recovery of dropped
  URLs from git history, and `mark-deleted` (R4.19 to R4.22);
- deletion of an old page only with the owner's confirmation (R4.23);
- `pending`, `check` and the hooks surface retired pages without ever blocking
  on them (R4.22, R8.13);
- the rule reaches an already open session through the after-command hook
  (R8.12);
- an older record is migrated because the hooks say so, and the end-of-turn
  hook blocks until it is (R8.14);
- an older copy of the rule file is removed by the migration commit (R8.15,
  R10.6).

### 0.6 What changed in 1.3.0

An Expected time with no stated reason cannot be judged: the owner could not tell
an estimate that waits on an agent slot from one that waits on a person. And a
project that keeps all its worktrees outside the repository had no way to keep
the record worktree there. 1.3.0 adds, both optional:

- `expected_basis`, the `--basis` option of `task-add` and `set-task-status`, its
  display under the Expected value and its checks (R6.10, R6.11);
- the record worktree location as a setting, one resolver, and the move of an
  existing worktree (R4.24 to R4.27).

The record format string stays `ARTIFACTSPEC 1.0.0`; a record without the new field is valid.

---

## Decision record

| # | Question | Resolution | Consequence |
|---|---|---|---|
| D1 | Where is a task's status stored? | Once, in the task registry `docs/artifacts/registry.json`. | Every checklist and tile is generated; none is typed (§4.3). |
| D2 | Do branch names start with the task ID? | Yes: `AR5-artifactspec`. | Hooks match events to tasks by branch name (§8). |
| D3 | How do changes made outside a session arrive? | At the next session start. | No cloud routine in 1.0 (§8.3). |
| D4 | Which look? | The project's own design tokens; the plugin's default design when it has none. | One fixed structure stylesheet, free tokens (§5.3). |
| D5 | App / service column? | On the full-progress artifact only. | Feature checklists keep four columns (§6.3). |
| D6 | Where is the record? | In the repo, `docs/artifacts/` of the working tree; the project commits it. | A deleted artifact is recreated from it without duplicates (§9). |
| D7 | How does a project get the plugin? | `luismc-project-setup` installs it in every project it sets up; it also installs on its own. | Installing creates nothing until the first artifact (§10). |
| D8 | Which clock do times use? | The owner's time zone, per project, from the manifest. | Expected and stamps name the zone (§6.4). |
| D9 | Does the plugin's home repository touch other projects? | No. | Each project adopts the plugin in its own sessions. |
| D10 | How does the activity rule reach a project? | The session-start hook prints the plugin's rule file as context, every session, in any project with a record. | No copy goes stale; a rule update reaches every project with the next plugin version (R8.9, R10.4). |
| D11 | Does the record format change in 1.1.0? | No. | `spec` in the manifest and the registry stays `"ARTIFACTSPEC 1.0.0"` (§4.2). |
| D12 | How are the owner's choices between options kept? | Every option offered and the one chosen, in the feature's `decisions.json`; the script draws the Decisions section. | The options, the recommendation and the choice are never lost in free text (§5.4). |
| D13 | How often is Full Progress published? | Once per turn, at the end of it, never mid-turn. | Status changes accumulate during the turn and cost one publish (R9.1; why: §15). |
| D14 | Are feature artifacts published? | No. Each is a standalone HTML file in the repository, `docs/artifacts/feature-<slug>.html`. | It opens by double-click in any browser and costs no publish; Full Progress links to it as a local file (R5.27, §5.5, R9.5). |
| D15 | Which rows fold into Earlier? | `Live` rows older than 14 days are not drawn; one earlier-rows line counts them. `Built` rows never drop out. | Unreleased work is never hidden (R6.3). |
| D16 | What arms the end-of-turn background check? | A background `Agent`, `Task` or `Bash` call: `tool_input.run_in_background` is true. | A foreground sub-agent no longer asks for a Running task (R8.8). |
| D17 | What happens to the claude.ai pages of feature artifacts published before feature artifacts became files? | Each URL moves to the manifest's `retired` list, recovered from the history of `manifest.json` when an earlier version already dropped it; a page is deleted only with the owner's confirmation, then recorded with `mark-deleted`. | No old page is orphaned, and none is deleted without the owner (R4.19 to R4.23). |
| D18 | Does a retired page block anything? | No: not `pending`'s exit code, not the end-of-turn hook. They are listed, and the session is told once to ask the owner. | Publishing never waits for a decision only the owner can take (R4.22, R8.13). |
| D19 | How does an upgraded project get the new rule and migrate? | The after-command hook delivers the rule once per session and rule text; the hooks tell the session to run `render`; the end-of-turn hook blocks until the record is migrated. | No restart and no manual step (R8.12, R8.14). |
| D20 | What happens to the rule copy that 1.0.0 `init` made? | The next writing command deletes it from the working tree (uncommitted) when its text is one a released version shipped; an edited copy stays and `check` notes it. | The old text, which says to publish feature artifacts, stops competing with the rule (R8.15, R10.6). |
| D21 | Is the basis of an estimate part of Expected? | No: its own optional field `expected_basis`, not a `; note`. | Expected stays machine-readable (R6.6); the basis is shown apart and validated apart (R6.10). |
| D22 | Where does the record worktree live? | Retired in 1.8.0: there is none; the record is `docs/artifacts/` of the working tree. | The old setting is ignored, and an old worktree's record is copied once when newer (R4.24). |
| D23 | Does the plugin commit or push? | No: it writes files; the project commits and pushes. | A record change never triggers a deploy by itself (R4.13, R4.28). |
| D24 | What happens to a finished feature artifact? | `retire` moves it to `retired_features`, keeps its decisions and tasks, deletes its file and content (owner, 30 Oct). | Finished features stop taking most of `docs/artifacts` without breaking INV-3 or R4.6 (R4.31 to R4.36). |
| D25 | How does Full Progress know where a pull request lives? | A provider table (`github`, `gitlab`, `custom`) in `pr_links.py` and an optional manifest field `pr_links`, derived from `git config --get remote.origin.url` when absent (DS272). | A new host needs one table row, not a code path in the renderer; `render` runs only the read-only `git config --get` of R4.13 (R5.65, R5.66). |
| D26 | What if a running release has no phases? | `set-task-status` refuses a Running or Waiting release without phases; `--no-phases REASON` (two words or more) is the one way round it, and `check` fails an open release with neither (DS278). | A release with only an Expected shows one diamond and no bars, so the timeline says nothing about its phases (R5.41a, R5.42c). |

---

## 1. Scope

### 1.1 In scope

| Area | Covered |
|---|---|
| Kinds | Feature artifacts and the one full-progress artifact of a project. |
| Record | `docs/artifacts/`: manifest, task registry, content, design tokens, rendered HTML. |
| Commands | `project_artifacts.py`: create, add tasks, change status, render, check, migrate, publish bookkeeping. |
| Hooks | After-command, end-of-turn and session-start hooks. |
| Look | Fixed structure stylesheet, project design tokens, default design. |

### 1.2 Out of scope

- **Publishing by a script.** Only a Claude session's Artifact tool can publish
  an artifact. The plugin makes sure the session does it (§8.2). This stays out
  of scope unless the Artifact service offers a non-session API.
- **Cloud routines** that update artifacts while no session runs. Not in 1.0.
- **Other document kinds** (decks, reports). This specification does not cover them.

### 1.3 Deferred extension points

| Deferred capability | The seam that keeps it cheap |
|---|---|
| A cloud routine applying queued events | The queue file format (§8.1); a routine would run the same commands. |
| More event sources (deploy providers) | The event table in the after-command hook (§8.1), one row per pattern. |
| More artifact kinds | `kind` in the manifest (§4.2) and one template per kind (§5.1). |

### 1.4 Definitions

| Term | Meaning |
|---|---|
| project artifact | A feature artifact or the full-progress artifact of a project. "Page" means its rendered HTML file. |
| feature artifact | The artifact of one feature, titled `Feature: <name>`: a standalone HTML file in the repository, `docs/artifacts/feature-<slug>.html`, never published (§5.1, R9.5). |
| full-progress artifact | The project's one artifact of all ongoing work, titled `Full Progress: <project>`: the only claude.ai artifact of the project, published once per turn (R9.1). |
| publish copy | The full-progress artifact rendered for publishing, with absolute `file:///` links to the feature files, written by `pending` to a git-ignored path (R5.31). |
| task | One unit of work with an ID, a status and a feature (the field `owner`). |
| feature (of a task) | The feature artifact a task belongs to (its `key`), or `project`. The JSON field is named `owner`. In text, "owner" means the person. |
| Running (task) | Any work for the task runs now. A task blocked on something or someone is Waiting or Needs you instead (R3.3). |
| Built (task) | The work is finished but not released. Release work still to come (join, CI, release) is its own task, Running or To do (R3.4). |
| project task | A task whose feature is `project`. |
| task registry | `docs/artifacts/registry.json`, the only store of task state. |
| manifest | `docs/artifacts/manifest.json`, the list of the project's artifacts and settings. |
| record | Everything in the record folder (R4.37). |
| record worktree | Retired in 1.8.0. A git worktree of the default branch where earlier versions wrote and committed the record; `migrate` copies its record once (R4.24). |
| retired page | An old claude.ai page of a feature artifact, listed in the manifest's `retired` (R4.19). |
| retired feature | A finished feature removed by `retire`, listed in `retired_features` (§4.10). |
| retired ID | A requirement number that is no longer in force. It keeps its place and is never reused. |
| render | Generating an artifact's HTML from the record. |
| publish | Sending the full-progress artifact's publish copy to claude.ai through the session's Artifact tool. |
| queue | Status events waiting for the session to apply (§8.1). |
| the script | `scripts/project_artifacts.py` in the plugin. |

---

## 3. Architecture

### 3.1 Components

| Component | Responsibility |
|---|---|
| `scripts/project_artifacts.py` | The only writer of the record. Every command in §7. Python 3.10+, standard library only. |
| `scripts/render_artifacts.py` | Pure functions: record in, HTML out (§5). Imported by the script. |
| `scripts/artifact_queue.py` | Reads and writes the queue (§8.1). Imported by the hooks and the script. |
| `scripts/artifact_hourly.py`, `scripts/publish_hourly.py` | The hourly, release-change and overdue checks (R8.18, R8.19, R9.8 to R9.10): pure helpers imported by the end-of-turn hook and the script, and the command a session's hourly cron runs. |
| `scripts/artifact_retire.py` | Retired and deleted pages, the history recovery, the migration check and the shipped rule hashes (R4.19 to R4.23, R10.6). Pure and read-only except where the script applies it. Imported by the hooks and the script. |
| `scripts/hook_post_tool_use.py`, `hook_stop_artifacts.py`, `hook_session_start_artifacts.py`, `hook_user_prompt_submit.py` | The four artifacts hooks (§8). The docs hooks `hook_stop_docs.py` and `hook_session_start_docs.py` are DOCSPEC's (R8.7). |
| `templates/feature-artifact.html`, `templates/full-progress-artifact.html` | Skeletons with placeholders: the first is a complete HTML document, the second a fragment (§5.1). |
| `templates/project-artifact.css` | The fixed structure stylesheet. |
| `design/default-design.css`, `design/DESIGN.md` | Default tokens and the token contract (§5.3). |
| `rules/project-artifacts.md` | The rule file the session-start hook delivers to every project with a record (§10). |
| Five skills | `feature-artifact-new`, `full-progress-artifact-new`, `task-add`, `task-status-update`, `project-artifact-check`. |

### 3.2 Invariants

- **INV-1** — A task's status exists in exactly one place, the task registry.
  Verified by `check_inv1_checklist_equals_registry`.
- **INV-2** — A project has at most one full-progress artifact, and has one
  whenever it has a feature artifact. Verified by `test_one_full_progress`.
- **INV-3** — Every rendered HTML file in the record equals what rendering the
  record produces now: a feature artifact's standalone document and the
  full-progress artifact with relative links. The publish copy (R5.31) is not in
  the record; it differs from the committed render only in its links. Verified
  by the INV-3 rows of `test_check_fixtures`.
- **INV-4** — No hook modifies the record, except that the end-of-turn hook
  applies a merged pull request or a failed CI watch (R8.22). Verified by
  `hooks_never_write_record` and `test_dl620_events`.

### 3.3 Status change lifecycle

1. Event: a command the session ran, a session start, or the owner's words.
2. Queue: a hook writes the suggested change to the queue (§8.1), or the
   session acts directly.
3. Apply: the session runs `set-task-status`. The script updates the registry,
   renders every artifact that shows the task, and writes the files in
   `docs/artifacts/`. It commits nothing (R4.13).
4. Publish, once, at the end of the turn: the session publishes the
   full-progress artifact's publish copy when `pending` lists it, and runs
   `mark-published`. A feature artifact is a file in the repository and is
   never published (R9.5).
5. End of turn: the end-of-turn hook lets the turn end only when the queue is
   empty, Full Progress is not pending, and background work started in the turn
   has a Running task (R8.10).

- **R3.1** — Retired: merged into R9.1.
- **R3.2** — Every activity is a task before it starts, whoever does it: work
  given to agents and the session's own work (contracts, specs, reviews, joins,
  test runs, releases, deploys, cleanup). The rule file has a line saying so.
  Verified by `rule_file_carries_the_activity_rules`.
- **R3.3** — A task is Running while any work for it runs, and Waiting or Needs
  you when it is blocked on something or someone (§1.4). Verified by
  `definitions_carry_running_and_built`.
- **R3.4** — Built means the work is finished but not released. Release work
  still to come (join, CI, release) is its own task, Running or To do (§1.4).
  Verified by `definitions_carry_running_and_built`.
- **R3.5** — Before ending a turn that leaves work running in the background,
  its task is Running. The rule file has a line saying so, and R8.10 enforces
  it. Verified by `rule_file_carries_the_activity_rules` and
  `stop_blocks_background_work_without_an_active_task`.

---

## 4. The record

### 4.1 Layout

```
docs/artifacts/
  manifest.json
  registry.json
  design.css                     only when the project has its own design
  content/<key>/meta.json        one folder per artifact; full-progress key is "full-progress"
  content/<key>/NN-<slug>.html   one file per section 1..N, in order
  content/<key>/history.json     feature artifacts only, optional; absent means an empty History (R5.4)
  content/<key>/decisions.json   feature artifacts only, optional (§5.4)
  content/<key>/assets/<file>    images of decision options, optional (§5.4)
  retired/<key>.decisions.json   the decisions of a retired feature (§4.10), only after `retire`
  feature-<slug>.html            a feature artifact: a standalone HTML document (§5.1)
  full-progress-<slug>.html      the full-progress artifact: a fragment, relative links (§5.5)
  README.md                      how to recreate (generated)
```

- **R4.1** — The record lives under `docs/artifacts/` and nowhere else, except
  the publish copy (R5.31), which is not part of the record. Section 0 of every
  artifact is generated and has no content file.

### 4.2 Manifest

| Field | Type | Meaning |
|---|---|---|
| `spec` | string | `"ARTIFACTSPEC 1.0.0"` |
| `project` | string | Project name shown in titles. |
| `timezone` | string | IANA zone, e.g. `Europe/Lisbon`. |
| `timezone_label` | string | Shown after times, e.g. `Lisbon`. |
| `windows_timezone` | string | Windows zone ID for the fallback, e.g. `GMT Standard Time`. |
| `design` | string | `"default"` or `"design.css"`. |
| `default_branch` | string | The project's default branch, e.g. `main`; recorded, not used to commit. |
| `merged_status` | string | Status a merge suggests: `"Live"` (default) or `"Built"`. |
| `full_progress_artifact` | object | `{key:"full-progress", title, url, file, published_sha256, published_at}`; `published_at` is the ISO time (with offset) of the last `mark-published`, absent before the first publish (R4.30) |
| `feature_artifacts` | array | `{key, title, file, prefix, apps:[...], updated}` each: no `url` and no `published_sha256`, because a feature artifact is never published; `updated` is the ISO time (with offset) of the stamp of the feature's page, written whenever the script writes that page with a new stamp, and absent in an older record (R4.30) |
| `retired_features` | array | Optional. `[{key, title, prefix, retired, url, decisions}]`: features removed by `retire` (§4.10, R4.31); `retired` is the ISO time, `url` the last claude.ai page of the feature or empty, `decisions` the path of its archive or empty. Not to be confused with `retired`, which lists old claude.ai pages. |
| `pr_links` | object | Optional. `{provider, repo, host, template}`: where pull requests live, so Full Progress links them (§5, R5.65, R5.66). `provider` is `github`, `gitlab` or `custom`. |
| `retired` | array | Optional. `[{key, title, url, retired}]`: claude.ai pages of feature artifacts still to delete (R4.19). |
| `deleted` | array | Optional. `[{key, url, deleted}]`, plus `"gone": true` for a page that no longer existed: pages recorded as deleted (R4.19). |
| `project_prefixes` | array | Task prefixes owned by the project, e.g. `["DS"]`. |
| `updated` | string | ISO time of the last change, with offset. |

- **R4.2** — `key` is lowercase letters, digits and hyphens; `prefix` is 2 to 5
  capital letters; every prefix appears once across the manifest.
- **R4.3** — The full-progress entry's `url` is empty until the first publish;
  its `published_sha256` is the SHA-256 of the committed render (not of the
  publish copy, R5.32) that was last published, empty before that. A `url` with
  an empty `published_sha256` is valid: an existing artifact adopted by a new
  record, listed by `pending` until it is published from the record. A feature
  entry has neither field (R4.18).
- **R4.4** — `file` is `<kind>-<slug>.html` with kind `feature` or
  `full-progress`; the slug is the title's words, lowercase, hyphenated.

### 4.3 Task registry

```json
{"spec": "ARTIFACTSPEC 1.0.0", "updated": "2026-10-10T12:39+01:00",
 "tasks": [{"id": "AR5", "owner": "artifacts", "app": "luismc-docs",
            "status": "Running", "item": "ARTIFACTSPEC 1.0.0",
            "detail": "...", "expected": "10 Oct ~14:15",
            "changed": "2026-10-10T13:02+01:00"}]}
```

- **R4.5** — A task's `id` is a registered prefix plus a positive integer; IDs
  are unique and never reused. A task is never removed from the registry (there
  is no remove command); dropped work is set `Dropped` (R5.49), so the next
  number, the highest plus one, is always unused.
- **R4.6** — `owner` is a feature `key` from the manifest or `project`. A
  feature task's prefix is its feature's prefix; a project task's prefix is
  in `project_prefixes`. A task moved into a feature after it got its ID keeps
  its ID, so a feature task may also carry a prefix from `project_prefixes`.
- **R4.7** — `status` is one of the nine statuses of §6.1. `changed` is set by
  the script on every status change, never by hand.
- **R4.8** — `expected` follows §6.4; an open row may also carry
  `expected_basis` (R6.10); a Waiting or On hold row may also carry `waits_on` (R5.34a); a release row may also carry `release`, `phases`,
  `risk` and any row `rides` (R5.40, R5.45). `item` is at most 80 characters; `detail`
  is plain text, at most 600 characters.
- **R4.9** — Tasks are stored in ID order (prefix, then number); rendering
  orders them (§6.2), the file does not.

### 4.4 Content

`meta.json`: `{title, hero, lede, extra_css}`.

- `lede` is a short note: one or two sentences of context the registry cannot
  show (an incident, a constraint, a plan). It never restates statuses: the
  generated At a glance block (§5.2) lists what is live, built, running,
  waiting and needs the owner. It may be empty. A lede over 300 characters is a
  warning (R5.37).
- Each `NN-<slug>.html` is an HTML fragment. Its first line is an HTML comment
  holding the section title: `<!-- title: The design -->`.
- `history.json`: `[{"date": "10 Oct 12:23", "change": "..."}]`, newest first.
- `decisions.json` is described in §5.4.

- **R4.10** — Content fragments contain no `<script>`, no `<style>` (styles go
  in `extra_css`) and no section numbers; the renderer numbers sections.
- **R4.11** — `extra_css` may add classes but **MUST NOT** redefine a selector
  of the structure stylesheet. A redefined rule changes every artifact's
  layout, and the check cannot see this per project.

### 4.5 Time

- **R4.12** — Every time the script writes comes from the real clock at the
  moment of the change, converted to the manifest's zone. The conversion uses,
  in order:
  1. `zoneinfo`;
  2. if the zone data is missing (Windows without `tzdata`), PowerShell
     `TimeZoneInfo` and `windows_timezone`;
  3. if that fails, the machine's local time, with a warning on stderr.

### 4.6 Writing the record

- **R4.13** — The script writes the record in the record folder (R4.37) of
  the session's working tree (the repo root is `git rev-parse --show-toplevel`
  of the current directory) and stops. Every writing command validates, applies,
  renders and writes the files there; they stay uncommitted. Nothing is synced
  from `origin` before a change. The plugin MUST NOT write git state: no script
  or hook of it runs `git commit`, `push`, `fetch`, `pull`, `reset`, `rebase`,
  `checkout`, `switch`, `stash`, `add`, `worktree add` or `worktree remove`, nor a
  `gh` command that writes. The git calls it makes are read-only: `rev-parse`,
  `symbolic-ref`, `status`, `diff`, `log`, `show`, `ls-files`, `config --get` and
  `worktree list`. The one exception is the progress branch (R4.39). The `gh` calls it makes are read-only too: `pr list`,
  `pr view`, `run list` and `run view`. Verified by `test_writing_commands_change_files_and_leave_git_alone`
  and `test_only_read_only_git_is_run`.
- **R4.14** — Retired in 1.8.0: the script commits nothing (R4.13). A writing command
  changes only paths under `docs/artifacts/` (and `.gitignore` for `init` and
  `feature-new`, R10.2, and the deletion of a stale rule copy, R10.6); the project
  decides what to commit.
- **R4.15** — Retired in 1.8.0: there is no push, so no push race and no exit 3.
- **R4.16** — Retired in 1.8.0: there is no push, so no protection refusal and no exit 4.
- **R4.17** — The lock that serialises writing commands is a file under
  `<repo root>/.claude/` (`artifacts-record.lock`, git-ignored, R10.2), never a file
  under `docs/artifacts/`. A change that fails puts the files under
  `docs/artifacts/` back as they were. `--push`, `--no-push` and `commit --retry`
  are accepted on writing commands for compatibility and do nothing (`--push`
  prints the note of R4.28 on stderr).

### 4.7 Older records

- **R4.18** — A manifest whose feature entry still holds `url` or
  `published_sha256` (a record made before feature artifacts stopped being
  published) is read as if the entry did not have them. The next writing
  command rewrites the manifest without them, moves each `url` to the
  `retired` list (R4.19) and renders every artifact again (a feature artifact
  as a standalone document, Full Progress with relative links); `check`
  reports the dropped fields as a note, not a finding, and
  `mark-published` never records a feature URL (R9.5). Verified by
  `test_old_feature_urls_migrate`.
- **R4.19** — `retired` is `[{"key", "title", "url", "retired": "<ISO time>"}]`
  and `deleted` is `[{"key", "url", "deleted": "<ISO time>"}]`, with
  `"gone": true` when the page no longer existed; both are optional, and an
  absent list is an empty one. Migration (R4.18) moves a feature entry's `url`
  to `retired` instead of dropping it, unless that URL is already retired or
  deleted. A URL is in at most one of the two lists, and Full Progress's URL is
  in neither. `check` reports a malformed list as a finding. Verified by
  `test_migration_keeps_feature_urls_as_retired` and
  `test_full_progress_url_is_never_retired`.
- **R4.20** — A record already migrated by 1.1.0 to 1.1.2 (feature URLs gone)
  recovers them: when the record loads (so in `check`, `pending` and every
  writing command), the script scans the history of `manifest.json` reachable
  from `HEAD` of the working tree for feature entries
  that had a `url`, and adds each URL not already retired, deleted or Full
  Progress's to `retired`. The scan is bounded (the 200 most recent commits
  that touch a `url` line, read with one `git log` and one `git show` per commit) and keeps no cache outside
  the record; a writing command writes the recovered entries to the manifest.
  Verified by `test_retired_urls_are_recovered_from_history`.
- **R4.21** — `mark-deleted [KEY] --url URL [--gone]` moves the retired entry
  with that URL to `deleted` (stamped with the time), so it is never listed
  again, also not by the history recovery. `--gone` records a page that no
  longer exists (404) and has the same effect, with `"gone": true`. It refuses
  a URL that is not retired, a KEY that is not the entry's, and, while the
  progress branch is off, Full Progress's URL, and changes nothing. With
  `progress_branch.enabled` true, Full Progress's URL is accepted: the old
  claude.ai page is recorded in `deleted` and `full_progress_artifact.url` (and
  its published hashes) is cleared, so `pending` lists no claude.ai publish.
  Verified by `test_mark_deleted_removes_the_page_for_good`,
  `test_mark_deleted_gone` and
  `test_mark_deleted_retires_full_progress_url_when_progress_branch_on`.
- **R4.22** — `pending` lists every retired page, with its title and URL and
  the instruction to ask the owner to confirm, delete it with the Artifact tool
  (`action: delete`) and run `mark-deleted`; in `--json` they are the `retired`
  array. A retired page never changes `pending`'s exit code. `check` reports
  the retired pages as a note, not a finding. Verified by
  `test_pending_lists_retired_pages_without_changing_its_exit_code` and
  `test_check_notes_retired_pages`.
- **R4.23** — A retired page is deleted only with the owner's confirmation:
  the script cannot delete a claude.ai page, so the session asks the owner,
  deletes each confirmed page with the Artifact tool, then runs `mark-deleted`.
  A page the owner declines stays listed. The rule file says so (R10.3).
  Verified by `rule_file_carries_the_retired_pages_rule`.

### 4.8 The retired record worktree

- **R4.24** — The record worktree is retired. `project_artifacts.py worktree`
  prints the record directory, `<repo root>/docs/artifacts`.
  `LUISMC_ARTIFACTS_WORKTREE` and `record_worktree` in
  `<repo>/.claude/artifacts-local.json` are ignored for writing and reading.
  `check` says so once, as a note, not a finding. **Migration, once and by
  itself:** when the old record worktree exists (by default
  `<repo>/.claude/worktrees/artifacts-record`, or the path the old setting names)
  and its `docs/artifacts/registry.json` is newer than the working tree's (by
  the newest `changed` stamp of its tasks, or the working tree has no
  registry), the files of its `docs/artifacts/` are copied into the working
  tree's `docs/artifacts/`, and the script says, once: `luismc-docs: the
  record now lives in docs/artifacts/ and is never committed or pushed by the
  plugin; copied it from <old path>. You may remove that worktree with git
  worktree remove <path>`. The plugin never removes the worktree itself. The
  command `migrate` runs exactly this and prints the line only when it copies
  (exit 0); every writing command and every read of the record runs it first,
  and the session-start hook runs it when it applies. Verified by
  `test_migrate_copies_the_old_record_once_and_only_when_newer`,
  `test_migrate_runs_before_a_writing_command`,
  `test_worktree_prints_the_record_folder_and_ignores_the_old_setting`.
- **R4.25** — Retired in 1.8.0: a worktree setting is no longer read, so none is refused.
- **R4.26** — The old setting file `.claude/artifacts-local.json` stays in
  `.gitignore`; the record never holds a machine path. The file holds the
  local Full Progress page fields of R9.7.
- **R4.27** — Retired in 1.8.0: the plugin does not move or remove a worktree.

### 4.9 Not pushing the record

- **R4.28** — The commands `commit` and `push` are removed: calling either
  exits 1 with `the plugin no longer commits or pushes (ARTIFACTSPEC 1.8.0);
  commit docs/artifacts/ when you choose`. Exit codes 3 and 4 are no longer
  used. No hook and no `pending` pushes (R4.13), except the `progress` branch (R4.39). Verified by
  `test_commit_and_push_are_removed` and `test_pending_does_not_push`.
- **R4.29** — Retired in 1.8.0: nothing is fetched or rebased, so the merge of
  concurrent record commits is the project's own git work.
- **R4.30** — A feature entry's `updated` is the ISO time (with offset) of the
  stamp of the feature's page; the script sets it whenever it writes that page
  with a new stamp (a task status change, a content edit, a decision, a plugin
  upgrade that redraws the page), and never when it writes the page keeping its
  stamp (R5.38). Full Progress section 1 shows it (R5.6); a record without it
  is read from the `<time datetime>` of the feature file. The full-progress
  entry's `published_at` is the time `mark-published` last ran; the feature
  pages show it (R5.38). Both are ISO times with an offset, or absent.
  `check` reports a malformed one.
  Verified by `test_feature_updated_and_published_line`.

### 4.10 Retiring a finished feature

A finished feature artifact (every task Live or Dropped) only costs space, and a project can have dozens.
`check` fails when a manifest feature lacks its file or content (INV-3), or when a content folder has no manifest
entry (R4.1). `retire` removes a finished feature cleanly and keeps what history needs.

- **R4.31** — `project_artifacts.py retire KEY --yes` moves the feature from `feature_artifacts` to the manifest's
  `retired_features` list: `{key, title, prefix, retired, url, decisions}`, all strings. `check` reports a
  malformed entry, a key that is also a live artifact key, and a prefix used twice across `feature_artifacts`,
  `retired_features` and `project_prefixes` (R4.2). A retired feature is never rendered, so `render` and every
  stale refresh (R7.5) leave it gone. Verified by `test_retire_moves_the_feature_and_check_stays_clean` and
  `test_check_reports_a_damaged_retired_record`.
- **R4.32** — `retire` keeps the feature's `decisions.json`, byte for byte, as
  `docs/artifacts/retired/<key>.decisions.json` (the entry's `decisions` field names it; `-2`, `-3` are added to the
  file name when a reused key is retired again); a feature with no decisions writes no archive and `decisions` is
  empty. Images of decision options (`assets/`) are not kept. `check` reports an entry whose archive is missing.
  The feature's `feature-<slug>.html` and its whole `content/<key>/` folder (sections, History, assets) are deleted.
  Verified by `test_retire_moves_the_feature_and_check_stays_clean`, `test_retire_without_decisions_writes_no_archive`.
- **R4.33** — `retire` refuses (exit 1, nothing written) unless every task owned by the feature is `Live` or
  `Dropped` and the feature has no open decision (R5.23); a feature with no task qualifies. Every task keeps its
  owner: R4.6 accepts a retired key as an owner, with the retired entry's prefix. The tasks stay in the registry
  and on Full Progress, as text rows with no link. Verified by `test_retire_refuses_a_feature_with_an_open_task`.
- **R4.34** — Full Progress section 1 lists the retired features in one closed `<details class="retired-features"
  data-group="features-retired">` after the two feature folds, titled `Retired feature artifacts (n)`, one `<li>` line each: the title, the key,
  `retired DD Mon` and, when kept, the decisions archive. The fold is absent when none is retired. It is drawn from
  the manifest, so INV-3 covers it. Verified by `test_retire_moves_the_feature_and_check_stays_clean`.
- **R4.35** — A retired key is not reused: `feature-new` refuses a key in `retired_features` and any prefix a retired
  feature holds, unless `--force` is given for the key. `--force` removes the retired entry, so the key is a live
  feature again and its old tasks belong to it (the new feature must keep the old prefix, else R4.6 refuses the
  change); a prefix held by a retired feature under another key is refused even with `--force`. `task-add` and
  `set-task-status` refuse a retired owner's tasks (R4.36). Verified by
  `test_retired_tasks_are_history_and_the_key_is_not_reused_without_force`.
- **R4.36** — Without `--yes`, `retire` is a dry run: it prints the tasks it keeps, each file it would delete with its
  size, the total, and the archive it would write, and writes nothing (`--json`: `dry_run`, `files`, `bytes`, `tasks`,
  `archive`, `archive_bytes`). With `--yes` it is a writing command like any other (R7.1): it writes files and stops
  (R4.13), puts everything back when the result would be invalid, and renders Full Progress. It never deletes a
  claude.ai page: a page of a retired feature stays on the `retired` list until the owner confirms its deletion
  (R4.23). The tasks of a retired feature are history: `task-add --owner KEY` and `set-task-status` on them are refused.
  Verified by `test_retire_dry_run_lists_files_and_changes_nothing`, `test_retire_leaves_git_alone_and_a_failed_retire_restores_the_files`.

### 4.11 The record folder

- **R4.37** — The record folder is a per-project setting, a folder relative to the repository root and strictly
  under `docs/` (for example `docs/work/artifacts`). The script and the hooks resolve it with one function
  (`artifact_queue.record_rel`), in this order:
  1. `record_dir` in `.claude/artifacts.json` (committed with the project);
  2. `docs/artifacts`, when `.claude/artifacts.json` exists without `record_dir`;
  3. `record_dir` in `docs/docs.json`, when `.claude/artifacts.json` does not exist;
  4. `docs/artifacts`, when it holds a `manifest.json` and `docs/project` does not, so a record in the old default
     folder keeps working;
  5. else `docs/project`.

  A value that is absolute, contains `..`, is `docs` itself or lies outside `docs/` is refused: every command that
  needs the record exits 2 naming the setting, and the hooks read `docs/artifacts` when `.claude/artifacts.json`
  exists, else `docs/project`. Every path this specification gives as `docs/artifacts/` means this folder. Verified by
  `test_record_dir_setting_absent_is_the_old_path`, `test_record_dir_setting_is_used_by_every_command`,
  `test_record_dir_setting_outside_docs_is_refused`, `test_hooks_read_the_record_dir_setting` and the cases of
  `claude/plugins/docs/tests/test_artifacts_ds219.py`.
- **R4.38** — `move-record NEW_DIR [--yes]` moves the record folder to NEW_DIR (same rules as R4.37) and writes the
  setting; moving back to `docs/artifacts` removes the key. It is a plain file move: it does not run git, so the
  project commits the moved folder and `.claude/artifacts.json` when it chooses (R4.28). Without `--yes` it is a
  dry run that prints the plan and writes nothing. It refuses (exit 1) a NEW_DIR that exists and is not an empty
  folder, and (exit 2) one that contains the current folder or lies inside it. Verified by
  `test_move_record_dry_run_changes_nothing`, `test_move_record_moves_the_folder_and_writes_the_setting`.

- **R4.39** — The plugin never commits or pushes the project's record or any branch of the project. The one exception is the `progress` branch (R4.13, R4.28): with `progress_branch.enabled` true in the manifest, `progress-branch --push` writes and pushes ONLY that orphan branch, from its own worktree, with no model (feature spec R5.43). A missing key is `false`. Verified by `test_progress_branch.py` and `test_dl484_progress_default.py`.
- **R4.40** — Setup writes `progress_branch.enabled` once, from the owner's answer (default yes), through `init --progress-branch yes|no` or `progress-setting`. Without the flag nothing is written. The schema default `false` describes a missing key and does not change. Verified by `test_dl484_progress_default.py`.
- **R4.41** — A command run inside a linked git worktree reads and writes the record of the main checkout, never the worktree's own copy, and says so once on stderr. A task added or numbered there cannot reuse an ID or land in the wrong copy. The lock of R4.17 is the main checkout's. Verified by `test_dl587_record_writes.py`.
- **R4.42** — The record lock is held only while the record is read, changed, rendered and validated. The host (`gh`: live CI runs), the publish copy and the docs index build run with no lock held; `refresh_ci_runs` asks the host on a copy of the tasks and the lock covers only writing the result. A lock whose holder process is gone is taken over at once; a lock older than 300 seconds is taken over too. A command that cannot get the lock in 60 seconds writes nothing, prints `RECORD WRITE FAILED` with the holder's pid and the lock's age on stderr, exits 1, and leaves `.claude/artifacts-record.lock-failed` (git-ignored) for the end-of-turn drift check (DELIVERYSPEC DL-138). The next write that gets the lock removes that file. Verified by `test_dl587_record_writes.py`.
- **R4.43** — `set-task-statuses --file <json|->` sets many tasks Built or Live in one locked write (`[{"id": "DM1", "status": "Built"}]`). It never moves a row backwards: a task already at or past the status, and a Dropped task, is skipped, so a second run changes nothing. An unknown task or one of a retired feature is reported and the others are still written; the exit code is then 1 and stderr names them. Each written task gets what `set-task-status` gives it (`changed`, Expected set to today, no basis, no `waits_on`). It is the writer the delivery watcher uses (DELIVERYSPEC DL-136). Verified by `test_dl587_record_writes.py`.

---

## 5. Artifact structure and look

### 5.1 Templates

The templates hold `{{placeholders}}`: `title`, `fonts_link`, `design_css`,
`structure_css`, `extra_css`, `kind_label`, `project`, `hero`, `contents`,
`sections`, `stamp`.

- A feature artifact is rendered as a complete HTML document. It opens in any
  browser on its own.
- The full-progress artifact is rendered as an HTML fragment beginning with
  `<title>`, as the Artifact tool expects (no `<html>`, `<head>` or `<body>`).

§5.5 describes both.

- **R5.1** — A feature artifact's title is `Feature: <name>`; the full-progress
  artifact's is `Full Progress: <project>`.
- **R5.2** — Sections are numbered from 0 in order with no gaps, and the
  contents list shows the same numbers and titles.
- **R5.3** — Section 0 is titled `Status and checklist`. In a feature artifact
  it holds, in order: the stamp, the lede (omitted when empty, R5.7), the At a
  glance block (R5.33), the tiles, the status key and the checklist. Full
  Progress's section 0 follows R5.61.
- **R5.4** — A feature artifact's last section is `History`, a table
  `Date | Change`, newest first. The full-progress artifact has no History.
- **R5.5** — The stamp reads `Last update: DD Mon HH:MM (<timezone_label>)` in
  a `<time>` element whose `datetime` attribute is the ISO time with offset.
- **R5.6** — The full-progress artifact's section 1 lists every feature
  artifact, split in two folds (R5.50), each holding a table `Feature artifact | Last updated | Tasks | State | Where it stands`:
  its link to the feature's file (R5.30, R5.31), the time its page was last
  updated (its stamp, `DD Mon HH:MM` in a `<time>` element, from the manifest
  entry's `updated`, R4.30), its task ID range, its State (R5.44) and one line on where it stands
  (taken from its `meta.json` lede's first sentence, or its generated summary
  when the lede is empty, R5.36). The committed rows of each table are in the default order
  (R5.39): Last updated, newest first, ties by title. Section 1 is generated, so the full-progress artifact's
  content files `01-*.html` onward render as sections 2 and up.

### 5.2 Lede, At a glance and tiles

- **R5.7** — The lede is the content lede alone, in `<p class="lede">`: a short
  note (§4.4). When the content lede is empty the paragraph is omitted. The
  statuses are not in it. The At a glance block's Needs you group is the one
  R5.34 lists. It reads `Nothing needs you.` when no task and no decision
  waits. `check` finds a Needs you group that differs from the generated set.

§5.6 specifies the At a glance block itself (R5.33 to R5.35).

- **R5.8** — Tiles show the count of each status that has at least one task,
  in the order of §6.1, computed from the registry.
- **R5.8a** — A tile's label names what it counts: `tasks <status in lower
  case>`. For example, `123` over `tasks live`; in the singular, `1` over
  `task running`. Verified by `tiles_say_tasks`.
- **R5.9** — The full-progress artifact embeds a window of the registry, not the
  whole registry, as `<script type="application/json" id="task-registry">`, the
  only JSON script it contains. The window holds every task whose status is not
  `Live` or `Dropped`, and the `Live` and `Dropped` tasks whose `changed` is within
  14 days of the page stamp (`EARLIER_DAYS`). It keeps every other top-level key of
  the registry, adds `"omitted"` (how many tasks it left out) and `"full_registry"`
  (the repository path of the whole `registry.json`), and is written without
  indentation. The checker compares the embedded JSON with this window. The only other script allowed in any artifact is the
  template's own theme-toggle and contents script, byte-identical to the
  template.

### 5.3 Design

- **R5.10** — Every artifact includes `templates/project-artifact.css`
  unchanged, plus one token block: `docs/artifacts/design.css` when the
  manifest says `design.css`, else `design/default-design.css`.
- **R5.11** — A token block defines every token of the contract in
  `design/DESIGN.md`, light values on `:root`, dark values under both
  `@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) }`
  and `:root[data-theme="dark"]`. The plugin's default design keeps the full
  contract. A project's `design.css` needs only the accent tokens: the page,
  surface, ink and rule tokens and the size tokens come from the default, and
  a file that sets them is accepted with a warning that they are ignored.
  `design set` and `check` refuse a `design.css` that lacks an accent token,
  or its dark value, and name the token.
- **R5.12** — A project's own design is found by the `feature-artifact-new` or
  `full-progress-artifact-new` skill, in this order: design-token files,
  Tailwind or theme configuration, CSS custom properties in the app, the live
  site if the project names one. The skill shows the owner what it found and
  writes `design.css` only after the owner agrees; otherwise the default.
- **R5.13** — Artifacts work in light and dark, and at 360 px wide with a
  16 px side gutter and no sideways page scroll; tables scroll inside their
  own box.

### 5.4 Decisions

A feature artifact shows the owner's choices between options (designs,
approaches, names). It keeps visible what the owner was offered, what was
recommended and what was chosen. The choices are kept in
`content/<key>/decisions.json` and drawn by the renderer. They are never
written as a content section.

```json
{"decisions": [
  {"id": "D1", "question": "Which layout for the checkout page?", "asked": "2026-10-10",
   "status": "decided",
   "options": [
     {"label": "Single page", "summary": "One scroll, all fields.", "recommended": true,
      "preview": "<pre>...</pre>"},
     {"label": "Three steps", "summary": "Address, delivery, payment."}],
   "chosen": "Single page", "decided": "2026-10-10",
   "owner_words": "single page, fewer clicks", "task": "AR9"}]}
```

**Data**

- **R5.14** — A feature artifact MAY hold `content/<key>/decisions.json`: an
  object with one key, `decisions`, a list of decision objects. A decision has
  `id`, `question` (1 to 200 characters), `asked` (a date, `YYYY-MM-DD`),
  `status`, `options`, `chosen` and `decided`, and optionally `owner_words`
  (the owner's own words, verbatim), `task` and `replaces`. An option has
  `label` (1 to 60 characters), `summary` (1 to 400; for a decision asked before 2026-11-14 an empty summary is a warning on `task-add`, fixed by `decisions-migrate --feature KEY [--fill-from-title] [--dry-run]`) and optionally
  `recommended` (true or false), `preview` and `image`. Other fields are
  refused. The full-progress artifact has no `decisions.json`. The file is part
  of the artifact's content: `export-content` and `edit-content` carry it, and
  the script validates it.
- **R5.15** — Decision IDs are `D1`, `D2`, ... in file order, oldest first,
  with no gap; an ID is never reused and a decision is never removed. The series steps over the IDs
  that the project decisions file holds (R5.67).
  `edit-content` refuses an edit that removes a decision or changes the status,
  choice or date of a decided one. A changed mind is a new decision that names
  the one it replaces (R5.18).
- **R5.16** — A decision has 2 to 6 options with unique labels (compared
  without case); a yes/no question lists Yes and No as its options. At most one
  option is `recommended`. `status` (the decision status) is `decided` or `open`. A `decided`
  decision has `chosen` equal to one option's label and `decided` a date not
  before `asked`. An `open` decision has `chosen` and `decided` null and no
  `owner_words`.
- **R5.17** — `preview` is a small HTML fragment of at most 4000 characters
  with no `<script>`, `<style>`, `<iframe>`, form, `on*` attribute, `id`, script
  URL or external URL (`http:`, `https:` or `//`); an inline `style` attribute
  may not use `url()`, `@import` or fixed positions; a `data:` URL must be a
  base64 image. `image` is `assets/<file>` under the artifact's content folder:
  the file exists, is a png, jpg, gif or webp, and is at most 300 KB. The
  renderer embeds it as a `data:` URL. An option has a preview or an image, not
  both.
- **R5.18** — `replaces` names an existing earlier decision of the same
  artifact. `task` is a task ID that exists in the registry.
- **R5.19** — A content file whose `<!-- title: -->` is `Decisions` is refused
  (R4.10 applies to fragments in general); decisions are drawn only from
  `decisions.json`.

**Rendering**

- **R5.20** — When `decisions.json` has any decision, the renderer draws a
  generated section titled `Decisions` just before `History`, numbered with the
  other sections (R5.2). Decisions are listed newest first (highest ID first).
  A feature artifact with no decision has no such section.
- **R5.21** — Each decision shows its ID and question, and its options side by
  side as cards: one column at phone width (R5.13), several where there is
  room. Each card shows the label, the summary and the preview or image, all in
  full.
- **R5.22** — In a decided decision the chosen card is marked: an accent
  border, a chip `Chosen by the owner · DD Mon` (the `decided` date) and, when
  given, the owner's words as a quote. Every other card is shown in full but
  muted, with a chip `Not chosen`. The recommended option carries a
  `Recommended` tag whether or not it was chosen.
- **R5.23** — An open decision has a `Needs you` chip on its question and no
  chosen card; its options carry no `Not chosen` chip. A replaced decision (one
  that a later decision names in `replaces`) is collapsed in a closed
  `<details>` whose summary reads `Replaced by Dn`, and has no `Needs you`
  chip.
- **R5.24** — Colour comes only from the design tokens (R5.10); the structure
  stylesheet holds the section's layout. The section adds no script (R5.9) and
  is part of the render, so INV-3 covers it.

**Where decisions surface**

- **R5.25** — Open, unreplaced decisions also count as Needs you (R5.34). In the
  full-progress artifact's section 1 a feature's line ends with `n decisions
  open.` (`1 decision open.`) when it has any.
- **R5.26** — `check` warns, without failing, for an open, unreplaced decision
  whose `task` is not a task of that feature in Needs you, or, when it names no
  task, when the feature has no task in Needs you.

### 5.5 Standalone files, the publish copy and links

Only the full-progress artifact is published (R9.1; why: §15). A feature
artifact is a file in the repository. Anyone with a checkout opens it by
double-click.

**The feature file**

- **R5.27** — A feature artifact's rendered file is a complete HTML document:
  it begins with `<!doctype html>` and has `<html lang="en">`, a `<head>` and a
  `<body>`. The `<head>` holds `<meta charset="utf-8">`, a viewport meta
  (`width=device-width, initial-scale=1`), the `<title>` (R5.1), the
  `artifact-kind` meta, the fonts link and the three `<style>` blocks of
  R5.10; the body holds the page and the template's own script (R5.9). Verified
  by `feature_artifact_is_a_standalone_document` and `check_r527_standalone_document`.
- **R5.28** — That document needs nothing but a browser. The structure
  stylesheet and the token block (R5.10, R5.11) are inlined in `<style>`
  elements; the only `<link>` elements are the preconnect and stylesheet links
  to Google Fonts (`fonts.googleapis.com`, `fonts.gstatic.com`) that the token
  block's font URL gives; no `<script src>`, no other stylesheet and no image or
  font file of the record is referenced. It looks the same in light and dark as
  it did as a claude.ai artifact: both themes' tokens are present (R5.11) and the
  theme-toggle script is the template's own (R5.9). Verified by
  `feature_artifact_needs_no_host` and `check_r528_no_external_resources`.
- **R5.29** — The full-progress artifact's rendered file stays a fragment
  beginning with `<meta charset="utf-8">` and then `<title>`, with no `<html>`,
  `<head>` or `<body>`, as the Artifact tool expects. Verified by `full_progress_is_a_fragment_beginning_with_title`
  and `check_r529_full_progress_fragment`. Every HTML page the plugin writes
  (feature pages, the Full Progress repo copy, its publish copy and its local
  copy) declares UTF-8 in its first 1024 bytes, so a page opened as a local
  file shows `·` and `…` correctly. The artifact host wraps the fragment and
  keeps the tag.

**Links to the feature files**

- **R5.30** — In the committed full-progress file, section 1 and every task's
  Item link to a feature artifact by its file name relative to the file,
  `feature-<slug>.html` (a `href` with no scheme and no folder), so the links
  work when the file is opened from a checkout. Every task of a feature has this
  link; a project task has none. Verified by `full_progress_links_are_relative`
  and `check_r530_relative_links`.
- **R5.31** — `pending` hands the session a separate publish copy: the same
  render with the same stamp, written to `.claude/artifacts-publish/<file>` in
  the session's repository (git-ignored, R10.2). A page on claude.ai cannot open
  a `file:` link, so in the publish copy each feature artifact in section 1 is
  named as text with a "Copy link" button (`<button class="copy-link">`) that
  copies its address to paste into the browser's address bar; the address is an
  absolute `file:///` URL built from the repository root on this machine:
  `file:///` plus the absolute path with forward slashes, each segment
  percent-encoded (a space is `%20`), for example
  `file:///C:/GitHub/dev-standards/docs/artifacts/feature-x.html`.
  The target is the feature file in `docs/artifacts/` of the working tree. The address
  is shown as selectable text (`<code class="local-path">`, hidden until then)
  only when the clipboard refuses. The publish copy has no link to a feature
  file anywhere: its checklist rows carry none, and only section 1 has the
  buttons, one per feature. The publish copy is outside the record. Verified by
  `publish_copy_has_file_links`, `publish_copy_path_encoding`,
  `publish_copy_with_partial_links_keeps_relative_for_the_rest` and
  `test_pending_and_mark_published`.
- **R5.32** — `mark-published` records the SHA-256 of the committed render, not
  of the publish copy (R4.3), so writing a publish copy never makes the record
  look stale: `pending` compares the committed file with `published_sha256`.
  Verified by `test_pending_and_mark_published`.

### 5.6 At a glance, notes and the feature table

- **R5.33** — Section 0 holds, right after the lede and before the tiles, an
  *At a glance* block generated from the registry: `<div class="at-a-glance">`
  with one `<details class="glance-group" data-glance="<kind>">` per kind (a
  collapsible group, R6.13), a `glance-label` and a list of items one per line. An item is the task ID
  (`<span class="task-id">`), the item text and, for an open status, the
  Expected (and its `expected_basis`, R6.10). The block is drawn on feature
  artifacts only, from the feature's own tasks and decisions; Full Progress has
  none (R5.61). It is deterministic (R7.4).
- **R5.34** — The groups, in this order, each omitted when empty except the
  first:
  1. `you` *Needs you*: tasks in Needs you, then Waiting or On hold tasks that
     wait on the owner (R5.34a), then Failed, then every open, unreplaced
     decision as `<ID> <question>` (R5.25).
  2. `running` *Running now*: Running tasks, soonest Expected first.
  3. `built` *Built, not released*: Built tasks, newest first.
  4. `waiting` *Waiting for other work*: Waiting, then On hold, except those
     that wait on the owner.
  5. `live` *Live in the last 24 hours*: Live tasks whose `changed` is within 24
     hours of the stamp, newest first, at most 8, then an item `and N more`.

  To do tasks are not listed. A group in a feature artifact never names a task
  of another owner.
- **R5.34a** — Who a Waiting or On hold task waits on is its optional field
  `waits_on`, `owner` or `work`; absent means `work`, so a record without the
  field groups as before the split, except that the group is now named *Waiting
  for other work*. `task-add` and `set-task-status` take `--waits-on owner|work`
  (`--waits-on ""` clears it on `set-task-status`); the field belongs to a Waiting
  or On hold row only: it is dropped when the status becomes any other and
  ignored with a warning when given for one, and `check` reports a value other
  than `owner` or `work` and the field on a row that does not wait. In the `you`
  and `waiting` groups a row of a Waiting, On hold or Needs you task reads its
  dependency first (`<span class="glance-dep">`), then the item, then the
  Expected: the dependency is the task's `expected_basis`, else the name of the
  release it `rides`, else the first sentence of its `detail`, cut to 80
  characters; the basis is then not repeated under the Expected. The count of the
  `you` group (R6.13) is the number of those tasks, Failed tasks and open
  decisions; the Needs you sentence (R5.7) and a feature's generated summary
  (R5.36) count the owner's waits as Needs you. Verified by
  `glance_splits_owner_waits_from_work_waits`, `glance_default_waits_on_work_keeps_old_grouping`,
  `glance_needs_you_count_matches_the_section`, `check_finds_a_wrong_split_or_dependency`,
  `test_waits_on_is_stored_and_defaults_to_work` and `test_check_refuses_a_bad_waits_on`.
- **R5.34b** — `waits_on` may also be `project`: the task waits on another
  project (DL536). It groups like `work` (*Waiting for other work*, never in the
  `you` group or the Needs you count), its dependency text starts with `another
  project: `, and a feature's stands line says `on another project` when the row
  has no basis. `task-add` and `set-task-status` take `--waits-on project`, and
  `check` accepts it. Verified by `test_waits_on_project_is_accepted_and_reads_another_project`.
- **R5.35** — `check` finds a group that does not list exactly the tasks (and
  decisions) of its statuses in the order of R5.34, a missing or extra group, a
  group out of order, or a wrong `and N more`.

- **R5.36** — When a feature's lede is empty, its line in the full-progress
  artifact's section 1 (R5.6) is its generated summary, from the registry:
  counts of its Running, Built, Waiting, To do, On hold and Live tasks, then
  `nothing needs you` or `N need(s) you`, as `2 running, 3 built, nothing needs
  you.` The column is never blank.
- **R5.37** — `check` warns, without failing, for a lede over 300 characters:
  keep the note to one or two sentences; the At a glance block lists the
  statuses. Records written before this requirement stay valid.
  The same warning applies to a lede that names a train
  label such as `train-2026-10-11-47` or a pull request as `#NN`; both go stale.
  `check` also warns, never as an error, when the Full Progress lede names
  `RELEASE-n` and a higher-numbered release is Live:
  `content/full-progress/meta.json: the lede names RELEASE-14 but RELEASE-35 is live; update it with edit-content`.
  `render` prints the same line as a note. Only the release number is
  compared; the record keeps no content change times.

- **R5.38** — Right under the stamp, a feature artifact shows `Full Progress
  published: DD Mon HH:MM (<timezone_label>)` in `<p class="full-progress-published">`,
  the time linking to Full Progress's `url`. It comes from the manifest's
  `published_at` and `url` and is omitted before the first publish. Recording a
  publish never moves a page's stamp: `mark-published` draws the feature pages
  again keeping their stamp and their `updated`, so Full Progress, which shows
  those stamps, does not change and is not listed by `pending` again. A command
  that renders features and Full Progress draws the features first, then Full
  Progress, so its section 1 shows the stamps just written (R7.4, INV-3).
  Verified by `test_publish_does_not_loop` and `feature_page_says_when_full_progress_was_published`.
- **R5.39** — The headers `Feature artifact` and `Last updated` of section 1 are
  buttons (`<button type="button" class="sort-header" data-sort="name|updated">`).
  A click sorts the rows by that column. A second click reverses the order. An
  arrow and `aria-sort` on the header show the current order. The page starts
  in Last updated, newest first (the committed order). The template's own
  script does the sorting on the page. It stores nothing and calls nothing
  outside the page, so it works in the publish copy, whose Copy link buttons
  (R5.31) keep working in any order. Verified by `check_r539_sort_headers_and_order` and
  `full_progress_sort_script`.

### 5.7 Releases, the release timeline and the State column

- **R5.40** — A task may be a **release**. A release row carries `"release": true`
  and may carry `"phases"`, `"risk"`; any task may carry `"rides"`. All are
  optional, so a record without them stays valid:

  ```json
  {"id": "DS51", "release": true, "expected": "10 Oct ~18:00",
   "phases": [{"name": "agents", "start": "2026-10-10T17:30+01:00", "end": "2026-10-10T17:45+01:00"},
              {"name": "merge", "start": "2026-10-10T17:54+01:00", "end": "2026-10-10T18:00+01:00"}],
   "risk": {"label": "+1 fix round", "minutes": 10}}
  ```

  A phase `name` is `agents`, `join`, `ci`, `fix` (a fix round between a red CI
  and the next CI) or `merge` (merge and cleanup). `ci` and `fix` may repeat
  (agents, join, ci, fix, ci, merge); a numbered repeat of any name (`ci2`, `fix2`) is also a phase name and shows in time order; the others appear at most once; `start` and `end` are ISO times with an offset, `end` after
  `start`. With `--phase NAME=HH:MM-HH:MM`, an end earlier than its start is the
  next day (`ci=23:48-00:28`), and the phases given after it continue on that
  day, so give them in time order; an end equal to its start is refused. `risk` is one named risk: a `label` of at most 40 characters and
  whole `minutes` of at least 1. `rides` is the ID of a release task, which must
  exist and be a release. Phases and risk belong to a release row only. The
  commands set them: `task-add` and `set-task-status` take `--release [N]`,
  `--phase NAME=HH:MM-HH:MM` (today, in the project's zone) or
  `--phase "NAME=DD Mon HH:MM-DD Mon HH:MM"`, repeatable and replacing all
  phases, `--phase ""` to clear them, `--risk "LABEL=MINUTES"` (`--risk ""`
  clears it) and `--rides ID` (`--rides ""` clears it). A command refuses a
  `--rides` that is not a release, and phases or risk on a task that is not a
  release. `check` reports the same (R5.40). Verified by `test_release_flags_store_the_fields`,
  `test_release_refusals` and the release fixtures of `test_check_fixtures`.
- **R5.41** — A release's Expected is the sum of its phases: when a release in
  an open status has phases, its Expected (before any `; note`) must equal
  `DD Mon ~HH:MM`, the end of its last phase to the minute. When a writing command
  gives `--phase` or changes the status or `--basis` without `--expected`, Expected is
  set to the end of the last stored phase (the date rolls past midnight; a `; note` is
  kept), and `task-add --release --phase` may leave `--expected` out. A command that
  passes an `--expected` which differs from the phases is refused, naming the right
  value, and `check` reports a mismatch (R5.41). There
  is no silent padding. A margin for what may go wrong is named as the
  release's `risk` and is not added to Expected. Verified by `test_release_expected_is_the_end_of_the_last_phase`,
  `rule_file_carries_the_release_rule` and the R5.41 fixture of `test_check_fixtures`.
- **R5.41a** — A release that is open in Running or Waiting has phases. The
  release is the task's own, or the one it rides (`rides`, R5.40). `set-task-status`
  exits 1 when it moves a task to Running or Waiting and that release has no phases
  once the command is applied; the message says to give
  `--phase agents=HH:MM-HH:MM` and the other phases. A move to To do, Built, Live
  or Dropped, and a task with `--no-release` (R5.47a), are exempt. The escape hatch
  is `--no-phases REASON`: it stores `no_phases` (the reason, at most 80 characters)
  on the release, is accepted only with Running or Waiting, and refuses an empty
  reason or a one-word reason. `check` reports a Running or Waiting release with
  no `phases` and no `no_phases` reason (R5.41a), so an old record or a hand edit
  is caught and CI fails on it; a row last changed before 26 Nov 2026 is a warning
  instead. `no_phases` belongs on a release row only. The page shows the reason in
  the release table (R5.42c). Verified by `test_running_release_needs_phases`,
  `test_no_phases_escape_hatch`, `test_no_phases_refusals`,
  `test_check_finds_a_release_without_phases` and `test_older_row_without_phases_warns`
  in `claude/plugins/docs/tests/test_artifacts_ds278.py`.
- **R5.42** — Section 0 of the full-progress artifact holds, after the status key
  and before the checklist, the **release timeline** whenever at least one
  release is open (Running, Waiting, To do, Needs you or On hold) and nothing
  otherwise: `<figure class="release-timeline">` with a `<figcaption>` reading
  `Next releases (<timezone_label>)`, an inline `<svg>` and a legend. It has one
  row per open release, ordered by Expected (ties by ID); each label is
  `<ID> · <item>` and, below it, the IDs of the tasks whose `rides` names it.
  Releases due within a day (a time in Expected, or phases, ending no more than
  24 hours after the stamp, whatever the calendar date; R5.42a) share a
  time axis drawn to scale: from the earliest phase start, Expected or stamp to
  the latest Expected or worst case, floored and ceiled to the half hour, with a
  tick every 30 minutes (every hour beyond 4 hours). Only the first and last tick are
  always labelled; a tick between them is labelled only when its text, with a
  small gap, clears the label before it and the last label, so time labels never
  print on top of each other (`axis_labels_keep_a_gap`). A release whose Expected is
  more than 24 hours after the stamp, or has no time, sits after an axis break in one slot per day, as
  an outline diamond with the day. A release without phases is an outline diamond at
  its Expected only (R5.42c). The figure is deterministic (R7.4): the "now" mark is the
  render stamp, never the wall clock. `check` finds a missing, extra or misplaced
  timeline and a wrong caption (R5.42). Verified by `timeline_rows_axis_and_break`,
  `timeline_axis_is_to_scale_from_the_earliest_phase`, `timeline_is_absent_without_open_releases`,
  `timeline_without_phases_is_a_diamond_at_expected` and `check_finds_a_wrong_timeline`.
- **R5.42a** — The time axis may cross midnight: a tick at midnight, and the
  first tick after it, carry the date (`12 Oct 00:00`), and the "now" mark is
  drawn wherever the stamp falls on the axis. A release expected at `00:05` the
  next day, drawn at `23:57`, keeps its phase bars and its Expected diamond on
  the axis; it never falls back to a bare day slot. `check` finds a timed
  release within 24 hours drawn in a day slot (R5.42a). Verified by
  `timeline_crosses_midnight`, `timeline_phase_spans_midnight` (one phase running
  across midnight) and `check_finds_a_timed_release_in_a_day_slot`.
- **R5.42b** — The release timeline carries a second strip, **Other work (no
  release)**, below the release rows and in the same figure, so it shares the
  axis, the axis break and the phone-width scroll. It has one row per task that
  is Running, Waiting, Needs you or To do, carries `no_release` (R5.47a) and has
  an Expected today or tomorrow (an overdue one stays); a Built, Live, Failed or
  On hold task is not shown. Each row is labelled `<ID> · <item>` (cut like the
  release rows), and a task due within 24 hours is a bar from its start (the
  task's optional `started` ISO time, R5.48, else the stamp) to its Expected, coloured
  by status with the status key's colours, with the Expected and its
  `expected_basis` as the label under it; a later or untimed Expected is an
  outline diamond in its day slot. A row past its Expected is outlined in the
  failed colour. Rows are ordered by Expected (ties by ID). With no open
  release the figure still appears when the strip has a row. The caption stays
  `Next releases (<timezone_label>)`. Verified by
  `other_work_strip_renders_beside_the_release_rows` and
  `other_work_strip_alone_and_overdue`.
- **R5.42c** — A release with no phases is drawn as an outline diamond at its
  Expected (never a filled one: a filled diamond is the end of the last phase),
  and its Live ETA cell in the release table reads `<time> · no phases`. When it
  carries a `no_phases` reason (R5.41a), the table's Item cell shows the line
  `no phases: <reason>`. The legend says an outline diamond alone is an
  estimate with no phases. The figure stays deterministic (R7.4). `check` finds
  a release row that does not match. Verified by `test_no_phases_diamond_is_an_outline`,
  `test_no_phases_live_eta_cell` and `test_no_phases_reason_in_the_table`
  in `claude/plugins/docs/tests/test_artifacts_ds278.py`.
- **R5.43** — The look of the timeline uses the design tokens only, through
  classes of the structure stylesheet: phases are bars in `--running-mark`
  (agents), `--signal` (join), `--live` (PR CI) and `--ink` (merge and cleanup);
  Expected is a filled diamond labelled `live ~HH:MM`; a risk is a thin
  `--rule-strong` extension from Expected to Expected plus its minutes ending in
  an outline diamond labelled `LABEL → worst ~HH:MM`; a `--failed` line labelled
  `now HH:MM` marks the stamp when it falls inside today's axis. The `<svg>` has
  `role="img"` and an `aria-label` stating each release's Expected and worst
  case; the legend under it names the four colours and says Expected is the sum
  of the phases. At phone width the figure scrolls inside its own
  `div.timeline-scroll` (the `<svg>` has a `min-width`), so the page does not. The drawing is never scaled up: its `viewBox` is at least 960 units wide and the `<svg>` carries a `max-width` equal to that width, so text is drawn at its own size on a wide page (`timeline_is_never_scaled_up`).
  Both themes follow from the tokens. Verified by `timeline_risk_now_and_accessibility`,
  `timeline_is_deterministic_and_uses_the_stamp_for_now`, `timeline_is_never_scaled_up` and `timeline_css_uses_tokens`.
- **R5.44** — The feature table of section 1 has a `State` column right after
  `Tasks`. A feature with no task in an open status (any status but Live) and no
  open decision (R5.23) shows one `Complete` chip (`status-live`); otherwise one
  chip per status with its count, as `2 Running`, in the order Running, Needs
  you, Failed, Waiting, Built, To do, On hold, then `N open decision(s)` in a
  Needs you chip. `check` finds a State that differs from the registry
  (R5.44). Verified by `state_column_counts`, `check_state_column` and
  `test_state_column_counts_in_the_record`.

### 5.8 Release numbers and items grouped by release

- **R5.45** — A release is numbered. A release row carries `"release": <n>`, a
  positive integer unique among all releases of the registry, Live ones
  included; the release is named `RELEASE-<n>` wherever it is shown. `--release`
  on `task-add` or `set-task-status` gives a task that is not yet a release the
  next number: one past the highest of the registry and of the delivery ledger
  (`.delivery/ledger.json`, `trains[].release_no`; read, never written), 1 when
  there is neither, and leaves an existing number alone. `--release N` sets
  number N, and on a task that already has a number it corrects the stored one;
  a number another release task uses is refused. Numbers are otherwise never
  reused or changed, like task IDs (R4.5). `--rides` takes a release's task ID or its name `RELEASE-<n>`;
  `rides` always stores the task ID. An older record's `"release": true` rows
  are numbered by the migration (§4.7) in order of `changed`, oldest first, ties
  by ID; `check` reports a `release` that is not a positive integer, a repeated
  number, and `true` left after migration (R5.45). Every release row's Item, in
  the checklists, the At a glance block and the timeline, starts with a
  `<span class="release-name">RELEASE-<n></span>` before its text; the timeline
  label reads `RELEASE-<n> · <item>` (replacing `<ID> · <item>` of R5.42) and
  the task ID stays in the row's ID cell. When the item itself already starts with
  its own `RELEASE-<n>` (optionally followed by `:` or ` · `), that lead is left
  out of the item text shown, so the number appears once (`RELEASE-55: ops` shows
  as `RELEASE-55 · ops` in the timeline); the registry keeps the item as written,
  and `check` compares the item as shown. The stored number is the only name a
  release is shown by, in the Item, the group header, the timeline and the
  `dropped: folded into` line. An Item that starts with a different `RELEASE-<m>`
  has that lead left out of the text shown, and `check` reports it (R5.45); when the
  delivery ledger records that lead's number, the report says the stored number is
  wrong and gives the command `set-task-status <id> --release <n>`, otherwise it
  names both values and says to correct the Item; a writing command refuses a change that would leave such a lead. Dropped releases keep
  their number, so the next number stays the highest plus one. Verified by `release_number_is_shown_once`,
  `test_release_numbers_are_assigned_and_never_reused`,
  `test_release_number_follows_the_delivery_ledger`, `test_release_label_advice_uses_the_ledger`,
  `test_phase_crossing_midnight`,
  `test_rides_accepts_the_release_name`, `test_migration_numbers_old_releases`
  and the R5.45 fixtures of `test_check_fixtures`.
- **R5.46** — The full-progress checklist is grouped by release, in this order,
  each group omitted when empty:
  1. one group per open release (R5.42), ordered by Expected, ties by number,
     headed `RELEASE-<n> · live ~HH:MM` (the Expected's time; `live DD Mon` when
     it has no time; `not scheduled` when it has no Expected and no timed
     phases), with ` · worst ~HH:MM` added when the release has a risk;
     its rows are the release row first, then every task riding it in the order
     of R6.2 (Running, Waiting, To do, Needs you, Failed, On hold, Built, Live),
     ties by ID;
  2. `Not in a release yet`: Running, Waiting and To do tasks that ride no open
     release, earliest Expected first;
  3. `Needs you, failed or on hold`, then `Live or built`, as in R6.2, holding
     only tasks that ride no open release.
  A task appears in exactly one group. In `Live or built`, and
  in a feature artifact's checklist, a row that rides a release shows
  `<span class="release-name">RELEASE-<n></span>` in a muted line under its
  Item, so what shipped in each release stays visible. Feature artifacts keep
  the groups of R6.2. `check` finds a row in the wrong group or order, a missing
  or extra group, a wrong heading and a missing release line (R5.46). The
  look uses the tokens only: a group heading like R6.2's, in the `<summary>` of R6.12, with the release
  name in `--ink`; `.release-name` is the mono face in `--signal`. Verified by
  `full_progress_groups_by_release`, `release_group_heading_with_risk`,
  `rows_show_the_release_they_rode` and `check_finds_a_row_in_the_wrong_release_group`.
- **R5.47** — Every task in Running or Built that is not itself a release rides
  a release (`rides`, R5.40). A writing command refuses a change that leaves a
  Running or Built task without one: `task-add --status Running` and
  `set-task-status ID Running|Built` take `--rides` in the same call when the
  task has none. `check` reports such a task (R5.47); an older record's
  existing findings do not freeze writing commands (R7.1a). The rule file says
  so in one line. Verified by `test_running_and_built_must_ride_a_release`,
  `rule_file_carries_the_rides_rule` and the R5.47 fixture of `test_check_fixtures`.
- **R5.47a** — A task that ships nothing (a publish, a study, a cleanup) may say
  so: `"no_release": "<reason>"`, at most 80 characters, set by `task-add` or
  `set-task-status` with `--no-release REASON` (`--no-release ""` clears it). Such
  a task may be Running, and any other open status, without riding a release;
  it is never Built (finished, it goes Live), never a release and never rides
  one: a command refuses `--no-release` together with `--release` or `--rides`,
  and refuses Built on a task that carries it. In Full Progress it sits in `Not
  in a release yet` with a muted line `ships nothing: <reason>`. `check` reports
  the same (R5.47a). Verified by `test_no_release_tasks_may_run_without_a_release`,
  `test_no_release_refusals` and `no_release_line_in_full_progress`.

- **R5.48** — A task row may carry `started`, an ISO time with offset: when work
  on it began. `set-task-status` (and `task-add`) take `--started "DD Mon ~HH:MM"`
  or `--started HH:MM` (today), read in the project's zone exactly as `--expected`
  and `--phase` are, and store the ISO time with that zone's offset;
  `--started ""` clears it. A start that does not parse, or that is not before
  the Expected of an open row, is refused and nothing is written, and the same
  holds when a later `--expected` would fall before it. A task that moves to
  Running with no `started` gets the current time (unless its Expected has
  already passed); a start already set is kept. The timeline's Other work strip
  draws a bar from `started` (R5.42b); the fingerprint of Full Progress includes
  it (R9.6). `check` reports an open row whose `started` is not before its
  Expected (R5.48). Verified by `test_started_is_stored_validated_and_cleared`,
  `test_started_is_set_when_a_task_first_runs` and `other_work_bar_starts_at_started`.
- **R5.49** — `Dropped` closes a task whose work was folded into another task
  (two releases merged into one) or is no longer wanted, without claiming it
  shipped (Live), broke (Failed) or waits (On hold). It is terminal and not
  open: its Expected is the date it was dropped, a dropped release is not in
  `open_releases` and has no bar on the timeline, and no task rides it.
  `set-task-status ID Dropped` needs `--into ID|RELEASE-n` (stored as
  `dropped_into`, another task; for a release, another release) or `--reason TEXT`
  (`dropped_reason`, at most 80 characters); a release needs `--into`. The fields
  belong to a Dropped row and are removed when it is reopened. Full Progress
  and feature artifacts list the row under `Live or built` with a muted line
  `dropped: folded into RELEASE-n` (`dropped: <reason>` without `--into`), the
  feature's History records the same line, and `check` reports a Dropped row
  that lacks its reason, a release dropped without a target, a target that is
  not a task (or not a release), a task that still rides a dropped release and a
  line that differs (R5.49). Verified by `test_dropped_release_is_closed_truthfully`
  and `dropped_release_is_closed_history`.

- **R5.50** — Section 1 of Full Progress is two collapsible folds, each the
  page's own `<details class="status-fold feature-group">` with its title in a
  `<summary><strong>` and a count: `Feature artifacts in progress (n)` first
  (`data-group="features-progress"`, rendered open) holding the features whose
  State is not `Complete` (R5.44), then `Complete feature artifacts (n)`
  (`data-group="features-complete"`, rendered closed) holding the features whose
  State is `Complete`. Each fold holds the R5.6 table with its sort buttons
  (R5.39) and links, sorting on its own; a fold with no feature holds no table
  and one line, `No feature artifacts in progress.` or `No feature artifacts are
  complete yet.` (`<p class="feature-none">`). The folds are not checklist
  groups (R6.12). `check` reports folds that are missing, out of order, open or
  closed against this rule, a title whose count differs from its rows, a
  feature in the wrong fold, and an empty fold with a table or without its
  line. Verified by `feature_artifacts_split_mixed_states`,
  `feature_artifacts_split_all_complete`, `feature_artifacts_split_none_complete`
  and `feature_artifacts_split_checker_finds_faults`.

- **R5.51** — Full Progress draws a foldable section `CI runs` (delivery-speed
  feature decision D48) as its last section, from `.delivery/ci-runs.json` (written by the
  delivery plugin's `ci_runs.py`, git-ignored). With no file, a file that is
  not JSON, or one whose `active` or `finished` is not a list, the section is
  not drawn. A feature artifact never has it. It is drawn into the publish copy
  (R5.31) only; the committed render never reads the file, so the committed
  render stays the same for the same record (R7.4). The section is one
  `<details class="status-fold ci-runs" data-group="ci-runs">`, closed, whose
  `<summary>` holds the title and one line: `N in progress · 20 latest · median Xm Ys · N fallbacks · N failed`. Inside, in order: the figures
  (median and p90 run time, median slot wait, fallbacks to the cloud, passed out
  of shown); the `In progress` table `Run | Why | Where | Started | Now`, where
  `Now` is one chip: `step · elapsed` for the latest real step (never `Set up
  job`, `Post Run ...` or `Complete job`), or an amber `waiting for a slot · 3m
  · fallback in 7m`; `Latest 20 finished`, at most 20 `<details class="ci-run">`
  rows, each with a result mark that is a glyph (passed, failed, cancelled),
  the bold `#run` and workflow, a middle dot and the why on the same line, one
  Where chip, total time and finish time. The chip reads kind, middle dot, host
  or OS: `Runner pool · host1`, `Windows service · host1`, `GitHub-hosted ·
  ubuntu` (OS from the runner labels, never the raw runner name), `Claude cloud
  · fallback`; colours by kind from tokens (pool teal, Windows blue-violet,
  hosted grey, cloud purple). Finish time is `HH:MM` for the day of the file's
  `generated_at`, else `DD Mon HH:MM`. Each row opens to a waterfall on one
  time scale: GitHub queue (grey), slot wait (amber; `Slot wait, then fallback
  to cloud` for a fallback run), then one row per job with its own bar (teal; the
  failure token when a step failed). Each job is a `<details>` that opens to its
  steps, so every step stays reachable; step labels stay on one line with the
  full name in `title`; and a legend of the bar colours. Times
  are tabular figures and in the stamp's time zone. Colours come from the design
  tokens only. Verified by the `ci_runs_*` cases in `claude/plugins/docs/tests/test_render_artifacts.py`.
- **R5.52** — `--phase NAME=HH:MM-HH:MM` (and `task-add`) reads a phase list with no
  date from the first HH:MM phase: that time takes the occurrence nearest now, yesterday, today
  or tomorrow, whichever is within 12 hours, the same idea as the nearest year of a
  `DD Mon` date. The R5.40 chaining then follows from that anchor (a phase that starts before the
  previous one ends is the next day, an end before its start is the next day). A phase given as
  `DD Mon HH:MM` keeps its date. A phase that lands more than 12 hours after now while the phase before it is past
  gets a warning, never a refusal, naming the phase, the date it got and the `DD Mon HH:MM` form.
  `--phase ""` with other phases is refused with the text "clear first with --phase "" alone, then give
  the new phases in a second call"; a change that leaves Expected behind the old phases is refused
  with the fix named (clear them with `--phase ""` first, or give new phases). Verified by
  `test_ar74_phase_dates`.

- **R5.53** — The `Where it stands` cell of Full Progress section 1 (R5.6) is built
  from the record on every render, not from the lede, for a feature that has tasks.
  It holds, in this order: `Live: RELEASE-<n> (DD Mon)`, the newest Live release that
  at least one of the feature's tasks rides, with the name and version the release row's
  item or detail gives when it names one; then one clause per open status present
  (Running, Needs you, Waiting, To do), as `<Status>: <IDs> on <basis> (~DD Mon)`. IDs
  are written as ranges when consecutive (`DL346-DL348`). The basis is the task's
  `expected_basis`, else `you` or `other work` from `waits_on`; a Running clause names
  the release it rides (`in RELEASE-<n>`) and that release's Expected. Dropped, Live and
  Built tasks are never listed. A feature with no tasks shows the first sentence of its lede.
  The lede stays as it is on the feature page. The cell is part of the publish
  fingerprint (R9.6), so a change in it counts as a Full Progress change. Verified by
  `test_ar77_where_it_stands`.
- **R5.54** — The cell is at most about 220 characters. When it is longer, whole clauses
  are dropped from the front (the Live part first); an ID is never cut. A single clause
  that is still too long has its basis shortened with an ellipsis.
- **R5.55** — A release may carry `pr` (a positive number), `release_start` (a time with
  offset) and `release_waits_on` (a list of other existing release IDs, no cycle). They
  are set with `--pr`, `--release-start` and `--release-waits-on` on `task-add` and
  `set-task-status`, and only on a release. They are in the publish fingerprint.
  `--pr` takes `N` or `#N`, and an empty value clears a field.
- **R5.56** — A release that waits on others is never live before them: its Live ETA is
  the latest of its own and theirs. The timeline and the table are sorted by that ETA;
  a dependency comes first on a tie.
- **R5.57** — When any release is open (R5.60), a table follows the
  timeline: Item, Live ETA, CI, Waits on, Status. A `tr.pr` row per PR, its releases as
  `tr.ch` rows (the last `tr.ch.last`), each with the sub-line `<task id> · in PR N`.
- **R5.58** — In the same case the timeline is a tree: a 4px left bar, a trunk at x=22, 18px
  elbows into each release, labels at x=46, dashed arrows for release-waits-on-release,
  no dashed box. The figure is at most 880 wide, about 52 per release row, and uses the page font.
- **R5.59** — Nothing needs hand input. For an open release with no `pr`, the PR is read
  from `.delivery/ledger.json`: the train whose `branch` is `<TASK-ID>-integration` belongs to
  the release with that task ID, and its `pr` is the release's PR. For an open release with no
  `release_waits_on`, it waits on every earlier open release (not Live) when its train holds
  commits of that release's integration branch that are not yet on the base branch (git
  ancestry; skipped when git cannot say), or when `deploy.serial` is true in
  `.delivery/config.json` and the other train merged first. A value set with `--pr` or
  `--release-waits-on` wins. The ledger and git are only read. With no ledger nothing changes.
  The tree (R5.58) then shows for any project with a linked PR. Verified by
  `test_dl420_ledger_links`.
- **R5.60** — The release table (R5.57) shows below the timeline figure whenever any release is open;
  the figure is the tree (R5.58) only with a carrier PR or a dependency. A release with no PR is a row of its own, CI "own run".
  Verified by `test_artifacts_ds256`.
- **R5.61** — In the full-progress artifact, section 0 holds, in this order: the stamp, a
  `div.status-badges` row, a `div.what-happens` block (R5.62), the status key and the checklist.
  It has no `At a glance` block (R5.33 to R5.35, R6.13 apply to feature artifacts only), no lede
  and no count tiles (R5.8 applies to feature artifacts only). The row is full width
  (`width: 100%`, no `max-width`) and holds `span.status-badge` chips, each with a
  `badge-label` and a `badge-value`, `data-badge` naming the kind: `needs-you` (always shown;
  Needs you, Failed, owner waits and open decisions; class `badge-alert` when above 0),
  `running`, `built`, `waiting`, `to-do` and `live-24h` (shown only above 0; the same counts as
  the glance groups of R5.34), one `release` badge for each active release (at most 4, then one
  badge `N more`) reading its R5.46 heading (`RELEASE-n · live ~HH:MM`), `pr` (the carrier PRs),
  `ci` (R5.63; class `badge-fail` with a failed run that no later run of the same workflow fixed), `agents` (the ledger's agents: running now and
  launched in all, each split into local and cloud) and `last-live` (the newest Live release and when). The colours are the existing
  tokens, light and dark. Verified by `test_artifacts_dl429`.
- **R5.62** — `div.what-happens` holds a `What is happening` title and a list of 1 to 8 bullets, generated
  on every render, never typed: one for each open release, then one for each of the last 3 Live
  releases, in that order. With 9 or more, the 8th bullet reads `And N more.`. With no open
  release the first bullet reads `No release is active.`. A bullet starts with `RELEASE-n`
  and its PR (`RELEASE-n (PR #N):`), never a train label, then plain sentences in this order:
  what went wrong (CI failed in the named jobs, fix rounds, a hold and its reason, what needs
  you, a wait on another release, merged but not cleaned up, not smoke-tested), what is being
  done (an agent running on the release or a task riding it, CI running again, or `Nothing is
  running on the fix yet.`) and what went well (CI passed on the first run, a failed run
  followed by a pass, `Merged green on the first CI run, live DD Mon HH:MM.`, `Smoke test
  passed.`, the Live ETA of an open release). A bullet with something wrong has class
  `happen-fail`, the others `happen-ok`. Full Progress renders no lede; the `lede` field stays for
  feature artifacts. `check` finds a bullet that names a train label, and a list that is empty
  or longer than 8. Verified by `test_artifacts_dl429`.
- **R5.63** — Inputs are read-only. `ci` reads `.delivery/ci-runs.json` (R5.51): a finished or
  active run belongs to a release when its `why` names the release's PR as `#N`, or its `run_id`
  is in the train's `ci.run_ids`. The badge counts the runs of the active releases and the last
  Live release: `N: x passed, y failed, z running`; when none maps to a release it counts the
  whole file. With no file, or one of the wrong shape, there is no `ci` badge. The PR, the agents,
  the hold, the fix rounds and the smoke state come from `.delivery/ledger.json`: the train whose
  branch is `<TASK-ID>-integration` belongs to that release (R5.59). With no ledger those parts
  are left out. Verified by `test_artifacts_dl429`.
- **R5.64** — The `ci-waste` badge follows the `ci` badge, in the same row and the same class, with
  no failed class. It reads the finished runs of `.delivery/ci-runs.json` only, so it shows only
  where `ci` does, and not when the file has no finished run. Its value is
  `N% green · M min per merged PR · K min cancelled (7 d)`. N is the finished runs with
  conclusion `success` over all finished runs. M is the sum of `total_s` of the finished runs
  whose `why` names a PR (`#N`) and whose `completed_at` is in the last 7 days, over the carrier PRs of the releases Live in the last 7 days
  (`n/a` with no such PR). K is the sum of `total_s` of runs with conclusion `cancelled` whose
  `completed_at` is in the last 7 days. Verified by `test_artifacts_ds258`.
- **R5.65** — In Full Progress every place that names a pull request by number is a link to that
  pull request's page when a URL can be built (R5.66): the PR row of the release table (`PR 298`,
  `in PR 298`, `via PR 298`), the PR label of the release tree figure, the `(PR #N)` in a `What is
  happening` bullet and the `Carrier PR` badge. The link text is what it was before. The anchor is
  `<a href="URL" target="_blank" rel="noopener noreferrer">`. With no URL the label is plain text.
  The URL comes from a provider table (`PR_URL_PATTERNS` in `pr_links.py`): `github`
  `https://{host}/{repo}/pull/{n}`, `gitlab` `https://{host}/{repo}/-/merge_requests/{n}`, `custom`
  the manifest's `template`. Every inserted value is escaped. Only `https` URLs are linked: a
  `javascript:`, `data:` or `http:` URL, a missing `{n}` or a value with a space, quote, `<` or `>`
  gives plain text. The render takes the setting as an input and never runs git, so the same record
  gives the same bytes (R7.4). A page published on claude.ai is sandboxed. Whether `target="_blank"`
  opens a new window there is unverified; if it does not, the link still works as a normal link.
  Verified by `test_artifacts_ds272`.
- **R5.66** — The manifest may hold `pr_links`: `{provider, repo, host, template}`. `provider` is
  `github`, `gitlab` or `custom`. `repo` is `owner/repo` (github) or `group/project` (gitlab, any
  depth); not for `custom`. `host` is optional (default `github.com` or `gitlab.com`) and a bare host
  name. `template` is for `custom` only, an `https://` URL with `{n}`. `check` reports a bad value
  (R4.2). When `pr_links` is absent, `render` and `pr-links` read `git config --get remote.origin.url`; an
  https or ssh URL of github.com or gitlab.com (or a host with `gitlab` in its name) is parsed and
  written to the manifest by `project_artifacts.py`, the one script that writes it. When it cannot
  be derived nothing is written and the labels are plain text. `pr-links --provider P --repo R
  [--host H] [--template T]` sets it by hand. Verified by `test_artifacts_ds272`.
- **R5.67** — Decisions that cover the whole repository live in `<record_dir>/content/project/decisions.json`
  (owner decision D358). The file has the row format of R5.14 to R5.18. The folder holds only that file (and
  `assets/` for option images); it has no manifest entry. `export-content project` and `edit-content project`
  read and write it, with the R5.15 edit rules. Decision IDs are one series across the record: the project
  file's IDs rise in file order and may leave gaps, a feature's series (R5.15) steps over the IDs the project
  file holds, and `check` and `edit-content` refuse an ID that is in the project file and in a feature's file.
  The next decision, in any file, takes the next free number. Decisions recorded before stay where they are.
  Full Progress draws the project decisions in a section titled `Project decisions`, as R5.20 to R5.23 draw a
  feature's. `docs_index.py` lists them in `docs/architecture/decisions.md` with the scope `project`. Verified
  by `test_ds333_project_decisions`.
- **R5.68** — Live CI runs (DS295). At `pending --refresh` and `render`, the
  plugin asks the host for the CI runs of each open task and release. On GitHub
  it runs `gh pr view N --json headRefOid,mergeCommit`, then
  `gh run list --commit <sha> --json name,status,conclusion,url,createdAt,updatedAt,headBranch,event`
  for the PR head and, once merged, the merge commit; runs whose branch is the
  release's `tag`; and, for a task with no PR, runs of a pushed branch named
  `<task-id>-*`. Live and Dropped tasks are not fetched. The runs are stored on
  the task as `ci_runs` (`fetched_at`, `runs` with `name`, `state`, `url`,
  `created`, `updated`, `kind`). The fetch is read-only (R4.13) and takes an
  injectable runner. `CLAUDE_ARTIFACTS_NO_GH=1` skips it. With no `gh`, no
  network or any error, the runs stored last stay with their fetched time, and
  the render never fails. `ci_runs` is not part of the publish fingerprint.
  Verified by `claude/plugins/docs/tests/test_ds295_live_ci.py`.
- **R5.69** — A release row in the next-releases table shows the PR link and
  each workflow run of the PR head commit: workflow name, state (queued,
  running, passed, failed, cancelled), a link to the run, the start time as UTC
  HH:MM, and the duration (finished) or the elapsed time at fetch (running). A
  carrier PR row shows the PR runs; a release under it shows its tag runs and
  the merge commit runs. A release with no carrier shows the PR link and every
  run. The runs show until the release is Live; a run list always says when it
  was fetched. Each run is a `.ci-chip` with the status colours of the
  checklist chips (`--done-bg` passed, `--failed` failed, `--running-bg`
  queued, teal running). Only https run links are made. Verified by
  `claude/plugins/docs/tests/test_ds295_live_ci.py`.
- **R5.70** — A task row that has a PR, or a pushed branch `<task-id>-*` with
  runs, shows the PR link and the same run list (R5.69) as a compact cell under
  the Item. No column is added; the Full Progress fonts and widths are
  unchanged. Verified by `claude/plugins/docs/tests/test_ds295_live_ci.py`.

- **R5.71** — A stale CI snapshot is marked (DS360). A run list's snapshot is stale
  when its `fetched_at` is more than `ci_live.STALE_AFTER_S` (600 seconds) older
  than the render time (the page stamp; the write time on the progress branch).
  Both pages then read `CI stale: as of HH:MM UTC, N h old` (or `N min old`) in
  place of `CI as of HH:MM UTC`, from the one function `ci_live.snapshot_note`.
  The HTML note gets the class `ci-live-stale`; a task cell in the Markdown page
  adds the same words after its CI summary. The age is not data: the progress
  branch version strips it. Verified by
  `claude/plugins/docs/tests/test_ds360_ci_snapshot.py`.
- **R5.72** — The time of a queued or running run ends at the fetch, never at the
  render (DS360). A fresh snapshot shows `elapsed` from the run's start to
  `fetched_at`. A stale snapshot shows `running at HH:MM UTC` (or `queued at`),
  the fetch time, and the HTML chip adds `started HH:MM UTC`. Both pages take the
  text from `ci_live.run_time`. Verified by
  `claude/plugins/docs/tests/test_ds360_ci_snapshot.py`.
- **R5.73** — An On hold release or task shows `on hold` in place of an Expected
  time (DS360): the Markdown `Expected live` and `Expected` cells, the HTML
  Expected cell and At a glance line, the release group heading
  (`RELEASE-n · on hold`), the What is happening line (`On hold.`), and the
  release figure's label and Live ETA. The record keeps its `expected`; `check`
  accepts `on hold` on an On hold row (R6.6, INV-1). Verified by
  `claude/plugins/docs/tests/test_ds360_ci_snapshot.py`.
- **R5.74** — A release's CI runs name the release (DS360). In the Markdown page
  the line `**RELEASE-n CI as of HH:MM UTC** · <summary>` sits above the release's
  CI table, and both sit inside that release's own Show / hide block. In the HTML
  page a release's run list note reads `RELEASE-n CI as of HH:MM UTC`. Verified by
  `claude/plugins/docs/tests/test_ds360_ci_snapshot.py`.
- **R5.75** — `progress-branch` refreshes CI when it is due (DS360). Before DS360
  only `render` and `pending --refresh` asked the host, so the progress branch
  kept the snapshot of the last `render`. `progress-branch` now runs the R5.68
  fetch first when an open task holds a stale snapshot, or one with a queued or
  running run older than `ci_live.REFRESH_AFTER_S` (120 seconds). A failed fetch
  changes nothing. When a snapshot is still stale, the branch's HTML copy is drawn
  at the write time so its marks agree with the Markdown page. Verified by
  `claude/plugins/docs/tests/test_ds360_ci_snapshot.py`.

The `gh` calls in R5.68 are facts about GitHub. A CI service other than GitHub Actions meets the same rule through its own adapter.

---

## 6. Statuses and the checklist

### 6.1 Statuses

These are the task statuses. A decision has its own decision status (R5.16), and a feature spec has a spec status (DOCSPEC R4.2).

| Status | Meaning |
|---|---|
| Live | Released or in production. |
| Built | Finished, not released yet (it may be merged). |
| Running | Being worked on now. |
| Needs you | Cannot go on without an owner action; set only with `--reason` (R8.19). A late row is not Needs you. |
| Waiting | Waits on something else: CI, a dependency, a time. |
| To do | Planned, not started. |
| On hold | Paused by decision. |
| Failed | Broke; needs a fix or a decision. |
| Dropped | Closed without shipping: folded into another task or no longer wanted (R5.49). |

- **R6.1** — Only these nine statuses exist; each has a fixed chip class
  `status-<lowercase-hyphenated>` styled by the structure stylesheet.

### 6.2 Groups and order

- **R6.2** — Checklist rows are grouped, in this order:
  1. `Running now and next`: Running, Waiting, To do, earliest expected first;
  2. `Needs you, failed or on hold`: Needs you, Failed, On hold;
  3. `Live or built`: newest `changed` first; Dropped rows with them (R5.49).

  An empty group is omitted. The full-progress artifact groups by release
  instead (R5.46); these groups still order the rows inside it.
- **R6.3** — In the full-progress artifact, `Live` rows whose `changed` is more
  than 14 days old are not drawn. The `Live or built` group holds one line,
  `<p class="earlier-note">`, in their place: `N earlier Live tasks (over 14 days
  old) are not shown; the full list is in <path to registry.json>`. The group's
  count says how many rows are shown and how many are earlier (`1 built, 8 live,
  270 earlier`). There is no `Earlier` fold. A feature artifact has no such line.
  `Built` rows never drop out, however old: unreleased work must not be hidden.
  Verified by `earlier_fold_older_than_14_days` and `built_rows_never_fold`.

### 6.3 Columns

- **R6.4** — A feature artifact's checklist columns are
  `Status | Item | Detail | Expected (<timezone_label>)`; the full-progress
  artifact's are `Status | Item | App / service | Detail | Expected
  (<timezone_label>)`.
- **R6.5** — In the full-progress artifact a feature task's Item links to its
  feature artifact's file (R5.30); every feature task appears there.

### 6.4 Expected

- **R6.6** — On a Running, Waiting, To do, Needs you or On hold row, Expected is
  `DD Mon` or `DD Mon ~HH:MM` (a time for work due within a day) in the
  owner's zone, optionally followed by `; ` and a short note. Words such as
  `today`, `soon`, `tomorrow` or `next` alone fail: a relative word goes stale
  without anyone changing it. `task-add` and `set-task-status` also take
  `DD Mon HH:MM` (no `~`) and store it as `DD Mon ~HH:MM`. On a To do or On
  hold row Expected may be empty; the page shows `Not scheduled`. A move to
  Running or Waiting with no Expected, stored or given, is refused. This is the
  form of a record row; an ETA given in chat is a clock time (DELIVERYSPEC DL-31).
- **R6.7** — On a Live or Built row, Expected is the date it happened.
- **R6.8** — `set-task-status` to Live or Built sets Expected to the current
  date when no `--expected` is given.

### 6.5 The retired status Done

- **R6.9** — `Done`, a status of 1.0.0, is retired. It meant "finished" even
  when merging, releasing or deploying was still to come. `Built` and `Live`
  say which. `set-task-status` and `task-add` accept `Done` as a deprecated
  alias, store `Built` and print a note. A record that still holds `Done` (a
  task status, or `merged_status`) is read as `Built`, the next writing command
  rewrites it as `Built`, and `check` reports the old values as a note, not a
  finding. Verified by `test_done_is_a_deprecated_alias_of_built` and
  `test_old_done_records_migrate_to_built`.

### 6.6 The basis of Expected

- **R6.10** — A task on an open status (Running, Waiting, To do, Needs you, On
  hold) may carry `expected_basis`, a plain-text line of at most 80 characters
  saying what sets the estimate: what it waits on and how long (for example
  `agent slot ~01:30, ~1.5 h`). `task-add` and `set-task-status` take it as
  `--basis TEXT`; `--basis ""` clears it on `set-task-status`. The field is
  absent when there is none. A task whose status becomes Live, Built or Failed
  loses it, as Expected itself is replaced (R6.7, R6.8); `--basis` given for such
  a status is ignored with a warning. `check` reports an empty or longer
  basis, and a basis on a row that is not open (R6.10). Verified by
  `test_basis_is_stored`, `test_basis_dropped_when_closed`, `test_basis_over_80_refused` and the basis
  fixtures of `test_check_fixtures`.
- **R6.11** — Both artifact kinds show the basis in a small, muted line under the
  Expected value (`span.expected-basis`, design tokens only, wrapping at phone
  width), on open rows only; the checklist still equals the registry (INV-1).
  The rule file says: when you give an Expected time, give its basis too (what
  it waits on and how long) (R10.3), and the skills that give one say so.
  Verified by `render_shows_the_expected_basis`, `check_expected_basis_matches_registry`,
  `basis_style_uses_tokens_and_wraps` and `rule_file_carries_the_basis_rule`.

### 6.7 Collapsible groups

- **R6.12** — Every checklist group, in both artifact kinds (each open release
  group, `Not in a release yet`, `Needs you, failed or on hold`, `Live or
  built`, and a feature artifact's status groups), is a native
  `<details class="status-fold" data-group="<key>">` whose first child is a
  `<summary>` holding the group heading in `<strong>` (and a muted
  `span.fold-count`), followed by the group's `table.status-checklist`; there is
  no group heading row and no script. In Full Progress every group is rendered
  closed, without the `open` attribute, so the page opens as a list of
  headings with their counts (DL313). In a feature artifact the group `built`
  (`Live or built`) is rendered closed every time and every other group is
  rendered `open`. The earlier-rows line of R6.3 sits inside
  the `built` group, after its table. A closed `Live or built` summary shows how
  many `Built` (unreleased) and `Live` rows it holds, so collapsing it does not
  hide unreleased work (R6.3). The structure stylesheet gives the summary a
  chevron that turns when open, a tap target of at least 2.75rem, a visible
  `:focus-visible` outline and no reliance on colour alone; the summary is
  keyboard operable (Enter or Space) by being a `<summary>`; printing shows the
  groups expanded where the browser supports `::details-content`. Columns stay
  aligned across groups with a `<colgroup>` and a fixed table layout. `check`
  reports a group that is not such a `<details>`, a heading kept as a table row,
  and a group whose open state differs from the rule above (R6.12). Verified by
  `groups_are_collapsible_details`, `live_or_built_starts_closed`,
  `check_finds_a_wrong_open_state` and `collapsible_group_style_is_accessible`.

- **R6.13** — Each group of the At a glance block (R5.33) is the same fold as a
  checklist group: a native `<details class="glance-group glance-<kind>"
  data-glance="<kind>">` whose first child is a `<summary>` holding
  `span.glance-label` (the group label) and a muted `span.fold-count` with the
  number of items the group lists, as `1 task` or `3 tasks` (tasks, open
  decisions and the `and N more` of `live` all count), followed by the list or,
  for an empty `you` group, the sentence `Nothing needs you.`. The groups `built`
  and `live` (done work) are rendered closed, without `open`; `you`, `running`
  and `waiting` are rendered `open`, and `you` is always shown, open, with its
  sentence when empty. Full Progress has no At a glance block (R5.61). The summary is styled by the rules of R6.12 (chevron,
  tap target of at least 2.75rem, `:focus-visible` outline, no script); the
  coloured left bar of each group stays; the groups stack at every width, so a
  phone never scrolls sideways. `check` reports a glance group that is not such
  a `<details>`, one in the wrong open state and one whose count is not the
  number of items it lists. Verified by `glance_groups_are_collapsible_details`,
  `check_finds_a_wrong_glance_state` and `at_a_glance_css_uses_tokens_and_fits_a_phone`.

- **R6.14** — Retired: merged into R8.19.

- **R6.15** — `task-add` of a To do, Running or Built task with no `--rides`,
  no `--release`, no `--no-release` and no open release row prints a warning
  that names the fix: `task-add --release` for the release, then `--rides` on
  the task. It is a warning; the exit code is 0. Verified by
  `test_task_add_warns_without_a_release_to_ride`.
- **R6.16** — A task with no `--expected` gets a default Expected by task type
  (owner decision D2 of the artifacts feature). `task-add` and
  `set-task-status` take `--type agent|ci|join|test|docs|study|release|other`;
  the default type is `other`. The minutes are 15, 5, 10, 10, 15, 20, 30 and
  30, in that order. The time is now plus those minutes, rounded up to 5
  minutes, in the project's zone, and the basis (§6.6) reads
  `default ETA, <type>: <n> min`. An explicit `--expected` wins; a To do or On
  hold row stays `Not scheduled`. Verified by
  `claude/plugins/docs/tests/test_artifacts_dp7.py`.

---

## 7. Commands

All commands run as `python <plugin>/scripts/project_artifacts.py <command>`
from anywhere inside the project's repository. They read `docs/artifacts/` from
the working tree (§4.6). Exit codes:

- 0: success;
- 1: findings or a refused action;
- 2: an unreadable record (exit codes 3 and 4 are no longer used).

`--json` prints a machine-readable result. Every writing command writes files
and stops (R4.13). It accepts `--no-push` and `--push` for compatibility, and
they do nothing (R4.17).

| Command | Does |
|---|---|
| `init --project NAME [--timezone IANA] [--label L] [--windows-timezone ID] [--default-branch B]` | Creates the manifest, an empty registry and the full-progress artifact's content. Refuses if a manifest exists. Zone defaults to the machine's. |
| `feature-new --key K --title NAME --prefix P --apps a,b [--hero TEXT] [--force] [init flags]` | Adds a feature artifact (content folder with `meta.json`, a section `01-what-and-why.html` stub and a first History row; its manifest entry has no `url`). Runs `init` first, with the same `init` flags, when there is no manifest; `--project` is then required. |
| `task-add --owner K\|project --item TEXT --detail TEXT --expected TEXT [--basis TEXT] [--app A] [--status S] [--prefix P] [--release] [--phase NAME=HH:MM-HH:MM]... [--risk LABEL=MINUTES] [--rides ID] [--waits-on owner\|work]` | Adds a task with the next free number; prints its ID. For `--owner project`, `--prefix` picks one of `project_prefixes`, and a new prefix not used by any feature is registered. |
| `set-task-status ID STATUS [--item TEXT] [--detail TEXT] [--expected TEXT] [--basis TEXT] [--history TEXT] [--release] [--phase NAME=HH:MM-HH:MM]... [--risk LABEL=MINUTES] [--rides ID] [--waits-on owner\|work]` | Changes one task; adds a History row to its feature artifact when `--history` is given. `--item TEXT` corrects the task's title (1 to 80 characters, as R4.8) and records `<ID> item changed from "<old>" to "<new>"` in the History of a feature task (a project task has no History; a warning says so). Verified by `test_set_task_status_item_corrects_title`. |
| `export-content KEY --to DIR` | Copies the artifact's content files from the record to DIR for editing, `decisions.json` and its `assets/` folder included. |
| `edit-content KEY --from DIR` | Replaces the artifact's content files in the record with those in DIR validates, renders and writes the files. It refuses an edit that removes a decision or changes the choice of a decided one (R5.15). |
| `design set FILE\|default` | Validates FILE against the token contract (R5.11), copies it to `docs/artifacts/design.css`, sets manifest `design` and renders; `default` removes it. |
| `move-record NEW_DIR [--yes]` | Moves the record folder under `docs/` and writes `record_dir` (R4.37, R4.38). Without `--yes` it prints the plan and writes nothing. |
| `promote-to-spec KEY [--feature ID] [--apply]` | Writes a feature artifact's content to `docs/features/<ID>/spec.md` (ID defaults to KEY) in the luismc-docs feature-spec template. Each page section goes to the template section its heading names (why, what, how it works, functional and non-functional requirements, screens, design, failure modes, tests, not built yet, code map; "for users" to section 3, "for developers" to section 7; a heading that matches none goes under 3 with its own heading and is listed); the lede is section 1, the decided decisions are the section 10 table, and `topics` are the `docs/docs.json` topics the page names (DOCSPEC R4.4, R4.10, R10.4). Open decisions are listed, not promoted. When the spec exists it is merged section by section: your text stays, new parts are appended under a marker comment, missing sections are inserted in order, a template placeholder is replaced (said in the output), a decision already in the table keeps your row. Without `--apply` (alias `--yes`) it prints the plan and, for an existing spec, the diff, and writes nothing. It never changes the record and never commits. |
| `retire KEY [--yes]` | Removes a finished feature artifact (R4.33) and its content, keeping its tasks, its decisions and a line in the manifest's `retired_features` (§4.10). Without `--yes` it lists what it would delete and writes nothing (R4.36). |
| `render [--all]` | Renders every artifact whose output would change (committed renders, with relative links). It is the migration of an older record (R8.14). |
| `check [--record PATH]` | The conformance checks of §14; lists findings with their requirement ID, then notes (including retired pages, R4.22) and any warnings (R5.26, R5.37), which do not change the exit code. |
| `pending` | Lists the full-progress artifact when the hash of its committed render differs from `published_sha256` (a feature artifact is never listed, R9.5), and queued events. When it lists Full Progress it writes the publish copy (R5.31). Exit 1 when anything is listed. `--refresh` lists Full Progress even when unchanged (R9.8). `--json` prints `{"artifacts": [{"key", "kind", "title", "file", "path", "url", "reason", "copy_sha256", "copy_written_at"}], "queue": [events]}`; `path` is the absolute path of the publish copy to publish. It also lists the retired pages (R4.22): `--json` adds `"retired": [{"key", "title", "url", "retired"}]`, and they never change the exit code. |
| `mark-published KEY --url URL` | Records the URL and the hash of the committed render (R5.32). Refuses a feature artifact (R9.5). |
| `mark-deleted [KEY] --url URL [--gone]` | Records that the owner confirmed and the session deleted a retired page (or that it no longer exists): moves it to `deleted` (R4.21). |
| `worktree` | Deprecated alias of `path` (R4.24). |
| `path` | Prints the record folder, `<root>/<record_dir>` (R4.37). |
| `pr-links [--provider P] [--repo R] [--host H] [--template T]` | Sets where pull requests live, so Full Progress links them. With no options it reads `git config --get remote.origin.url` (R5.66). |
| `overdue-sweep` | Lists Running and Waiting rows past their Expected. It changes no status (R8.19). |
| `mark-deferred KEY --until ISO [--local DIR] [--no-open]` | Records that claude.ai refused the publish for its daily limit; `pending` stops asking until then (R9.7). |
| `decisions-migrate --feature KEY [--fill-from-title] [--dry-run]` | Fills empty option summaries of a feature's decisions (R5.14). |
| `migrate` | Copies the old record worktree's `docs/artifacts/` into the working tree when it is newer, and prints the one-line note only when it copies; otherwise prints nothing. Idempotent; exit 0 (R4.24). |
| `queue list\|clear [--id ID]` | Shows or removes queued events. |
| `push` | Removed in 1.8.0: exits 1 with the message of R4.28. |
| `commit [--retry] [--message M]` | Removed in 1.8.0: exits 1 with the message of R4.28. |

- **R7.1** — Every writing command validates the record before and after the
  change and writes nothing when the change adds a finding: one the record
  did not have before. A finding is identified by its requirement ID and its
  file, never by its message text, and findings are counted, so a second
  finding of the same requirement in the same file is an added one. The
  command prints the added findings and writes nothing.
- **R7.1a** — A writing command MUST NOT refuse a change because of findings
  the record already had. Some of them, such as two feature artifacts each
  holding a hand-written section titled Decisions (R5.19), clear only by
  edits, one artifact at a time. The command prints
  `N earlier findings remain; run check`. An artifact whose content is already
  invalid is not rendered by another change and keeps its file, and the
  command says so; `edit-content` of that artifact refuses content that is
  still invalid and, once the content is valid, renders it. `render` skips such
  an artifact the same way, and Full Progress shows a feature whose content is
  invalid from what can be read of it.
- **R7.2** — `set-task-status` updates the registry, renders the task's feature
  artifact (if any) and the full-progress artifact with a new stamp, removes
  the task's queued events, and writes the files — in one invocation.
- **R7.3** — `set-task-status` rejects a status outside §6.1 and names the
  nearest allowed status (`Merged` → `Live`).
- **R7.4** — Rendering is deterministic: the same record and the same stamp give
  byte-identical HTML.
- **R7.5** — A command that renders Full Progress draws it after the feature
  pages it draws in the same command (R5.38). Every writing command except `render` (which does this itself) also
  renders, with a new stamp, each artifact whose file differs from a fresh render
  with that file's own stamp, so a plugin upgrade that changes the templates or
  the stylesheet brings every page up to date at the next change, not only the
  pages that change names (INV-3). An artifact whose content is invalid is
  skipped as in R7.1a. A page that is already up to date keeps its stamp.
- **R7.6** — Retired: merged into R4.13. `pending` writes no git state, like
  every command. Verified by `test_pending_does_not_push`.

---

## 8. Hooks

The plugin's `hooks/hooks.json` registers the docs hooks (DOCSPEC R8.7) and
these artifacts hooks:

- the after-command hook for `Bash`, `Agent` and `Task` (§8.1);
- the end-of-turn hook (§8.2);
- the session-start hook (§8.3);
- the turn-start hook (R8.20).

The before-command hook (`Bash` and `PowerShell`) is retired (AR50) and its
script is removed (DS304). An installed plugin version carries its own
`hooks.json` and scripts together, so no entry can name the missing script.

Each runs `python <plugin>/scripts/hook_*.py`. Each exits 0 and does nothing
when the project has no `docs/artifacts/manifest.json` in the current checkout
or on `origin/<default branch>`.

### 8.1 After-command hook (PostToolUse and PostToolUseFailure for Bash; PostToolUse for Agent and Task)

The hook reads the hook input and takes the task ID from the current branch
name (`^([A-Z]{2,5}[0-9]+)-`). On a matching command, it appends an event to
the queue `<repo>/.claude/artifacts-queue.json` (gitignored):
`{"id", "suggested_status", "event", "command", "time"}`.

| Command (exit 0 unless noted) | Suggested status |
|---|---|
| `gh pr create` | Running |
| `gh pr ready` | Waiting |
| `gh pr merge` (not `--auto`, which only schedules) | `merged_status` |
| `ci_watch.py` (any path), `gh run watch` with exit ≠ 0 | Failed |
| `ci_watch.py` (any path), `gh run watch` with exit 0 | Waiting |
| a production deploy (`vercel deploy --prod`, `fly deploy`, `wrangler deploy`, `firebase deploy`) | Live |

The `gh pr merge` row is for a project that merges in a session. With the
delivery watcher, merges are caught up at session start (R8.5).

- **R8.1** — The hook only queues; it never writes the record (INV-4). A
  command with no task ID in the branch queues nothing. (It also delivers the
  rule, R8.12, which writes only the stop state.)
- **R8.2** — The hook finishes in under 2 s and never fails the tool call: any
  error exits 0 with a one-line message on stderr. The line names the
  dependency that failed and its exit code (R11.1 is merged here).

### 8.2 End-of-turn hook (Stop)

- **R8.3** — When the queue is not empty or `pending` lists Full Progress (the
  only artifact it lists), the hook blocks the stop (`{"decision": "block",
  "reason": ...}`) with a reason that names each item and the exact commands to
  run, Full Progress's as one publish of its publish copy (R5.31) and a
  `mark-published`. It keeps blocking until Full Progress is published, so
  a status change made at any point of the turn is published once, at its end
  (R9.1).
- **R8.4** — After 3 consecutive blocks in one session with no change in what
  is pending, the hook lets the turn end and prints a `systemMessage` naming
  what is still unpublished. A session that cannot publish (no Artifact tool)
  must not loop forever.

### 8.3 Session-start hook (SessionStart)

- **R8.5** — The hook writes no git state (R4.13). It lists pull requests with
  `gh pr list --state all --json number,headRefName,state,mergedAt --limit 200`, and
  queues `merged_status` for every task in Running, Waiting or To do whose
  branch `<ID>-*` was merged, and `On hold` for one whose only pull request
  was closed unmerged.
- **R8.5a** — A merge event carries the pull request numbers it is about
  (`prs`). When a task's queued events are removed without the task taking the
  suggested status (`queue clear`, or `set-task-status` to another status), the
  queue file remembers each (task ID, pull request number) pair in a `dismissed`
  list next to `events`. The catch-up queues no merge event for a task whose
  merged pull requests are all dismissed. A new merged pull request queues as
  before.
- **R8.5b** — A merge suggests `Built`, not `Live`, for a release task (it has a
  release number) and for a task that rides a release that is not `Live`. The
  event text says the release is not out yet. Where the manifest's
  `merged_status` is `Built`, nothing changes.
- **R8.6** — When `gh` is missing or not signed in, the hook queues nothing and
  prints one `systemMessage` saying the catch-up was skipped. The catch-up is
  informational, so it fails open.
- **R8.7** — The hook prints a `systemMessage` listing queued events, if any.

### 8.4 Background work and the rule

- **R8.8** — The after-command hook records that background work started when
  the tool is `Agent`, `Task` or `Bash` and `tool_input.run_in_background` is
  true (a foreground `Agent` or `Task` call, which finishes within the turn,
  records nothing): it stamps the session's entry in
  `<repo>/.claude/artifacts-stop-state.json` (gitignored) with the time and the
  session ID. Every write of that file goes through a temp file that is removed
  when the write fails, and temp files of it over 60 seconds old are swept; a
  write that cannot finish is skipped with a warning, never a failed hook
  (AR60). It writes that file only, never the record (INV-4), needs no task
  ID in the branch name, and does nothing in a project without a manifest. A
  foreground call of any of the three tools, or a call that failed, records
  nothing. A `Bash` call whose command only runs a watch script (`delivery_watch.py`
  or `ci_watch.py`, any path before it, `python`, `python3` or `py` in front,
  arguments after, one leading `cd <dir> &&` allowed) is a monitor, not work, and
  records nothing. A command that chains other work (with `&&`, `;`, `|` or a
  second command) still records.
  `Agent` and `Task` calls are never exempt. Verified by
  `after_background_agent_and_bash_mark_the_session`,
  `after_foreground_calls_do_not_mark_the_session`,
  `after_watch_only_commands_do_not_mark_the_session` and
  `after_chained_watch_commands_and_agents_still_mark_the_session`.
- **R8.9** — In any repository that has a record manifest, the session-start
  hook prints the plugin's `rules/project-artifacts.md` text as
  `{"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext":
  ...}}`, alongside the `systemMessage` when there is one, every session,
  whether or not `gh` works. Without a manifest it prints nothing. It stays
  inside R8.2's rule of never failing. The same context then carries what
  R8.13 to R8.15 say. Verified by
  `start_delivers_the_rule_as_additional_context` and
  `start_delivers_the_rule_when_gh_is_missing`.
- **R8.10** — The end-of-turn hook blocks the stop when the session has
  recorded background work (R8.8) since the check was last satisfied and the
  registry has no task in Running, Waiting or Needs you; the reason says that
  work was started in the background with no Running task and to record it with
  `task-add` or `set-task-status`, then publish. Once such a task exists the
  marker is cleared. The check fires once per marker: the block that gives the
  reason marks the marker as told, and the next stop removes a told marker
  without blocking on it. The marker is also removed when a turn is let through
  after the block limit. A new background call (R8.8) writes a fresh marker and
  arms the check again. When other items are pending too, R8.4's give-up rule
  still applies to them. Without a manifest it does nothing. Verified by
  `stop_blocks_background_work_without_an_active_task`,
  `stop_allows_background_work_with_an_active_task_and_clears_the_marker`,
  `stop_background_fires_once_per_marker`,
  `stop_background_shares_the_give_up_rule_with_pending_artifacts` and
  `stop_background_block_limit_removes_the_marker`.
- **R8.11** — The end-of-turn hook acts on Full Progress only. An entry of
  `pending` for a feature artifact (from a script older than R9.5) is ignored:
  it neither blocks the stop nor counts towards R8.4's give-up. Verified by
  `stop_counts_only_full_progress`.

### 8.5 Upgrading a project

- **R8.12** — The after-command hook also delivers the rule, so a session that
  is already open when the plugin updates does not need a restart: on a
  `PostToolUse` of Bash, Agent or Task in a repository with a manifest, when
  this session (`session_id`) has not yet been given the current rule text, it
  prints `{"hookSpecificOutput": {"hookEventName": "PostToolUse",
  "additionalContext": ...}}` with the rule text, the context of R8.13 to R8.15
  and the line `luismc-docs was updated; this rule replaces earlier
  instructions about publishing feature artifacts.` It records a hash of the
  delivered text per session in `.claude/artifacts-stop-state.json` (key
  `rule:<session_id>`; the session-start hook records it too), so it prints
  once per session and again after the rule text changes. It stays inside
  R8.2's rule of never failing and writes that file only (INV-4), plus one
  marker file in the system temp directory per session, rule text and
  repository (keyed by the git common directory), so a new worktree of the same
  repository does not print the rule again (DS271). Verified by
  `after_delivers_the_rule_once_per_session_and_again_when_it_changes` and
  `start_records_the_delivery_so_after_stays_quiet`.
- **R8.13** — When retired pages exist (the manifest's `retired` list, plus
  feature URLs the history of `manifest.json` still shows that are neither
  retired nor deleted), the session-start and after-command contexts list them
  and tell the session to offer the owner their deletion at the start of the
  session, with the commands of R4.22. The end-of-turn hook never blocks on
  them: it prints a `systemMessage` listing them once per session (and again
  only when the list changes). Verified by
  `start_context_offers_deleting_retired_pages` and
  `stop_tells_retired_pages_once_and_does_not_block`.
- **R8.14** — When the record needs migrating, which the hooks read without
  writing (a feature entry holding `url` or `published_sha256`, a task or
  `merged_status` still `Done`, or a feature file in the old fragment form),
  both contexts say `run project_artifacts.py render now to migrate the
  record`, and the end-of-turn hook blocks the stop with that instruction as
  its reason until the record is migrated. The block shares R8.4's give-up rule:
  after 3 consecutive blocks with no change it lets the turn end with a
  `systemMessage`. The hooks never write the record (INV-4). Verified by
  `stop_blocks_while_the_record_needs_migrating`,
  `stop_migration_gives_up_after_three_blocks` and
  `hooks_never_write_record`.
- **R8.15** — Until the migration commit removes it (R10.6), the context of both
  hooks adds: `If .claude/rules/project-artifacts.md exists in this repo, it is
  an older copy; this rule replaces it.` Verified by
  `start_context_names_an_older_rule_copy`.

### 8.6 No push by a hook

- **R8.16** — (Retired in AR50.) There is no before-command hook: `hooks/hooks.json`
  registers no `PreToolUse` hook, nothing pushes the record before `gh pr create`,
  `gh pr ready` or `gh pr merge`, and `hook_before_command.py` is removed (DS304). Verified by
  `hooks_json_registers_no_before_command_hook` in `claude/plugins/docs/tests/test_project_artifacts_hooks.py`.
- **R8.17** — Retired: merged into R4.13. No hook pushes. Verified by
  `hooks_never_write_record` in the same file.

- **R8.18** — The hook also blocks when Full Progress has a URL and (a) its
  `published_at` is more than 60 minutes old while work is open (the hourly
  fail-safe, R9.8), or
  (b) a release task's `changed` stamp is later than `published_at` (a release
  task's status or phase changed since the last publish, R9.9), even though
  `pending` lists nothing. The reason names the cause and the three steps of
  R9.10. It never blocks a project that has not published Full Progress yet
  (the first publish is `pending`'s), nor when `pending` already lists it.
  The R8.4 ceiling applies. Verified by
  `stop_blocks_when_full_progress_is_over_an_hour_old`,
  `stop_blocks_when_a_release_task_changed_since_the_publish` and
  `stop_hourly_and_overdue_checks_need_a_published_record_and_respect_the_ceiling`.
- **R8.19** — The one past-due check (owner decision C12). An open row whose
  Expected time is in the past is past due. A date alone (`DD Mon`) ends at
  23:59 of that day in the project's zone. `check` prints one warning per such
  row, in `--json` under `warnings`, naming the task and its Expected. It is a
  warning and not a finding, so a writing command is never refused for it.
  For a past-due row the hook first warns: it prints a `systemMessage`
  naming each row and the fix, and does not block. It tells again only when the
  row gets a new Expected. A Running or Waiting row more than 5 minutes past
  due blocks the stop once. It asks for the real status or a new Expected
  (`set-task-status ... --expected`) and never recommends a status-changing
  sweep (DL579). The delivery watcher wakes the session once per Expected value
  at 5 minutes past due and changes no status (DL565, DL579). A Needs you row is not
  named. The R8.4 ceiling applies. Verified by
  `test_check_flags_open_rows_past_their_expected_time`,
  `stop_warns_once_on_open_rows_past_their_expected_time` and
  `stop_blocks_once_for_a_row_over_five_minutes_past_due_and_never_recommends_a_move`,
  `dl579_overdue_sweep_only_reports_late_rows_and_changes_no_status`,
  `dl579_needs_you_needs_a_reason_and_keeps_it` and
  `dl579_full_progress_marks_a_late_row_and_shows_the_needs_you_reason`.

### 8.7 Turn-start hook (UserPromptSubmit) and plan rows

- **R8.20** — The turn-start hook (`hook_user_prompt_submit.py`, UserPromptSubmit)
  stamps the turn's start per session in `.claude/artifacts-stop-state.json`.
  It runs no git and no `gh` command, and it never blocks. Verified by
  `the_turn_start_hook_stamps_the_session_and_is_wired_on_user_prompt_submit`.
- **R8.21** — The end-of-turn hook blocks while a report under `docs/work/`
  written in this turn has plan rows with no task (`plan_rows_check.py`). A
  report counts as written in this turn when it changed after the R8.20 stamp,
  or, with no stamp, in the last 2 hours. The reason lists one `task-add` line
  per row. The R8.4 ceiling applies. Verified by
  `a_report_of_an_earlier_turn_does_not_block_and_one_of_this_turn_does` and
  `without_a_turn_stamp_the_two_hour_window_still_applies`.
- **R8.22** — At the end of a turn, before it reads `pending`, the end-of-turn
  hook applies the queued events that have one meaning, with no model turn
  (`artifact_events.py`): a merged pull request sets the task to the status
  the event holds (`Live`, or `Built`), and a failed CI watch sets an open task
  (Running, Waiting, To do or Needs you) to `Failed`. One `set-task-statuses`
  call writes them (R4.43), drops their queue events and leaves one line in
  `systemMessage`. Every other event stays queued for the session: a closed
  pull request, a passed CI watch, a created or ready pull request, a deploy.
  A task with two different events, an unknown task or a refused write stays
  queued. `CLAUDE_ARTIFACTS_AUTO_EVENTS=off` turns it off. When several events
  wait, the block reason names `set-task-statuses --file -`, which takes a JSON
  list of `{"id", "status"}` of any status (optional `reason`, `into`), never
  moves a Built or Live row to another status and skips a row already at the
  status. Verified by `test_dl620_events`.

---

## 9. Publishing and recreation

- **R9.1** — The session publishes the full-progress artifact with the Artifact
  tool once per turn, at the end of the turn, never mid-turn. Steps 3 to 5 of
  §3.3 complete in the same turn as the event, and status changes accumulate
  during the turn. It publishes the publish copy that `pending` names in `path`
  (R5.31), unedited, passing the manifest URL when there is one, then runs
  `mark-published`. No other artifact is published. The end-of-turn hook keeps
  blocking until it is published (R8.3). Verified by
  `stop_blocks_when_an_artifact_is_pending` and `test_session_sequence_ends_clean`.
- **R9.2** — When the manifest URL no longer opens (the publish is refused
  because the artifact does not exist), the session lists the owner's
  artifacts. If one has the same title, it publishes to that one and runs
  `mark-published` with its URL. Only if none does, it publishes a new one.
  At most one artifact per title is ever created.
- **R9.3** — The full-progress artifact deleted on claude.ai is recreated from
  the record alone: `render`, then R9.1 and R9.2. A feature artifact cannot be
  lost that way: it is a file in the repository.
- **R9.4** — A publish refused because the artifact changed elsewhere is
  retried once after reading the live version. Changes made by others to a
  generated section are not kept (section 0 is always generated). Changes to
  content sections are copied into `content/` first.
- **R9.5** — A feature artifact is never published and has no URL.
  `mark-published` refuses its key with a message saying that feature
  artifacts are files in the repository and only Full Progress is published,
  and changes nothing; `pending` never lists one. Verified by
  `test_mark_published_refuses_a_feature_artifact` and
  `test_pending_never_lists_a_feature_artifact`.
- **R9.6** — Full Progress needs a publish only when what the owner sees
  changes: a task added, or a task's status, item, Expected, release (`release`,
  `rides`, `phases`, `risk`, `no_release`), `waits_on`, an open decision, or a feature row of
  section 1. A change to a detail, a basis, a content section or the stamp alone
  is committed and rendered but does not make `pending` list Full Progress; it
  rides the next publish. `mark-published` stores a fingerprint of those fields
  (`published_fingerprint` in the manifest) and `pending` compares against it.
  Verified by `test_detail_only_change_needs_no_publish` and
  `test_status_change_needs_a_publish`.
- **R9.7** — When claude.ai refuses a publish for its daily limit, the session
  runs `mark-deferred full-progress --until <ISO time of the reset>` (for a
  limit that resets at UTC midnight, the next UTC midnight). Until that time
  `pending` lists Full Progress as `deferred until HH:MM (<timezone_label>)` and
  exits 0, and the end-of-turn hook does not block on it: it prints one line
  saying the publish is deferred and when. After that time both behave as
  before. `mark-deferred` also writes a local copy of the current Full
  Progress page to
  `<dir>/full-progress/<project slug>/<file name>`. The page is the repo copy
  (the one that links each row to its feature page), and every `feature-*.html`
  beside it is copied into the same folder, so each link opens offline. Each
  local page has `<meta http-equiv="refresh" content="60">` in its head; the
  repo copy and the publish copy do not. The page opens once in the default
  browser per deferral (not with `--no-open`, with `CI` or
  `CLAUDE_ARTIFACTS_NO_OPEN` set, or with no display); `local_opened` records it, and a second
  `mark-deferred` in the same deferral does not open it again. `<dir>` is
  `--local DIR`, else `work_root` of `.delivery/config.json`, else `work_root`
  of `machine.json` in the delivery machine folder, else the publish-copy
  folder (with a warning that names `machine.json`). `--local DIR` may name
  the work root, its `full-progress` folder or the full
  `full-progress/<project slug>` folder: all three give the same folder, and a
  nested `full-progress/full-progress` is never made. The command prints the
  folder it used. The path is recorded as
  `local_path`. Both fields live under `deferred_local.<key>` in the git-ignored
  `.claude/artifacts-local.json`, never in the committed manifest (R4.26); the
  next writing command moves them out of an older manifest. While the deferral is active, every writing
  command refreshes the copies; after the until time they are left as they
  are, never deleted. `pending` shows the path (`local_path` in `--json`) and
  the hook line reads `Full Progress is deferred until HH:MM; local copy:
  <path>`. Any later `mark-published` clears the deferral. Verified by
  `test_deferred_publish_does_not_block_until_the_reset`,
  `test_deferred_local_page_lives_in_the_local_file_not_the_manifest` and
  `end_of_turn_reminds_once_while_deferred`.
- **R9.8** — Full Progress is published at least every 60 minutes while
  work is open: while a task is Running, Waiting or Needs you (the hourly
  fail-safe). With no open work nothing changes on the page, so the hook and
  `publish_hourly.py` ask for no hourly publish (artifacts feature decision D20, AR61). `pending --refresh` lists it
  even when nothing changed (reason `refresh requested ...`) and writes a
  fresh publish copy; the end-of-turn hook asks for it (R8.18). Verified by
  `test_pending_refresh_lists_an_unchanged_full_progress`.
- **R9.9** — A change to a release task's status or phase is published in the
  same turn, not left to the hour (R8.18).
- **R9.10** — `scripts/publish_hourly.py` prints exactly what a session's
  hourly cron does. It prints nothing when Full Progress was published less than
  60 minutes ago or no work is open (R9.8), and no release task changed since. Otherwise it prints the
  one-line reason and the three steps (`pending --json --refresh`, publish the copy
  unedited, `mark-published`). It only reads the record and never publishes.
  Verified by `test_publish_hourly_prints_what_the_cron_does_or_nothing`.
- **R9.11** — The fresh-copy check (DL-62). `pending --json` records, for the
  publish copy it writes, `copy_sha256` and `copy_written_at` (and keeps
  them, with a hash of the record files Full Progress is made from, beside the
  copy in `.claude/artifacts-publish/<file>.meta.json`). `mark-published`
  refuses, changing nothing, when that copy was edited since, or when the
  registry, content, design or a rendered page changed after it was written:
  the refusal names the three steps of R9.10, in order. The command never
  refreshes the copy itself. Make every status change
  first, then run `pending`, then publish. With
  no recorded copy it behaves as before. Verified by
  `test_pending_records_the_publish_copy_hash_and_time` and
  `test_mark_published_refuses_a_stale_or_edited_copy`.

- **R9.12** — The publish copy follows the record (AR70). Every command that
  writes the record (`set-task-status`, `task-add`, `edit-content`, `render`
  and the others) also rewrites the Full Progress publish copy when it no
  longer matches the record, so the copy is never older than the record. This
  refreshes the copy only: whether `pending` lists Full Progress still follows
  R9.6, and the R9.11 check is unchanged. `render` prints
  `record already rendered; publish copy is current` or `... publish copy
  refreshed` when nothing new rendered, never a bare `nothing to do`. The
  end-of-turn hook and the rule line give the order of R9.10. Verified by
  `test_copy_follows_set_task_status_and_task_add`,
  `test_detail_only_change_reaches_copy_but_is_not_listed`,
  `test_render_wording` and `test_order_in_hook_and_rule`.

- **R9.13** — The settle window (AR72). The claude.ai daily publish limit counts
  every republish, so a burst of record changes is published once, after the
  last change. `full_progress.settle_sec` in `<root>/.delivery/config.json`
  sets the window in seconds; the default is 60. While the previous Full
  Progress publish, or the record's last change, is less than the window old,
  `pending` does not list Full Progress. `pending --json` then adds a
  `settling` list (key, `wait_sec`, reason) and the plain output a `settling`
  line. The end-of-turn hook does not block for that publish; it prints
  `Full Progress changes are settling; publish once after the last change`.
  When the window has passed and the page still differs, `pending` lists it
  and the hook blocks as before, so no change is lost. `mark-published` warns
  when the previous publish was less than the window ago. Both times are kept to
  the second under the key `settle` of `.claude/artifacts-stop-state.json`
  (the record's own stamps are to the minute). The plugin has no hook on the
  Artifact tool, so the check lives in `pending`, `mark-published` and the
  end-of-turn hook. Publishes minutes apart are not affected, and the hourly
  fail-safe (R9.8) ignores the window. Verified by
  `test_burst_is_asked_for_once_after_the_window`,
  `test_second_publish_inside_the_window_is_warned_and_one_after_is_not`,
  `test_changes_unpublished_after_the_window_are_still_asked_for` and
  `test_settle_key_defaults_to_60_and_is_read_from_config`.
  At the end of a turn the burst is over: the end-of-turn hook sets
  `CLAUDE_ARTIFACTS_TURN_END=1` for the `pending` it runs, and then only the
  previous publish holds Full Progress back, never the record's last change,
  so a turn that changed the record seconds before it ends is still asked to
  publish once. Verified by `test_a_turn_end_asks_once_after_its_own_changes`.

- **R9.14** — A copy identical to the last published one is not asked for. With
  `--refresh`, `pending` lists an unchanged Full Progress only when the hourly
  fail-safe (R9.8) or a release change (R9.9) asks for it. Verified by
  `test_unchanged_copy_is_not_asked_for_outside_the_hourly_failsafe` and
  `test_daily_failsafe_fires_after_24_hours`.
- **R9.15** — With `progress_branch.enabled` true the old claude.ai Full Progress page is never republished, so it goes stale. When the manifest still holds its `url` or `published_sha256`, `pending` lists it once as a pointer page (`"pointer": true`, a short page in `.claude/artifacts-publish/full-progress-pointer.html` that links the progress branch). `mark-published` then records `pointer_published_at` and `pending` never lists the page again. A record with no published page gets nothing. Verified by `test_dl587_record_writes.py`.

---

## 10. Installation and the rule file

- **R10.1** — The plugin is installable on its own
  (`/plugin install luismc-docs@<marketplace>`) and is enabled by
  `luismc-project-setup`'s `claude-setup` in every project it sets up, through
  `enabledPlugins` in the project's `.claude/settings.json`. `<marketplace>` is
  the name under which the owner registered this plugin's marketplace: the
  suffix of the `luismc-project-setup@...` entry in the owner's user
  `enabledPlugins`, else the marketplace file's own name. A project that names
  a marketplace the owner registered differently enables nothing.
- **R10.2** — Installing creates no file in the project. The first
  `feature-new` or `init` adds these to `.gitignore`:
  - `.claude/artifacts-queue.json`;
  - `.claude/artifacts-stop-state.json`;
  - `.claude/artifacts-publish/` (the publish copy, R5.31);
  - `.claude/artifacts-record.lock` (R4.17);
  - `.claude/worktrees/`.

  Since 1.1.0 it no longer copies the rule file (R10.4). Verified by
  `test_init_session_files`.
- **R10.3** — The rule file `rules/project-artifacts.md` holds one short imperative line per rule, and no
  definition (§1.4 has those) and no line that repeats another:
  - start branch names with the task ID;
  - change status only with `set-task-status`;
  - publish Full Progress once, at the end of the turn, never mid-turn (R9.1), with the steps of R9.10, and
    never publish a feature artifact;
  - the plugin writes the record and never commits or pushes it (R4.13);
  - the lines of R3.2 and R3.5;
  - record the options the owner chose between, and the choice, in the
    feature's `decisions.json` in the same turn (§5.4);
  - old claude.ai pages of feature artifacts are deleted only with the owner's
    confirmation (R4.23);
  - an Expected time comes with its basis (R6.11);
  - the release lines of R5.47 and R5.47a, and `mark-deferred` when the daily limit refuses a publish (R9.7).

  The file is the list; `rule_file_carries_the_activity_rules` and the other `rule_file_carries_*` cases of
  `claude/plugins/docs/tests/test_project_artifacts_hooks.py` check it.
- **R10.4** — The plugin delivers the rule file itself: the session-start hook
  (R8.9) prints it in every project that has a record, every session, so a rule
  change reaches every project with the plugin and no copy can go stale.
- **R10.5** — `check` reports a `.claude/rules/project-artifacts.md` that
  differs from the plugin's `rules/project-artifacts.md` as a note, not a
  finding. It does not change the exit code. It says that the plugin now
  delivers the rule at session start and the copy can be deleted. Verified by
  `test_check_notes_a_differing_rule_copy`.
- **R10.6** — The `.claude/rules/project-artifacts.md` that `init` of 1.0.0
  copied into the project is deleted from the working tree by the next writing
  command (left uncommitted) when its text, with line endings normalised and
  surrounding whitespace stripped, has the SHA-256 of a rule file a released
  plugin version shipped (the script holds the hash of each) or of the current
  one; the command output says so. A copy that differs (the owner edited it) is
  kept, and `check` keeps noting it (R10.5). Verified by
  `test_stale_rule_copy_is_removed_with_the_migration_commit` and
  `test_edited_rule_copy_is_kept`.

---

## 11. Failure modes

| Dependency | Unavailable → | Rationale |
|---|---|---|
| Artifact tool | **fail closed** for the turn, then open after 3 blocks (R8.4) | Unpublished status is the drift this exists to stop; a loop is worse. |
| `file:` links from a claude.ai page | **fall back** to the path shown as text (R5.31) | Some browsers block `file:` links from a web page; the path beside each link can be copied and opened by hand. |
| Committing the record | **not done** (R4.13) | The plugin writes files; the project commits them when it chooses. |
| `gh` at session start | **fail open** (R8.6) | Catch-up is a convenience; the next session tries again. |
| Time zone data | **fall back** (R4.12) | A slightly wrong label beats no stamp; the warning says so. |
| Project design discovery | **fall back** to the default (R5.12) | The look never blocks a status. |

- **R11.1** — Retired: merged into R8.2.

---

## 12. Configuration reference

| Key | Default | Ceiling | Direction | Section |
|---|---|---|---|---|
| `merged_status` | `Live` | — | `Live` or `Built` | §8.1 |
| Earlier-rows age (`Live` rows only, R6.3) | 14 days | — | fixed (`EARLIER_DAYS`) | §6.2 |
| End-of-turn blocks | 3 | 3 | fixed | §8.2 |
| `CLAUDE_ARTIFACTS_HOOKS` | `on` | — | `off` disables all hooks | §8 |
| `record_dir` in `.claude/artifacts.json` | the order of R4.37 (`docs/project` when nothing is set) | under `docs/` | any folder under `docs/` | §4.11 |

---

## 13. Test gate

- **R13.1** — `claude/plugins/docs/tests/test_project_artifacts.py` builds throwaway git repos with
  a local bare remote (to prove it is never touched) and proves each command, each check of §14 (one fixture per
  check that fails without it), INV-1 to INV-3, R4.13 to R4.29, R6.10, R6.11, R5.31, R5.32,
  R5.33 to R5.39, R5.45 to R5.47, R5.8a, R4.30, R4.31 to R4.38, R7.4 to R7.6, R9.5 and R10.6.
- **R13.2** — `claude/plugins/docs/tests/test_project_artifacts_hooks.py` feeds sample hook input
  to each hook and asserts the queue, the exit code and the output, including
  R8.4, R8.8 to R8.17 and INV-4, and that every hook does nothing without a
  manifest.
- **R13.3** — CI runs `project_artifacts.py check --no-render` on the record
  of the plugin's own repository. It checks every record invariant except the
  HTML render comparison (INV-3), because the committed pages are rendered by
  the installed plugin and carry live stamps.
- **R13.4** — `spec_check.py` passes on this document. The model and effort of
  each SKILL.md are checked by the `profiles` job of spec-lint, not by this
  plugin.

---

## 14. Conformance gate

`project_artifacts.py check` reports, each with its requirement ID:

| Check | Requirement |
|---|---|
| Titles start with `Feature: ` or `Full Progress: ` | R5.1 |
| Exactly one full-progress artifact when any feature artifact exists | INV-2 |
| Section 0 first, named `Status and checklist`; a feature artifact holds the stamp, the lede (optional), At a glance, tiles, key and checklist in order; Full Progress as R5.61 | R5.3, R5.61 |
| At a glance block (feature artifacts): groups in order; each group lists exactly its tasks; Live within 24 hours, at most 8 | R5.33 to R5.35 |
| Each glance group a `<details class="glance-group">` with label and count in the `<summary>`; `built` and `live` closed, the others open | R6.13 |
| Sections numbered 0..N without gaps; contents match | R5.2 |
| Stamp format, `datetime` attribute and zone label | R5.5 |
| Checklist columns per kind | R6.4 |
| Only the nine statuses; each row in its group; no `Live` row older than 14 days drawn, one earlier-rows line instead | R6.1, R6.2, R6.3 |
| Every group a `<details class="status-fold">` with its heading in the `<summary>`; Full Progress: all closed; feature artifact: `Live or built` closed, the others open; the earlier-rows line inside `Live or built` | R6.12 |
| Expected format on open rows | R6.6 |
| Warning: open row whose Expected time has passed | R8.19 |
| `expected_basis`: a string of 1 to 80 characters, on open rows only | R6.10 |
| Checklists and tiles equal the registry | INV-1, R5.8 |
| Every feature task on the full-progress artifact, linked to the feature file by a relative link | R6.5, R5.30 |
| Section 1 of Full Progress: the in-progress and complete folds, their open state and counts; the five columns, a Last updated time and a State per feature, sort buttons, rows in the default order | R5.6, R5.39, R5.44, R5.50 |
| The CI runs section of Full Progress: absent without the file, folded, summary, figures, In progress table, 20 finished rows with waterfalls, legend, tokens only | R5.51 |
| Where it stands is derived from the record: Live release, open work with IDs, basis and Expected; short; lede only when no tasks | R5.53, R5.54 |
| Release fields: `release`, `phases`, `risk`, `rides`; Expected is the end of the last phase | R5.40, R5.41 |
| A Running or Waiting release has phases or a `no_phases` reason; no phases is an outline diamond and `no phases` in the table | R5.41a, R5.42c |
| Release numbers: positive, unique, none left `true`; `RELEASE-<n>` on every release row | R5.45 |
| Full Progress grouped by release; release line on rows that rode one | R5.46 |
| Every Running or Built task rides a release | R5.47 |
| Tile labels name tasks | R5.8a |
| The release timeline is present exactly when a release is open, between the key and the checklist, with its caption and `aria-label` | R5.42, R5.43 |
| A feature page's Full Progress published line equals the manifest's | R5.38 |
| `updated` and `published_at` in the manifest are ISO times with an offset | R4.30 |
| A feature artifact is a complete HTML document with its CSS inlined and no external resource but the fonts link; Full Progress is a fragment beginning with `<meta charset="utf-8">`, then `<title>` | R5.27, R5.28, R5.29 |
| IDs unique, prefixes registered | R4.5, R4.6 |
| History last on feature artifacts, Date / Change | R5.4 |
| `decisions.json` valid: fields, IDs, options, choice, previews, images, task | R5.14 to R5.18 |
| No hand-written Decisions section | R5.19 |
| Decisions section just before History, newest first, one card per option, the choice marked, open and replaced decisions shown | R5.20 to R5.23 |
| Needs you group equals the generated set (tasks, then open decisions); `Nothing needs you.` when empty | R5.7, R5.25 |
| Warning: open decision with no task in Needs you | R5.26 |
| Warning: lede over 300 characters | R5.37 |
| Structure stylesheet byte-identical; token block complete | R5.10, R5.11 |
| `extra_css` redefines no structure selector | R4.11 |
| Rendered HTML equals a fresh render | INV-3 |
| `retired` and `deleted` are lists of well-formed entries | R4.19 |
| `retired_features` entries well-formed, keys and prefixes unique, each decisions archive present, no content folder for a retired key | R4.31, R4.32, R4.1 |
| Note, not a finding: retired pages still to delete; feature `url` fields still to move | R4.18, R4.22 |

`check --no-render` runs every check above except the INV-3 comparison with a fresh render, and says that it skipped it. spec-lint runs it on the record of this repository (R13.3), whose pages are rendered by the installed plugin.

Exit 0 clean, 1 findings, 2 unreadable.

---

## 15. Design rationale

**Why one registry.** Status typed in two places drifted within hours in an
earlier project. A single record with generated views cannot disagree with
itself.

**Why the repo is the record.** A claude.ai artifact can be deleted. A
project's repo is its durable memory. Rendering from the repo makes the
artifacts disposable views.

**Why the plugin writes files and never commits.** Versions up to 1.7 kept the
record in a worktree of the default branch and pushed it, which committed to the
default branch of every project and triggered a paid deploy on each record
change. From 1.8.0 the record is files in the working tree; the project, which
knows its own branches and deploys, commits them when it chooses.

**Why hooks block the turn.** A sentence in CLAUDE.md asking to keep pages
current already failed. The end-of-turn hook makes "published" a condition of
finishing. The 3-block limit keeps it from trapping a session that cannot
publish.

**Why only Full Progress is published, once per turn.** claude.ai allows 200
artifact publishes per account per day and every republish counts. Publishing
every artifact after every change used the whole day's budget in one day. Full
Progress is the status the owner needs at a glance. The feature pages are
reference material, read from a checkout. Changes accumulate during the turn
and cost one publish at its end.

**Why a feature artifact is a standalone file.** A complete document with its
CSS inlined opens by double-click in any browser, light and dark, with the same
look it had on claude.ai, and it is versioned with the repository. Full
Progress links to it by relative link in the committed file (works from a
checkout) and by absolute `file:///` link in the publish copy (works from the
owner's machine); browsers that block `file:` links from a web page still show
the path as text.

**Why an old page is never deleted without the owner.** Deleting a claude.ai
artifact cannot be undone and stops its link for everyone who has it. The
script cannot delete one, and a hook that made the session delete would turn a
cleanup into a decision taken without the owner. The pages are therefore
listed, the owner is asked, and the end of the turn never waits for the answer.

**Why the hooks tell the session to migrate.** A hook may not write the record
(INV-4), and waiting for an unrelated writing command left an upgraded project
half migrated for days. The hooks read the record, say what is old, and the
end-of-turn block makes the session run the one command that migrates it.

**Why Expected is a date.** "today" is true when written and wrong the next
morning without anyone changing it. A date goes visibly stale.
