# luismc-delivery

## At a glance

- **What you get:** Delivery rules for a repository that opts in with `.delivery/`: a ledger, hooks, and a watcher that pushes trains and merges per `watcher.merge_mode`.
- **Install:** `/plugin marketplace add luis-mc/dev-standards`, then `/plugin install luismc-delivery@dev-standards`.
- **First command:** `/luismc-delivery:delivery-onboard` (it starts in warn mode, so nothing is blocked)
- **Turn off:** `/plugin disable luismc-delivery@dev-standards`, or set `enforcement.mode` to `warn` in `.delivery/config.json`.

## What it does

It enforces delivery rules in a repository that opts in with a `.delivery/` folder. Without `.delivery/` the delivery hooks do nothing.
Hooks keep a ledger (`.delivery/ledger.json`) of trains, CI runs, agents, installs, publishes and owner questions, and block a turn or a tool call that breaks a rule.
A background watcher pushes the next train, opens its pull request and merges it at green CI, per `watcher.merge_mode`. The rules are in DELIVERYSPEC (`references/deliveryspec.md`).

The rules name no CI tool. The GitHub Actions adapter (`adapters/github-actions/`) is the one shipped today. It holds the GitHub commands, paths and settings (DELIVERYSPEC section 7). Another CI service needs its own adapter.

## Install

```
/plugin marketplace add luis-mc/dev-standards
/plugin install luismc-delivery@dev-standards
```

On Claude Code 2.1.275 or later, one step also works: `/plugin install luismc-delivery --marketplace luis-mc/dev-standards`.

Then, in a project that has no `.delivery/` yet, run `/luismc-delivery:delivery-onboard`. It writes the config in warn mode, so nothing is blocked at first.

## Requirements

- Python 3.11 or newer, on `PATH` as `python3` or `python`. The scripts use the standard library only. On Windows, `pip install tzdata` so the time zone loads.
- git: the hooks read branches and pushes, and the watcher pushes trains.
- gh, signed in: the hooks read pull requests and CI runs, and the watcher opens and merges pull requests.
- Git Bash on Windows: every hook command runs through bash.

## What it adds

- Skill `/luismc-delivery:delivery-onboard`: turns the rules on in warn mode for a project that has none. It asks the merge mode, then writes `.delivery/`.
- Skill `/luismc-delivery:delivery-ci-setup`: guided CI setup for Options 1 to 4. It asks every question, writes `.delivery/config.json`, installs the CI files and runs the doctor.
- Hooks: PreToolUse, PostToolUse, PostToolUseFailure, UserPromptSubmit, Stop and SessionStart (listed below).
- Scripts: the ledger (`delivery_ledger.py`), the watcher (`delivery_watch.py`), the config check (`delivery_config.py`), the doctor (`delivery_doctor.py`) and the CI tools.
- Templates: the delivery scripts and CI files that `delivery_ci_install.py` and tech-stack-setup write into a project.

## What it runs and sends

Every hook does nothing in a project without `.delivery/`, and starts no python there (`hooks/entry.sh` walks up for the folder with bash builtins, DL-140); except the design-edit guard: it acts in any project that has `docs/design-system/`.

