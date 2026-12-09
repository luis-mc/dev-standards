---
id: delivery
title: Delivery guard rails
apps: [luismc-delivery, luismc-project-setup]
topics: [delivery, hooks, ci]
status: live
version: 0.68.0
owner: agents
type: reference
code:
  - claude/plugins/delivery/scripts/*.py
  - claude/plugins/delivery/hooks/hooks.json
  - claude/plugins/delivery/hooks/watcher-pane.tsx
  - claude/plugins/delivery/skills/*/SKILL.md
  - claude/plugins/delivery/.claude-plugin/plugin.json
  - claude/plugins/delivery/references/*.json
  - claude/plugins/delivery/references/design-gate.md
  - claude/plugins/delivery/templates/shared/scripts/delivery/*.py
  - claude/plugins/delivery/templates/**
  - claude/plugins/delivery/templates/shared/scripts/delivery/CONTRACT.md
  - claude/plugins/delivery/tests/test_delivery_*.py
  - claude/plugins/delivery/tests/*.py
  - claude/plugins/delivery/tests/test_delivery_cloud.py
last_verified: 2026-12-09
---
# Delivery guard rails

Related: [delivery speed](../delivery-speed/spec.md), [test cost](../test-cost/spec.md), [agents](../agents/spec.md), [artifacts](../artifacts/spec.md). The normative rules (DL-nn, Q-n) live in [DELIVERYSPEC](../../../claude/plugins/delivery/references/deliveryspec.md). This page does not copy them.

## 1. In one paragraph

`luismc-delivery` keeps a release train moving without the owner watching it. A ledger records trains, agents and questions. Hooks block a turn that leaves work half done. A background watcher pushes the next train, opens its pull request and merges it at green CI. The shared delivery scripts do the gate, join, CI watch and cleanup. They live in `luismc-delivery` (`templates/`), and its installer writes them into a product; `luismc-project-setup` only calls the installer. The owner picks where CI runs, per OS (section 13).

## 2. Why

Delivery lessons used to live in memory notes that an orchestrator had to remember. Notes are forgotten. Hooks are not. Goals:

- Turn each lesson into a check: a hook, a script or a ledger field.
- Never leave a green train unmerged, a merged branch uncleaned or a deploy unsmoked.
- Never crash the machine with parallel installs and test runs.

Non-goals: the plugin does not run the product's tests. It never kills, suspends or re-prioritises a process.

## 3. How it works

```mermaid
flowchart LR
  agent[Agent branches] --> join[join.py]
  join --> train[Train branch]
  train --> watch[delivery_watch.py]
  watch --> pr[Ready PR]
  pr --> ci[ci_watch.py: CI on the head]
  ci -->|green| merge[Merge, head matched]
  merge --> clean[cleanup.py]
  clean --> smoke[Production smoke]
  hooks[Hooks] -. read and write .-> ledger[(.delivery/ledger.json)]
  watch -. writes .-> ledger
  guard[Load guard] -. refuses heavy work .-> hooks
```

1. Agents work on branches. Each branch gets a gate result.
2. `join.py` merges trusted branches into a train branch. It runs a quick check.
3. The watcher pushes the train and opens the ready PR. It watches CI on the PR head.
4. When the current head is green, the watcher merges with `--match-head-commit`. It never uses `--auto`.
5. `cleanup.py` removes merged branches and worktrees. A smoke run on production closes the train.
6. Hooks read the ledger. At turn end, the Stop hook blocks on open items (for example a green unmerged train). A project with no `.delivery/` folder gets no delivery hooks.

## 5. Functional requirements

**R5.1** — With no `.delivery/` folder, every delivery hook does nothing.

**R5.2** — The ledger `.delivery/ledger.json` is written only through `delivery_ledger.py`. The write is atomic, runs under a lock and carries `schema: 1`. Hooks never edit it by hand.

The ledger lives in the main checkout. A command or hook run from a git worktree finds it there, because a `.delivery/` folder counts only when it holds `config.json` or `ledger.json`. `delivery_ledger.py link --pr N` links a PR to its train by hand when a record was missed.

**R5.3** — The PostToolUse recorder fills the ledger from tool calls (agents, installs, publishes, questions, the owner's prompt time).

**R5.4** — The Stop hook blocks a turn end for each open finding. The same finding blocks at most `enforcement.block_ceiling` times (default 3), and at most `stop_repeat_limit` turns with no ledger change. After that, the hook prints one notice. In `warn` mode it blocks nothing.

**R5.5** — The PreToolUse hook denies the calls that DELIVERYSPEC lists (for example a local `Agent` launch without a `PC-bound:` reason, or a question dialog while work is actionable).

**R5.6** — SessionStart prints a short ledger summary and injects the question rules (Q-1 to Q-5). It says when no watcher has a fresh heartbeat.

**R5.7** — The watcher pushes the next joined train, opens its ready PR (or adopts the one open PR of a train pushed by hand), and merges only when the PR head is the commit whose required workflows (`watcher.ci_workflows`) all succeeded, and every other `pull_request` workflow with a run on that head (not those in `watcher.ignore_workflows`) succeeded too. Runs made while the PR was a draft do not count, and a draft PR is never green. A `hold` stops it.

**R5.8** — When `runner_plan` allows it, the watcher cancels CI runs that a newer push replaced, per delivery-speed R5.24. It also holds non-train CI runs while a train's CI runs.

**R5.11** — `delivery_ledger.py smoke` and `cleaned` are the only writers of `smoke`, `live_at` and `cleaned_at`. `cleaned` records nothing while a train or cargo branch or worktree is left.

**R5.12** — `delivery_config.py validate` checks `.delivery/config.json` against `references/config-schema.json`. An unknown key is a warning. A wrong type is an error. `delivery_doctor.py` self-checks config, `gh`, time zone, hook registration and ledger.

**R5.13** — Shared scripts (generated into a product): `branch_gate.py` runs the gate and writes `gate-result.json`; `gate_verify.py` trusts a result only for the same head and base; `join.py` merges trusted branches and runs the quick check; `ci_watch.py` watches the runs of one head; `cleanup.py` removes merged branches; `train_freeze.py` refuses pushes to a train in CI. When a job fails, `ci_watch.py` names it at once and keeps waiting until every job of the head has ended, then lists every failure (D105, DL-97); it never cancels a red run by default. `ci_watch.cancel_on_red: true` or `--cancel-on-red` cancels the other runs of a train head whose failure blocks every later job (never other commits or agent branches); `--no-cancel-on-red` never cancels. Exit codes are shared: 0 pass, 1 failed or untrusted, 2 usage, 3 join conflict, 4 timed out.

**R5.14** — A branch that changes UI code or e2e specs runs the e2e specs of the screens it changed before it is done (DL-86). `branch_gate.py` records them in `gate-result.json` (`e2e`), `branch_gate.py --e2e-only` does it alone for an agent on the CI-gate path, `gate_verify.py` and `agent_ci.py` refuse a UI branch without a passing record for the head (DL-87), `e2e_push_check.py` in the pre-push hook refuses a push of changed e2e specs that were not run and passed (DL-88; a spec that came with a merge of the default branch is not counted, because both scripts diff from the merge base with `origin/<default>`), and the launch check requires the brief to say so (DL-89). The `CODE DONE` line that starts the CI-gate run (DL-81) may be a plain line, a list item (`- `, `* `, `+ `, `1. `) or a ticked checkbox (`- [x] CODE DONE`); an unticked `- [ ] CODE DONE` or a mention inside a sentence does not count. A project's own configured `marker` is used as written (DL309).

The template's `playwright install` step picks by runner (DL230). On GitHub-hosted runners (`RUNNER_ENVIRONMENT=github-hosted`) it runs `playwright install --with-deps chromium`. On self-hosted runners that have no sudo, it runs `playwright install chromium` and prints that the system libraries must come from the runner image. Both `ci.yml` and `nightly-full.yml` do this.

The TS template's e2e step downloads Chromium unless `E2E_CHROMIUM_PATH` points at an existing executable (DL89). `agent_setup.sh` sets it for the session when a sandbox has a Chromium preinstalled under `/opt/pw-browsers`. A project that wants this sets the path in `playwright.config`:

```ts
use: { launchOptions: { executablePath: process.env.E2E_CHROMIUM_PATH || undefined } },
```

**R5.15** — One cloud launch has two ids: the routine id (`trig_...`) and the run session id (`cse_...`). The ledger keeps one agent entry and stores the run id in `run_ids`. Every agent command (`agent-eta`, `agent-done`) accepts either id, and DL-30 asks once per agent. A ledger that holds both as two agents is merged on read. (DL96)

**R5.16** — DL-31 accepts an assumed start that a person's action sets, when it is named: "~16:40 if you approve the plan by 15:00". A past duration ("took 3 hours") is a fact, not an ETA. The refusal message lists the accepted forms. (DL97)

**R5.17** — Each watcher row records the plugin `version` it started with. SessionStart stops a watcher with an older version (or none) by its recorded pid, never by name, and starts the newest. A watcher of the same version is left running. (DL98)

**R5.18** — A cloud `RemoteTrigger` create sets `"mcp_connections": []` and `"clear_mcp_connections": true`, or lists the connectors the brief needs. DL-93 refuses a create body with neither. (DL100)

**R5.19** — On Windows the watcher opens no console windows. SessionStart starts it on a hidden console (`CREATE_NO_WINDOW`, never `DETACHED_PROCESS`), and each `gh` and `git` call it makes passes `CREATE_NO_WINDOW`. A watcher that finds another live watcher for the same root, with a heartbeat newer than three intervals and a version not older than its own, exits. (DL109)

**R5.20** — `join.py` never discards a clean merge. A branch that conflicts (other than in lockfiles only) is aborted and skipped, and the join goes on with the next branch. At the end it names each conflicting branch and its files and says which clean merges it kept. With `--push` it pushes the clean merges; without it they stay committed on the local integration branch. Either way it exits 3. The join result adds `partial`, `conflicting` (branch to files), `pushed`, `skipped_steps` and `refused`. On a partial join the steps that judge the whole head (docs strip, gallery rebuild, light checks, ready PR text) wait for the call that joins the rest. A gate refusal still stops the join, and it keeps the clean merges made before it. (DL111)

**R5.21** — Every sibling module a shipped delivery script imports ships with it, and a test checks this. When one is missing, `ci_watch.py` and `fallback_launch.py` print one line that names the missing file, its folder and the fix (`delivery_ci_install.py update --track <track>`, then commit `scripts/delivery/`), and exit 2. After an install or update, and on a dry run, `delivery_ci_install.py` lists `missing imports:`. In a git repository it also lists the managed files git does not track, under `not in git yet (commit them):`. A missing import makes it exit 3. Untracked files never change the exit code. (DL112)

**R5.22** — Removed (DS293, owner decision D324): `cancel_joined_runs.py` had no caller; a joined branch's runs finish on their own.

**R5.23** — CI jobs keep pinned tools on the runner's own disk. `scripts/delivery/ci_tool.py fetch <url> --sha256 <hex> --name <tool>/<version>/<file>` prints the path of a verified file in the per-runner cache. The cache is `CI_TOOLS_DIR`, else `C:/ci-tools` on Windows and `~/.cache/ci-tools` elsewhere, laid out as `<tool>/<version>/<file>`. It is never `$RUNNER_TEMP` or the workspace. A cached file is used only when its SHA-256 matches the pin; a mismatch is deleted and fetched again. A fetch makes 5 attempts (waits of 10, 20, 30 and 40 s; `CI_TOOL_RETRY_DELAY` sets the base) with a 20 s timeout. It downloads to a `.partial` file, verifies it, then renames it. `ci_tool.py gitleaks [--platform P]` does the same for the gitleaks pin in `tools.json` and prints the binary's path. Exit 0 prints the path, 1 is a failure (one stderr line with the URL, the attempts and the last error), 2 is a usage error. The shipped `ci.yml` gitleaks steps use it. (DL115)

**R5.24** — DL-94: a workflow step that downloads a release asset or binary (curl, wget, Invoke-WebRequest, iwr or urllib, on a `/releases/download/` URL or a `.zip`, `.tar.gz`, `.tgz`, `.exe`, `.msi` or `.xz` file) is flagged when it does not go through `ci_tool.py`, writes into `RUNNER_TEMP`, or has no SHA-256 check. `workflow_fetch_check.py [FILES...]` reports each finding as `<file>:<line>: DL-94 <what> (<fix>)` and exits 0 when clean, 1 on findings and 2 on a usage error. The PreToolUse hook runs the same check on a Write, Edit or MultiEdit of `.github/workflows/*.yml` and blocks a finding. It fails open on its own errors. A reviewed exception ends the line with `# ci-tool: ok <reason>`. (DL116)

**R5.25** — Session start never fails silently on an old watcher. When it cannot stop one (access denied, an elevated process), it tells the session: `delivery_watch pid <pid> (plugin <version or unstamped>) could not be stopped: <reason>. Stop it yourself, from an Administrator shell on Windows: Stop-Process -Id <pid>` (on POSIX, `kill <pid>`, with sudo if needed). It still starts the installed watcher, and it repeats the warning while that row's heartbeat stays fresh. A dead pid is never warned about. Only a row's recorded pid is ever signalled, never a process name. The running watcher prunes, at its heartbeat, watcher rows whose pid is dead and whose heartbeat is older than 24 hours; session start never writes the ledger. (DL118)

**R5.26** — A project keeps its own choices across `delivery_ci_install.py update` with a tracked `scripts/delivery/ci-install.json`: `{"keep": [paths], "skip": [paths]}`, paths relative to the project root. The installer never writes that file. Update never overwrites a `keep` file: it lists it as `kept (ci-install.json) <path>`, and ends with `kept <path>: the plugin's version differs; diff it with <template path> and fold your change into the plugin or drop it`. A missing `keep` file is still written. Install and update never write a `skip` file, even when it is missing, and list it as `skipped (ci-install.json) <path>`. A path the plugin does not manage gets a warning line. Bad JSON exits 2, names the file and writes nothing. The plugin ships `ci-install.example.json`. (DL120)

**R5.27** — `ci_tool.py` needs Python 3.11+ visible to the runner's own account. A Windows runner that runs as a service (for example NETWORK SERVICE) cannot see a per-user Python, so it needs a machine-wide install. Otherwise the gitleaks step fails at once. (DL120)

**R5.28** — `artifact_prune.py` reads an optional `artifact_prune` section from `.delivery/config.json` (or `--config FILE`). `groups` lists objects with `pattern` (a full-match regex with one capture group that names the group), `keep` (default `--keep`), `protect_pr_heads` (`{head_prefix, base}`: keep artifacts built from the head of an open PR from `head_prefix*` into `base`) and `hold_workflow` (keep the whole group while that workflow's newest run per head failed, was cancelled or timed out in the last 24 hours). Artifacts of runs still queued or running, and artifacts younger than `min_age_seconds` (default 3600), stay. GitHub API calls retry 5xx, 429, rate limits, timeouts and dropped connections up to 5 times with backoff; 404 and 410 count as gone. With no section the old rule applies. (DL121)

**R5.29** — `session_guard.py` does not block `gh pr create` or `gh pr ready` aimed at another repository with `-R` or `--repo`. When origin cannot be read, the guard stays on. (DL121)

**R5.30** — `ci_scope.py` reads `no_test_reads` (globs that never trip a `full_files` valve and are not counted as code) and `package_json` (`{file, keys, scripts}`) from `ci-scope.json`. A change to that file runs the full set only when a listed key changed (default: name, type, main, module, exports, bin, engines, packageManager, workspaces, dependencies, devDependencies, peerDependencies, overrides, resolutions, pnpm) or a script matching a `scripts` glob was added, removed or changed (default `*`). Unreadable JSON runs the full set. Without `package_json` the file follows `full_files`. (DL121)

**R5.31** — `ci_watch.py` trims the local Docker disk after the watched runs finish when `ci.docker_trim` is true in `.delivery/config.json` (default off; Windows with Docker only). `ci.docker_trim_images` (default `["postgres:16"]`) names the image used for the trim. `--no-trim` skips it. A failed trim only logs a line. (DL121)

**R5.32** — `cleanup.py` writes the delivery log only when asked: `--delivery-log`, or `cleanup.delivery_log: true` in `.delivery/config.json`; `--no-delivery-log` wins. The default changed from on to off; a project that relies on the log sets the config key. For merge-commit trains, "no work of its own" is judged against the default branch as it was before the train's merge. (DL121)

**R5.33** — `artifact_prune.py` reads `artifact_prune.workflows` from `.delivery/config.json` (or `--config FILE`): a non-empty list of workflow names, default `["CI", "Package"]`. `--print-workflows` prints one name per line. `--sync-workflow [FILE]` rewrites the one-line `workflows: [...]` in FILE (default `.github/workflows/artifact-prune.yml`) and prints `synced` or `unchanged`. It first prints `workflow list from: <source>`. The source is `config` when `artifact_prune.workflows` is set, which always wins. With no such key it is `existing file`, and the file's own list stays. It is `default` (`["CI", "Package"]`) only when the file is new (written from the shipped template) or has no list. (DL242) `--check-workflow [FILE]` exits 1 when FILE differs. An empty list, a non-string name, a name with a quote, newline or backslash, or a file with no one-line list exits 2. GitHub reads the list before any step runs, so it cannot come from a file at run time; run `--sync-workflow` after `delivery_ci_install.py update`, which restores the template line. The workflow's last step only warns when the list differs; it never fails. (DL122)

**R5.34** — DL-53 accepts a worktree path in Git Bash form (`/c/Work/x`) or WSL form (`/mnt/c/Work/x`) when the work root is `C:/Work`. The hook maps both to `c:/x`, turns backslashes into slashes, lowercases and drops a trailing slash before it compares. A real outside path (`/c/Other`, `/d/Work`, `/mnt/c/Workshop`) is still refused. (DL133)

**R5.35** — The PreToolUse hook warns, and never blocks, on a `RemoteTrigger` `create` or `update` whose `run_once_at` is under 2 hours ahead while a question is open. A question is open when the ledger holds an `owner_questions` entry with no `answered_at`. The warning is a `systemMessage`. (DL136)

**R5.36** — `delivery_ledger.py agent-check <agent or task>` sets `last_checked` on an open agent and adds an `agent.checked` event. It also records the agent's liveness (`liveness_at`, `liveness_source`): the newer of the branch's last commit time (`git ls-remote`, then `gh api repos/{owner}/{repo}/commits/<branch>`, then a fetch and `git log`) and the run's `last_event_at` (`--last-event-at`, which lags); `last_event_at` alone is used when the branch does not exist yet or the lookups fail. `agent-check --note TEXT` stores the text on the agent row. `agent-done` or `agent-check` on a closed agent prints `agent <id> is already closed` and exits 0, and the stale-agent flag never fires for a closed row. (DL392) The stop hook's "was not checked for N min" rule counts from the newest of `last_checked` and `liveness_at`. (DL303) The `record` op `agents_done(pr, branches, tasks)` closes (done, ready) the open agents whose task is in the train's cargo or whose branch is in the list. After a clean `cleanup.py --pr N` run, the close-agents step calls it with the train's branches. `delivery_ledger.py show` lists open agents whose task row in `docs/project/*.html` (a `<tr data-task=...>` with a `status-live`, `status-dropped` or `status-built` chip) is finished. An unreadable record adds nothing and never raises. (DL127)

**R5.36b** — The pre-push hook blocks a push from a worktree with no `node_modules` only when the push changes a file the JS checks cover (`.js .jsx .mjs .cjs .ts .tsx .mts .cts`, `package.json`, `pnpm-lock.yaml`, `pnpm-workspace.yaml`, `tsconfig*.json`). Otherwise it prints one note and skips the node checks. An unknown range counts as a JS change. (DL392)

**R5.36c** — Implements DL-114 (DL424). Usage: `cancel_old_run.py --pr N [--repo OWNER/NAME] [--dry-run]`. Tests: `claude/plugins/delivery/tests/test_dl424_findings.py`.

**R5.36d** — Implements DL-115 (DL425). The config suffixes are `.md .mdx .txt .rst .json .yaml .yml .toml .ini .cfg`. `fast_guards.py` gives the skip reason `no code changed (docs/config-only push)`. Tests: `claude/plugins/delivery/tests/test_dl424_findings.py`.

**R5.36e** — Implements the worktree reading of DL-88 (DL426) in `e2e_push_check.py`, which finds the other worktrees with `git worktree list`. Tests: `claude/plugins/delivery/tests/test_dl424_findings.py`.

**R5.36f** — Every diff in the pre-push hook that decides what to run uses `--diff-filter=d`: a deleted file is not an input. A branch that deletes a Go package, or a JS file, is not blocked for it. (DL400)

**R5.36a** — `agent-eta` takes `--owns TEXT` or `--brief FILE` (the `owns:` line of the brief's delivery block). It stores the text on the agent row, compares it with the `owns` of every agent that is running or done but not joined, and prints a WARNING to stderr naming each other agent and the overlapping paths. Overlap is the same path, or one path a prefix of the other after parenthetical notes are removed and `<...>` placeholders and globs are cut to their fixed prefix. It never blocks. (DL303)

**R5.37** — `ci_watch.py` finds the ledger in the main checkout when run from a worktree: `git rev-parse --git-common-dir` names a `.git` whose parent holds `.delivery/`. Otherwise it uses the repo root as before. (DL132)

**R5.38** — `ci_watch.py` records a CI result against a train in this order: train, PR, branch, head sha. The branch is the local or remote branch at the commit, never `main` or `master`. With no match and a branch, it creates the train in state `ci` (as `delivery_ledger.py plan --branch`). With no branch, it records `ci.unmatched` and prints `delivery_ledger.py plan --branch <branch>` to stderr. `plan --branch` returns the open train of that branch instead of a second one. (DL138) When no train links the commit afterwards, it prints one line to stderr: `ci_watch: no train in the ledger links <sha>; the result was not recorded; link it with delivery_ledger.py link --pr N --sha <sha> --branch <branch>, then run ci_watch again`. It never links on its own. When the merge hook (DL-06) refuses `gh pr merge N` and no ledger train carries that PR, its message says the PR is not linked and prints the fix: `delivery_ledger.py link --pr N --sha <head sha> --branch <head branch>`, then `ci_watch.py <head sha>`. A linked PR without a green CI record keeps the short message. (DL265)

**R5.39** — When the runs of the named workflow are complete, `ci_watch.py` makes one unfiltered `gh run list --commit <sha>` and adds the runs of every other workflow. A run that is queued or in progress keeps the watch waiting, and is never reported as failed; a job that is not completed is never printed as `FAILED job`. A failed run makes it exit 1 only after every run of the commit has completed, and all failures are reported together. (DL226) `--only-workflow` keeps the old watch. If the unfiltered read fails, it prints one warning and the named runs decide. (DL139)

**R5.40** — `join.py` merges a branch B that holds an older head of another branch A of the same call like any other branch. A clean merge goes through with one info line naming A. A real conflict refuses B: it prints `join: B was cut from an older head of A and both changed: <files>. Merge B alone, or rebase B on the current A.`, reports B as conflicting with those files (or the reason when none is left), and exits 3. Siblings cut from one older head of a third branch are not stacked on each other. If B carries A's whole head, it merges normally. (DL128, DL272)

**R5.41** — `join.py --into X` fails with exit 2 when X is not on the remote but a local X exists (DL225: a wholly new X is created instead): `integration branch 'X' not found on remote 'origin'; run again with --create, or create it: git push origin origin/<default>:refs/heads/X`. With `--create` it pushes `origin/<default>` as X, prints `join: created X on origin from origin/<default>` and goes on. (DL129)

**R5.42** — When the light check fails and a log in the join log folder holds "unhandled API call" (any case), `join.py` prints, and writes to `quick_check.join_interaction` in `join-result.json`, a `join-interaction failure` note. The note says that each branch passed alone and that a call one branch added is not mocked by another branch's test. (DL135)

**R5.43** — After the light check and before the runner check and the push, `join.py` runs `pre_pr_docs`: `design_system.py visuals --apply` (only when `docs/design-system/next-version` exists), `docs_index.py build` (docs changes are committed as `Rebuild generated docs`) and `docs_check.py --strict`. It lists specs with T2 findings under `specs with T2 findings, verify before push:`. A missing script prints `luismc-docs X not found; ... not run`. The result goes to `pre_pr_docs` in `join-result.json`. This step never changes the exit code. (DL140)

**R5.44** — When the local integration branch is ahead of `origin/X`, `join.py` builds on it and prints `join: local X is ahead of origin/X; building on the local branch`. When the local branch holds commits that origin does not, and origin is not built on them, it exits 2 with `... joining would lose them. Push or rebase local X first.` A conflict under `docs/work/` takes the branch's side and says so. (DL145)

**R5.46** — The join's "Strip temporary agent docs" step removes only the `docs/work/` paths the joined branches added or changed compared with `origin/<default>`. After `docs_work.py strip --apply`, `join.py` restores `docs/work` from that base (`git checkout <base> -- docs/work`) and makes one commit. A file the base has keeps the base's content; a path the branches added is deleted. When the base has no `docs/work/`, the whole folder is stripped as before. Report summaries are collected before the strip. (DL197)

**R5.45** — After its steps, `branch_gate.py` restores `docs/work` only (`git restore --staged --worktree`, then `git clean -fd`), so the next push or gate run sees a clean tree. The gate sets `PYTHONIOENCODING=utf-8`, `PYTHONUTF8=1`, `FORCE_COLOR=0` and `NO_COLOR=1`, and reconfigures stdout and stderr to UTF-8 with `errors=replace`. After the run it rewrites each step log as UTF-8 (UTF-8 bytes, else cp1252 with replace), removes ANSI sequences and turns CRLF into LF. (DL131, DL134)

**R5.46a** — When a branch changes `.cs` or `.csproj` files, `branch_gate.py` builds each owning project with `dotnet build` if dotnet exists and the project is not Windows-only. A failing build adds the failed step `csharp-build`. Otherwise `gate-result.json` gets `"warnings": ["C# changed, not compiled on <os> (release CI compiles it)..."]` and the summary prints `warning : ...`. The `warnings` key is written only when it is not empty. With `--only` or `--skip`, the build is skipped. (DL141)

**R5.47** — `test_dl147_workflow_needs.py` reads every `.yml` under `adapters/github-actions/*/workflows/`. A job with `needs` must have an `if:` that starts with `!cancelled()` and checks each needed job's result (`needs.<name>.result`). A job that depends on a `decide` or `plan` job accepts a skipped one: it tests `!= 'failure'`. An aggregate job that judges results itself tests `!= 'cancelled'`. (DL147)

**R5.48** — The rust track's CI helper `scripts/delivery/rust_ci.py` (standard library only) holds the Rust steps, so CI, the pre-push hook and the agent gate run the same commands.
- `toolchain` installs the exact channel and targets of `rust-toolchain.toml` with the pinned `rustup-init`. A channel that is not exact (such as `stable`) fails.
- `env [--format json|sh|cmd]` sets the linker env. For a Windows MSVC target it uses the pinned LLVM `lld-link`, `clang-cl` and `llvm-lib`. On a Linux or macOS host it uses a system `cc`, `gcc` or `clang` first, then the pinned Zig through a `zig cc` wrapper, else it fails with `linker cc not found. Fix: install a C compiler (sudo apt-get install -y build-essential pkg-config), or pin Zig ...`. (DS206, D146)
- `deny` keeps the advisory database in `<tool cache>/advisory-db` and writes `deny.generated.toml` with `db-path`; the committed `deny.toml` is never edited. It runs `cargo deny fetch`, then `check --disable-fetch`. If the fetch fails, a cached copy up to 7 days old gives a warning (stderr and `$GITHUB_STEP_SUMMARY`) and the run goes on. An older copy, or none, fails. The rust branch gate (`gate.json`) runs `rust_ci.py deny` after `lint`, only when the change touches a `Cargo.toml` (root or member), `Cargo.lock` or `deny.toml`; otherwise it is skipped with the reason `no change under when_changed (...)`. A step key `when_changed` (a list of path patterns, matched like `widen_on`) makes any step conditional this way; other tracks do not use it. (DL304)
- `run [--] CMD...` runs with the linker env. Only when gate.json `toolchain-isolated` is true (default false, D146) does it remove the folders that hold `cc`, `gcc`, `clang` or `ld` from `PATH`. Folders that hold `cargo` or `rustc` stay. (DS200, D140, D141, D142, D143)

**R5.49** — The rust `smoke.json` has `smoke.binaries`, a list of names. `rust_ci.py smoke` builds each in debug and runs `<bin> --version`. The rust `gate.json` has `toolchain-isolated` (default false, D146), the steps `deny` (when `Cargo.lock` or `deny.toml` changed) and `xwin` (only when a cross target is declared), and runs its cargo steps through `rust_ci.py run --`. `widen_on` keeps `Cargo.lock`. (DS200)

**R5.50** — The rust `ci.yml` and `package.yml` install the toolchain with `rust_ci.py toolchain` and write the linker env from `rust_ci.py env`. `Swatinem/rust-cache` runs only on GitHub-hosted runners. The pinned cargo-deny runs as `rust_ci.py deny`. The sqlx-cli install no longer ends in `|| true`. On `pull_request` the rust workflow runs only for its paths (`crates/**`, `**/Cargo.toml`, `Cargo.lock`, `rust-toolchain.toml`, `rustfmt.toml`, `deny.toml`, `**/*.rs`, `scripts/delivery/rust_ci.py`, `tools.json` and the workflow itself), so Rust under `apps/` runs it. On push it keeps `paths-ignore` for docs, Markdown and JS-only paths; `apps/**` is not ignored. The ts workflow's `paths-ignore` adds the Rust-only paths, so a Rust-only change skips the JS suite and a mixed change runs both. A push to the default branch that changes only JS under `apps/` still runs the rust workflow; pull requests are exact. Branch protection must not require rust jobs on JS-only pull requests. (DS206, D148) `cancel-in-progress` equals the one in the ts workflow. `package.yml` builds a Windows exe with cargo-xwin as the artifact `packaged-program-windows`, beside `packaged-program`, and downloads nothing from other runs. (DS201, D144) **Crate scoping** (DL295): each rust job starts with a `scope` step that runs `rust_scope.py --event E --head-ref R [--diff-base REF] [--config FILE] [--github-output]` and writes `run`, `full`, `crates` and `why`. `run=false` only for a pull request whose diff touches no Rust path (the workspace members, `Cargo.toml`, `Cargo.lock`, `rust-toolchain*`, `rustfmt.toml`, `deny.toml`, `.cargo/**`, `vendor/**`, `rust_ci.py`, `tools.json`, the workflow). A push, a release pull request (head matches `release_pr.head_re` in `ci-scope.json`, default `^release/.+`) or an unreadable diff is `full=true`, as is any workspace-wide input, a changed file in a crate folder that is not a member, or no crate placed. Otherwise `crates` lists the touched members and every member that depends on them, transitively; the graph is read from the members' `Cargo.toml` (root `[workspace] members`, globs allowed). The diff is `git diff --name-only <diff-base> HEAD`, default base `HEAD^1`. The workflow sets `RUST_CRATES` from `crates` (empty on a full run); `rust_ci.py fmt|check|clippy|test` then use `-p a -p b` in place of the whole workspace. `cargo-deny` runs only on a full run, and every rust step is skipped when `run=false`. **Target cache** (DL295): unless `CARGO_TARGET_DIR` is set or `DELIVERY_NO_TARGET_CACHE=1`, `rust_ci.py` sets `CARGO_TARGET_DIR` to `<tool cache>/cargo-target/<RUNNER_NAME or local>/<channel>-<first 16 hex of the sha256 of Cargo.lock, or nolock>` and exports it with `rust_ci.py env`. The runner's keys are pruned oldest first while their total size is over `RUST_TARGET_CAP_GB` (default 40); the current key, the newest other key and any key a cargo process holds a lock on are kept, and on Windows no key is deleted. A cache error prints one line and falls back to `target/`; it never fails a job.

**R5.51** — `delivery_doctor.py` has a `rust` check. It shows nothing unless gate.json `track` is `rust` or `scripts/delivery/rust_ci.py` exists. Failures: `rust.toolchain` (file missing, or channel not `X.Y.Z`), `rust.linker` (no `cc` or `zig` on PATH or in the tool cache; message `linker cc not found. Fix: ...`), `rust.windows` (`clang-cl` or `lld-link` missing while a `targets` entry names `windows`), `rust.pins` (`rustup-init`, `llvm`, `zig` or `cargo-deny` has no 64-hex sha256 in `scripts/delivery/tools.json`; a missing file, bad JSON or missing keys are findings, never a crash). Warnings: `rust.advisory` (no `advisory-db*` folder in the tool cache, or older than 7 days) and `rust.disk` (under 10 GB free). Warnings never fail the check. The doctor changes nothing and prints the fix command. (DS202, D142)

**R5.52** — A repeat CI run starts with the jobs that have not passed yet (DL181, next to R5.30, DL-80). When `scripts/delivery/ci-areas.json` has `"rerun_first": true`, the ts `ci.yml` plan job runs `ci_rerun_first.py` on a pull-request push. The script finds the previous head's newest completed run of the same workflow and lists the jobs that failed, were cancelled, timed out, or were skipped or absent while selected (matrix shards count as their job). The `integration` and `e2e-shard` jobs that passed there are held back as a planned skip, the others run, and the last step of `e2e` dispatches a second run (`workflow_dispatch` input `only`) for the held jobs once the first set passed. `verify` is never held. The held jobs read as skipped until the second run ends, so a merge waits for it (DL183): the plan job sets the commit status `rerun-first/held` to `pending` as soon as it decides to hold (with `statuses: write`; if the status cannot be set, nothing is held). A last step of `e2e` closes it: in the second run `success` when the held jobs passed, `failure` when one failed, `error` when cancelled; in the first run `failure` ("first set failed; held jobs not run") when the first set failed. `ci_watch.py` keeps waiting ("waiting for held jobs (run 2)") while the status is pending and the dispatched run has not completed, and includes that run in its result; it reads the status only when `rerun_first` is true. A project that does not opt in never gets the status. A project that uses `rerun_first` should make `rerun-first/held` a required status check (branch protection) so GitHub itself blocks the merge; the setup and doctor by-hand item for it is a follow-up. A second run cancelled before its `e2e` job starts leaves the status pending, which keeps the merge blocked. A first run, a key that is off or missing, a fork, an all-green previous head, or any error gives `rerun=false`: the run is exactly as before.

**R5.53** — Removed (DS335, owner decision D367): the Linux runner pool is gone, so this rule for CI templates on a pool runner no longer applies.

**R5.54** — Rust template paths and targets (DL192). In every toolchain step of the rust `ci.yml` (three) and `package.yml` (one), `export PATH="$HOME/.cargo/bin:$PATH"` comes before the first `ci_tool.py` or `cargo` call, because `$GITHUB_PATH` only applies to later steps; the `$GITHUB_PATH` line stays. `ci.yml` runs the codegen drift check (`--bin codegen`) and the contract tests (`--test contract`) only when `cargo metadata` lists the target, and a step says so in the log when it skips. `package.yml` copies the binaries named in `smoke.json` `smoke.binaries` (the Windows `.exe` copy too), not a fixed `app`; an empty list copies nothing and says so.

**R5.55** — Join peer fixes (DL225). (a) `join.py --into X` with X neither local nor on the remote creates X from `origin/<default>` and pushes it, with or without `--create`; a branch that is only local still needs `--create`. (b) A branch argument `<remote>/X`, for any remote that `git remote` lists, means X. (c) `--into` may be left out: the integration branch is then `<first task id>-integration`, and the join prints that name. (d) On a `Cargo.lock` conflict the join takes the integration side, runs `cargo fetch` (then `cargo update -w` if needed), stages the lock, and verifies with `cargo fetch --locked`. Without cargo it stops and names `Cargo.lock`. The session PR guard's refusal names the convention: `<task>-integration`, made by `join.py --into <task>-integration --create`.

**R5.56** — `ci_watch.py` spares the shared GitHub quota (DL235, rule DL-95). It polls every 60 s by default; `--interval` from 1 to 30 is raised to 30 (a value under 1 s polls at once and skips the quota read, for tests). While every watched run is still queued, the wait grows by half each poll up to `--max-interval` (default 120 s) and returns to the interval once a run starts. Before each poll cycle it reads `gh api rate_limit` (a free call). When `core.remaining` is below `--min-remaining` (default 200), it prints one line with the reset clock time and sleeps until the reset; the wait does not count against `--timeout`, and a low quota never makes the watch exit with an error. One list call is made per commit per cycle. One process watches many: pass several commit SHAs and/or `--run RUN_ID` (watches that run's commit); each commit is reported as it completes, and the exit code is the highest of the per-commit codes. The pre-tool hook (DL-95) blocks `gh run watch` without `--interval N` of 60 or more. The watch resolves the repository once at start (`--repo OWNER/NAME`, else `gh repo view --json nameWithOwner`) and passes `--repo` to every later `gh` call, so it survives its working directory going away; when the repository cannot be resolved it exits 2 at once (DL247). When `gh` fails five times in a row, on any of its three poll paths, it prints `giving up, gh failed` and exits 5, never 0; the other codes stay: 0 success, 1 a failed run, 2 usage, 4 timed out.

**R5.57** — Join siblings and partial joins (DL241). (a) A branch is stacked on an older A only when it holds an older head of A that is not the tip of a remote branch outside the call, and the files A's old work touched and A rewrote later are not empty. Siblings cut from one shared contract branch are never stacked. The stacked stop lists those files (`join: files in both: ...`) and never an empty list. (b) The join prints `skipped <branch>: <reason>` for each skipped branch (conflict with files, stacked with files, no trusted gate result, missing on the remote, not reached). (c) When any branch is skipped it ends with `joined N of M branches; skipped: <names>`. A conflict or stacked skip still exits 3, a gate refusal keeps its code, and a branch missing on the remote exits 5. `--allow-partial` makes the conflict, stacked and missing skips exit 0; the summary still prints. R5.40 reports the files of a stacked branch.

**R5.58** — Join conflicts and held runs (DL249). (a) The conflict line `join: B conflicts with X in:` always lists the conflicting files, the same list the `skipped` line uses; a list that is truly unknown prints `(files unknown)`. (b) A conflict only in files `docs_index.py build` generates (`docs/index.html`, `docs/llms.txt`, `docs/features/index.md`, `docs/architecture/decisions.md`, `docs/docs-map.json`, `docs/_site/**`, `docs/reference/**`) takes the integration version, runs the docs index build, commits and goes on, and prints `join: B conflicts only in generated docs (...); took X's version and rebuilt them with docs index build`. A conflict that also touches another file stays a normal conflict. (c) The watcher records a run it holds (R5.8) with `state: held`, prints `delivery_watch: HELD run <id> on <branch> ... not a failure`, and prints a line when it re-runs it. No code in this plugin writes `CI_RUNS_ON` as anything but JSON.

**R5.59** — Held runs in the agent brief (DL258). The brief template says a cancelled or `held` branch run while a release PR's CI runs is not a failure. The agent checks `gh run view <id> --json conclusion` and the run list for a re-run, waits about 10 minutes and dispatches once more if none appeared, and after two held or cancelled runs writes READY when every local test passed and says in the report that CI was held. A docs check W1 on docs/work is expected on a branch and is never a reason for NOT READY. `test_brief_template.py` pins the phrases.

**R5.60** — Rust-only release scope (DL294, next to R5.30, DL-80). `ci-scope.json` may carry a `rust_release` block: `why`, `rust_only` and `node_inputs` (the same glob forms as the other keys). On a release pull request whose code files all match `rust_only` and none matches `node_inputs`, `ci_scope.py` returns the fourth scope `rust-release` instead of `full`. The Node suites do not run for it; the project's CI plan runs only the tests that call Rust builds. The order is: no diff, `full_files`, CI-only (`ci-smoke`), then release PR (`rust-release` when Rust-only, else `full`), else `affected`. A non-release PR never gets it, a docs-only release stays `full`, and no block means `full` as before.

**R5.61** — **Target link** (DL329, after R5.60). When the target cache is used, `rust_ci.py` makes `<repo>/target` point at the cache folder of the job, so a test in any language that runs `<repo>/target/{debug,release}/<bin>` finds the binary. On Linux and macOS the link is a symlink; on Windows it is a directory junction (`_winapi.CreateJunction`, else `cmd /c mklink /J`), which needs no symlink privilege. A missing `target` gets the link. A link or junction is replaced and points at the current key. A real folder is never touched: `rust_ci` prints `rust_ci: <repo>/target is a real folder; bins live in <cache>` and still uses the cache. A link failure is a warning and never fails a job. `rust_ci.py env` also exports `DELIVERY_RUST_TARGET=<cache path>` beside `CARGO_TARGET_DIR`, so a tool can read the path without the link. `DELIVERY_NO_TARGET_CACHE=1` and a preset `CARGO_TARGET_DIR` make no link. The link is added to `.git/info/exclude` as `/target` (a `target/` line in `.gitignore` does not match a link), so `git status`, fast guards and cleanup do not see it.

**R5.62** — **Default branch head** (DL336, after R5.61). `ci_watch.py <sha>` records a train only for a feature branch. `head_of` reads full ref names, drops every `*/HEAD` ref (so `origin/HEAD` is no longer read as a branch called `origin`) and drops the default branch (`default_branch` in `.delivery/config.json`, else `git symbolic-ref refs/remotes/origin/HEAD`, else `main` and `master`). A commit only on the default branch, such as the merge commit of the post-merge smoke watch, gives `(None, None)`: the ledger makes no train and the stop hook does not ask for a merge (DL-03).

**R5.63** — Runner variables (DL394). Every `runs-on` in the workflow templates picks, in order, the variable of the runner service for its OS (`CRSP_RUNS_ON_LINUX`, `CRSP_RUNS_ON_WINDOWS`, `CRSP_RUNS_ON_MACOS`; a Windows job that declares a size reads `CRSP_RUNS_ON_WINDOWS_<SIZE>` first), then the old variable (`CI_RUNS_ON`, `CI_RUNS_ON_WINDOWS`), then the GitHub-hosted default, as `fromJSON(vars.NEW || vars.OLD || '"ubuntu-latest"')`. An unset variable falls through. When both are set the new one wins; the way back is to delete `CRSP_RUNS_ON_*` or set it to the old labels. `delivery_ci_setup.py` writes `CRSP_RUNS_ON_LINUX` for a new setup. The doctor reports which variable each OS resolves to and warns when the old and the new variable differ. Tests: `claude/plugins/delivery/tests/test_dl394_runs_on_vars.py`.

**R5.64** — Per-job runner variable (DL399). The runner service also writes one variable per job, `CRSP_<JOB>`: the workflow job key uppercased, every non-alphanumeric character turned into `_` (job `linux-suites` reads `CRSP_LINUX_SUITES`). A matrix job keeps its job key. Every `runs-on` in the workflow templates reads it first, then the R5.63 chain unchanged. The doctor's runner report lists the per-job overrides it finds set. The way back is to delete `CRSP_<JOB>` and `CRSP_RUNS_ON_*`. Tests: `claude/plugins/delivery/tests/test_dl394_runs_on_vars.py`.

**R5.66** — Declared stack (DL406, owner decision D316). `.delivery/config.json` may carry an optional `stack` block with a closed field list: `e2e`, `unit`, `build` (tool names), `package_manager`, `e2e_spec_globs`, `test_globs`. `scripts/delivery/stack.py` finds the tools of a repository from its files (`detect_tools`), reads the block (`declared`) and says for each tool whether it is known (the plugin's checks handle it: playwright, vitest, jest, pytest, go, cargo, dotnet, pnpm), declared, or unchecked (`resolve`); the declaration wins over detection, and with no block the track preset (ts, go, rust, dotnet) stands as the declaration, so a default project sees no change. `delivery_doctor.py` check `stack.tools` prints `ok` for each known tool and `ok` for each declared tool (a declared tool that is not known reads `declared; delivery runs its commands but cannot judge them`), and FAILS for a detected tool that is neither known nor declared: `<tool> found (<evidence>) but delivery cannot check it: declare it under stack in .delivery/config.json, or remove it`. It blocks at once, whatever `enforcement.mode` says. An unknown field under `stack` also fails.

**R5.67** — Cypress and Selenium guardrails (DL409, owner decision D316). `test_guardrails.py` judges both, and `stack.py` KNOWN lists them, so `stack.tools` no longer fails on them. Cypress: a path with `cypress` or a `*.cy.*` file is e2e. G1: `cypress.config.*` must set `defaultCommandTimeout` (Cypress has no per-test timeout); each of `defaultCommandTimeout`, `pageLoadTimeout`, `requestTimeout`, `responseTimeout`, `execTimeout`, `taskTimeout` that is set must be a plain number within the e2e limit; a `*.cy.*` override over the limit breaks. G3: `retries` of 1 or more (or `runMode` of 1 or more), `cypress-plugin-retries` and `Cypress.currentRetry` break. G4: `cy.wait(<number>)` is a sleep; `cy.wait('@alias')` is not. Selenium: G1 breaks on `WebDriverWait`, `implicitly_wait`, `set_page_load_timeout` and `set_script_timeout` (seconds) or `driver.wait` and `setTimeouts` (ms) over the e2e limit; G4 catches `time.sleep` and `driver.sleep`. Selenium under pytest keeps the pytest G1 once.

**R5.68** — Cypress rerun (DL410, owner decision D316). `rerun_tests.py` accepts the runner `cypress`. It reads the failed spec files from the job log: the rows of the `Run Finished` table marked with a cross, or, when there is no table, each `Running:  <spec>` header followed by `N failing` (ANSI colour codes and table borders are stripped). It also reads a JUnit XML report: the `file` attribute of each `testsuite` that holds a failed case. The rerun is per spec file, not per test: the arguments are one `--spec <file1>,<file2>` (comma-joined), with the spec files of changed code added. Default test globs: `**/*.cy.*`, `cypress/e2e/**/*.*`. A log with no failing spec is unreadable, so the whole job runs.

**R5.69** — Watcher death and post-merge steps (DP6, D1). (a) A watcher counts as dead when no `delivery_watch` row has a heartbeat newer than `watcher_min` minutes (default 20). SessionStart then stops any stale row's pid (never by name) and starts the installed watcher; it asks the owner to start one only when the start fails. (b) After the watcher merges a PR it runs the project's `cleanup_command`, then its `smoke_command` (`{pr}` is the PR number; an unset command is skipped) and records `post_merge.ok` per command. If one fails it records `post_merge.failed`, skips the second command and pushes no next train: the agent stops. The merge step is one function, `maybe_merge`; the post-merge step is `after_merge`.

**R5.70** — Warn-mode report (DP8, owner decision D3). With `enforcement.mode` `warn`, the Stop and PreToolUse hooks log each finding they would have blocked to `.delivery/blocks.log` as `time<TAB>stop:warn|pre-tool:warn<TAB>rule<TAB>message<TAB>session`, whatever `log_every_block` says. The report counts a rule once per session (DP17, owner decision D7); a line without a session counts each time. `delivery_report.py [--root DIR] [--since ISO] [--json] [--write]` counts those lines per rule and prints `would have blocked N times` for the project and for each rule. In block mode it says there is no report. `--write` also writes `.delivery/warn-report.json` (schema 1: `mode`, `total`, `rules`, `first`, `last`). Full Progress, on its publish copy, reads that file and adds one section, `Warn mode`, with one summary line (`render_artifacts.warn_report_line`); a project not in warn mode, or with no file, gets no section. The command never edits the ledger or the log. Tests: `claude/plugins/delivery/tests/test_delivery_report.py`. The Stop hook's warn-mode message to the person folds three or more findings of one rule to the first one, a count and the ids (DS280); the block reason for the model keeps every finding in full. Test: `claude/plugins/delivery/tests/test_delivery_hooks.py`, `stop_user_message_folds_a_long_run_of_one_rule`.

**R5.71** — Merge mode (DP16, owner decision D5; DS303). `watcher.merge_mode` is `auto` (the default: merge on green) or `manual` (the owner merges). In `auto` the watcher merges a PR whose CI is green for its current head, as before. In `manual` the watcher never merges (`watcher_flags` forces `merge_on_green` off). In both modes the PreToolUse hook refuses a session's `gh pr merge` under DL-03: the watcher is the only merger (R5.99). Any other value reads as `auto`. `/delivery-ci-setup` asks the question, with no default, and `delivery_ci_setup.py apply` refuses without `merge_mode` and writes it. Tests: `claude/plugins/delivery/tests/test_dp16_merge_mode.py`.

**R5.72** — Dead config keys (DP3, owner decision D8). The config schema and the shipped `.delivery/config.json` no longer list `long_pole_globs` or `update_state_files`; nothing read them. A project that still has them gets the `unknown key (ignored)` warning, never an error, and the keys go on the next write of the file. `measure_globs` (read by the watcher), the ledger `jobs` list (read by the ETA table) and `held_runs` (read by the watcher) stay. Tests: `claude/plugins/delivery/tests/test_config.py`.

**R5.73** — One-command onboarding (DP10, owner decision D10). `/delivery-onboard` (engine `delivery_onboard.py --merge-mode auto|manual [--root DIR]`) turns the rules on in a project with no `.delivery/config.json`. It writes the config from the plugin template with `enforcement.mode` `warn` and the chosen `watcher.merge_mode`, drops the template's `_` comment keys, and writes `.delivery/ledger.json` when missing. There is no default merge mode: without `--merge-mode` it exits 2 and writes nothing. An existing config is never touched (exit 1). It never commits or pushes. Tests: `claude/plugins/delivery/tests/test_dp10_onboard.py`.

**R5.74** — Implements DL-116 (DS261). Tests: `claude/plugins/delivery/tests/test_ds261_ci_areas.py`.

**R5.75** — Implements DL-117 (DS262). Tests: `claude/plugins/delivery/tests/test_ds262_image_reuse.py`.

**R5.76** — Implements DL-118 (DS263). `lifecycle_release_check.py` accepts a lane result of `source: "record"` only when the record is on the default branch and its key equals the key computed for this pull request. Tests: `claude/plugins/delivery/tests/test_ds263_pass_record_results.py`.

**R5.77** — Implements DL-119 (DS259) in `delivery_watch.py`. The compare is `gh api repos/.../compare/BASE...HEAD` (`behind_by`). With `update`, a failed update records `merge.update_failed` and does not merge. Proof: `claude/plugins/delivery/tests/test_ds259_merge_result.py`.

**R5.78** — Implements DL-120 (DS260) in `delivery_watch.py`. The classes are `startup_failure`, `runner_lost` (no steps, or the log says the runner lost contact or got a shutdown signal), `before_project_step` (the first failed step is set-up, container start or checkout) and `log:<text>`. The default `watcher.infra_retry_patterns` are `Hash Sum mismatch`, `Could not resolve host`, `TLS handshake timeout`, `502 Bad Gateway`, and `The operation was canceled` only when the log also names a docker pull or apt. A failed re-run command records `ci.retry_failed` and goes red. Proof: `claude/plugins/delivery/tests/test_ds260_infra_retry.py`.

**R5.79** — Implements DL-121 (DS264). The file format is `{"tests": [{"test", "task", "review", "reason"}]}`; `test`, `task` and `review` (YYYY-MM-DD) are required. `quarantine_check.py names` prints the names for the project's steps. The session line reads `Quarantined tests (N): ...`. Proof: `claude/plugins/delivery/tests/test_ds264_quarantine_smoke.py`.

**R5.80** — Implements DL-122 (DS264). Here the e2e step has scope `ui-changed`, its specs are named by `e2e_map` or the dependency graph, and its skip reason reads `smoke gate: touched specs not derived, CI is the one full run`. Proof: `claude/plugins/delivery/tests/test_ds264_quarantine_smoke.py`.

**R5.81** — Implements DL-123 and DL-124 (DS267) in `hook_post_tool.py` and `hook_stop.py`. Tests: `claude/plugins/delivery/tests/test_ds267_record_local_agents.py`.

**R5.82** — Implements DL-125 (DS269). `affected_targets.py` has the commands `affected`, `lane --lane L`, `unmapped` and `scaffold`; `scaffold` adds `inputs` and `no_target` to an existing `lifecycle.json`. The lane template runs `lane` first. The doctor check is `affected-targets`. Tests: `claude/plugins/delivery/tests/test_ds269_affected_targets.py`.

**R5.83** — Implements DL-126 and DL-127 (DS270) in `hook_pre_tool.py`. The DS270 task listed what is enforced and what is advice (D4, DL-38, DL-39, DL-40, DL-41). Tests: `claude/plugins/delivery/tests/test_ds270_bundling.py`.

**R5.84** — Implements DL-128 for `change_notes.py` (DS274). The record is `<record_dir>/registry.json` (default `docs/project`, ARTIFACTSPEC R4.37). The task is the one in the note's file name (`<task-id>-<slug>.md`). Tests: `claude/plugins/delivery/tests/test_ds274_release_fold.py`.

**R5.85** — Implements DL-129 (DS275) in `hooklib.py` and `hook_stop.py`. Tests: `claude/plugins/delivery/tests/test_ds275_release_names.py`.

**R5.86** — Implements DL-130 (DS276) in `hook_stop.py`. Tests: `claude/plugins/delivery/tests/test_ds276_merged_not_idle.py`.

**R5.87** — Implements DL-131 (DS277) in `delivery_ledger.py link`. Tests: `claude/plugins/delivery/tests/test_ds277_link_sets_pr.py`.

**R5.88** — Carry-forward plan (DS287, owner decisions of 27 Nov: carried jobs may merge; on at once; main's post-merge full run and the nightly full run are the safety net). `carry_plan.py` runs in a workflow's plan job on a `pull_request` event. For each job of that workflow it finds the job's proof head: the newest earlier head of this pull request where the job's newest completed run ended `success` (a job skipped by a carry is not a proof; the search goes further back). The job runs when it has no proof head, or when a commit after the proof head touches one of its areas (the `areas`, `always_jobs` and valves of `scripts/delivery/ci-areas.json`, read by `area_select.py`). Every other job is carried: it is skipped, and the plan names the run that proved it. A force-push or rebase keeps a proof head: a commit whose `git patch-id --stable` matches a commit of the proof head's range (merge base to proof head) counts as proven, and only the paths of the other commits count. A merge commit counts with the paths it brings (diff to its first parent). When the proof head cannot be fetched, or any step fails, the job runs. Outputs to `$GITHUB_OUTPUT`: `run=<jobs>`, `run_<job>=true|false` for each job, `carried=<json {job: {"sha", "run_url"}}>`, `reason=<one line>`; `--json` prints the same.

**R5.89** — Implements the first-run rule of DL-80 (DS287). DL-97 and DL-98 are unchanged. Later heads follow R5.88. `ci_scope.py` and `changed_areas.py` keep their `full` and `release_full` answers for the first run; the plan job passes `--carry` to them on later heads.

**R5.90** — Narrower run-everything valves (DS287). In `ci-areas.json`: a change to a workflow file runs every job of that workflow only (other workflows treat it as no change; a change under `.github/actions/**` runs every workflow); `script_jobs: true` makes a change to a script under `scripts/ci/**` or `scripts/delivery/**` run the jobs whose steps name that script plus the `ci_tests` area; `lock_jobs: {"<lockfile glob>": ["<job>", ...]}` makes a lockfile or toolchain change (`pnpm-lock.yaml`, `go.mod`, `go.sum`, `Cargo.lock`, ...) run only the listed jobs. A path that matches no rule still runs everything.

**R5.91** — The required check treats a carried job as passed (DS287). `carry_verify.py --needs '<toJSON(needs)>' --carried '<plan carried json>'` passes when every needed job is `success`, or is `skipped` and named in `carried`. It fails on any other result, and on a skipped job that is not carried. It writes a table to `$GITHUB_STEP_SUMMARY`: each job, run or carried, and for a carried job the link to the run that proved it. One composite action, `.github/actions/carry-plan/action.yml` (shipped in the shared templates), runs `carry_plan.py` for any workflow, so every workflow of a repository (CI, package, installer, smoke) skips and carries the same way.

**R5.92** — Inside a failed test job, failed tests first, then affected packages, on every trigger (DS287, extends R5.68 and DL375). The templates pass the previous head's job conclusion to `rerun_tests.py` on `pull_request` pushes as well as on `workflow_dispatch`. After a red run the job runs the failed tests first; when they pass it runs the tests of the packages affected by the change: Go by `go list -deps` (every package whose dependencies include a changed package), vitest by `vitest related <changed files>`. A runner with no affected-package rule runs the tests of the changed files, as today. Wiring: in the ts, go and rust `ci.yml`, each test job has, on `pull_request` only, the `rerun-narrow` action. It finds the previous head's job conclusion and test report (`test-report-<job>` artifact), runs `rerun_tests.py`, then runs the narrow step (`rerun_step.py exec`: step 1, then each `then` invocation; the job fails if either fails) or the job's normal command for `whole`, `current` or any lookup error (a warning).

**R5.94** — Every tracked file belongs to an area (DS287). A CI step, `changed_areas.py unmapped --check`, fails the pull request when a file in `git ls-files` matches no area, no `docs` glob and no explicit run-everything entry, and names each such file, so a new file must be mapped before it merges; a path that falls to run-everything only by default never stays silent. The doctor reports the same count. `area_select.py --unmapped --check` does the same for `scripts/delivery/ci-areas.json`. The plan job of each template runs the matching check on `pull_request`.

**R5.93** — Proof of the carry-forward plan (DS287). `carry_replay.py --repo OWNER/REPO --prs N,N,...` replays each pull request's heads through `carry_plan.py` from the recorded runs and prints, per head, the jobs that ran, the jobs the plan would run, and the job-minutes saved; it reads only the GitHub API and the repository's git history, and changes nothing. Tests: `claude/plugins/delivery/tests/test_ds287_carry_forward.py` (planner on git fixture repositories, patch-id on rebase, valves, verify, replay on recorded fixtures).

**R5.95** — A push of a merge commit to the default branch carries what the pull request proved (DS287, owner decision 27 Nov; replaces main's post-merge full run, the nightly full run stays). The carry-plan action runs `carry_plan.py --push` on a push to the default branch. It finds the merged pull request of the commit and searches each job's proof head among that pull request's heads. The changed paths are the tree diff from the proof head to the merge commit: the same tree carries every job; a differing tree runs only the jobs those paths reach. A job named in the action's `always` input (release, publish, smoke) always runs; a job with no proof on the pull request (one that runs only on main) runs. A push that no merged pull request made, or any error, runs every job.

**R5.96** — Cloud bootstrap script (DS296). `scripts/delivery/cloud_setup.sh` runs only when `CLAUDE_CODE_REMOTE=true` (or with `--force`) and is idempotent. It fetches the pinned dev-standards checkout into `.dev-standards-tools` (shallow, quiet) from the `repository:` and `ref:` of `.github/workflows/dev-standards.yml`, installs gitleaks at the version and SHA-256 in `scripts/delivery/tools.json` into `~/.local/bin` (a mismatch installs nothing and exits 2), pip installs the project's `requirements-dev.txt`, `requirements-ci.txt`, `requirements-test.txt` or `requirements.txt` (first found), and prints `DEV_STANDARDS_SCRIPTS=<path>`. Source: `claude/plugins/delivery/templates/shared/scripts/delivery/cloud_setup.sh`. Tests: `claude/plugins/delivery/tests/test_ds296_cloud_setup.py`.

**R5.97** — Cloud SessionStart hook (DS296). In a cloud session of a project with `.delivery/` and `scripts/delivery/cloud_setup.sh`, `hook_cloud_setup.py` runs the script (150 s limit) and adds one `additionalContext` line with the scripts path. A failure or a timeout prints a warning and never blocks the session. Locally it does nothing. Source: `claude/plugins/delivery/scripts/hook_cloud_setup.py`, `claude/plugins/delivery/hooks/hooks.json`. Tests: `claude/plugins/delivery/tests/test_ds296_cloud_setup.py`.

**R5.98** — One scripts path (DS296). `scripts/ds_scripts.py` prints where the luismc-docs scripts are: `$DEV_STANDARDS_SCRIPTS`, else the docs plugin beside the delivery plugin, else the newest plugin cache, else `.dev-standards-tools/claude/plugins/docs/scripts`. The agent brief template tells cloud agents to run docs scripts from `$DEV_STANDARDS_SCRIPTS`, never hand-write change notes, and open pull requests only with `gh pr create` from Bash (D322: no MCP PR tools; agents never merge). Source: `claude/plugins/delivery/scripts/ds_scripts.py`, `claude/plugins/delivery/references/agent-brief-template.md`. Tests: `claude/plugins/delivery/tests/test_ds296_cloud_setup.py`.

**R5.99** — The watcher is the only merger (DS303, DL-03). `hook_pre_tool.py` denies `gh pr merge` in every session, in both merge modes: `--auto` under DL-05, every other merge under DL-03, with a message that names the mode. With `checks_off: ["DL-03"]` the DL-06 head check runs instead. In `manual` mode Q-4 does not count a green PR as an action to take before a question, and the Stop hook does not block on it: it says one warning line, "DL-03 green, waiting for the owner to merge", once per session for the same PRs. In `auto` mode the Stop line and the Q-4 denial say the watcher merges it and name `delivery_watch.py`, never `gh pr merge`. Tests: `claude/plugins/delivery/tests/test_dp16_merge_mode.py`.

**R5.100** — Rule keys match DELIVERYSPEC (DS303). The Running-but-idle line is keyed `DL-124` (it was `DL-123`, so `checks_off: ["DL-124"]` did nothing). The cloud-first deny is keyed `DL-39` (the old key `D4` still switches it off). The postponed-routine warning is keyed `DL-35`. The delivery Stop hook no longer checks past-due Expected times: DL-63 is merged into ARTIFACTSPEC R8.19, which the docs plugin's end-of-turn hook enforces. `claude/plugins/delivery/tests/test_rule_ids.py` fails when a delivery script cites a DL or Q ID that DELIVERYSPEC lacks, when a hook key is a retired row, when the Today column and the hook keys differ, or when the counts line is stale (`--fix` rewrites it). `claude/plugins/delivery/tests/test_rule_tags.py` accepts three-digit IDs and reads the Q-n rows of the section 1 table. Tests: `claude/plugins/delivery/tests/test_rule_ids.py`, `claude/plugins/delivery/tests/test_rule_tags.py`, `claude/plugins/delivery/tests/test_dl171_hook_rules.py`.

**R5.101** — Zero-token wake (DS353). `delivery_wake.py` runs in the session's background (run_in_background), checks every `wake.every_s` seconds (default 300) with git and gh only, and exits with one line per change, so the session wakes once per change and creates no cron or loop for check-ins. It reports, for every active agent (an open ledger row, or a task Running in the project record):
- **Verdict.** A READY or NOT READY in a `docs/work/<TASK>` report on a pushed branch, read from the first 8 lines or the last line ("in progress" and similar forms are not verdicts). If no report has a verdict, the report the branch later removed is read. If that has none either, the head commit's subject is read.
- **FINISHED.** The head commit deletes the agent's own `docs/work/<TASK>` files. Agents do this as their last step.
- **QUIET.** A push, then nothing for `wake.quiet_min` minutes (default 20), with no verdict for that head.
- **NO PUSH.** A launched agent whose task has no branch on origin twice that long after its start.
- **Local agents.** A local row's log: a final verdict line, or a quiet log.
- **CI.** Every run on the head of a ready pull request, or of a draft pull request of an active task, finished green or red (a cancelled run is held for a re-run, so it waits).
- **Ledger events.** New events whose kind is in `wake.kinds`.

When the reports have no verdict, the body of the pull request whose head is that commit gives one: agents often write READY there after their last report commit, then remove the report. A task branch speaks only for its own task, because it inherits other tasks' reports from its base. A `-integration` branch is a release join, not an agent, so its CI speaks for it. QUIET counts from the tick that saw the push, never from the commit date, which a join or rebase keeps old. A shared branch, such as a notes branch, speaks for the tasks whose report files its push changed. Each line is told once (`.delivery/state/wake.json`). The first run records past work silently. When no `delivery_watch` is alive for the root, the wake runs one watcher pass per tick (`--no-takeover` turns this off). Tests: `tests/test_wake.py`, against real temporary git repositories.

## 6. Non-functional requirements

**R6.1** — Every hook fails open on its own error. It prints a warning and exits 0, except a deliberate deny (exit 2).

**R6.2** — `CLAUDE_DELIVERY_HOOKS=off` disables all hooks. `checks_off` switches one rule off per project.

**R6.3** — Scripts use only the Python standard library and run on Linux, macOS and Windows.

**R6.4** — `.delivery/` is git-ignored except `.delivery/config.json`, which is committed: CI, other clones and agents read the same limits, and a change to it shows in a pull request. The ledger keeps events only as long as the project keeps the folder.

## 7. Design

```mermaid
flowchart TB
  subgraph plugin[claude/plugins/delivery]
    hooks[hook_pre_tool, hook_post_tool, hook_stop, hook_session_start]
    lib[hooklib.py]
    led[delivery_ledger.py]
    w[delivery_watch.py]
    cfg[delivery_config.py, delivery_doctor.py]
  end
  subgraph shared[delivery templates/shared/scripts/delivery]
    gate[branch_gate, gate_verify, fast_guards]
    j[join, train_freeze]
    c[ci_watch, ci_scope]
    cl[cleanup, delivery_log]
  end
  hooks --> lib --> led
  w --> led
  w --> c
  j --> gate
  cl --> led
```

Hook events (`hooks/hooks.json`): PreToolUse (Bash, PowerShell, Agent, Workflow, RemoteTrigger, AskUserQuestion, Write), PostToolUse and PostToolUseFailure, UserPromptSubmit, Stop, SessionStart. Each hook runs `python3` and falls back to `python`.

Ledger fields: `trains`, `agents`, `jobs`, `installs`, `publishes`, `runners`, `watchers`, `owner_questions`, `events` (`references/ledger-schema.json`). A train moves through `planned`, `joining`, `joined`, `pushed`, `ci`, `green`, `merged`, `live`, `cleaned` (or `red`, `abandoned`). Only the watcher sets `green_at`.

`CONTRACT.md` lists the shared scripts, their paths in a product and their command lines. It sits next to the scripts. Change the contract first, then the code.

## 8. Failure modes

| Dependency | Fails | Why |
|---|---|---|
| `gh` or the network (hooks) | open | A hook must not stop work for an outage. It warns. |
| Machine measurement | open | The guard protects. It does not gate on a guess. |
| Ledger lock held too long | open, warns | A stale lock must not freeze a session. |
| `gh` in `ci_watch.py` | closed after repeated errors | A watch must not report green it did not see. |
| Gate result missing or stale | closed | An untrusted result is never a pass (exit 1). |
| `train_freeze.py` offline | open, warns | See [delivery speed](../delivery-speed/spec.md), D4. |
| Runner hook with no Python or a refusing PowerShell policy | job fails | The doctor reports it first; see the plugin README. |

## 9. How it is proven

| Requirement | Test |
|---|---|
| R5.1, R5.4, R5.5 | `claude/plugins/delivery/tests/test_stop.py`, `claude/plugins/delivery/tests/test_pre_tool.py`, `claude/plugins/delivery/tests/test_delivery_hooks.py` |
| R5.69 | `claude/plugins/delivery/tests/test_delivery_watch_post_merge.py`, `claude/plugins/delivery/tests/test_delivery_hooks.py` |
| R5.2, R5.11 | `claude/plugins/delivery/tests/test_ledger.py` |
| R5.3 | `claude/plugins/delivery/tests/test_recording.py`, `claude/plugins/delivery/tests/test_post_tool.py` |
| R5.5 (questions) | `claude/plugins/delivery/tests/test_questions.py` |
| R5.6, R5.14 | `claude/plugins/delivery/tests/test_brief_template.py`, `claude/plugins/delivery/tests/test_pre_tool.py`, `claude/plugins/delivery/tests/test_rule_tags.py` |
| R5.7, R5.8 | `claude/plugins/delivery/tests/test_watch.py` |
| R5.121 to R5.126 | `claude/plugins/delivery/tests/test_dl477_writer.py` |
| R5.61 | `claude/plugins/delivery/tests/test_dl329_rust_target_link.py` |
| R5.62 | `claude/plugins/delivery/tests/test_dl336_ci_watch_default_head.py` |
| R5.70 | `claude/plugins/delivery/tests/test_delivery_report.py` |
| R5.71, R5.99 | `claude/plugins/delivery/tests/test_dp16_merge_mode.py` |
| R5.100 | `claude/plugins/delivery/tests/test_rule_ids.py`, `claude/plugins/delivery/tests/test_rule_tags.py`, `claude/plugins/delivery/tests/test_dl171_hook_rules.py` |
| R5.72 | `claude/plugins/delivery/tests/test_config.py` |
| R5.73 | `claude/plugins/delivery/tests/test_dp10_onboard.py` |
| R5.81 | `claude/plugins/delivery/tests/test_ds267_record_local_agents.py` |
| R5.82 | `claude/plugins/delivery/tests/test_ds269_affected_targets.py` |
| R5.83 | `claude/plugins/delivery/tests/test_ds270_bundling.py` |
| R5.84 | `claude/plugins/delivery/tests/test_ds274_release_fold.py` |
| R5.85 | `claude/plugins/delivery/tests/test_ds275_release_names.py` |
| R5.86 | `claude/plugins/delivery/tests/test_ds276_merged_not_idle.py` |
| R5.87 | `claude/plugins/delivery/tests/test_ds277_link_sets_pr.py` |
| R5.12 | `claude/plugins/delivery/tests/test_config.py`, `claude/plugins/delivery/tests/test_doctor.py` |
| R13.36 | `claude/plugins/delivery/tests/test_delivery_records.py` (TreeKeyTests) |
| R13.1 to R13.9 | `claude/plugins/delivery/tests/test_ci_options.py`, `claude/plugins/delivery/tests/test_delivery_cloud.py` |
| R5.13, R5.14 | `claude/plugins/delivery/tests/test_delivery_gate.py`, `claude/plugins/delivery/tests/test_delivery_ci.py`, `claude/plugins/delivery/tests/test_delivery_cleanup.py`, `claude/plugins/delivery/tests/test_session_guard.py` |
| R5.180, R5.181, R5.182 | `claude/plugins/delivery/tests/test_dl494_test_cost_lint.py` |
| R5.200, R5.201, R5.202, R5.203, R5.204 | `claude/plugins/delivery/tests/test_dl498_test_cost_gate.py` |

Run: `python3 -I -m unittest discover -s claude/plugins/delivery/tests -t claude/plugins/delivery/tests` and `python3 -I claude/plugins/delivery/tests/test_delivery_hooks.py`. The shared script tests are in `claude/plugins/delivery/tests/`.

## 10. Decisions

| ID | Question | Chosen | Date |
|---|---|---|---|
| D1 | How are rules enforced? | Hooks inside sessions, scripts for time-critical steps (MADR 0030) | 2026-10-14 |
| D2 | When does the watcher merge? | At green on the current head, never `--auto` | 2026-10-14 |
| D3 | Do findings block or warn? | Block, with a ceiling | 2026-10-14 |
| D4 | Local or cloud agents? | Cloud first | 2026-10-14 |
| D5 | Machine limits? | Removed: the plugin no longer owns machine limits (DELIVERYSPEC, "Removed rules") | 2026-10-14 |
| D6 | Who merges a green PR? | The watcher only. A session never runs `gh pr merge`, in either merge mode (DS303, DL-03) | 2026-11-27 |

Decisions in MADR form: [0030](../../architecture/decisions/0030-delivery-hooks-and-watcher.md). The full owner decisions are in DELIVERYSPEC section 5.

## 11. Not built yet

Some DL rules are advice only today. DELIVERYSPEC section 1 marks the ones that no mechanical check covers yet (for example DL-16, DL-17). A hook for them would go in `hook_stop.py` and `hook_pre_tool.py`.

## 12. Code map

Source: claude/plugins/delivery/scripts/
Source: claude/plugins/delivery/templates/shared/scripts/delivery/
Source: claude/plugins/delivery/templates/

The plugin holds hooks, ledger, watcher, doctor, the CI option command and the installer. The templates folder holds the shared scripts (gate, join, CI watch, cleanup, the cloud shard runner and status poster), `CONTRACT.md`, the workflow files and each track's `gate.json` and `smoke.json`.

## 13. CI options

CI can run in four ways. The owner picks one **per OS** (linux, windows, macos). The choice is stored in `.delivery/config.json` under `ci.options`. Every project uses the same CI contract; the option decides only where a shard runs and how its result comes back. The docs and the setup say "Option 1 to 4". The config keeps names.

| Option | Name in config | Runs on | Result comes back as |
|---|---|---|---|
| 1 | `self-hosted` | GitHub Actions on the owner's own runners, on **any** machines (a PC, a spare box, a server, a VM) | commit status |
| 2 | `github-hosted` | GitHub Actions on GitHub's runners | commit status |
| 3 | `cloud` | Claude cloud sessions: no Actions, no webhooks | commit status |
| 4 | `self-hosted` plus a `ci.fallback` block | Option 1 first. After X minutes of waiting for a runner, the fallback (Option 2 or 3) runs the shard | commit status |

Option 4 is not a fourth name. It is Option 1 with a `ci.fallback` block for that OS (R13.30).

```mermaid
flowchart LR
  table[Shard table] --> o1[Option 1: own runner job]
  table --> o2[Option 2: GitHub-hosted job]
  table --> o3[Option 3: cloud session per shard]
  table --> o4[Option 4: Option 1, then a fallback]
  o1 --> st[(commit statuses)]
  o2 --> st
  o3 --> res[result JSON on a result branch] --> st
  o4 --> st
  st --> w[delivery_watch, ci_watch]
```

**R13.1** — There is no default option. Setup asks the owner once for each OS the product tests on and records the answer. `/delivery-ci-setup` is the guided way (see the [set up CI guide](../../guides/set-up-ci.md)); `delivery_ci.py set --os <os> --option <name>` is the bare command and `unset` clears it. The same command changes the choice later. An OS with no answer is "not chosen". Changing the choice changes the config only; the command says what the new choice still needs.

**R13.2** — All options use one **shard table**, `scripts/delivery/ci-shards.json` (path set by `ci.shard_table`). Each shard has an `id`, an `os` and `commands`. It may also have a `context`, the check name it reports under; the `id` is the fallback. The table may name test commands under `tests`; a command `@name` expands to one. The product owns the table. The format is in `CONTRACT.md`. A guard fails when a test file is in no shard or in two shards, and a shard's sizing (workers, memory, timeout) comes from the table.

**R13.3** — The CI and delivery templates live only in `luismc-delivery` (`templates/`). `delivery_ci_install.py install` writes the ones that are missing; `update` overwrites the plugin-owned scripts that the project has not changed, 3-way merges the ones it has (see R13.92), and keeps the files the project edits (`gate.json`, `smoke.json`, the area and timing maps, `ci.yml`, `package.yml`, `ci-shards.json`). Neither command commits, pushes or chooses an option. `tech-stack-setup` calls the installer at the end of its setup and copies none of these files itself. The installer also writes `.gitleaks.toml` (the file the CI secret-scan step reads with `--config`) when the project has none (DL186). `templates/shared/.gitleaks.toml` is the only copy; `tech-stack-setup` carries none. The project owns the file after that: `install` keeps a different one and `update` never overwrites it. Its two rules, `project-named-secret` and `project-database-url`, stay on one line and match an assignment with a value (`KEY=value`, `key: "literal"`), not a type annotation (`name: Type`, `&str`), a struct field or an empty value (`KEY=`, or only a comment after it). Its allowlist also skips shapes that are not secrets (DL211): a name ending in `public_key`; a value that is `NULL`, `None` or `nil`; a SQL placeholder (`$1`, `?`, `:name`); a call wrapping an identifier (`Some(x)`); and an env var read (`os.environ[...]`, `std::env::var(...)`). Two more shapes are skipped (DL237). Each must hold for the whole line: no quote except one opening or closing SQL quote, and no `=` that is not followed by a placeholder. (1) A SQL placeholder (`$1` to `$99`, `?`, `:name`) bound to a name that ends in `_key`, `_token`, `_secret` or `_pass`, with more SQL after it (`AND`, `OR`, `LIMIT`, `RETURNING`, `ORDER`, `GROUP`, `OFFSET`, `)`, `,` or a closing quote). (2) A nested call whose first argument is an identifier path, such as `Some(Arc::new(signer))` or `Box::new(load(path))`. These stay caught: a quoted string anywhere on the line, a string literal argument (`Some("...")`), a bare token after `=`, and a second assignment on the same line. A quoted literal assigned to a name that ends in `_key` still matches. Every `ci.yml` template has a `workflow_dispatch` trigger (DL210), so `agent_ci.py` and `gh workflow run ci.yml` can start it on a branch; and its secret-scan step runs `gitleaks git` with `--log-opts="HEAD"`, so it scans the history of the commit under test, not every remote branch that `fetch-depth: 0` fetches (DL211). This repository's root `.gitleaks.toml` carries the same rules.

**R13.4** — Option 1 runs on the owner's own runners, on any machines. Each machine has one runner entry (a name, an OS and labels). A second or third machine is added the same way as the first. Option 1 keeps the config keys `runners` and `local_runners`, the runner repair loop and the runner load gate. The setup prints the add-a-runner commands for the OS of each machine, and says to add a runner on another machine when a job waits longer than X minutes, because one runner per label is the first bottleneck. Option 2 needs workflow files in `.github/workflows/` and, for larger runners, a paid plan.

**R13.5** — Option 3 uses only cloud sessions. A launcher session starts one shard session per missing shard through the routines API (`RemoteTrigger` create, run, then disable). A scheduled cloud routine watches the heads of the branches in `ci.cloud.branches` with plain git (`cloud_status.py pending`). It starts no GitHub Actions run and needs no webhook. Cloud sessions run Linux only. A shard with `os: windows` needs Option 1 or 2 for Windows.

**R13.6** — A cloud shard runs its commands in order from the repository root, stops at the first failure and writes a result JSON (`schema`, `shard`, `context`, `os`, `sha`, `state`, `started`, `finished`, `commands`, `summary`). `state` is `success`, `failure` or `error`. `error` (wrong OS, HEAD not the requested sha, bad table, a speed probe above 3) is never a pass. With `--push` the result is published as the only file of a new branch `<results_prefix>/<sha>/<shard id>` (default prefix `ci-result`); each (sha, shard) has its own branch, so shards never conflict.

**R13.7** — **Required checks are always commit statuses**, for every option (owner answer 2). The status is `POST /repos/{owner}/{repo}/statuses/{sha}` with the shard's `context`, the result's `state` and a description of at most 140 characters. The contexts are the names the required checks use. The repository ruleset must accept **"Any source"** for them, because the status is not posted by the Actions app; this is the one setting the plugin cannot change, so the setup prints it as a by-hand step. A job name of the workflow is never a required name. Option 3 and the cloud fallback use a statuses-only token the owner creates. It is read from the environment variable named by `ci.cloud.status_token_env` and is never written to a file or printed. A status is posted only for the `sha` in the result; a result for another sha is refused. A newer status on a context replaces the older one.

**R13.8** — The watcher reads results the same way for all options. A train is green when, for the PR head, the newest status of every required context is `success`. A missing result is not green; a failed or errored one is red. `ci_watch.py SHA --context NAME` waits for statuses with the exit codes of the workflow watch (0 pass, 1 failed, 4 timed out).

**R13.9** — `delivery_doctor.py` has a `ci` check. It fails when the shard table has a shard for an OS that was not chosen, or a `windows` shard with no option that can run Windows. For Option 1 it needs a `runners` entry for the OS and warns when no online runner carries a job's labels; for Option 2 a workflow file; for Option 3 `ci.cloud.repo`, `status_token_env` and `branches`, a shard table, and one context per cloud shard; for Option 4 all of Option 1 and the fallback's own parts. A missing token variable is a note, not a failure, because the token lives in the cloud environment. With nothing chosen and no shard table the check passes with a note.

**R13.10** — A shard may list `inputs` (paths) in the shard table, and the table may list `root_files`. From these `pass_records.py` computes an **inputs key**: a hash of the shard id, OS, commands and the git blob ids of the files at HEAD. With `cloud_shard.py run --records` a shard whose key has a `success` pass record is skipped; its result is `success` with `skipped: true` and the record it relied on. A shard with no key (no `inputs`, a path that matches nothing, uncommitted changes under its paths) always runs. A `failure` record never skips, and `--all` ignores records.

**R13.11** — Pass records live on one orphan branch (`ci-pass-records`), one file per branch, shard and key, so shards never conflict. A ready pull request to the base branch reads only the base branch's records, never its own branch's; other runs read their own and the base's. `pass_records.py cleanup` and `cleanup.py` remove the records of branches that no longer exist, and keep the newest 20 records of each branch and shard.

**R13.12** — `/delivery-ci-setup` (skill of `luismc-delivery`) is the guided setup for Options 1 to 3. It has **no default at any question**: the engine `delivery_ci_setup.py apply` refuses and lists each missing answer. A cap (monthly minutes, sessions a day) is offered and may be skipped, but only by an explicit "none". It reads the project, asks the option per OS, asks the option's own questions, writes `.delivery/config.json` (`ci.options`, `ci.guided`, `runners`, `ci.limits`, `ci.serial`, `ci.wait_min`, `ci.hosted`, `ci.cloud`), runs `delivery_ci_install.py install` and `delivery_doctor.py`, and prints a numbered by-hand list. Option 1 asks for each machine (name, OS, labels, memory and CPU ceilings) and the minutes X after which the owner adds a runner on another machine; the example for X is 10. Option 2 asks the runner size per OS and larger runners; Option 3 asks the repository, branches, shard timeout and the name of the token variable (Linux only).

**R13.13** — The by-hand list is one function, `by_hand_items`. The printer and the doctor both read it, so each printed step has one doctor check. Option 1: the runner is online with its labels, `CRSP_RUNS_ON_LINUX` (or the old `CI_RUNS_ON`) and `CI_SERIAL` are set, the load gate is set up on the machine. Option 2: the larger runner exists, `CRSP_RUNS_ON_LINUX` (or the old `CI_RUNS_ON`) is set, a GitHub spending limit is set. Option 3: the statuses-only token variable, the ruleset accepts "Any source" for the cloud checks, the sessions can reach the repository. When the project used the setup (`ci.guided`), the `ci` check fails for a step that is open. A step the doctor cannot read (billing, a remote machine, the cloud environment) fails until the owner runs `delivery_ci_setup.py confirm ITEM`. Running the command again changes the choice and prints what the new choice still needs.

**R13.14** — Option 1 is the user's own self-hosted runners **on any machines they run**, not one machine. Every text that names these runners says so. The `ci` doctor check names the runners it found for each OS, and the by-hand steps to add one more on another machine for that OS (`delivery_ci.py add-runner --os <os>` prints the same steps). The rule behind it: a job that waits more than X minutes for a runner means add a runner with the same label on another machine. The config keeps the names `self-hosted`, `github-hosted` and `cloud`, and has an empty `ci.fallback` block for Option 4. The docs and the setup say Option 1 to 4.

**R13.20** — Windows. Only a test that needs a real Windows machine runs on Windows. `windows-real.json` lists those files (with a `marker`, a `cap` and `max_minutes`), and `windows_real.py check` fails when a listed file is gone or has lost its marker, when the table is over its cap, and when an `os: windows` shard is anything but `"set": "windows-real"` running only `@windows-real`. The Linux MSI recipe (`windows-msi-linux.sh`, `windows-msi-check.yml`) is optional and a CI check only: the shipped MSI is built on Windows, because Wine cannot write LZX (the recipe uses `mszip`). It is reopened once a Windows install smoke passes on the Linux-built file at each release. Installers are held until the publish succeeds: `package-windows.yml` cleans up only when no job failed or was cancelled, `artifact_prune.py --hold NAME --hold-workflow FILE` keeps every artifact of NAME while the newest run of that workflow has not succeeded, and `publish_token.py` retries a 5xx token answer after 1, 2 and 4 seconds. A `smoke.json` with `"installer": true` must name a `rollback_check`, the command that proves an update leaves a verified copy of the running version.

### 13.x Option 4 core: a fallback after a wait

Own runners run a shard first. If the shard waits too long for a runner, a fallback may run it. The code is `scripts/delivery/ci_fallback.py` (standard library, plain git, no service).

```mermaid
flowchart TD
  wait[Shard waits for a runner] -->|X minutes, caps allow| gate[fallback_gate counts the caps]
  gate --> fb[Fallback boots]
  main[Runner frees] --> c{claim ci-claim/sha/shard/attempt}
  fb --> c
  c -->|won| run[Run the shard]
  c -->|lost| end[End, post nothing]
  run --> post[post_checked: one status]
  run -.->|no result after shard_timeout_min| reap[Reaper posts error, opens attempt N+1]
```

**R13.30** — Config block `ci.fallback`: `options` (the fallback per OS, `cloud` or `github-hosted`), `after_min` (X, no default; absent means the fallback is off), `after_min_if_offline` (absent means the same as X), `only_for` (`all`: every run may use it), and the optional caps `max_shards_per_day` and `max_minutes_per_month` (hosted only). A fallback without caps is allowed; the setup says what that risks. It is Option 4: own runners first, a fallback after a wait. For Windows the only fallback kind is `github-hosted`. The setup shows 10 as an example for `after_min` and has no default. `only_for` narrows which runs may use the fallback (owner answer 6). Hosted Windows runs only the Windows-only set, on ready pull requests to the default branch, within the caps if set (owner answer 7). The setup offers the caps and does not refuse a fallback without them (owner answer 4). GitHub's own spending limit is the hard stop for hosted runners; it stays a by-hand step the setup prints.

**R13.31** — The wait is per shard. It counts only while a job is `queued` and no runner has started it. A run held back by the `CI_SERIAL` queue has no jobs or a pending run status and counts as no wait. The wait is now minus the job's `created_at`. Only waits for a runner count toward X (owner answer 5). A job with a GitHub-hosted label does not count. A job belongs to the shard whose `id` or `context` is part of the job name.

**R13.32** — The claim is the branch `ci-claim/<sha>/<shard>/<attempt>`, created by a push that creates it. The first claim wins. Nobody is pre-empted: a runner that frees up during a fallback sees the claim, ends, and posts nothing. The fallback claims last, just before its first test command. A second create of the same name is refused by git (owner answer 9). The main job claims in its first step and ends in seconds if refused. A new push gives a new sha; old claims are ignored, and `cleanup.py` deletes `ci-claim/*` for finished commits.

**R13.33** — A shard's result is one commit status with the shard's context, posted only by `post_checked`. It refuses a result for another sha, a poster that is not the claim holder, a superseded attempt, and a second post of the same attempt (the `ci-posted/<sha>/<shard>/<attempt>` branch is created first). `cloud_status.py post` also refuses a result for any sha but its own.

**R13.34** — The reaper: a claim with no posted marker and no result branch after `ci.cloud.shard_timeout_min` is dead. It posts `error` ("run lost") and opens attempt N+1. Attempts are capped at 2; after attempt 2 the error stays.

**R13.35** — Caps are counted on the pass-records branch (`fallback-counter.json`) before a fallback starts, with the shard timeout as the worst case for hosted minutes, and settled to the real minutes after. A cap that would be passed pauses the fallback with one line (`fallback paused: daily cap` or `fallback paused: monthly cap`). A cap is never overrun, also with two watchers at once. When a cap is hit the launcher starts nothing and prints one warning for that commit and launch kind. The run then waits for its own runners.

**R13.36** — Pass reuse by git tree (DP9, D9). A shard with `"tree": true` instead of `inputs` is keyed on the git tree hash of HEAD, its id and its OS: the same tree on any branch gives the same key, and there is no key while the working tree is dirty. `branch_gate.py` uses it for one shard, `branch-gate`: before setup it looks for a `success` record for this tree and, on a hit, runs no step, prints `reuse`, and publishes a passing result that names the record (`reused_from`). After a full pass it writes the record. It never reuses for a partial run, for a branch that changes UI paths or e2e specs (the record carries no e2e result), or with `--no-tree-reuse`. The read rule of R13.11 still holds.

### Option 4 fallback launchers (DL24)

When Option 4 is chosen, a shard that waits too long for its own runner may start on a fallback. The core's settings are `ci.fallback` in `.delivery/config.json` (`options` per OS, `after_min` = X with no default, optional caps). The launchers add their own keys (`cloud.fire_url`, `cloud.token_env`; `hosted.workflow`, `hosted.ref`). Caps are optional.

```mermaid
flowchart LR
  w[ci_watch.py of the session that opened the run] -->|every poll| m[measure queued time per shard]
  r[hourly routine: fallback_launch.py sweep] --> m
  m -->|under X| n[nothing]
  m -->|over X| c{caps allow?}
  c -->|no| p[one warning, no launch]
  c -->|yes| k[reserve ci-fallback/sha/shard]
  k -->|cloud| s[one cloud session per shard]
  k -->|hosted, and every Windows shard| h[ci-fallback.yml on a hosted runner]
  s --> run[fallback_run.py: claim last, then tests, then one status]
  h --> run
```

**R13.40** — Removed (DS337): stated once in R13.31.

**R13.41** — Under X nothing starts. Over X, `ci_watch.py` starts one launch per waiting shard, once. The launch is reserved first by creating the branch `ci-fallback/<sha>/<shard>`; git refuses a second create, so the watching session and the hourly routine never start the same shard twice. A shard that already has a claim or a result branch is not started. The hook never changes the exit code of the watch. The **fallback starter** is the CI watch of the session that opened the pull request, plus an hourly routine as a safety net (`templates/shared/routines/ci-fallback-watch.json`, a template: nothing creates it; owner answer 1). There is no watchdog job in a workflow, also for a hosted fallback. **An unattended fallback can start up to an hour late**, because a routine runs at most hourly. The setup says this in plain words. If `runner_health.py` sees no online runner with the job's labels, the starter uses `after_min_if_offline` instead of X.

**R13.42** — Removed (DS337): stated once in R13.41.

**R13.43** — The cloud launcher fires the routine's API trigger once per shard (`ci.fallback.cloud.fire_url`, token from the variable named by `cloud.token_env`). The hosted launcher runs `gh workflow run ci-fallback.yml` once per shard. Cloud sessions are Linux, so every Windows shard uses the hosted launcher, and only for a ready pull request.

**R13.44** — A launched job runs `fallback_run.py`: it checks that HEAD is the sha, takes the claim last (just before the first test command), runs the shard and posts one commit status. If the claim is already held it ends at once: no tests, no status. If the claim module is missing it runs nothing and exits 2.

**R13.45** — Removed (DS337): stated once in R13.35.

**R13.92** — Keep, merge and report (DL201, D206). The installer records a sha256 of every file it writes in `.delivery/ci-install-state.json` (path to hash, plus the plugin version). It also keeps a copy of each template as written in `.delivery/ci-install-base/<same path>`, the merge base. The project should commit `.delivery/ci-install-base/` so every clone can merge; the plugin never commits it. `update` compares an installed plugin-owned file with the record. Equal to the new template: `same`. Equal to the record (untouched): overwritten, and the base is refreshed. Different from the record (the project changed it) with a stored base: a line-based 3-way merge (standard library, difflib) applies the template's changes since the base to the project file. A clean merge writes the file (action `merged`) and refreshes the base. The record then holds the template hash, so the next update still sees the project's lines as its own and never overwrites them. A hunk that both sides changed differently is a conflict: the project file stays untouched, `<file>.new` holds the merged text with `
**R13.92b** — `gate.json` on update (DL397). `update` never replaces a project's `gate.json`. It merges by step name: every project step stays as it is, a template step the project lacks is added, and the run prints `gate.json: added step(s) from the template, ...`. A file with nothing to add is not touched. `install` keeps an existing `gate.json`. Every template test step carries a per-test timeout: `go test -timeout 10s` (Go), `--testTimeout=10000` (vitest) and `--blame-hang-timeout 10s` (dotnet). The doctor check `gate-steps` fails when e2e spec files (`e2e_spec_paths`) are tracked but `gate.json` has no step with scope `ui-changed`, and says to add one. `e2e_push_check.py` (DL-88) then prints `no e2e step in gate.json` and allows the push instead of demanding an e2e result.

**R13.93** — Secret scans skip the installer's state (DL204). `.delivery/ci-install-state.json` holds file names next to sha256 hashes, and `.delivery/ci-install-base/` holds copies of templates. Neither holds a secret. The shipped `.gitleaks.toml` allowlists exactly these two paths, and the project-setup pre-commit hook skips them in its pattern check. Every other path stays scanned. No shipped script assigns a variable whose name ends in `_key`, `_token`, `_secret` or `_pass`; a test pins this. `branch_gate.py` does not count untracked files under `docs/work/` as a dirty tree.

**R13.96** — Adopt template changes (DL308). `scripts/template_adopt.py`, run from the project root, compares three versions of each file the install manages: BASE (`.delivery/ci-install-base/<path>`), OURS (the project's file) and THEIRS (the current plugin template). `status` prints one line per file: `same`, `template-changed` (ours equals base), `project-changed` (theirs equals base), `both-changed` or `missing`. With no stored base it records the current template as the base and says so. `diff PATH` shows base to template and base to project as unified diffs. `adopt PATH` runs `git merge-file -p` on ours, base and theirs. A clean merge is written and the base becomes the template. A conflict changes nothing and exits 1, or writes markers with `--write-conflicts`. `--dry-run` writes nothing. `adopt --all` copies every `template-changed` file, merges every clean `both-changed` file and lists the rest. It never commits, never pushes and never touches a file outside the install list.

**R13.95** — Several tracks in one project (DL245, D244). `delivery_ci_install.py install --track rust,ts` takes one or more tracks, comma-separated, and `update` reads a list from the state file, `.delivery/config.json` or `gate.json`. State, `gate.json` and config keep a string for one track and a list for several. One track installs exactly as before. With several tracks the shared files are written once and each track's own files as they are. A file two tracks ship at one path is built from the template texts alone (no network), so `update` rebuilds the same merge base and its 3-way merge keeps the project's edits. (1) `ci.yml` is one workflow. The ts jobs keep their ids (the held-job protocol names them); the jobs of every other track end in `-<track>` and their display names end in `(<track>)`. `decide` is written once. A `tracks` job reads `scripts/delivery/ci-scope.json` and switches each track's jobs off when a pull request touches only another track's paths. A push, a manual run, a file under `shared` and a file under no track run every track. The aggregate job waits for every job of every track and fails when one failed. The `paths-ignore` of the ts triggers drops the paths the other tracks own. (2) `gate.json` holds every track's steps, each tagged `"track"`. A step both tracks have word for word (`secret-scan`, `change-notes`) stays once; a name both use with different commands becomes `<name>-<track>`. Each track has a `scope_map` key and its steps carry `paths`. `packages` is the pnpm workspace when there is one; every track's value is in `packages_by_track`. (3) `ci-scope.json` gains `tracks` (each track's patterns) and `shared`. (4) For any other file both tracks ship (`package.yml`, `smoke.json`), the first track's copy is installed and the run prints `note: track <t>: <file> is also shipped by track <first>; ...`. Nothing is dropped silently. A ts project with no packaged program leaves out only the ts copy of those two files. The doctor check `ci.scripts-current` checks the files of every track, and its detail names the track list. `/delivery-ci-setup` asks for one or more tracks, as a multi-select. (DL256) Setup: the answers file takes `track` as a string (one track) or a list (`["rust", "ts"]`); each name must be `ts`, `go`, `rust` or `dotnet`. `delivery_ci_setup.py facts` returns `tracks`, every track the project's files show (`package.json` ts, `go.mod` go, `Cargo.toml` rust, `.sln` or `.csproj` dotnet), in the order ts, go, rust, dotnet; `track` stays one string for one track. `apply` passes every track to the installer and prints a `Tracks:` line. Gate: with `packages_by_track` in `gate.json`, each package has its own kind from the track that owns its folder (a Cargo workspace member is rust, a pnpm workspace package is ts). A step tagged with a `track` gets only that track's packages in `{changed_dirs}` and `{affected_dirs}`. A gate.json with one repo-wide `packages.kind` works as before.

**R13.94** — No package placeholder (DL229, D225). On the ts track the installer writes `package.yml` and `smoke.json` only when the project has a `Dockerfile` at the root, a Dockerfile at the path in `packaged_program.dockerfile` of `.delivery/config.json`, or a `packaged_program` setting there (a build command string, or an object with `build`). Otherwise both are skipped and the run says `skipped: no Dockerfile and no packaged-program setting (<path>)`; the summary counts them as skipped. An installed `package.yml` or `smoke.json` is never deleted; the run lists it with the same hint. The ts `package.yml` keeps its build command in the job env `PACKAGE_BUILD`. Its guard step checks that the command is still the shipped `docker build` placeholder and that no `Dockerfile` exists. If so, it prints a notice and the other steps are skipped, so the job ends successfully.

**R13.50** — The setup is a conversation with **no default at any question**. It reads the project, asks per OS for the option, asks that option's own questions, writes the config, runs the installer and the doctor, and prints the **by-hand list**: the steps only a person can do (runner install, tokens, repository variables, the ruleset, the spending limit). The doctor re-checks each one. Step by step, see the guide.

**R13.51** — Removed (DS337): stated once in R13.30.

**R13.52** — Removed (DS337): stated once in R13.31.

**R13.53** — Removed (DS337): stated once in R13.32 and R13.33.

**R13.54** — Removed (DS337): stated once in R13.41.

**R13.55** — Removed (DS337): stated once in R13.34.

**R13.56** — Removed (DS337): stated once in R13.35 and R13.30.

**R13.57** — **Speed rules the templates follow.** Cheap checks run first (secret scan, format, lint, typecheck, boundary check). Linux gets one job per suite family; Windows gets as few jobs as the tests allow. A job that only reports is a step of the last job, not a job. A shard is skipped when its **inputs key** (a hash of the shard id, its commands, the git blob ids of its workspaces and their dependencies, and a list of root files) has a pass record; pass records live on one orphan branch, a failed record never skips, and a ready PR to the default branch reads only the default branch's records. `--all` ignores records.

**R13.58** — **Budgets and limits.** Timing budgets run only in CI, alone, on a runner of known speed. A speed probe (median of 5 runs of a fixed workload) scales every millisecond budget; a scale above 3 refuses to judge and the shard reports `error` (owner answer 8). `ci.limits` holds `browser_workers`, `integration_workers` and `memory_gib` per option; a shard that reports a peak above its limit fails a guard.

**R13.59** — **Windows.** The Windows-only test set is a table (`windows-real`) with a guard, and the shard table gets `os: windows` shards that name only that set. Installer pieces may be built on Linux (an optional recipe). A Linux-built MSI is a **CI check only** (owner answer 10); the shipped MSI is built on Windows. Installer artifacts are kept until publish succeeds. Option 3 does not cover Windows.

**R13.72** — **Install keeps the prune workflow list** (DL150). After `delivery_ci_install.py update` rewrites `artifact-prune.yml` from the template, it runs `scripts/delivery/artifact_prune.py --sync-workflow` in the project. The project's `artifact_prune.workflows` list is applied and does not revert. When the sync fails, the update prints the error and the fix. It does not undo the update. (DL255) Before the sync, `update` applies one list rule to the file's `workflows:` line, whether the file is overwritten, merged or in conflict on that line: the project's list wins; names the template added since the stored base are appended once; names the project removed stay removed. All other lines take the normal 3-way result. The run prints `artifact-prune list: kept N project name(s)` and the names added.

**R13.73** — **Install checks time zone data** (DL157). Windows Python has no time zone data, so `zoneinfo` cannot load a zone such as `Europe/Lisbon` and the delivery scripts fall back to UTC. The installer, and the install step of the claude-setup skill, load the `tz` of `.delivery/config.json`. When that fails, they run `python -m pip install --user tzdata`, ask first when interactive, say what they did, and check again. The doctor keeps its own `tz` check.

**R13.74** — **Stale agent check** (DL151, D149). `delivery_ledger.stale_agents(root, record)` returns the open ledger agents (state not done or failed) whose task the project record (`registry.json` in the artifacts `record_dir`, default `docs/project`) shows as Live, Built or Dropped. The session start summary lists each one under "needing a check" with the task, the agent id and the fix: `delivery_ledger.py agent-done <id> --by session --result ...`. With no record file it says nothing.

**R13.75** — **Ledger guards** (DL156, D158). `plan` takes the next free train id, and the ledger write path refuses a duplicate id with an error that names the fix. The agent write path refuses a row without a task and names the fix. A CI record finds its train by PR number and head SHA, never by id alone. `show` prints each agent's task, id and branch, with `-` for a missing value. Existing ledgers with old rows still load and write.

**R13.76** — Removed (DS335, owner decision D367): the WiX 5 guidance lived in the Windows packaging guide for the Linux pool, which is retired with the pool.

**R13.77** — **Which branches `agent_ci.py` runs** (DL153, D155). A plain pass picks only the branches of agents that are open in `.delivery/ledger.json` (state not done, empty, failed, stopped or disabled), matched by branch name, or by task id when the row has no branch. `--task ID` and `--branch NAME` (both repeatable) pick explicitly. `--all` scans every branch under the prefix, as before. With no ledger and no flag, it prints what to pass and starts nothing. The task id is the leading letters and digits (`RS6`, `DL153`) of the branch name after the last `/` of the prefix, so `--branch-prefix claude/RS` finds the report of `claude/RS6-x`. `agent_ci.py` reads the agent report at `docs/work/<TASK>/REPORT.md` first, then at `docs/work/reports/<TASK>.md` (then the two older paths); the skip line names both of the first two (DL226). `gh run cancel` can stall on a queued run; the force-cancel API works: `gh api -X POST repos/{owner}/{repo}/actions/runs/{id}/force-cancel`. The script help says the same.

**R13.78** — **Secret scan reads the pushed commit's ignore files** (DL154, D156). The pre-push `gitleaks` step gets `.gitleaksignore` from the pushed commit (`git show <sha>:.gitleaksignore` into a temp file, passed with `--gitleaks-ignore-path`; an empty file when the commit has none) and `.gitleaks.toml` with `--config` when the commit has one. The working tree's copies do not apply, whether the pushed commit is `HEAD` or not, and whether the tree is dirty or not. The `run` string in `gate.json` stays unchanged.

**R13.81** — **Mock handler guard** (DL146, D152). `mock_handler_guard.py` is a fast guard in the ts template. It reads only what the branch adds since its base (`git diff BASE...HEAD`). For each new exported function in an API client file that calls a route written as a string literal, it checks that the shared e2e mock has a default handler for that route (MSW `http.get('/api/x', ...)` or `rest.post(...)`). A miss fails with the route, the client function and the mock file to add the handler to. Both file sets are set in `.delivery/config.json` as `e2e_mock`: `{"client": [globs], "mock": [globs]}`; the defaults are `**/api/client.ts`, `**/api-client.ts`, `**/lib/api.ts` and `**/mocks/handlers.ts`, `**/mocks/handlers/*.ts`. With no client file or no mock file found, it passes with a one-line note. Limits: only string-literal paths are seen (a path built in code is not); parameters (`:id`, `${id}`) match any value; the method is compared only when both sides show one; a handler made in a loop is not seen; a unit-test mock does not count, only the shared mock.

**R13.82** — **TS tests that run a Rust binary** (DS208, D157). The `rust` track ships `test/rust-binaries.global-setup.ts`, a vitest globalSetup. For each crate in `RUST_TEST_CRATES` it runs `cargo build --locked -p <crate>` once and sets `<CRATE>_BIN` to the exe path. It fails with a clear message when cargo is missing. The JS `ci.yml` unit job installs the pinned Rust toolchain only when `scripts/delivery/rust_ci.py` exists.

**R13.83** — **Owns overlap** (DL158). The DL-41 launch check compares `owns` entries path by path, not by the text before the first wildcard. A trailing `(note)` is cut off before the compare and shown in the message. Commas inside the note do not split the entry. An entry with no `/` and no `.` is prose and is ignored. Two entries overlap when one path can match both: `*` and `?` match a segment by `fnmatch` in either direction, `**` matches any number of segments, and a plain directory entry owns everything under it. The same file named twice is an overlap and is denied, and the message shows both notes. One exception: when both entries name the same file and both notes say `only` and name disjoint requirement IDs (such as `R13.72` and `R5.48`), the launch is allowed.

**R13.85** — **Train ids on every path** (DL163). Every path that makes a train row takes the next free id of the day: `plan`, the CI record with `create`, the join script (which records its `into` branch with `create`), the post-tool hook and `link`. `link` for a PR and branch that no open row has makes a new row; it never attaches the PR to another branch's row. The write guard counts copies, so a ledger that already holds a duplicate id still loads, but a write cannot add another copy. `show` prints a warning for each duplicate id and says how to fix it.

**R13.89** — **ETAs from measured history** (DL168). The ledger records `finished_at` for an agent when it is marked done (the report commit time when the watcher reads the READY line) and the start and end of each CI run on the train row (`ci.run_started_at`, `ci.run_completed_at`). Old rows without them still load. `delivery_eta.py --kind agent|ci|join` prints the median and p75 in minutes and the sample size, and says `no history` with fewer than 3 samples. The launch check (DL-30) refuses a brief whose `eta:` total is more than 50 % above the measured p75 for that kind and place, when there are at least 5 samples. The message names the median and p75. The fix is a lower eta or an `eta-reason: <why>` line in the delivery block. `delivery_ledger.py show` prints `eta <N> min, took <M> min` for done agents and one `cloud agents: eta median ... vs actual median ...` line.

**R13.90** — **Doctor and the CI tools** (DL188). The doctor finds Zig and LLVM in the `ci_tool.py` cache, at the path `ci_tool.py` uses, then on PATH. It accepts a flat `sha256` or per-platform `platforms` pins in `tools.json`, and names the platform that has no pin. Its fix text names only real `ci_tool.py` subcommands (`fetch`, `gitleaks`, `tool`). A new warn-only check, `ci.scripts-current` (row `scripts`), warns when a `scripts/delivery` file is older than, or missing from, the plugin templates; it names the files and `delivery_ci_install.py update`. A file in the `keep` list of `ci-install.json` is fine. The doctor shows and uses `ci.wait_min` (10 when unset).

**R13.91** — **Windows deferred** (DL192). On the rust track the installer writes `windows-msi-check.yml` and `package-windows.yml` only when `ci.options.windows` in `.delivery/config.json` holds a CI option. When it is absent (or the value is `deferred`), Windows is deferred: both files are skipped and the installer says so. `package.yml` runs its cargo-xwin steps only when the repository variable `CI_WINDOWS` is `on`. To turn Windows on, run `delivery_ci.py set`, set `CI_WINDOWS` to `on`, and run `install` again; no file is edited by hand. The other tracks are unchanged.

**R13.96a** — **Guards on input** (DL307). `gate.json` may list `always_on_guards`: `{name, command, inputs: [globs]}`. `fast_guards.py` runs, after the `pre_push` steps, each guard whose `inputs` match a file changed since the base, one at a time. The others are skipped with one line each. `["**"]` always runs. A failed guard fails the run and prints its name and the tail of its output. With no list, nothing changes. The ts template declares the boundary check (dependency-cruiser) this way.

The cloud runner (`cloud_shard.py`) and the poster (`cloud_status.py`) are tested versions of this contract. A product may contribute a proven runner later. It keeps the result JSON, the result branch name, the claim and the status rules.

Failure modes:

| What fails | Result |
|---|---|
| A shard session or runner dies after claiming | No status. The reaper posts `error` after the timeout and opens attempt 2. |
| Main and fallback start together | One claim wins; the other ends and posts nothing. |
| The main runner frees up during a fallback run | The first claim wins; the fallback finishes. The caps limit the cost. |
| A cap is hit | The fallback pauses; the run waits; one warning line. |
| The ruleset still says "Actions app" | The doctor cannot see it. The checks stay missing. The setup lists it as a by-hand step. |
| The status token is missing or wrong | `cloud_status.py` exits 2 and posts nothing. The head stays not green. |
| A new push moves the branch | Results and claims of the old sha are ignored. |
| Nobody has a session open | The hourly routine starts the fallback, up to an hour late. |
| The speed probe is above 3 on a fallback runner | The shard reports `error`, not `success`. |
| The records branch cannot be reached | No shard is skipped; every shard runs (R13.10). The gate runs in full (R13.36). |

## Versions

Written by the release fold. Do not edit by hand.

| Version | Date | Release | What changed | Tasks |
|---|---|---|---|---|
| 0.68.0 | 2026-12-09 | RELEASE-242 | Test cost lint strict by default, allow comment, write-time hook and gate wiring (R5.200 to R5.204).<br>Test-only: the 36 TC-2 findings of the test-cost lint are cleared. Fixed waits became condition polls; waits that are the thing under test carry a test-cost allow comment with a reason.<br>Every config key declares its default in config-schema.json (tz Europe/Lisbon); eta_table, outbound_deny and registry_open removed; test keeps schema and code equal (R5.230, R5.231). | DL498, DL499, DL500 |
| 0.67.0 | 2026-12-09 | RELEASE-241 | Add the test cost lint (R5.180 to R5.182): test_cost_lint.py flags cross-product test loops, time waits and missing test time limits; warn by default.<br>Test budget check test_budget.py (R5.190 to R5.194): per-file test-minute deltas, WARN on growth, PR line, optional hard cap with Test-cost line, unmapped-paths guard. | DL494, DL495 |
| 0.66.0 | 2026-12-09 | RELEASE-240 | Host contract reference, neutral wrappers in forge.py with a docs plugin copy, adapter.json descriptor and the ci.service key (R5.170 to R5.172). | DL490 |
| 0.65.0 | 2026-12-09 | RELEASE-239 | Plugin-smoke, secret-scan and template-build skip their work when an earlier green run of the same workflow proved the same tree (R5.160, R5.161); the job stays green. | DL488 |
| 0.64.0 | 2026-12-08 | RELEASE-236 | R5.108, R5.109: join carries only a branch's own commits past a squash-merged PR, and names the missing pnpm install in a fresh worktree (join_pnpm_install, default off).<br>R5.120: the test guardrails skip gitignored paths and still report real breaks. | DL480, DL481 |
| 0.63.0 | 2026-12-08 | T-2026-12-08-09 | R5.107: delivery_wake.py runs progress-branch --push when the record changes (opt-in), with no model turn. The Watcher pane draws a check-in red when its news is a red CI, a failed pass, an agent with no push or a NOT READY verdict, and shows that news line in red. | DL476 |
| 0.62.3 | 2026-12-08 | RELEASE-233 | Wording checks DL-31, DL-64 and DL-124 no longer block; one note line at the next prompt. Shorter SessionStart text (R5.106). | DL475 |
| 0.62.2 | 2026-12-08 | RELEASE-232 | Watcher pane: no repeated news in the check line, word-wrapped row count, and a taken command name no longer stops the readers. | DL471 |
| 0.62.1 | 2026-12-08 | RELEASE-230 | Watcher.auto_close: the watcher runs cleanup and records the cleanup and the smoke of a merged PR, so DL-14 and DL-18 need no session turn. Off by default. | DL467 |
| 0.62.0 | 2026-12-08 | RELEASE-228 | R5.104: delivery_wake.py sweeps overdue tasks itself and has --status (one line); no hourly check-in turn.<br>R5.105: the pane reads cloud agent results with no model; CLOUD lines; clearer status line and short form; no wake for the session's own agent-done. | DL460, DL462 |
| 0.61.0 | 2026-12-08 | RELEASE-227 | R5.102: delivery_wake.py prints CHECK RUN for an open cloud agent with no verdict (every 12 min, up to 4) instead of a false NO PUSH, and watches an agent on a shared branch by its ledger row.<br>R5.103: delivery_wake.py writes a status line and log after every check; the status line and a Watcher side pane show the last checks (peer work DS353). | DL458, DL459 |
| 0.60.2 | 2026-12-04 | RELEASE-223 | cleanup.py closes the open pull requests into a merged release's head with gh pr close --delete-branch and no comment, and a new --sweep (also run by --pr N) removes remote branches of Live tasks with no open pull request and of Dropped tasks; it keeps the default branch, ci-pass-records, cleanup.keep_branches and artifact-linked branches, and keeps pull requests into a branch whose files are not on the default branch.<br>The join closes the open pull request of each joined task branch after it pushes the integration branch. It passes no comment and keeps the branch. It never closes a pull request based on the default branch. A forge failure prints one line and changes neither the exit code nor the push. join-result.json lists the closed pull requests under closed_prs.<br>delivery_doctor.py has a stale-prs-branches check: it WARNS with the count of open PRs and branches whose task is Live or Dropped in the registry, and names cleanup.py --sweep; no gh or no registry skips it. The SessionStart summary flags the same counts, cached 60 min in .delivery/stale-cache.json. agent-check and the summary close open agent rows of Live or Dropped tasks (done_by task-live or task-dropped, event agent.closed_by_record); a reopened row stays open. Plugin: claude/plugins/delivery/.claude-plugin/plugin.json. | DL448, DL449, DL450 |
| 0.60.1 | 2026-11-29 | RELEASE-217 | R5.36c to R5.36e, R5.74 to R5.83 and R5.85 to R5.89 cite their DL rows and keep only this repository's detail (D359). Option 4 is stated once in R13.30 to R13.36 and R13.41, R13.43, R13.44; R13.40, R13.42, R13.45 and R13.51 to R13.56 point there. | DS337 |
| 0.60.0 | 2026-11-29 | RELEASE-216 | The watcher can run the release fold on the default branch after a merge (DL-133, watcher.release_fold, default off).<br>R5.53 and R13.76 are removed: the Linux runner pool is gone (D367). R13.89 drops the pool-refresh ETA kind. | DS334, DS335 |
| 0.59.3 | 2026-11-29 | RELEASE-215 | D349: /delivery-ci-setup and /delivery-onboard are skills of luismc-delivery (skills/<name>/SKILL.md), not commands. The slash names stay the same. | DS329 |
| 0.59.2 | 2026-11-29 | RELEASE-213 | R5.82 and R5.84 cite DL-125 and DL-128; R5.8 cites delivery-speed R5.24; the Option 4 starter is called the fallback starter; drop a dead work-file link and a project short name. | DS324 |
| 0.59.1 | 2026-11-27 | RELEASE-211 | Test paths only: the tests that lived in tools/ now sit in their plugin's tests/ folder (DS307). No requirement changes. | DS307 |
| 0.59.0 | 2026-11-27 | RELEASE-210 | The watcher is the only merger: the hook refuses a session's gh pr merge in both merge modes, and in manual mode Q-4 and the Stop hook never ask a session to merge; the Stop hook says one warning line once (R5.71, R5.99).<br>Rule keys match DELIVERYSPEC (DL-124, DL-39, DL-35); the delivery Stop hook drops the past-due Expected check, which the docs plugin keeps; tools/test_rule_ids.py checks cited IDs, the Today column and the counts line (R5.100).<br>Fixes: R5.13 cancel default, R5.12 doctor checks, R5.80 cites DL-122, duplicate IDs renamed (R5.36f, R5.46a, R13.96a), decision D5 says machine limits are removed. | DS303 |
| 0.58.0 | 2026-11-27 | RELEASE-207 | CI carry-forward: a pull request's later heads run only the jobs with no proof head or whose areas the new commits touch; the rest are carried with a link to the proving run (R5.88). A release pull request runs everything on its first run only (R5.89). Narrower valves (R5.90), carried counts as pass in the required check and one carry-plan action for every workflow (R5.91), failed tests first then affected packages on every trigger (R5.92), replay proof (R5.93).<br>DELIVERYSPEC ships in the delivery plugin at references/deliveryspec.md, so projects can read the DL IDs their rules cite; cancel_joined_runs.py is removed (R5.22); the shared-runners guide moved to docs/guides.<br>Cloud sessions get the docs scripts and gitleaks: `cloud_setup.sh` fetches the pinned dev-standards checkout and installs gitleaks from `tools.json`, a SessionStart hook runs it, and `ds_scripts.py` gives one scripts path (R5.96 to R5.98). The brief tells cloud agents to use `gh pr create` and never hand-write change notes. | DS287, DS293, DS296 |
| 0.57.1 | 2026-11-26 | RELEASE-204 | Stop hook warn-mode message folds 3+ findings of one rule to the first, a count and the ids; the model's block reason stays full. Changes claude/plugins/delivery/.claude-plugin/plugin.json. | DS280 |

Older rows are in [history.md](history.md).

**R5.102** — Cloud runs and shared branches in the wake (DL458). A cloud agent can end with READY or NOT READY only in its final run result, with no push and no report file. `delivery_wake.py` has no model and no cloud call, so it cannot read a run. For an open cloud row with no verdict told it prints one `CHECK RUN <task> <id>` line every `wake.cloud_check_min` minutes (default 12, up to 4); the session then reads the run once (RemoteTrigger list_runs) and records the result with `agent-done --result`. A cloud row never gets a false NO PUSH. A row whose `branch` is a shared branch with no `<task>-` name (a join agent on an integration branch) is watched by that row: a push there speaks for its task, and it is never NO PUSH.

**R5.103** — Watcher status view (DS353). After every check `delivery_wake.py` writes one line to `.delivery/state/wake-status.txt` (time, "ok" or the news count and first line, active agents with their age) and appends it to `wake-status.log`. The project status line shows the latest line (green ok, yellow news, red when the file is over 15 minutes old). A side pane "Watcher" in the delivery plugin fills its height with the latest checks (newest at the bottom, up to 300 kept), opens 50 columns wide on a dark grey background, shows a toast in the terminal on news, is toggled by `/delivery-watcher` (Escape at an empty prompt also closes it), and runs only in a project with `.delivery/`. The pane and the status line only read the file: they add no checks and use no model tokens.

**R5.104** — Quiet hours cost no model turn (DL460). `delivery_wake.py` runs the record's `overdue-sweep` itself at most every 10 minutes, so a Running or Waiting task over 60 minutes past its Expected moves to Needs you with no model and the Stop hook has nothing to force (an `OVERDUE moved to Needs you` line says what moved). `delivery_wake.py --status` prints the whole status in one line (the last check line and whether Full Progress is pending), so a status question costs one call. The SessionStart text no longer asks for an hourly check-in: the session acts on a wake line, and runs `--status` when asked.

**R5.105** — Cloud results and status in the pane (DS353). The Watcher pane module calls RemoteTrigger `list_runs` and `get_run_log` itself every 5 minutes, with no model, for each open cloud agent in the ledger, and writes `.delivery/state/cloud-results.json`. `delivery_wake.py` tells each stopped run once: `CLOUD <task> READY|NOT READY (<session>): <text>`, or that the run stopped with neither. While that file is fresh (written in the last 15 minutes) the `CHECK RUN` line of R5.102 is not printed; it stays the fallback when no session runs the pane. The status line names each agent, release phase and window; a short form of at most 50 characters goes to `wake-status-short.txt` for the status bar. An `agent.needs_you` within 10 minutes of the session's own `agent-done` for the same task does not wake the session.

**R5.106** — Wording notes cost no model turn, and the static text is short (DL475). The Stop hook no longer blocks for DL-31 (ETA without a clock time, or "tomorrow"), DL-64 (train or branch label instead of RELEASE-n) or DL-124 (Running with no agent). It saves one short line in `.delivery/hook-state.json` and `hooks/hook_prompt_notes.py`, a UserPromptSubmit hook, shows it once to the owner as a systemMessage at the next prompt. Checks about real work (DL-03, DL-14, DL-18) still block. The SessionStart summary has at most 4 lines and drops lines that say nothing. The rule text for questions is 2 lines; the full Q-1 to Q-5 rules are in the `questions` skill, loaded on demand. `delivery_wake.py` prints only on news and the plugin text tells no session to start a cron or loop for check-ins.

**R5.107** — The progress branch costs no model turn (DL476). When the record's manifest sets `progress_branch.enabled` to `true`, `delivery_wake.py` runs `project_artifacts.py progress-branch --push` whenever the registry or manifest bytes change, and tells only a failure (once). See the artifacts feature R5.42 to R5.46. Proof: `claude/plugins/delivery/tests/test_wake.py`.

**R5.108** — Join carries only a branch's own commits past a squash-merged PR (DL480). When a branch to join is built on the head of a PR that was squash-merged into the default branch, `join.py` finds that head (`refs/pull/N/head` for a recent `(#N)` or `Merge pull request #N` subject; it fetches the ref when missing) and runs `git rebase --onto <integration> $(git merge-base branch pr-head)`. It then merges the rebased tip and prints one line: `<branch> is built on the merged head of PR #N; carried its K own commit(s)`. When it cannot decide, or the rebase conflicts, it aborts the rebase and merges the branch as before. Proof: `claude/plugins/delivery/tests/test_dl480_join_carry.py`.

**R5.109** — Join names the missing install in a fresh worktree (DL480). With `--create`, when the worktree has `pnpm-lock.yaml` and no `node_modules`, `join.py` prints up front that `pnpm install --frozen-lockfile` is needed, because pre-push fails first with "node_modules is missing". It runs the install only when `.delivery/config.json` sets `join_pnpm_install` to `true` (default `false`, in `references/config-schema.json`). Proof: `claude/plugins/delivery/tests/test_dl480_join_carry.py`.

**R5.120** — The test guardrails skip gitignored paths (DL481). `test_guardrails.py` drops every file that `git check-ignore` reports from its scan, so a tool folder such as `.dev-standards-tools/` adds no false breaks. A tracked file is never dropped. Outside a git work tree, or when git cannot run, the scan keeps every file. Real breaks are still reported. Proof: `claude/plugins/delivery/tests/test_dl481_guardrails_ignored.py`.

**R5.121** — One writer per repo (DL477). `delivery_wake.py --writer` runs forever. It takes `.delivery/state/writer.lock` (`pid`, `at`, `version`) and refreshes it each cycle. A second writer sees a live lock and exits 0 with no output. A lock is stale when its process is gone or it is older than 3 times the check interval; the next writer takes it over. Each cycle does one check and writes the pane files, but adds a line to `wake-status.log` only when the status changed (the time aside), news came, or 5 minutes passed. `--once` takes the same lock for its one cycle.

**R5.122** — Events and read marks (DL477). The writer appends every news item to `.delivery/state/events.jsonl`, one JSON object per line: `seq` (from 1, +1 each), `at`, `kind` (`verdict`, `ci_red`, `ci_green`, `no_push`, `quiet`, `needs_you`, `merged`, `other`), `wake` and `text`. `wake` is true for every kind except `merged` and `other`. The writer never marks an event as told. `--read-events --session ID` prints the wake events after the session's mark in `.delivery/state/marks/<session>.json` (up to 20, oldest first, one JSON object per line) and moves the mark. `--catchup --session ID` prints the last 10 wake events for a session with no mark and sets the mark.

**R5.123** — Claims and the wake loop (DL477). `delivery_wake.py claim --seq N --session ID` records the session as the handler of event N in `.delivery/state/claims.json` (atomic replace, under a lock). It exits 0 when this call claimed it or the session already holds it, and 1 with the holder's id when another session does. `--wake --session ID` is a background command with no model: every 20 seconds it writes `.delivery/state/wake-heartbeat-<ID>`, and it exits 0 with the events as soon as `--read-events` would print some. It exits after 6 hours.

**R5.124** — No false "no push" (DL477). An agent row gets a NO PUSH line only when origin has no branch named like its task (`<TASK>` or `<TASK>-...`, any case) and none named in the row's `branch` field.

**R5.125** — Waiting on you in the status (DL477). When the project record has tasks with status Needs you, or Waiting with an `expected_basis` that names the owner, the first line of `wake-status.txt` and `wake-status-short.txt` carry "waiting on you: " and their ids. The short text stays within 50 characters (the label is shortened to "you: " first, then the other parts). Without a record it shows nothing.

**R5.126** — Hooks start and check the wake (DL477). SessionStart tells the session to start `delivery_wake.py --wake --session <id>` with `run_in_background`, and starts the writer when no live lock exists. The Stop hook blocks the end of a turn with one line when a writer lock is live and this session's `wake-heartbeat-<id>` is missing or older than 90 seconds.

**R5.140** — The Watcher pane runs the checks and wakes the session (DL477). `hooks/watcher-pane.tsx` runs `delivery_wake.py --root <repo root> --once` at session start and every 5 minutes, with a busy guard (a tick is skipped while one runs) and the python3-then-python fallback. After each run it runs `--read-events --session <id>`, joins the events of the cycle into one `$.prompt.submit` text (never `asUser`) that names `claim --seq <n> --session <id>`, and submits at most once per cycle. It submits nothing while an earlier submit is unanswered: a `turn.complete` or 10 minutes clears that. A missing script, missing python or failed call draws one dim line in the pane and never throws. The red colouring, the toasts and the `wake-status.log` lines are unchanged, and the events file is not drawn. The module was proven in a test mod; its checks read the source as text. Proof: `claude/plugins/delivery/tests/test_dl477_pane_wake.py`.

**R5.160** — A CI job skips work on a tree already proven (DL488, D420). The jobs of the plugin-smoke, secret-scan and template-build workflows run `tools/same_tree_gate.py` after checkout. It takes `git rev-parse HEAD^{tree}` and looks at the newest successful runs of the same workflow file. It writes `passed=true` when an earlier run on the same tree completed with `success` and had a job that passed and none that failed. The later steps carry `if: steps.same.outputs.passed != 'true'`, so the job still ends green and branch protection holds. The job names do not change. It reuses the helpers of `ci_skip_check.py` and the `passed` and `reason` keys of `same_tree_pass.py`.

**R5.161** — The gate fails closed (DL488). A failed, cancelled or running earlier run never counts, nor does the run itself or a run whose jobs all skipped. A different tree, a `gh` or `git` error or a missing variable gives `passed=false` and the work runs. The script always exits 0. Proof: `tools/test_same_tree_gate.py`, run by the profiles job of `spec-lint.yml`. CI behaviour on a real second run is proven only by CI.

**R5.170** — The host contract (DL490). `references/host-contract.md` lists the operations a pull request host must offer and the neutral fields they return (`head_sha`, `conclusion`, never the host's own JSON names). Scope is hosts with pull requests. The contract is a Python class; the GitHub adapter is `GitHubForge` in `scripts/forge.py`, which keeps the `gh` command line. Data a host does not give is `None`. `scripts/forge_contract.py` lists the operations, and `tests/test_host_contract.py` checks that the adapter covers every one. No script calls the operations yet; callers still use `forge.run` and `forge.json`.

**R5.171** — Three equal copies of `forge.py` (DL490). The plugin copy, the project copy in `templates/shared/scripts/delivery/` and the docs plugin copy in `claude/plugins/docs/scripts/` are byte-equal. A test fails when they differ.

**R5.172** — The adapter descriptor and `ci.service` (DL490). `adapters/<service>/adapter.json` holds the static facts of one CI service (`workflow_dir`, `ci_file`, `output_env`, `summary_env`, `pr_ref`, `merge_subject_re`, `required_check_source`). The config key `ci.service` names the adapter and declares the default `github-actions`. No script reads the descriptor yet.

**R5.180** — The test cost lint (DL494). `scripts/delivery/test_cost_lint.py` (project templates, standard library, no model) scans test files and prints one line per finding, `file:line: TC-n message`. Files come from `stack.test_globs` and `stack.e2e_spec_globs` in `.delivery/config.json`, else `*.spec.ts`, `*.test.ts`, `*_test.go`, `test_*.py`. A file it cannot read is skipped with a `NOTE` line; it never crashes.

**R5.181** — The rules (DL494). TC-1: a `test(`, `it(`, `t.Run(` or `parametrize(` call inside two or more loops (a cross product); the fix is the loop inside one test. TC-2: `waitForTimeout`, `setTimeout`, `sleep(`, `time.Sleep`, `networkidle`. TC-3 (best effort text checks): a workflow job that runs tests without `timeout-minutes`, `go test` without `-timeout`, a vitest config without `testTimeout`.

**R5.182** — Warn by default (DL494). Exit 0 on findings; exit 1 on any finding only with `--strict` or `test_cost.lint` set to `"strict"`. The config key `test_cost.lint` is `"off"`, `"warn"` or `"strict"` and declares the default `"warn"` in `references/config-schema.json`. Proof: `claude/plugins/delivery/tests/test_dl494_test_cost_lint.py`.

**R5.190** — A test budget check (DL495). `scripts/delivery/test_budget.py BASE.json HEAD.json` compares two per-test timing files, base from main and head from the branch. A file is a list of `{"file", "title", "duration_ms"}` or a Playwright JSON report (suites, specs, tests, `results[].duration`). It sums tests and test-minutes per spec file. It uses no model and only the standard library.

**R5.191** — Warn on growth (DL495). A file gets a WARN when it grows by more than `test_budget.warn_pct` percent (default 25) and by more than `test_budget.min_delta_min` test-minutes (default 1). The last line is `tests: N (+d), test-min: M (+d) vs main`; `--pr-line` prints only that line for a PR body. Each key declares its default in `references/config-schema.json`.

**R5.192** — Hard cap (DL495). The exit code is 0, unless `--strict` is given and `test_budget.hard_cap_min` is above 0 (default 0, no cap). Then the exit code is 1 when a file is over the cap, unless the text given with `--pr-body` has a line starting `Test-cost:`.

**R5.193** — Never a crash on input (DL495). A missing or unreadable timing file gives a note and counts as no tests.

**R5.194** — Unmapped paths guard (DL495). `--unmapped-count N --unmapped-base M` warns when N is above M, so path map coverage does not shrink. It is a plain numeric compare.

**R5.200** — Strict by default (DL498, D444). The config key `test_cost.lint` now declares the default `"strict"` in `references/config-schema.json` and `test_cost_lint.py` uses it when the key is missing. `"warn"` and `"off"` still work. This supersedes the default in R5.182; the exit rules there are unchanged.

**R5.201** — The allow comment (DL498). A line, or the line below a line, carrying `test-cost: allow <reason>` in any comment style (`#`, `//`, `/* */`) is exempt from every rule. An allow with an empty reason exempts nothing and is reported as `TC-0 allow comment without a reason`. The TC-2 hint names the fix (wait on the page's ready signal or a condition, never on time or `networkidle`). The TC-3 hints name the exact key or flag to add (`timeout-minutes`, `-timeout`, `testTimeout`).

**R5.202** — The write-time hook (DL498). A PostToolUse hook for Write, Edit and MultiEdit (`scripts/hook_test_cost.py`, standard library, no model call) runs the lint on that one file when it is a test file. When there are findings and `test_cost.lint` is `warn` or `strict`, it returns them as additional context so the agent fixes them in the same turn. It is silent when the file is clean or not a test file, when the lint is off, when there is no `.delivery/` folder, and on any error.

**R5.203** — The gate runs the lint (DL498). `branch_gate.py` runs `test_cost_lint.py` over all files of the project on a full gate run. In strict mode a finding adds a failed step `test-cost-lint` and the gate exits 1; in warn mode the findings print and are kept in `gate-result.json` as `test_cost_findings`.

**R5.204** — The gate prints the test budget (DL498). When `test_budget.base_file` and `test_budget.head_file` (both default `""`) name two timing files that exist, `branch_gate.py` runs `test_budget.py --pr-line` on them, prints the line and writes it to `gate-result.json` as `test_budget`. With either key empty or a file missing it does nothing.


**R5.230** — Every config key declares its default (DL500). `references/config-schema.json` gives each optional key of `.delivery/config.json` a `default`: `null` for a cap or a fallback, `""` for a string or a command, `[]` and `{}` for a list or a map, `false` for a switch. `tz` defaults to `Europe/Lisbon`. A key that has no sensible default is marked required and has no `default`: `ci.cloud.repo` (once an OS is cloud), `install_state_files[].product` and `.path`. The keys the code reads but the schema lacked now have entries: `check_interval_min`, `watcher.check_interval_min`, `watcher.lost_after_min`, `release_branches`, `ci_watch.cancel_on_red` and `full_progress.settle_sec`. The keys `eta_table`, `outbound_deny` and `registry_open` are removed; no script read them, and a config that still has them only gets the unknown-key warning. Proof: `test_every_leaf_declares_a_default`, `test_dead_keys_are_gone`, `test_tz_is_lisbon_everywhere`, `test_required_keys_are_marked` in `claude/plugins/delivery/tests/test_dl500_schema_defaults.py`.

**R5.231** — Schema and code agree (DL500). The code still holds its default constants. `test_schema_defaults_match_code` fails when a schema default differs from the constant the code uses, and `test_config_keys_read_by_scripts_have_a_schema_entry` fails with the key name when a script reads a config key the schema does not list. Neither test calls a model.

**R5.240** — Three callers use the neutral forge functions (DL504). `delivery_watch.py` reads a pull request (`pr_get`) and a run's jobs (`run_get`), and cancels and re-runs runs (`run_cancel`, `run_rerun`), through the neutral functions. `delivery_wake.py` reads pull request bodies, open pull requests and the runs of a commit, and `ci_runs.py` reads the repository, the recent runs and a run's jobs, through the neutral functions. The argument lists, the `--repo` flag, the dry run and the Shell seam are unchanged. Calls that still build raw `gh` arguments stay in `delivery_watch.py`: run lists with `headBranch` and `workflowDatabaseId`, the pull request `createdAt`, `mergeCommit` and `commits` fields, `run view --log-failed`, `pr merge`, `pr update-branch`, `pr create`, `pr list` for adoption and the issue timeline. Proof: `claude/plugins/delivery/tests/test_dl504_forge_callers.py`.

**R5.241** — The forge seam (DL504). `forge.via(runner)` is a context manager: inside it, `forge.run` calls `runner(args) -> (returncode, stdout, stderr)` instead of starting the program, so a caller keeps its own seam (a test Shell, a dry run). `forge.py` also gives `repo_get`, `runs_recent`, `run_jobs`, `pr_bodies`, `prs_open` and `run_names_for`. They are not contract operations (not in `OPERATIONS`). The three copies of `forge.py` stay equal.

**R5.250** — The stop hook and the ledger call the neutral forge operations (DL505, D391 stage 3 piece C2). `hook_stop.py` (the one-CI-per-release check) and `delivery_ledger.py` (smoke, link, plan adoption, stale-train check, branch commit time) no longer build raw `gh` arguments. They call `forge.pr_get`, `pr_merge_info`, `prs_for_head`, `checks_for`, `run_get`, `runs_of`, `run_brief`, `commit_tree` and `commit_date`. Their test seams still answer the same forge arguments, so the results are unchanged. Proof: `test_dl505_neutral_callers.py`.

**R5.251** — `forge.scoped` and the new operations (DL505). `forge.scoped(runner, cwd, timeout, prog)` is a context manager: inside it every start of the host program goes through `runner(args) -> (code, stdout)`, or runs for real with the given `cwd`, `timeout` and `prog`. The new operations (`pr_merge_info`, `commit_tree`, `commit_date`, `runs_of`, `run_brief`, `prs_for_head`) are added after the neutral section, each marked `# DL505`, and the three copies of `forge.py` stay equal.

**R5.252** — `hooklib.forge_call` (DL505). `hooklib.forge_call(root, fn, *args)` runs one neutral operation in `root`, honours `DELIVERY_GH`, and returns None on any failure. The hooks that still build `gh` text move onto it in piece D. No model call.

**R5.260** — Two callers on the neutral forge (DL506, D391 stage 3 piece C3). `session_guard.py` looks up the head branch of a pull request with `forge.pr_head_name`, and `agent_ci.py` reads the dispatch runs of a CI branch with `forge.runs_on_branch` and starts CI with `forge.run_start`. Neither builds `gh` arguments. Behaviour is unchanged. Both functions keep the exit-code rules the callers had: an unreadable answer is "unsure" and the guard or the starter stays safe.

**R5.261** — What stays on raw arguments (DL506). `ci_watch.py`, `cancel_old_run.py`, `train_freeze.py` and `fallback_launch.py` keep their own `gh_json`, `gh_text`, `gh` and `run` seams, because tests replace those seams with raw `gh` output. They already start the host only through `forge.run`. Moving their calls needs those tests to change, which is a later piece.
