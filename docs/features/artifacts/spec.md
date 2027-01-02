---
id: artifacts
title: Project artifacts
apps: [luismc-docs]
topics: [artifacts]
status: live
version: 0.39.0
owner: agents
type: reference
code:
  - claude/plugins/docs/references/artifactspec.md
  - claude/plugins/docs/rules/**
  - claude/plugins/docs/design/**
  - claude/plugins/docs/scripts/hook_session_start_artifacts.py
  - claude/plugins/docs/scripts/artifact_*.py
  - claude/plugins/docs/scripts/project_artifacts.py
  - claude/plugins/docs/scripts/render_artifacts.py
  - claude/plugins/docs/scripts/publish_hourly.py
  - claude/plugins/docs/scripts/plan_rows_check.py
  - claude/plugins/docs/scripts/hook_post_tool_use.py
  - claude/plugins/docs/scripts/hook_stop_artifacts.py
  - claude/plugins/docs/scripts/progress_md.py
  - claude/plugins/docs/scripts/progress_branch.py
  - claude/plugins/docs/tests/test_progress_branch.py
  - claude/plugins/docs/tests/test_artifacts_dp7.py
  - claude/plugins/docs/tests/test_artifacts_dl429.py
  - claude/plugins/docs/tests/test_artifacts_ds258.py
  - claude/plugins/docs/tests/test_artifacts_ds272.py
  - claude/plugins/docs/tests/test_artifacts_ds278.py
  - claude/plugins/docs/scripts/pr_links.py
  - claude/plugins/docs/skills/feature-artifact-new/**
  - claude/plugins/docs/skills/full-progress-artifact-new/**
  - claude/plugins/docs/skills/project-artifact-check/**
  - claude/plugins/docs/skills/task-add/**
  - claude/plugins/docs/skills/task-status-update/**
  - claude/plugins/docs/templates/feature-artifact.html
  - claude/plugins/docs/templates/full-progress-artifact.html
  - claude/plugins/docs/templates/project-artifact.css
  - claude/plugins/docs/tests/test_project_artifacts.py
  - claude/plugins/docs/tests/test_project_artifacts_hooks.py
  - claude/plugins/docs/tests/test_render_artifacts.py
  - claude/plugins/delivery/tests/test_artifact_prune.py
  - claude/plugins/docs/tests/test_artifacts_ar*.py
last_verified: 2027-01-02
---
# Project artifacts

This page describes the `luismc-docs` plugin as it is built. The normative rules are in [ARTIFACTSPEC](../../../claude/plugins/docs/references/artifactspec.md); this page links to them. It does not copy them.

## 1. In one paragraph

`luismc-docs` keeps one record of a project's work in the folder `record_dir` (default `docs/project`, ARTIFACTSPEC R4.37) and draws it as pages. Each feature has a feature artifact (a standalone HTML file). The whole project has one full-progress artifact. It is published to claude.ai once per turn. An owner can see what is live, what is running and what needs them without reading code or chat. Every status is written once, in a task registry. Every page is generated from it.

## 2. Why

A project builds many things at once. In an earlier project the pages drifted. A feature page still said "Needs you" hours after the step was done. The status was typed by hand in two places.

Goals:

- One owner-facing view of all work, across every app and service.
- The same look and structure for every artifact in a project.
- Statuses that cannot drift: written once, drawn many times.
- Few publishes: claude.ai allows 200 artifact publishes a day per account.
- A record that lives in the repository, so a deleted page can be rebuilt from it.

Non-goals: the content of a feature, the claude.ai Artifact service, and how a project plans its work.

## 3. How it works

```mermaid
flowchart LR
  ev[Status event] --> set[set-task-status]
  set --> reg[(registry.json)]
  reg --> feat[Feature artifact file]
  reg --> fp[Full Progress copy]
  fp --> pub[Published once per turn]
  hook[End-of-turn hook] -. blocks until published .-> pub
```

- The project keeps its record in `<record_dir>`. It holds a manifest, a task registry, the content of each feature and the rendered pages.
- A task is a unit of work with an ID (a registered prefix plus a number). Every activity is a task before it starts. This includes the session's own work.
- One command, `set-task-status`, changes a task's status. It renders every page that shows the task and writes the files. It never commits or pushes (see [decision 0010](../../architecture/decisions/0010-artifacts-never-commit-or-push.md)).
- A feature artifact is a file opened in a browser. It is never published. Full Progress lists every task and links the feature files. It is the only page published to claude.ai (see [decision 0011](../../architecture/decisions/0011-only-full-progress-is-published.md)).
- Hooks make the session do the rest. They queue status changes seen in git and CI. They deliver the rule at session start. They stop a turn that ends with something unpublished.

Eight statuses with fixed meanings: Live, Built, Running, Needs you, Waiting, To do, On hold, Failed (ARTIFACTSPEC section 6). A release is a task that other tasks ride. Full Progress draws a release timeline and groups items by release (ARTIFACTSPEC sections 5.7 and 5.8).

### The skills

| Skill | What it does |
|---|---|
| `feature-artifact-new` | Writes a feature artifact and its tasks. It creates Full Progress first if the project has none. |
| `full-progress-artifact-new` | Writes the project's one full-progress artifact. It refuses if one exists. |
| `task-add` | Records new work as a task with the next ID. |
| `task-status-update` | Runs `set-task-status`, checks, and publishes what changed. |
| `project-artifact-check` | Checks a project's artifacts against ARTIFACTSPEC. |

The commands are listed in ARTIFACTSPEC section 7. They include `init`, `feature-new`, `task-add`, `set-task-status`, `render`, `check`, `pending`, `mark-published`, `retire` and `promote-to-spec`.

## 4. Screens and states

The two pages are HTML. Section 0 of each is always "Status and checklist". A feature page holds a stamp, a lede, an At a glance block, tiles and the checklist (ARTIFACTSPEC R5.3). Full Progress holds a stamp, a row of badges, a "What is happening" list, the key and the checklist (ARTIFACTSPEC R5.61). Both pages work in light and dark themes and at phone width. The structure stylesheet is fixed. A project's design tokens are free. See ARTIFACTSPEC section 5.

### CI runs section (D48)

Full Progress ends with a folded section, `CI runs`. The summary line reads, for example, `2 in progress · 20 latest · median 11m 00s · 1 fallback · 1 failed`. Opened, it shows five figures (median and p90 run time, median slot wait, fallbacks to the cloud, passed out of shown), a table of runs in progress, and the latest 20 finished runs. The Where column is one chip, for example `Runner pool · host1` or `GitHub-hosted · ubuntu`; Now is a chip too (`Unit tests · 4m 12s`, or an amber `waiting for a slot · 3m · fallback in 7m`). A finished row opens to a waterfall on one time scale: GitHub queue (grey), slot wait (amber), then one row per job (teal) with its own bar. A job opens to its steps. A failed step is red. A legend names the bar colours. Rules: ARTIFACTSPEC R5.51.

![The CI runs section, opened, in the light theme](ci-runs-section.png)

The picture is made from fixture data.

Where the data comes from:

```mermaid
flowchart LR
  gh[GitHub Actions API<br/>runs and jobs, step times] --> cr
  slots[(slot-log.jsonl<br/>written by the machine layer)] --> cr
  claims[ci-claim markers<br/>cloud fallback holder] --> cr
  cr[ci_runs.py collect] --> file[(.delivery/ci-runs.json<br/>git-ignored)]
  watch[delivery_watch.py<br/>every tick, at most once a minute] --> cr
  file --> render[render_artifacts.py<br/>publish copy only]
  render --> page[Full Progress<br/>CI runs section]
```

- The delivery plugin writes the file. The artifacts plugin only reads it.
- The committed render never reads the file, so it does not change with every CI run. The section appears in the copy that is published.
- With no file, the section is not drawn.

## 5. Functional requirements

**R5.1** — A project has feature artifacts and exactly one full-progress artifact. Creating the first feature artifact creates Full Progress when none exists.

**R5.2** — Implements ARTIFACTSPEC INV-1 (the registry in `<record_dir>/registry.json`).

**R5.3** — Implements ARTIFACTSPEC R7.2.

**R5.4** — Implements ARTIFACTSPEC R7.3 (`set-task-status` and the nine statuses of ARTIFACTSPEC section 6.1).

**R5.5** — Implements ARTIFACTSPEC R7.4.

**R5.6** — Implements ARTIFACTSPEC R7.1 and R7.1a.

**R5.7** — Implements ARTIFACTSPEC R9.5.

**R5.8** — Implements ARTIFACTSPEC R9.6.

**R5.9** — Implements ARTIFACTSPEC R9.7 (the deferral).

**R5.9a** — Implements ARTIFACTSPEC R9.7 (the local copy; DL246, DL264, D245, D246, DS283, DS298 U11). The artifact tests set `CLAUDE_ARTIFACTS_NO_OPEN`.

**R5.10** — Implements ARTIFACTSPEC R9.8.

**R5.11** — Implements ARTIFACTSPEC R5.41.

**R5.11b** — Implements ARTIFACTSPEC R6.6.

**R5.11c** — Implements ARTIFACTSPEC R9.10, R9.11 and R9.12.

**R5.11a** — Implements ARTIFACTSPEC R5.45 and R5.52 (DL359).

**R5.11d** — Implements ARTIFACTSPEC R5.11 (DL259).

**R5.12** — Implements ARTIFACTSPEC R4.31 to R4.36.

**R5.13** — `promote-to-spec` writes a feature artifact's content to a feature spec in the luismc-docs template.

**R5.14** — Implements ARTIFACTSPEC R5.51 (the `CI runs` section; owner decision D48).

**R5.15** — `pending --refresh` renders first, so the publish copy matches a fresh render and `mark-published` accepts it. The refusal text names `render` or `pending --json --refresh`. (AR67)

**R5.16** — The `task-status-update` skill lists `--phase NAME=HH:MM-HH:MM` with the names `agents`, `join`, `ci`, `fix` and `merge`. `ci` and `fix` may repeat. (AR68, DL305)

**R5.17** — The Full Progress and feature pages show the generator badge in the header (`luismc-docs X.Y.Z` and its latest flag) and use the plugin's default page colours and 0.9x font sizes; a project's `design.css` changes accents only (see [Documentation standard plugin](../docs/spec.md) R5.16 to R5.18). The latest flag does not make a page stale: INV-3 compares pages without it. (DL239)

**R5.17a** — Implements ARTIFACTSPEC R5.27 and R5.29 (DL260).

**R5.37a** — Implements ARTIFACTSPEC R5.37 (DL251).

**R5.18** — Implements ARTIFACTSPEC R9.12 (AR70).

**R5.20** — A release can lose its number or be merged into another (DL465). `set-task-status <id> <status> --release none` removes the release number and the release-only fields (phases, risk, PR, start, waits); it is refused while another task still rides it. `--merge-into <release>` (a task ID or RELEASE-n) is for a release merged into another: the number and the release-only fields go, every task that rode it now rides the target, and the merged release rides the target itself, with `merged_into` recording it. It is refused for a task that is not a release, a target that is not a release, the same task, and when `--release` is also given.

**R5.21** — Full Progress is published by code (DL463, DL460). The fail-safe in ARTIFACTSPEC R9.8 is 24 hours, not 60 minutes: a changed record is listed by `pending` and published at once, and a quiet record is not republished. The plugin's `hooks/full-progress-publisher.ts` module publishes the Full Progress page with no model turn: at session start, every 10 minutes, when `docs/project/registry.json` changes, and at the end of a turn. It runs `pending --json --refresh`, publishes the file through the claude-artifacts server, then runs `mark-published`, and logs each step to `.claude/artifacts-publish/auto-publish.log`. It touches `auto-publish.alive` every 30 seconds. While that file is under 5 minutes old and the last log line is not a failure, the Stop hook does not ask the model to publish.

**R5.19** — Implements ARTIFACTSPEC R6.15 (AR70).

**R5.20** — Implements ARTIFACTSPEC R9.13 (AR72).

**R5.21** — Implements ARTIFACTSPEC R9.14 (AR72).

**R5.22** — Implements ARTIFACTSPEC R5.52 (AR74).

**R5.23** — Implements ARTIFACTSPEC R5.53 and R5.54 (AR77).

**R5.24** — Implements ARTIFACTSPEC R6.16 (DP7, owner decision D2). Proof: `claude/plugins/docs/tests/test_artifacts_dp7.py`.

**R5.25** — Past-due Expected follows ARTIFACTSPEC R8.19, the one past-due check: warn once, then block once a Running or Waiting row more than 5 minutes past due, asking for the real status or a new Expected. A late row keeps its status: Full Progress marks it late from its Expected at render time, and `overdue-sweep` only lists late rows (DL579). Needs you is set only with `--reason`, and Full Progress shows the reason. (DP7, owner decisions D2 and C12)

**R5.26** — Implements ARTIFACTSPEC R5.55 and R5.60 (DS256).

**R5.27** — Implements ARTIFACTSPEC R5.56 (DS256).

**R5.28** — Implements ARTIFACTSPEC R5.57, R5.58 and R5.43 (DS256).

**R5.29** — Implements ARTIFACTSPEC R5.59 (DL420). Proof: `claude/plugins/docs/tests/test_dl420_ledger_links.py`.

**R5.30** — Implements ARTIFACTSPEC R5.60 (DL428). Proof: `claude/plugins/docs/tests/test_artifacts_ds256.py`.

**R5.31** — Implements ARTIFACTSPEC R5.61 (DL429). Proof: `claude/plugins/docs/tests/test_artifacts_dl429.py`.

**R5.32** — Implements ARTIFACTSPEC R5.62 (DL429). Proof: `claude/plugins/docs/tests/test_artifacts_dl429.py`.

**R5.33** — Implements ARTIFACTSPEC R5.63 (DL429). Proof: `claude/plugins/docs/tests/test_artifacts_dl429.py`.

**R5.34** — Implements ARTIFACTSPEC R5.64 (DS258). Proof: `claude/plugins/docs/tests/test_artifacts_ds258.py`.

**R5.35** — Implements ARTIFACTSPEC R5.65 (DS272). Proof: `claude/plugins/docs/tests/test_artifacts_ds272.py`.

**R5.36** — Implements ARTIFACTSPEC R5.66 (DS272). Proof: `claude/plugins/docs/tests/test_artifacts_ds272.py`.

**R5.37** — Implements ARTIFACTSPEC R5.41a (DS278). Proof: `claude/plugins/docs/tests/test_artifacts_ds278.py`.

**R5.38** — Implements ARTIFACTSPEC R5.42c (DS278). Proof: `claude/plugins/docs/tests/test_artifacts_ds278.py`.

**R5.39** — Implements ARTIFACTSPEC R5.68 (DS295). The fetch is in `ci_live.py`. Proof: `claude/plugins/docs/tests/test_ds295_live_ci.py`.

**R5.40** — Implements ARTIFACTSPEC R5.69 (DS295). Proof: `claude/plugins/docs/tests/test_ds295_live_ci.py`.

**R5.41** — Implements ARTIFACTSPEC R5.70 (DS295). Proof: `claude/plugins/docs/tests/test_ds295_live_ci.py`.

**R5.42** — `project_artifacts.py progress-branch` writes Full Progress as `full-progress.md` (GitHub Markdown, from `progress_md.py`) and `full-progress.html` (the rendered record page) side by side on an orphan git branch, with `full-progress.version.js` and a README. It runs with no model and no tokens, for any project, private repositories too (no GitHub Pages). Feature pages stay HTML files on feature branches and are never copied to this branch. Proof: `claude/plugins/docs/tests/test_progress_branch.py`.

**R5.43** — The command commits only inside a separate worktree of the progress branch (`manifest.progress_branch.clone_dir`, default `../<repo>-progress`; branch default `progress`; made with `git worktree add --orphan`). It never touches the project's own working tree, index or branch. This is the one place where the "plugins never write git" rule (ARTIFACTSPEC R4.13) is relaxed. `--push` pushes only that branch and never forces. Proof: `claude/plugins/docs/tests/test_progress_branch.py`.

**R5.44** — The data version is a hash of both files with clock stamps removed. A run whose version equals the stored one commits nothing; a changed record commits once. The HTML carries a small script: every 20 seconds it loads `full-progress.version.js` through a `<script>` tag (this works on `file://`) and reloads when the version differs, keeping the scroll position and the open sections. Proof: `claude/plugins/docs/tests/test_progress_branch.py`.

**R5.45** — Switch: `progress_branch.enabled` in `manifest.json`. A missing key means `false` (existing projects stay off until the owner says yes; R5.54 sets it at setup). When `true`, `pending` lists no Full Progress, the Stop hook asks for no publish (and no stale or hourly publish), and so the claude.ai publisher module publishes nothing. When `false`, everything works as before. To switch: set `"progress_branch": {"enabled": true}` in the manifest, then run `progress-branch --push` once. Proof: `claude/plugins/docs/tests/test_progress_branch.py`.

**R5.54** — Setup asks once, with its other questions: "Publish Full Progress to a `progress` branch (a no-model page you can open from a clone)? Default Yes" (D433). `project_artifacts.py init` and `feature-new` take `--progress-branch yes|no` and write `progress_branch.enabled` `true` or `false`; `progress-setting --progress-branch yes|no` writes it into an existing manifest. With no flag nothing is asked and nothing is written, so a project that already exists stays off and an update never pushes a branch unasked. The schema default stays `false` (it describes a missing key). Proof: `claude/plugins/docs/tests/test_dl484_progress_default.py`.

**R5.55** — One writer for the progress branch (DS358). The data version hashes the record only: the generator stamp (`luismc-docs X.Y.Z`) is stripped, so two versions on the same record write the same version and the second reports `unchanged`. A writer never overwrites a page whose `Generated by luismc-docs` stamp is newer than its own (state `skipped-newer`). Writers take a lock file in the worktree's git dir (`progress-writer.lock`) during write, commit and push; a second writer waits 90 s, then skips (`skipped-locked`). The publisher module runs `progress-branch --push --defer-to-watcher`, which does nothing while a `delivery_watch` for the root has a heartbeat under 3 minutes old and a live pid in `.delivery/ledger.json`. Proof: `claude/plugins/docs/tests/test_progress_branch.py`. The watcher heartbeat it checks is the newest of `.delivery/state/watch-<pid>.json` and the ledger row (DL575).

**R5.56** — Record writes are safe from a worktree, a slow host and a busy lock (DL587). Implements ARTIFACTSPEC R4.41 to R4.43 and R9.15. (a) A command run in a linked git worktree works on the main checkout's record. (b) The lock covers only the record change; the `gh` calls for CI runs, the publish copy and the docs index build run outside it. A lock that cannot be taken prints `RECORD WRITE FAILED`, exits 1 and leaves a marker the Stop hook reports. (c) `set-task-statuses` writes many Built or Live statuses in one locked call and never moves a row back. (d) With the progress branch on, the old claude.ai page gets one pointer page, once. Proof: `claude/plugins/docs/tests/test_dl587_record_writes.py`.

**R5.46** — `claude/plugins/delivery/scripts/delivery_wake.py` runs `progress-branch --push` when the record fingerprint (registry and manifest bytes) changes and `progress_branch.enabled` is `true`, with no model turn. It is quiet unless the command fails; one failure is told once. Proof: `claude/plugins/delivery/tests/test_wake.py`.

**R5.47** — `pending --refresh` and the content loader ignore dot-folders (such as a stray `.claude/`) inside a feature's content folder. Proof: `claude/plugins/docs/tests/test_progress_branch.py`.

**R5.48** — With `progress_branch.enabled` true, the publisher module (`hooks/full-progress-publisher.ts`) runs `project_artifacts.py progress-branch --push` on its usual triggers (start, turn end, every 10 minutes, a record change), with no model. It never calls the claude-artifacts `get_artifact` or `publish_files`, and it runs no `mark-published` (the Stop hook already asks for no publish, R5.45). With the switch off, it publishes to claude.ai as before. Proof: `claude/plugins/docs/tests/test_progress_branch.py`.

**R5.49** — The publisher module resolves its log, heartbeat, manifest and registry paths against the repo root (git's top level, else the nearest parent with `docs/project/registry.json` or `.git`), so a session whose working folder is a subfolder makes no stray `.claude/` folder there. Proof: `claude/plugins/docs/tests/test_progress_branch.py`.

**R5.50** — `install` is a release phase (DL481), for the time between merge, tag and self-update. It is the last phase name, after `merge`. `set-task-status --phase` takes `install=HH:MM-HH:MM` and the numbered repeat form (`install2`). The release timeline draws it as its own bar, and its legend and bar titles name it `install`. A release's Expected is the end of its last phase, so it is the end of `install` when one is given. Proof: `claude/plugins/docs/tests/test_dl481_install_phase.py`.

**R5.51** — With `progress_branch.enabled` true, the publisher module also writes the progress branch while a session is open, once a record change has settled: the registry unchanged for `full_progress.settle_sec` (default 60 s, R9.13 of ARTIFACTSPEC), checked on the 30 s watch tick, not only at turn end. It starts no run while another is busy, and none when the hash of the registry and manifest is the one last written. A failure is a log line, never a throw. With the switch off the claude.ai path is unchanged, and the progress path still never calls `get_artifact` or `publish_files` (R5.48). Proof: `publisher_settles_then_writes_the_branch_while_the_session_is_open` in `claude/plugins/docs/tests/test_progress_branch.py`.

**R5.52** — Both Full Progress pages group tasks the same way (DL496). `progress_groups.py` holds the one grouping: a group per open release (Running, Waiting, To do, Needs you or On hold), with every task that rides it listed under it whatever its own status. `render_artifacts.py` (full-progress.html) and `progress_md.py` (full-progress.md) both call it. A task that rides no open release is listed outside any release in both pages. Proof: `claude/plugins/docs/tests/test_dl496_same_grouping.py`.

**R5.53** — The record manifest has a schema (DL500): `references/manifest-schema.json`. `spec`, `project` and `updated` are required and have no default. Every other key declares one: `timezone` `Europe/Lisbon`, `timezone_label` `Lisbon`, `windows_timezone` `GMT Standard Time`, `design` `default`, `default_branch` `main`, `merged_status` `Live`, `project_prefixes`, `feature_artifacts`, `retired_features`, `retired` and `deleted` `[]`, `pr_links` and `full_progress_artifact` `null`. `pr_links.provider` is required when `pr_links` is set. `progress_branch` declares `enabled` false, `branch` `progress` and `clone_dir` `../<repo>-progress`, the values `progress_settings` uses. `project_artifacts.py init` writes `Europe/Lisbon` when it cannot tell the machine's zone. Validation (R4.2 of ARTIFACTSPEC) still reports a missing key. Proof: `test_manifest_required_and_defaults`, `test_manifest_defaults_match_code`, `test_manifest_keys_read_by_scripts_have_a_schema_entry` in `claude/plugins/docs/tests/test_dl500_schema_defaults.py`.

**R5.54a** — The HTML and Markdown Full Progress pages built from one record agree (DS354). Both call `progress_groups.counters`, so the header counters have the same names, order and numbers: Needs you, Running, Built, Waiting, On hold, To do, Live in 24 h (zero counters are left out, except Needs you). Waiting and On hold are separate buckets. Both pages show one clock, the last record change (the registry `updated` time), as "Last update" (HTML) and "last update" (Markdown); the Markdown page no longer shows its build time. Proof: `claude/plugins/docs/tests/test_dl496_same_grouping.py`.

## 6. Non-functional requirements

**R6.1** — Implements ARTIFACTSPEC R4.13 (read-only git and `gh` calls only).

**R6.2** — The scripts use the Python standard library only.

**R6.3** — The after-command hook takes the task of a `ci_watch.py` or `gh run watch` result from the watched head, not from the checkout: the branch whose head is the watched sha, and no event when that head is on no task branch or its task is already Live. It finishes in under two seconds. Every hook does nothing in a project without a manifest.

**R6.4** — Hooks fail open on an internal error. They exit 0 and print one line on stderr. A turn is released after three unchanged blocks.

**R6.5** — Implements ARTIFACTSPEC R5.13.

**R6.6** — Times are shown in the project's own time zone, named in the page.

**R6.7** — Every error and refusal of `project_artifacts.py` goes to stderr only and exits non-zero (DL555). With `--json` too: the error object is on stderr. Notes and warnings go to stderr. Stdout carries only results, so `ID=$(project_artifacts.py task-add ... | tail -1)` never captures an error. Verified by `test_dl555_artifacts_stderr.py`.

Limit: 200 publishes a day per account (a claude.ai limit). The plugin spends at most one per turn.

## 7. Design

```mermaid
flowchart TB
  skills[Skills] --> script[project_artifacts.py]
  hooks[Hooks] --> script
  script --> render[render_artifacts.py]
  script --> rec[(record_dir)]
  render --> rec
  hooks --> queue[artifact_queue.py]
```

- `project_artifacts.py` is the one script. Skills and hooks call it. They never edit the record themselves.
- `render_artifacts.py` renders the pages from the record.
- Four hooks: after-command (queues status changes), before-command (silent), end-of-turn (blocks), session-start (delivers the rule and migrates an older record).
- The rule is delivered at each session start. No copy is placed in the project (ARTIFACTSPEC section 10).
- Record files are listed in ARTIFACTSPEC section 4. The record folder can move under `docs/` with `move-record`.

## 8. Failure modes

| Dependency | If it fails | Why |
|---|---|---|
| `gh` or CI lookup at session start | Skip the catch-up. Say so once. | A missing tool must not stop work. |
| `pending` unreadable in the end-of-turn hook | Fail open | A broken script must not trap a turn. |
| claude.ai daily limit | Defer. Do not block. | The owner cannot fix it. It resets. |
| Time zone data missing (Windows) | Fall back to local time, with a warning | The page still renders. |
| A change that adds a finding | Fail closed: write nothing | A record that was valid stays valid. |
| Content or a task that is invalid | The error names the field and its limit, or the entry and the rule (`item is 93 characters; the limit is 80`). `task-add` and `set-task-status` refuse the replacement character U+FFFD in any free-text option, naming the option and the position; `check` reports one already held in a task or a content file. | The caller can fix it without running `check`. |
| `edit-content` replaces a content folder | The replace is atomic. The script writes a staging folder, swaps it in, then removes the old one. If the folder is locked it replaces the files in place, or stops with `content/<key> is in use ...; nothing changed`. Invalid content restores the old folder. On any failure the old content stays complete. `retire` sets the folder aside the same way. | A locked folder on Windows must never leave a half-deleted folder that a later commit records as deleted. |
| `task-add` for a feature whose decisions asked before 2026-11-14 have empty option summaries | Warns and names `decisions-migrate --feature KEY [--fill-from-title] [--dry-run]`, which fills each empty summary from the option label or sets it to `summary missing`. | A newer decision with an empty summary is still refused (R5.14). |
| `--phase` repeats | `ci2`, `fix2` and so on name a second round of any phase, shown in time order. | Plain `ci` and `fix` may still repeat. |
| `edit-content` of a `decisions.json` | Prints `run docs_index.py build: docs/architecture/decisions.md is now stale`. | The script does not run `docs_index.py`; the generated index is rebuilt there. |

## 9. How it is proven

| Requirement | Test |
|---|---|
| R5.1 | `test_one_full_progress`, `test_feature_new_runs_init_first` in `claude/plugins/docs/tests/test_project_artifacts.py` |
| R5.2 | `test_mark_published_leaves_registry_byte_identical`, `test_non_task_commands_leave_registry_alone` in `claude/plugins/docs/tests/test_project_artifacts.py` |
| R5.3 | `test_set_task_status`, `test_set_task_status_only_touches_its_artifacts` in `claude/plugins/docs/tests/test_project_artifacts.py` |
| R5.17 | `test_badge_in_both_pages`, `test_project_design_changes_accent_not_page_colour`, `test_latest_flag_does_not_make_pages_stale` in `claude/plugins/docs/tests/test_dl239_badge_colour_fonts.py` |
| R5.4 | `test_status_nearest` in `claude/plugins/docs/tests/test_project_artifacts.py` |
| R5.9a | `test_deferred_copy_is_the_repo_copy_with_its_feature_pages`, `test_deferred_local_page_lives_in_the_local_file_not_the_manifest`, `test_deferred_local_page_is_opened_once_per_deferral` in `claude/plugins/docs/tests/test_project_artifacts.py`; `claude/plugins/docs/tests/test_artifacts_dl264.py` |
| R5.5 | `test_determinism` in `claude/plugins/docs/tests/test_project_artifacts.py` |
| R5.6 | `test_earlier_findings_do_not_block_a_change`, `test_a_new_finding_is_refused_beside_earlier_ones` in `claude/plugins/docs/tests/test_project_artifacts.py` |
| R5.37 | `test_running_release_needs_phases`, `test_no_phases_escape_hatch`, `test_no_phases_refusals`, `test_check_finds_a_release_without_phases`, `test_older_row_without_phases_warns` in `claude/plugins/docs/tests/test_artifacts_ds278.py` |
| R5.38 | `test_no_phases_diamond_is_an_outline`, `test_no_phases_live_eta_cell`, `test_no_phases_reason_in_the_table` in `claude/plugins/docs/tests/test_artifacts_ds278.py` |
| R5.7 | `test_mark_published_refuses_a_feature_artifact`, `test_pending_never_lists_a_feature_artifact` in `claude/plugins/docs/tests/test_project_artifacts.py` |
| R5.8 | `test_detail_only_change_needs_no_publish`, `test_status_change_needs_a_publish` in `claude/plugins/docs/tests/test_project_artifacts.py` |
| R5.9 | `test_deferred_publish_does_not_block_until_the_reset` in `claude/plugins/docs/tests/test_project_artifacts.py`; `end_of_turn_reminds_once_while_deferred` in `claude/plugins/docs/tests/test_project_artifacts_hooks.py` |
| R5.10 | `test_pending_refresh_lists_an_unchanged_full_progress` in `claude/plugins/docs/tests/test_project_artifacts.py`; `stop_blocks_when_full_progress_is_over_an_hour_old` in `claude/plugins/docs/tests/test_project_artifacts_hooks.py` |
| R5.11 | `test_release_expected_is_the_end_of_the_last_phase`, `test_release_refusals` in `claude/plugins/docs/tests/test_project_artifacts.py` |
| R5.11a | `claude/plugins/docs/tests/test_dl359_phase_gap_midnight.py` (a phase after a gap past midnight, same-day phases, a contiguous wrap) |
| R5.12 | `test_retire_moves_the_feature_and_check_stays_clean`, `test_retire_refuses_a_feature_with_an_open_task` in `claude/plugins/docs/tests/test_project_artifacts.py` |
| R5.13 | `test_promote_to_spec_writes_the_feature_spec`, `test_promote_mapping_by_heading` in `claude/plugins/docs/tests/test_project_artifacts.py` |
| R5.18 | `test_copy_follows_set_task_status_and_task_add`, `test_detail_only_change_reaches_copy_but_is_not_listed`, `test_render_wording`, `test_render_says_refreshed_when_the_copy_was_old`, `test_order_in_hook_and_rule`, `test_mark_published_still_refuses_an_older_copy` in `claude/plugins/docs/tests/test_ar70_publish_copy.py` |
| R5.19 | `test_task_add_warns_without_a_release_to_ride`, `test_task_add_no_warning_with_an_open_release` in `claude/plugins/docs/tests/test_ar70_publish_copy.py` |
| R5.20 | `test_burst_is_asked_for_once_after_the_window`, `test_a_turn_end_asks_once_after_its_own_changes`, `test_second_publish_inside_the_window_is_warned_and_one_after_is_not`, `test_changes_unpublished_after_the_window_are_still_asked_for`, `test_settle_key_defaults_to_60_and_is_read_from_config` in `claude/plugins/docs/tests/test_ar72_publish_settle.py` |
| R5.21 | `test_unchanged_copy_is_not_asked_for_outside_the_hourly_failsafe`, `test_hourly_failsafe_fires_at_60_minutes` in `claude/plugins/docs/tests/test_ar72_publish_settle.py`; `test_pending_refresh_lists_an_unchanged_full_progress` in `claude/plugins/docs/tests/test_project_artifacts.py` |
| R5.22 | `test_next_morning_keeps_the_evening_before`, `test_evening_chains_to_next_day`, `test_same_day_stays_today`, `test_dated_phases_keep_their_date`, `test_far_phase_warns_and_succeeds`, `test_clear_with_others_hint`, `test_waiting_expected_with_old_phases_hint` in `claude/plugins/docs/tests/test_ar74_phase_dates.py` |
| R5.23 | `claude/plugins/docs/tests/test_ar77_where_it_stands.py` (Live part, ranges, Running release, fallback, length, fingerprint, stale-lede warning); `section_one_never_blank` in `claude/plugins/docs/tests/test_render_artifacts.py` |
| R5.24 | `dp7_default_eta_table_and_format`, `dp7_task_add_without_expected_takes_the_default_for_its_type`, `dp7_set_task_status_running_without_expected_takes_the_default` in `claude/plugins/docs/tests/test_artifacts_dp7.py` |
| R5.25 | `dp7_overdue_sweep_moves_only_rows_over_an_hour_past_due` in `claude/plugins/docs/tests/test_artifacts_dp7.py`; `stop_warns_once_on_open_rows_past_their_expected_time`, `stop_blocks_once_to_move_a_row_over_an_hour_past_due_and_leaves_needs_you_alone`, `stop_still_blocks_on_the_other_noisy_checks_with_an_overdue_row_present` in `claude/plugins/docs/tests/test_project_artifacts_hooks.py` |
| R5.26 | `validation_rules`, `cli_options_store_and_refuse`, `old_look_without_fields` in `claude/plugins/docs/tests/test_artifacts_ds256.py` |
| R5.27 | `eta_rule_lifts_dependent` in `claude/plugins/docs/tests/test_artifacts_ds256.py` |
| R5.28 | `tree_draws_pr_rows_and_arrows`, `whole_artifact_checks_clean` in `claude/plugins/docs/tests/test_artifacts_ds256.py` |
| R5.39 | `test_fetch_parses_gh_json_and_stores_ci_runs`, `test_states`, `test_failed_fetch_keeps_the_old_runs`, `test_raising_runner_keeps_the_old_runs`, `test_no_gh_skips_the_fetch`, `test_live_and_dropped_tasks_are_not_fetched` in `claude/plugins/docs/tests/test_ds295_live_ci.py` |
| R5.40 | `test_release_row_shows_name_status_link_and_time` in `claude/plugins/docs/tests/test_ds295_live_ci.py` |
| R5.41 | `test_task_row_shows_pr_link_and_runs`, `test_branch_task_without_pr_takes_runs_of_its_branch` in `claude/plugins/docs/tests/test_ds295_live_ci.py` |
| R5.50 | `test_phase_flag_accepts_install_and_numbered_form`, `test_expected_is_the_end_of_install`, `test_timeline_labels_and_legend_name_install` in `claude/plugins/docs/tests/test_dl481_install_phase.py` |
| R5.51 | `publisher_settles_then_writes_the_branch_while_the_session_is_open` in `claude/plugins/docs/tests/test_progress_branch.py` |
| R5.53 | `test_manifest_required_and_defaults`, `test_manifest_defaults_match_code` in `claude/plugins/docs/tests/test_dl500_schema_defaults.py` |
| R6.1 | `test_writing_commands_change_files_and_leave_git_alone`, `test_only_read_only_git_is_run` in `claude/plugins/docs/tests/test_project_artifacts.py`; `hooks_never_write_record`, `start_runs_no_git_write` in `claude/plugins/docs/tests/test_project_artifacts_hooks.py` |
| R6.3 | `after_finishes_in_under_two_seconds`, `stop_does_nothing_without_a_manifest` in `claude/plugins/docs/tests/test_project_artifacts_hooks.py` |
| R6.4 | `stop_fails_open_when_pending_cannot_be_read`, `stop_lets_go_after_three_unchanged_blocks_with_a_system_message` in `claude/plugins/docs/tests/test_project_artifacts_hooks.py` |
| R6.6 | `test_time_summer_and_winter`, `test_time_local_fallback_warns` in `claude/plugins/docs/tests/test_project_artifacts.py` |

R6.2 and R6.5 have no automated test. R6.5 is a manual check (ARTIFACTSPEC section 13). Page rendering is covered by `claude/plugins/docs/tests/test_render_artifacts.py`.

## 10. Decisions

The full list is the ARTIFACTSPEC decision record (D1 to D25). These are the lasting ones.

| ID | Question | Chosen | Date |
|---|---|---|---|
| [0010](../../architecture/decisions/0010-artifacts-never-commit-or-push.md) | Does the plugin commit or push? | No: it writes files; the project commits | 2026-10-12 |
| [0011](../../architecture/decisions/0011-only-full-progress-is-published.md) | Which pages are published? | Only Full Progress, once per turn | 2026-10-10 |
| [0012](../../architecture/decisions/0012-release-timeline-and-state-column.md) | How are releases shown? | A timeline and a State column; Expected is the sum of the phases | 2026-10-11 |
| ARTIFACTSPEC D1 | Where is a status stored? | Once, in the registry | 2026-10-10 |
| ARTIFACTSPEC D2 | Do branch names start with the task ID? | Yes | 2026-10-10 |
| ARTIFACTSPEC D4 | What look do pages get? | The project's own design, else a default | 2026-10-10 |
| ARTIFACTSPEC D15 | Which rows fold into Earlier? | Live rows older than 14 days; Built never | 2026-10-12 |
| ARTIFACTSPEC D24 | What happens to a finished feature artifact? | `retire` | 2026-10-30 |
| ARTIFACTSPEC D25 | How does Full Progress know where a pull request lives? | A provider table and an optional `pr_links` setting | 2026-11-26 |
| ARTIFACTSPEC D26 | What if a running release has no phases? | `set-task-status` refuses it; `--no-phases REASON` is the one way round | 2026-11-26 |

Where the record lives: ARTIFACTSPEC R4.37 gives the lookup order (D182, DS219). With no setting at all it is `docs/project`. The tests are in `claude/plugins/docs/tests/test_artifacts_ds219.py`.

The skills live in `claude/plugins/docs/skills/`; the script is `scripts/project_artifacts.py`. The five skills are `luismc-docs:feature-artifact-new`, `full-progress-artifact-new`, `project-artifact-check`, `task-add` and `task-status-update`. The artifacts hooks run beside the docs hooks in one `hooks/hooks.json`. The artifacts session hook is `scripts/hook_session_start_artifacts.py`, because the docs plugin has a `scripts/hook_session_start.py` of its own.

## 11. Not built yet

- A cloud routine that catches changes made outside a session. Today the next session start catches them (ARTIFACTSPEC D3).
- Moving other projects onto the plugin from dev-standards. Each project adopts it in its own sessions (ARTIFACTSPEC D9).

## 12. Code map

Source: claude/plugins/docs/references/artifactspec.md
Source: claude/plugins/docs/scripts/project_artifacts.py
Source: claude/plugins/docs/scripts/render_artifacts.py
Source: claude/plugins/docs/scripts/ci_live.py
Source: claude/plugins/docs/templates/project-artifact.css
Source: claude/plugins/docs/scripts/hook_post_tool_use.py
Source: claude/plugins/docs/scripts/hook_stop_artifacts.py
Source: claude/plugins/docs/scripts/hook_session_start_artifacts.py

| Path | Holds |
|---|---|
| `scripts/project_artifacts.py` | The commands |
| `scripts/progress_md.py`, `scripts/progress_branch.py` | Full Progress as Markdown, and its write to the orphan progress branch (R5.42 to R5.45) |
| `scripts/render_artifacts.py` | The renderer, including the CI runs section |
| `scripts/artifact_queue.py` | The shared queue |
| `scripts/hook_*.py`, `hooks/hooks.json` | The four hooks |
| `scripts/publish_hourly.py` | What the hourly cron prints |
| `scripts/artifact_promote.py`, `artifact_retire.py` | `promote-to-spec`, `retire` |
| `templates/`, `design/` | Page templates, structure stylesheet, default design |
| `rules/project-artifacts.md` | The rule delivered at session start |
| `skills/` | The five skills |
| `references/artifactspec.md` | ARTIFACTSPEC |

Tests: `claude/plugins/docs/tests/test_project_artifacts.py`, `claude/plugins/docs/tests/test_project_artifacts_hooks.py`, `claude/plugins/docs/tests/test_render_artifacts.py`, `claude/plugins/delivery/tests/test_artifact_prune.py`, `claude/plugins/docs/tests/test_ds295_live_ci.py`.

## Versions

Written by the release fold. Do not edit by hand.

| Version | Date | Release | What changed | Tasks |
|---|---|---|---|---|
| 0.39.0 | 2027-01-02 | RELEASE-268 | R5.56: record writes from a linked worktree go to the main record; the lock no longer covers host calls; set-task-statuses; one pointer page for the old claude.ai page. | DL587 |
| 0.38.0 | 2027-01-02 | RELEASE-266 | R5.25, ARTIFACTSPEC R8.19: a late row keeps its status and Full Progress marks it late; overdue-sweep only lists late rows; Needs you needs --reason and Full Progress shows it. | DL579 |
| 0.37.3 | 2026-12-28 | RELEASE-264 | R5.55: the progress branch writer reads the watcher heartbeat from its own file as well as from the ledger. | DL575 |
| 0.37.2 | 2026-12-17 | RELEASE-261 | R5.25: the Stop hook blocks an overdue row at 5 minutes past Expected; overdue-sweep moves it at 10 minutes.<br>The session-start catch-up remembers cleared merge events and does not queue them again. A merge suggests Built for a release task or a task riding a release that is not Live (ARTIFACTSPEC R8.5a, R8.5b). | DL565, DL568 |
| 0.37.1 | 2026-12-17 | RELEASE-257 | Errors and refusals of project_artifacts.py go to stderr only, with a non-zero exit (R6.7). | DL555 |
| 0.37.0 | 2026-12-10 | RELEASE-252 | Full Progress marks a stale CI snapshot, ends a running run's elapsed at the fetch, shows on hold for an On hold release or task, names the release on its CI table, and progress-branch refreshes CI when due (ARTIFACTSPEC R5.71 to R5.75). | DS360 |
| 0.36.0 | 2026-12-10 | RELEASE-250 | ARTIFACTSPEC R5.34b: waits_on may be project (waits on another project); it groups with other work and reads another project: first. | DL536 |
| 0.35.3 | 2026-12-10 | RELEASE-248 | One writer for the progress branch: the data version ignores the generator stamp, an older generator never overwrites a newer page, writers share a lock, and the publisher module defers to a live delivery_watch (R5.55). | DS358 |
| 0.35.2 | 2026-12-09 | RELEASE-247 | Full Progress html and md share one counter list (Needs you, Running, Built, Waiting, On hold, To do, Live in 24 h) and one Last update clock, the last record change (R5.54a).<br>mark-deleted retires the old claude.ai Full Progress page when the progress branch is on (R4.21). | DS354, DS357 |
| 0.35.1 | 2026-12-09 | RELEASE-245 | The docs plugin post-tool hook reads host command words from adapters/<service>/commands.json through an equal copy of adapter_commands.py (delivery R5.301). Behaviour is unchanged. | DL521 |
| 0.35.0 | 2026-12-09 | RELEASE-243 | Setup asks whether to publish Full Progress to a progress branch (default yes) and writes progress_branch.enabled; a missing key stays off (R5.54). | DL484 |
| 0.34.0 | 2026-12-09 | RELEASE-242 | New manifest-schema.json: required keys and defaults of the record manifest, timezone Europe/Lisbon, progress_branch defaults (R5.53). | DL500 |
| 0.33.0 | 2026-12-09 | RELEASE-240 | R5.51: the publisher module writes the progress branch while a session is open, once the record has settled, with a busy guard and an unchanged-hash skip.<br>Both Full Progress pages (md and html) group tasks by release with one shared function, so a task riding a To do release shows in both (R5.52). | DL491, DL496 |
| 0.32.0 | 2026-12-08 | RELEASE-236 | R5.50: install is a release phase after merge, for the time between merge, tag and self-update. | DL481 |
| 0.31.1 | 2026-12-08 | RELEASE-235 | R5.48, R5.49: the publisher module pushes the progress branch with no model when progress_branch.enabled is true; its log and heartbeat paths use the repo root. | DL479 |
| 0.31.0 | 2026-12-08 | T-2026-12-08-09 | R5.42 to R5.47: Full Progress as full-progress.md and full-progress.html on an orphan progress branch (progress-branch command, opt-in progress_branch.enabled); pending --refresh ignores dot-folders. | DL476 |
| 0.30.3 | 2026-12-08 | RELEASE-233 | Shorter static session text (DL475); rules keep their meaning. | DL475 |
| 0.30.2 | 2026-12-08 | RELEASE-231 | R5.21: the publisher ignores its own mark-published write when it watches the registry, so it no longer republishes in a loop. | DL470 |
| 0.30.1 | 2026-12-08 | RELEASE-230 | Skill descriptions and the SessionStart rule are shorter; no behaviour change. | DL467 |
| 0.30.0 | 2026-12-08 | RELEASE-228 | R5.21: Full Progress publisher module; daily fail-safe; the Stop hook stays quiet while the publisher is alive. | DL463 |

Older rows are in [history.md](history.md).