| Event | Script | What it does |
|---|---|---|
| PreToolUse (Bash, PowerShell, Agent, RemoteTrigger, AskUserQuestion, Write, Edit, MultiEdit) | `hook_dispatch.py pre_tool` | Runs `hook_pre_tool.py`: denies a call that breaks a delivery rule, with the rule ID and the fix, every fault of a launch at once; fills a missing model or effort. It reads the ledger only when a check needs it. It may run `gh run view` (read-only). For Edit, MultiEdit and Write it also runs `hook_design_edit.py`: in a project with `docs/design-system/`, it warns on the first edit that adds CSS or a hand-made UI part to app code in a turn, and denies a repeat. |
| PostToolUse and PostToolUseFailure | `hook_dispatch.py post_tool` | Runs `hook_post_tool.py`: records pushes, pull requests, merges, installs, agent launches, artifact publishes and questions in the ledger. It never blocks. The shell recorder is async and starts only for a command that names git, the host CLI, msiexec, schtasks or ci_watch. Runs `hook_test_cost.py` for Write, Edit and MultiEdit: the test cost lint on a test file the agent just wrote, findings as context, silent when clean. No model. |
| UserPromptSubmit | `hook_dispatch.py prompt` | Runs `hook_post_tool.py` (marks questions answered, stamps the owner's prompt), `hook_prompt_notes.py` (says the saved notes once) and `hook_design_edit.py` (clears the design-edit count for the turn). |
| Stop | `hook_dispatch.py stop` | Runs `hook_stop.py`: blocks the end of a turn while the ledger or the last reply breaks a rule, at most `enforcement.block_ceiling` times for the same findings. It may run `gh` read-only calls. Also `hook_design_edit.py`. |
| SessionStart | `hook_dispatch.py start` | Runs `hook_session_start.py`: adds a ledger summary and the question rules to the session, lists merged pull requests with `gh pr list` (read-only), starts the watcher in the background when no watcher has a fresh heartbeat, and stops a hung or older one by its recorded process ID. Then `hook_cloud_setup.py`. |
| SessionStart, Stop (async, `asyncRewake`) | `hook_wake.py` | Starts the wait for wake news from code (DL-142). News arrives as a system reminder. Does nothing when the pane module wakes the session. |
| (part of `start`) | `hook_cloud_setup.py` | In a cloud session only, runs the project's `scripts/delivery/cloud_setup.sh` when it exists. |

Files it writes, all in the project unless noted:

- `.delivery/ledger.json`, the ledger.
- `.delivery/hook-state.json`, the per-session loop limit.
- `.delivery/blocks.log`, when `enforcement.log_every_block` is true, and one line per hook error.
- `.delivery/ci-runs.json`, written by the watcher for Full Progress.
- A small design-edit count file in the system temp folder.

Network calls:

- The hooks run `gh` read-only calls to api.github.com.
- The watcher runs `git push` and `gh` calls to github.com and api.github.com. It pushes train branches, opens pull requests, merges a green pull request when `watcher.merge_mode` is `auto`, pushes the release fold commit to the default branch when `watcher.release_fold` is true, and cancels or re-runs CI runs per `runner_plan`.
- Nothing else is sent.

## Turn it off or remove it

- Turn the rules to warnings: set `enforcement.mode` to `warn` in `.delivery/config.json`.
- Turn one check off: list its ID in `checks_off` in `.delivery/config.json`.
- Turn every hook off for a shell: `CLAUDE_DELIVERY_HOOKS=off`.
- Stop the watcher: stop its process. Its process ID is in the `watchers` rows of the ledger.
- Turn the plugin off: `/plugin disable luismc-delivery@dev-standards`.
- Remove: `/plugin uninstall luismc-delivery@dev-standards`. Delete `.delivery/` to remove its files from a project.

## Details

| Script | What it does |
|---|---|
| `hook_*.py` | Stop, PreToolUse, PostToolUse, SessionStart hooks; `hooks/hooks.json` starts them through `hook_dispatch.py` (one per event) and `hooks/entry.sh` |
| `delivery_launch_plan.py` | `--task <ID>`: before a launch, the siblings, caps, cloud or PC, measured eta and a ready `delivery` block (DL-147) |
| `delivery_ledger.py` | the ledger `.delivery/ledger.json` |
| `delivery_watch.py` | background watcher: pushes the next train, opens its PR (or adopts the one open PR of a train pushed by hand), merges at green, tidies CI runs |
| `delivery_progress.py` | task statuses from the ledger and git, no model (DL-136, DL-138): `drift` lists rows that disagree, `sync` writes Built or Live in one locked call; the watcher runs the same step |
| `rules/clarifying-questions.md` | the canonical question rules (Q-1..Q-5); SessionStart injects them every session |
| `rules/test-cost.md` | four test-cost rules; SessionStart injects them. Detail in `references/test-cost-guidance.md` |
| `delivery_config.py validate` | checks `.delivery/config.json` against `references/config-schema.json` |
| `delivery_doctor.py` | self-check: config valid, gh signed in, tz loads, hooks registered, ledger writable |

## Watching agents with no tokens

`scripts/delivery_wake.py` is the one watcher. It checks every 5 minutes with git and gh, writes `.delivery/state/wake-status.txt` and `wake-status.log` after each check,. It cannot read a cloud run, so for an open cloud agent with no verdict it prints `CHECK RUN` (every `wake.cloud_check_min`, default 12) and the session reads the run once. The status line segment and the Watcher side pane (`/delivery-watcher` toggles it, 50 columns, Escape closes) only read the status file: they run no checks and use no model tokens.

## Machine limits

The plugin no longer owns machine limits, runner hooks or CI slots. Another project owns them. The plugin keeps tasks, trains, when a CI run starts, how finished CI is detected, merge, the watcher and the Stop hook.

## `.delivery/config.json`

Every key is optional. The defaults keep the plugin's first behaviour. Unknown keys warn. `_` keys are comments. Check it with

```
python3 scripts/delivery_config.py validate --root .      # exit 0 valid, 1 errors, 2 unreadable
python3 scripts/delivery_doctor.py                        # exit 0 all ok
```

An example:

```json
{
  "tz": "Europe/Lisbon",
  "enforcement": { "mode": "block", "block_ceiling": 3, "log_every_block": true },
  "watcher": { "push_trains": true, "open_prs": true, "merge_on_green": true },
  "runner_plan": { "cancel_replaced_runs": true, "hold_dependabot_during_train": true }
}
```

| Key | Default | Effect |
|---|---|---|
| `enforcement.mode` | `block` | `warn` shows findings and denials as a message and blocks nothing |
| `enforcement.block_ceiling` | 3 | the same findings block a session this many times, then the turn ends |
| `stop_repeat_limit` | `block_ceiling` | the Stop hook stops blocking a finding after it blocked this many turn ends in a row with no change to the ledger fields it depends on; 0 = never limit |
| `cleanup_command`, `smoke_command` | unset | the project's commands (`{pr}` = PR number) that the DL-14 and DL-18 messages name before the recording command |
| `smoke_workflow` | `Production smoke` | the workflow `delivery_ledger.py smoke` looks for |
| `smoke.required`, `smoke.reason` | `true`, unset | `{"required": false, "reason": "ships an installer, no production deploy"}` makes DL-18 not applicable: no warning, no watcher smoke step, `delivery_ledger.py smoke` says so. The reason is required and shown by the doctor |
| `enforcement.log_every_block` | false | append every block to `.delivery/blocks.log`: time, hook (`stop`/`pre-tool`), rule id, message (tab separated) |
| `watcher.push_trains` | true | push the next joined train |
| `watcher.open_prs` | true | open its ready PR; the body carries `.delivery/docs-summaries.md` (written by `join.py`) when present |
| `watcher.merge_mode` | `auto` | `auto`: merge on green. `manual`: the owner merges and the watcher never merges. The hooks refuse a session's `gh pr merge` in both modes (DL-03) |
| `watcher.release_fold` | false | after a merge, fold the change notes on the default branch in a temporary clone and push the fold commit `Release RELEASE-n: fold change notes`, never forced. A failure pushes nothing and is said once by the Stop hook (DL-133) |
| `watcher.release_fold_commands` | `python3 scripts/delivery/change_notes.py fold` when that file exists | the fold commands; `{release}` = RELEASE-n, `{pr}` = PR number. A project may add a feature-spec fold and a docs index rebuild |
| `watcher.release_fold_config` | unset | the `--config` path of the default fold command |
| `watcher.merge_on_green` | true | `gh pr merge N --merge --match-head-commit SHA`, never `--auto`, only when the head is unchanged since the green run |
| `watcher.merge_result` | `warn` | a green PR whose head is behind its base has an untested merge result (DS259). `warn`: print one line and merge as before. `update`: run `gh pr update-branch` and merge only after CI is green on the new head. GitHub's merge queue does the same, but only for organization-owned repositories |
| `watcher.infra_retry` | false | when a run failed for an infrastructure reason (runner lost, startup failure, a failure before any project step, or a log line in `infra_retry_patterns`), re-run the failed jobs once and record a `ci.retry` event. A test failure is never retried (DS260) |
| `watcher.infra_retry_patterns` | `Hash Sum mismatch`, `Could not resolve host`, `TLS handshake timeout`, `502 Bad Gateway`, `The operation was canceled` | log texts that mark a failed step as infrastructure |
| `deploy.serial` | false | releases deploy one after another; Full Progress then shows a release waiting on every earlier open release whose train merged first. A project with serial deploys sets it once |
| `runner_plan.cancel_replaced_runs` | true | cancel CI runs of a head a newer push replaced |
| `runner_plan.hold_dependabot_during_train` | true | cancel, then re-run, non-train CI runs while a train's CI runs |

Accepted alternative spellings: `watcher.merge_method: "merge"` or `merge_flag: "--merge"` (plus `never_auto_merge: true`). The plugin's earlier names (`caps`, `runners[]`, `watcher_interval_s`, ...) are unchanged.

**Recording the smoke and the cleanup (DL-14, DL-18).** The Stop hook reads `cleaned_at` and `smoke.state` of the train row, which only the ledger writes. Project scripts (`cleanup.py`, `delivery_log.py live`) may not write them, so the plugin has its own commands. The DL-14 and DL-18 messages name the project's configured command, then these:

```
python <plugin>/scripts/delivery_ledger.py smoke --pr N [--run <id|url>]
python <plugin>/scripts/delivery_ledger.py cleaned --pr N
```

**Recording an agent's ETA (DL-30).** The Stop hook blocks when an agent was launched without an ETA breakdown. Record it with `python <plugin>/scripts/delivery_ledger.py agent-eta <agent id or task> --setup N --work N --checks N [--basis TEXT] [--root R]`. It takes any open agent (queued, running, pushed or stalled), by routine id, run session id or task, and sets its `eta` (total, breakdown, basis, due = started + total) under the ledger lock and prints it. `--root` works before or after the subcommand. It exits 1 when no open agent matches. One launch that left a routine row and a run session row is merged into one row. The `delivery` block may also carry the one-line form `eta: setup 5 + work 60 + checks 10 = 75 min`. Separate `setup:`, `work:`, `checks:` lines win when both exist.

`smoke` uses `gh` to find the newest `Production smoke` run (`smoke_workflow`) on the PR's merge commit (or the run you pass): success records `smoke {state: pass, at, run}` and `live_at` on every row with that `pr`; a failed run records `fail` and exits 1; a missing or unfinished run records nothing and exits 1. `cleaned` checks with `git ls-remote` that the train's branch and its cargo branches are gone from `origin` and with `git worktree list` that no worktree holds them, then records `cleaned_at` on every row with that `pr`; otherwise it lists what is left and records nothing. Both write through the ledger lock, touch only those fields and add an event. CI fields are never touched.

**Loop limit (`stop_repeat_limit`).** `.delivery/hook-state.json` keeps, per session, each finding's key plus the ledger fields it depends on (the train's or agent's row). The same unchanged finding blocks that many turn ends (3). After that, later turn ends are not blocked for it. One notice per session says it is still open and names the command. A change to those fields, or a new finding, starts the count again. It matters for findings that only the owner or an outside step can clear: DL-14, DL-18, DL-03, DL-02, DL-76 and DL-63. Findings you can clear by acting now (DL-33 watcher heartbeat, DL-30 and DL-32 agent checks, DL-31 and DL-64 wording, Q-2) are limited the same way, but each rewrite or fix changes the finding, so they keep blocking as before.

**Questions (Q-5).** `AskUserQuestion` is denied when this session's agents are still running and a question batch was already asked within `question_window_min` (default 60) since the owner's last prompt: park the question until the wave reports, then ask everything at once. Allowed when every running agent has `blocked_on: "owner"`, when the owner's latest prompt asked for questions ("ask me questions"), or for dialogs issued within `question_batch_sec` (default 90) of the previous one (several dialogs in one message, Q-1). `checks_off: ["Q-5"]` switches it off.

`tz` must load through zoneinfo. Where tzdata is missing (Windows: `pip install tzdata`), the validator and the doctor fail, and the ledger warns on stderr instead of quietly using UTC.

## Green trains, measured durations and one CI per release

- **DL-31** no longer flags measured durations (`took`, `saves`, `costs`, `each`...), a sentence listing two or more durations, or a sentence whose bullet already carries a clock time or the dependency. `ready in about 5 minutes` and `takes about 1 hour` about future work are still flagged.
- **DL-03** a train is green only when every workflow in `watcher.ci_workflows` (default `["ci.yml"]`) completed with `success` on the PR head commit. `ci_watch.py` passing no longer sets green; the watcher does, and revokes green when a required run is running again.
- **DL-76** one CI per release. `pr_proven_jobs` in `.delivery/config.json` lists the job names the release PR proves (globs ok), e.g. `["Windows tests", "test-*"]`. After the merge the Stop hook finds the PR's merge commit, and when its tree equals the PR head tree it flags every such job that ran on the default branch. Rule: "A release runs CI once: nothing after the merge re-runs what the release PR proved on the same tree; only publish, deploy and production smoke run on the default branch." Off while `pr_proven_jobs` is empty.

## Branch gate order (DL-84)

The branch gate runs the always-on guards, then typecheck + lint of the touched packages and their dependents, then the test steps. A time limit never skips lint or types. `gate_verify.py` refuses a result where they did not run. The generated pre-push hook runs them too.

## CI-gate path (opt-in, DL-80..83)

For a project whose agents are gated by CI on their branch instead of a full local gate. Nothing changes for a project that does not opt in. The scripts live in this plugin (`templates/shared/scripts/delivery/`). The project's patterns live in `scripts/delivery/ci-scope.json`. This plugin carries the rules, the spec and the brief:

- **Agents** run the tests of what they touch and the fast guards, push, and write a `CODE DONE` line in their report. `agent_ci.py` merges the branch onto its base (`--base`, default the target of `origin/HEAD`, else `origin/main`; a release branch while a train is open) into a two-parent commit on `ci/<task>` and starts one `workflow_dispatch` CI run per branch head; that run is the gate. A conflict is reported by file and starts nothing; `cleanup.py --pr N` removes the `ci/<task>` refs. The manual run plans `origin/<default>...HEAD`.
- **Caps** (DL-38): defaults cloud 50, local 3, total 53; a project's `.delivery/config.json` `caps` overrides them.
- **Orchestrator** joins urgent work at code push (`join.py --ci-gate`) and sizes ETAs from coding time plus the branch CI run. A CI plan script that a helper imports has no top-level `await`.
- **CI scope** (`ci_scope.py`): release PR full; CI files only, the CI tests and a named smoke set; root configuration full; else affected.
- **Run times**: the last job writes the artifact `ci-run-times` (repository variable `CI_RUN_TIMES=true`).
- **E2E (DL-86..DL-89)**: an agent that changes UI code runs the e2e specs of the screens it changed (`scripts/delivery/branch_gate.py --e2e-only`) before CODE DONE. The gate records them, `gate_verify.py` and `agent_ci.py` refuse a UI branch without the record, the pre-push hook refuses an unrun e2e fix, and the launch check needs the brief line "run the e2e specs of the screens you change" (or "no UI change").
- **Brief**: `references/agent-brief-template.md`; `brief_markers` entries may be lists (`["one affected gate", "CI is the gate"]`).

## CI options (DL15)

CI can run in four ways (the owner's Option 1 to 4). The owner picks one for each OS (linux, windows, macos). Config values exist for Options 1 to 3; Option 4 is the `ci.fallback` block on an Option 1 OS. There is no default: `/delivery-ci-setup` asks every question and writes the config, and running it again changes the choice.

| Option | Config value | Runs on |
|---|---|---|
| 1 | `self-hosted` | GitHub Actions on your own self-hosted runners, on any machines you run |
| 2 | `github-hosted` | GitHub Actions on GitHub's runners |
| 3 | `cloud` | Claude cloud sessions (no Actions, no webhooks) |
| 4 | `self-hosted` plus `ci.fallback` | Own runners first, a fallback after X minutes of runner wait (`ci.fallback`: `options`, `after_min`, optional caps, `cloud`, `hosted`) |

0. Onboarding: in a project with no `.delivery/`, run `/delivery-onboard` (engine `scripts/delivery_onboard.py --merge-mode auto|manual`). It writes the config in warn mode, so nothing is blocked, and the ledger. It never overwrites a config.
1. Guided: run `/delivery-ci-setup` (engine `scripts/delivery_ci_setup.py`). It writes `ci.options`, `ci.fallback`, `ci.limits`, the runners and the files, and prints the by-hand list. By hand: ask the owner, per OS. Record it: `python3 scripts/delivery_ci.py set --os linux --option 1|2|3` (`show`, `unset` also exist). It writes `ci.options` in `.delivery/config.json`.
2. Write the CI and delivery files: `python3 scripts/delivery_ci_install.py install --track ts|go|rust|dotnet --root .` (`update` later). The files come from `templates/`. tech-stack-setup calls this at the end of its setup. The command never commits.
3. The product gives a shard table, `scripts/delivery/ci-shards.json` (format: `ci-shards.example.json`).
4. Option 1: list the runners in `runners`, one entry per machine. Option 3: set `ci.cloud.repo`, `ci.cloud.status_token_env` and `ci.cloud.branches`; the owner creates a statuses-only token and puts it in the cloud environment under that name.
5. `python3 scripts/delivery_doctor.py` reports the `ci` check. For Option 1 it names each machine it found and the by-hand steps to add another.

### Add a second runner (Option 1)

One runner of a label is the first bottleneck. A job that waits more than X minutes (the CI watch warns at 10) means: add a runner with the same label on another machine, any machine you run. A plugin cannot do it; it needs a person on that machine. Print the steps for that machine's OS:

```
python3 scripts/delivery_ci.py add-runner --os linux|windows|macos --labels self-hosted,linux
```

The steps: get the token on GitHub, unpack the runner, run `config.sh` (`config.cmd` on Windows) with the same labels, install it as a service, add the machine to `runners`, run the doctor.

Rules: `docs/features/delivery/spec.md` section 13. File formats: `templates/shared/scripts/delivery/CONTRACT.md`, "CI options".

## CI runs for Full Progress (DL31, D48)

`scripts/ci_runs.py collect --root .` writes `.delivery/ci-runs.json` (git-ignored). The artifacts plugin draws it as the `CI runs` section of Full Progress.

```
python3 scripts/ci_runs.py collect --root . [--repo owner/name] [--slot-log PATH]
```

- **Runs and steps** come from `gh api` (`actions/runs`, `actions/runs/{id}/jobs`). Finished runs are kept in the file, so only new runs cost a jobs call.
- **Why** is the trigger: ready PR, push to the default branch, agent branch, schedule, re-run, or a fallback with its wait.
- **Where** is the runner kind (`pool`, `windows`, `hosted`, `cloud`) and its name. For a cloud fallback the name is the holder of the `ci-claim` marker.
- **Slot wait** comes from the machine layer's `slot-log.jsonl` (the folder of `DELIVERY_MACHINE_DIR`, else the machine default). A missing log means a wait of 0.
- **Fallback in** uses `ci.fallback.after_min` in `.delivery/config.json`. Without it the file says the time is unknown.
- `delivery_watch.py` runs the collector each tick, at most once a minute. A failure leaves the old file and never fails the tick.
- Schema: `docs/guides/shared-self-hosted-runners.md` section 12.5. One optional field is added to a finished run: `slot_start_s`, and `fallback: true` for a run that lost its claim.

Test: `python3 -I -m unittest discover -s claude/plugins/delivery/tests -t claude/plugins/delivery/tests -p "test_ci_runs.py"` (fixtures in `tests/fixtures/ci_runs/`).

## Tests

```
python3 -I -m unittest discover -s claude/plugins/delivery/tests -t claude/plugins/delivery/tests
python3 -I claude/plugins/delivery/tests/test_delivery_hooks.py
```

The suites with their own CI step (gate, cleanup, change notes, CI, hooks and the other `test_delivery_*.py`) run on their own, for example `python3 -I claude/plugins/delivery/tests/test_delivery_gate.py --no-mutants`. They add no cases to discover.


## Trust

`.delivery/config.json`, `gate.json` and `smoke.json` are code: they choose scripts and shell commands that run with your rights. Trust them only after review.
