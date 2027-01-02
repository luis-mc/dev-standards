# luismc-docs

## At a glance

- **What you get:** Docs laid out by reader question, feature specs, a generated offline index, change notes and checks that keep docs true to the code.
- **Install:** `/plugin marketplace add luis-mc/dev-standards`, then `/plugin install luismc-docs@dev-standards`.
- **First command:** `/luismc-docs:docs-setup`
- **Turn off:** `/plugin disable luismc-docs@dev-standards`, or remove `docs/docs.json` in a project.

## What it does

It keeps a project's docs to DOCSPEC (`references/docspec.md`): a layout by reader question, feature specs, a generated offline `docs/index.html`, change notes folded at release, and checks that keep docs true to the code.
It keeps the project record and its artifacts to ARTIFACTSPEC (`references/artifactspec.md`): one feature artifact per feature, one Full Progress artifact and a task registry.
It also writes and checks normative specs. It is generic: nothing in it belongs to one project.

## Install

```
/plugin marketplace add luis-mc/dev-standards
/plugin install luismc-docs@dev-standards
```

On Claude Code 2.1.275 or later, one step also works: `/plugin install luismc-docs --marketplace luis-mc/dev-standards`.

## Requirements

- Python 3.11 or newer, on `PATH` as `python3` or `python`. The scripts use the standard library only.
- git: the Stop hook compares the branch with its base, and `docs-setup` moves files with `git mv`.
- gh, signed in, for the project record: the session-start catch-up and the CI watch follow-up read pull requests and runs. Without gh the catch-up is skipped with one message.
- Git Bash on Windows: every hook command runs through bash.

## What it adds

- Skill `docs-setup`: lays out `docs/`, or moves an existing repository to the layout (dry run first).
- Skill `feature-spec-new`: writes or revises `docs/features/<feature>/spec.md` from the template.
- Skill `docs-index`: builds `docs/index.html`, `docs/_site/`, `features/index.md`, `decisions.md`, `docs-map.json` and `llms.txt`.
- Skill `docs-check`: checks links, `Source:` lines, front matter, generated files, the code-to-doc map, the `docs/work` guard and UX rules.
- Skill `docs-note`: writes a one-line change note, and folds notes at release.
- Skill `design-system-setup`: creates and keeps `docs/design-system/`, and promotes a draft to a read-only version after a recorded owner approval.
- Skill `feature-artifact-new`: creates the standalone HTML file of one feature.
- Skill `full-progress-artifact-new`: creates the project's one Full Progress artifact.
- Skill `task-add`: adds a task to the record before work starts.
- Skill `task-status-update`: changes a task's status.
- Skill `project-artifact-check`: checks the record and artifacts against ARTIFACTSPEC.
- Skill `spec-new`: interviews you and writes a normative spec that is not a feature spec.
- Skill `spec-check`: checks a spec's numbering and cross-references.
- Hooks: SessionStart, Stop, PostToolUse, PostToolUseFailure and UserPromptSubmit (listed below).

## What it runs and sends

The hooks act only in a project that adopted the plugin: `docs/docs.json`, `.claude/artifacts.json` or a record manifest in `docs/project/` or `docs/artifacts/`. The test is on files alone (`hook_adopt.py`). Without one of them a hook exits before any git call and writes no file. Each event starts one process: `hook_dispatch.py stop` runs both Stop handlers and `hook_dispatch.py session-start` runs both SessionStart handlers. The launcher in `hooks.json` starts Python with `exec` and no pipe.

| Event | Script | What it does |
|---|---|---|
| SessionStart | `hook_session_start_docs.py` | Adds the documentation rule to the session. When the project's `AGENTS.md` or `CLAUDE.md` already holds the docs section, it adds one short line that points there. |
| SessionStart | `hook_session_start_artifacts.py` | Adds the project-artifacts rule to the session. Copies an old record worktree into the record folder when that copy is newer. Copies only when the old worktree folder exists. Lists pull requests with `gh pr list` (read-only; the list is cached for 10 minutes in `.claude/artifacts-gh-cache.json`) and queues status changes for merged or closed task branches. |
| Stop | `hook_stop_docs.py` | Warns when mapped code changed on the branch without a doc, a change note or `Docs: none, <reason>`. It only warns. |
| Stop | `hook_stop_artifacts.py` | First applies a queued merged pull request or failed CI watch to the record with one `set-task-statuses` call and says so in one line (R8.22). Then blocks the end of a turn while status events wait or Full Progress needs publishing, when background work has no Running task, or when a plan in `docs/work/` has untasked rows. After 3 unchanged blocks it lets the turn end. |
| PostToolUse (Bash, Agent, Task) and PostToolUseFailure (Bash) | `hook_post_tool_use.py` | Queues a status event after `gh pr create`, `gh pr ready`, `gh pr merge` or a CI watch, and notes background work. It may run `gh run view` (read-only). |
| UserPromptSubmit | `hook_user_prompt_submit.py` | Stamps the turn start for the Stop hook. |

Files the hooks write:

- `.claude/artifacts-record.lock-failed`, the last record write the lock refused (R4.42); the next write removes it.
- `.claude/artifacts-queue.json`, the queue of status events.
- `.claude/artifacts-stop-state.json`, per-session state. Parallel hooks write it under `.claude/artifacts-stop-state.json.lock` and each keeps only its own changes.
- `.claude/artifacts-gh-cache.json`, the last pull request list of the session-start catch-up.
- The record folder, only when the session-start hook copies an old record worktree into it.

Network calls:

- The hooks run `gh` read-only calls to api.github.com.
- Full Progress is a private claude.ai artifact. The agent publishes it through Claude Code's Artifact tool when the Stop hook asks for it. The hooks publish nothing. Only the opt-in publisher module does (next paragraph).
- `docs_index.py fetch-mermaid` downloads Mermaid from cdn.jsdelivr.net, only when you run it. The plugin ships its own copy.
- No hook commits, pushes or runs a git or gh write. Two opt-in paths are the exceptions. Both are in `hooks/full-progress-publisher.ts`, which runs only where `docs/docs.json` exists:
  - With `progress_branch.enabled` true in the record manifest, it runs `project_artifacts.py progress-branch --push --defer-to-watcher`, which commits the progress branch and pushes it.
  - Otherwise it publishes Full Progress to claude.ai through the artifacts server.
  Nothing else in the plugin writes git or publishes. See [Full Progress publisher](#full-progress-publisher).

## Turn it off or remove it

- Turn the docs hooks off in a project: remove `docs/docs.json`.
- Turn the record hooks off for a shell: `CLAUDE_ARTIFACTS_HOOKS=off`.
- Turn the plugin off: `/plugin disable luismc-docs@dev-standards`.
- Remove: `/plugin uninstall luismc-docs@dev-standards`. The docs and record files stay in the project.

## Details

| Part | What it does |
|---|---|
| `docs-setup` | Lay out `docs/` (overview, features, design-system, architecture, guides, reference, project); move an existing repo with `git mv` and link rewriting (dry run by default); move the artifacts record to `docs/project` |
| `feature-spec-new` | Write `docs/features/<feature>/spec.md` from the template: why / what / how, requirements, visuals, for product and engineering readers |
| `docs-index` | Build `docs/index.html` (offline, search, feature index by app and topic, gaps), `docs/_site/`, `features/index.md`, `decisions.md`, `docs-map.json`, `llms.txt` |
| `docs-check` | Links, `Source:` lines, front matter, version tables, generated files (the home page too) and reference, code-to-doc map, `docs/work` guard, UX rules, freshness. Warnings: a requirement no test names (Q1), the context budget (B1 to B4), a major change note with no owner approval record (A1). The text output shows the first 5 of each code and writes the full list to `docs/_site/check-report.txt`; `--full` prints all |
| `design-system-setup` | Create `docs/design-system/` (README with the order of work, `next-version/` with rules, components, tokens, words, changes and an offline gallery); promote `next-version` to read-only `v1`, `v2` ... only with a recorded owner approval; guard-test templates per stack (DOCSPEC §15); opt-in shared component templates for React and TypeScript: `DatePicker`, `TimePicker` (h, hm, hms) and `NumberKeypad` (`design_system.py components`, R15.10), with their words in `content.md` and drawings in the gallery; starter rule UX-56 and the kit's raw-inputs guard ban native date, time and number inputs (R15.11) |
| `docs-note` | One-line change notes; the fold, on the default branch after the release merges, writes one version row per doc |
| `feature-artifact-new`, `full-progress-artifact-new`, `project-artifact-check`, `task-add`, `task-status-update` | The project record and artifacts, to ARTIFACTSPEC (`references/artifactspec.md`): a feature artifact per feature, one Full Progress artifact, a task registry, by `scripts/project_artifacts.py` |
| `spec-new`, `spec-check` | Write a normative spec with IDed requirements; check its numbering and references |
| Hooks | SessionStart hands the agent the docs rule and the artifacts rule; Stop warns when mapped code changed without docs, keeps Full Progress published and blocks on untasked plan rows (ARTIFACTSPEC R8.21); UserPromptSubmit stamps the turn start (R8.20). The docs hooks are opt-in with `docs/docs.json` and only warn. The artifacts hooks queue status events and never run a git or gh write |

Bundled: `vendor/mermaid.min.js`, Mermaid 11.4.1 from the npm package `mermaid@11.4.1` (MIT, `vendor/LICENSE-mermaid`). `docs_index.py` uses it by default (`--mermaid PATH` and `fetch-mermaid` override).

Scripts (`scripts/`, Python standard library only): `docs_setup.py`, `docs_index.py`, `docs_fold.py`, `docs_check.py`, `docs_reqs.py`, `docs_budget.py`, `spec_get.py`, `docs_work.py`, `design_system.py`, `docs_lib.py`, `hook_stop_docs.py`, `hook_session_start_docs.py`, `hook_dispatch.py`, `hook_adopt.py`, `artifact_events.py`, and for the artifacts `project_artifacts.py`, `render_artifacts.py`, `artifact_*.py`, `publish_hourly.py`, `hook_post_tool_use.py`, `hook_stop_artifacts.py`, `hook_session_start_artifacts.py`, `hook_user_prompt_submit.py`, `plan_rows_check.py`. Tests: `python3 -I -m unittest discover -s claude/plugins/docs/tests`. The artifacts, design-system guard and `spec_check` suites in `tests/` run on their own, for example `python3 -I claude/plugins/docs/tests/test_render_artifacts.py`.

Install: `claude plugin install luismc-docs@dev-standards --scope project`. First use in a repo: `python3 <plugin>/scripts/docs_setup.py migrate` (plan), then `--apply`, set `apps` and `topics` in `docs/docs.json`, `docs_index.py build`, `docs_check.py`.


Settings live in `docs/docs.json`: `apps`, `topics`, `record_dir` (default `docs/project`), `default_branch`, `stale_days` (90), `binding`, `code_roots`, `generated_reference`.

## Trust

`docs/docs.json` is code: its `generated_reference` commands run through a shell when `docs_check.py` runs (it prints each one first; `--no-reference` skips them). Trust that file only after review.

## Look up one requirement

`python3 <plugin>/scripts/spec_get.py [SPEC] <ID>` prints one requirement or one section of a spec: `spec_get.py DOCSPEC R2.5`, `spec_get.py DOCSPEC §9`, `spec_get.py DL-12`. Use it in place of reading a whole spec. When several specs define the ID and you name none, it lists them and exits 2. `--list` shows the specs it searches.

## Checks that only warn

- **Q1** names a requirement (`**R5.1** —`) that no test names. A test names it when a row of "How it is proven" lists an existing test path for the ID, or a test file that the table or the doc's `code:` globs name writes the ID.
- **B1 to B4** check the context budget. Defaults: `CLAUDE.md` or `AGENTS.md` 200 lines, `SKILL.md` 500 lines, the skill descriptions of one plugin 4,000 characters, the text `CLAUDE.md` and `AGENTS.md` load with their `@` imports 24,000 characters. Change them under `context_budget` in `docs/docs.json`.
- **A1** flags a change note with `change: major` that lacks `approved_by`, `approved_on` (`YYYY-MM-DD`) and `evidence` in its front matter (DOCSPEC R7.10). Set `"owner_approval": "error"` in `docs/docs.json` to make it an error. Only the owner's own approval may be written there.

## What the install carries

The installed folder holds `tests/` (about 2.7 MB), `templates/design-system/` (about 650 KB) and `vendor/mermaid.min.js` (about 2.5 MB). They stay in the plugin:

- `tests/` is where CI and `tools/ci_areas.py` look for the plugin's suites, and the tests read the scripts by their place beside it. A marketplace entry has no way to leave a folder out of an install, so taking it out would mean a second copy of the plugin to build and keep in sync.
- `templates/design-system/` is read at run time: `design_system.py init` and the opt-in component step copy from it, and `lifecycle_check.py` reads its starter files.
- `vendor/mermaid.min.js` is what `docs_index.py` uses to draw diagrams offline.

## Full Progress publisher

`hooks/full-progress-publisher.ts` publishes the Full Progress page with no model turn: at session start, every 10 minutes, when `docs/project/registry.json` changes, and at the end of a turn. It only runs where `docs/docs.json` exists, and it logs to `.claude/artifacts-publish/auto-publish.log`. While it is alive the Stop hook does not ask the model to publish. If it fails, the hook asks the model again. The fail-safe publish is daily (24 hours), not hourly.
