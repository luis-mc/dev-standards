---
id: delivery-speed
title: Delivery speed
apps: [luismc-delivery, luismc-project-setup]
topics: [delivery, ci]
status: live
version: 0.25.1
owner: agents
type: explanation
code:
  - claude/plugins/delivery/templates/shared/scripts/delivery/*.py
  - claude/plugins/delivery/templates/shared/.githooks/pre-push
  - claude/plugins/delivery/templates/shared/.githooks/pre-commit
  - claude/plugins/delivery/templates/lifecycle/**
  - claude/plugins/delivery/templates/rust/scripts/delivery/*.py
  - claude/plugins/delivery/references/release-asset-names.md
  - claude/plugins/delivery/tests/test_delivery_*.py
last_verified: 2027-01-02
artifact: feature-delivery-speed.html
---
# Delivery speed

## 1. In one paragraph

Shipped as STACKSPEC 8.0.0 in #47; the first delivery log is in the GitHub release train-2026-10-11-47.

## 2. Why

The owner brought a prompt measured in one product over seven days: 82 releases, 971 workflow runs, 3,039 CI jobs. Its diagnosis matches what dev-standards found about itself (see Feature: Test and validation cost). The problem is not the number of tests. It is that each delivery layer reruns the full suite instead of doing its own share. A finished change also waits for its whole train. Pushes to a train branch keep restarting CI.

- Each change ran the full suite 4 to 6 times: 1 to 3 agent gates, the join gate, PR CI, and a default-branch run on the same tree.
- 56% of CI job-minutes went to cancelled or failed runs, most of the cancels from pushes to a train branch while its CI ran.
- In one traced release, tests ran 51 of the 492 minutes from built to live. The rest was waiting for cargo, restarted CI, and 3 hours queued for the only runner with a required label, which was offline.
- A gate result went stale only because the default branch moved by docs-only commits.
- A packaged program shipped with a worker that never started while every test passed. No test ran the packaged form.

The numbers describe one product. They stay here, not in the specs. The work changes luismc-project-setup (STACKSPEC 13.5 and 13.6, the delivery scripts, the agents rule). It is released as **STACKSPEC 8.0.0** after the TC6 train merges, because it builds on that train's join change (DS45).

## 3. How it works

### The plan (rewritten prompt)

The owner's prompt, reviewed on 11 October and rewritten with the review's fixes and the owner's answers (decisions below). Order matters. Each step builds on the one before. Each row is a speed point. Speed points 1 to 7 carry the IDs DL1 to DL7. These are not DELIVERYSPEC rows (`DL-n`) or task IDs (`DLnnn`).

| Speed point | Change | Settled by the review |
|---|---|---|
| DL1 | **Stale results.** `gate.json` gets `inert_paths` (default `docs/**`; tech-stack-setup adds `<record_dir>/**` when luismc-docs is enabled). `gate_verify.py` keeps a result valid when the base moved only by commits touching inert paths. Rule: R5.1. | The setup writes it. A sibling plugin does not declare it. It is trusted only because the ready PR's CI still tests the real merge. |
| DL2 | **Quick join check.** See R5.2. | Builds on DS45 (TC6). Union plus dependents (D6). |
| DL3 | **Agent rule.** Superseded by DELIVERYSPEC DL-12, the one agent test rule. | Merged with DS45's rule, which is stricter on CI. |
| DL4 | **Gate scope.** Steps already scope by package (`changed`, `changed+dependents`, `widen_on`). New: a lockfile change widens only when it changes an affected package's dependencies. A shared-UI change runs the end-to-end tests of the apps that import the changed files (found from imports, so `e2e_map` becomes optional). `--full` stays. The e2e step widens to the whole suite only on an explicit `--full` (DL389): other widening, such as a lockfile or root config change on a release head, leaves it to the changed UI files and changed specs, and a change with neither needs no e2e. The whole suite runs in CI on the ready PR. Rule: R5.3. | Half of the original point existed already. |
| DL5 | **Build-artifact workflows.** See R5.4. | Extends 7.1.0's `ci_skip_check`. |
| DL6 | **Train freeze.** See R5.5. CI finishes on pass or fail, so fix forward works. A train is abandoned when its ready PR closes unmerged. Late branches ride the next train. | Offline behaviour (D4), override (D9) and a definition of abandoned. |
| DL7 | **Runner health.** Before the ready PR opens, `join.py` checks that an online runner exists for every label the workflow's jobs need, and `ci_watch.py` warns when a job has been queued over 10 minutes with no online runner for its labels. Warnings only. Standard hosted labels count as available. Without admin rights to list self-hosted runners, it says so. tech-stack-setup's runner question warns against a label that only one runner carries, unless a fallback job exists. Rule: R5.6. | Warn, don't block (D5). The single-runner rule moves from generated CI to setup. Generated CI cannot know the runners. |
| DL8 | **Delivery log.** See R5.7. The deploy step adds live. | Release notes (D3). It never commits to main. Live comes from the deploy, not cleanup. |
| DL9 | **Packaged smoke test (a new MUST).** See R5.8. | MUST, so STACKSPEC 8.0.0 (D2). Products that claim 7.x get it as an upgrade item. |
| DL10 | **dev-standards adopts** the delivery log in its own releases and the train freeze on its integration branches. | Dogfood (D7, D8). |

Each delivery-script change gets scenarios and mutants. Versions come from change notes: STACKSPEC 8.0.0, luismc-project-setup major.

Related: [delivery](../delivery/spec.md), [test cost](../test-cost/spec.md). Rules: STACKSPEC 13.5 and 13.6, [DELIVERYSPEC](../../../claude/plugins/delivery/references/deliveryspec.md). Contract: the `CONTRACT.md` beside the delivery scripts.

```mermaid
flowchart LR
  a[Agent branch gate] --> j[Quick join check]
  j --> p[Ready PR opens]
  p --> f[Train freeze: no pushes while CI runs]
  f --> c[CI on the head]
  c --> m[Merge]
  m --> l[Delivery log in release notes]
```

## 5. Functional requirements

**R5.1** — `gate_verify.py` keeps a gate result valid when the base moved only by commits touching `inert_paths` (default `docs/**`).

**R5.2** — `join.py` runs install, build, typecheck and the tests of the union of the branches' affected packages and their dependents. It skips the check when the joined tree equals a trusted branch head. It records per-step times.

**R5.3** — A lockfile change widens the gate only when it changes an affected package's dependencies. Shared-UI changes run the end-to-end tests of the apps that import the changed files.

**R5.4** — Build-artifact workflows run only when the paths that feed them change. They never run for docs-only or record-only merges.

**R5.5** — After the ready PR opens, the pre-push hook refuses pushes to that train branch until its CI finishes or the train is abandoned. Offline, it allows the push and warns. `DELIVERY_FREEZE_OVERRIDE=1` allows a push and says that CI will restart.

**R5.6** — Before the ready PR opens, `join.py` checks that an online runner exists for every label the jobs need. `ci_watch.py` warns when a job has been queued over 10 minutes with no online runner for its labels. Both only warn.

**R5.7** — When the delivery log is on, `cleanup.py` records a branch's finished, joined, CI start, CI end and merged times before it deletes the branch. The switch is the delivery feature's R5.32. The log is appended to the train's release notes. Times are UTC. CI start is the earliest run on the ready PR's branch since the PR was created.

**R5.8** — A product that ships a packaged program has CI start the packaged form. CI exercises every child process (`smoke_packaged.py`, `smoke.json`).

**R5.9** — When all watched runs finish, `ci_watch.py` prints each run's wall time and slowest job. It never changes the exit code.

**R5.10** — The CI workflow templates fail fast and use few jobs (CIR10 L1, L2, L6). In `verify`, the secret scan runs first, then format, lint, typecheck, the boundary check, the codegen drift check, and last the unit and contract tests. Each track's `gate.json` lists its steps in `fail_fast_order`, and the steps run in that order. A Linux workflow has one job per suite family (`verify`, `integration`, `e2e`), never one per tool. A job that only reports is the last step of the last job, with `continue-on-error`, and is never a job of its own. Guard tests in `claude/plugins/delivery/tests/test_delivery_ci.py` fail a template that breaks any of this.

**R5.11** — `speed_probe.py` times a fixed workload (median of 5 runs) and gives a scale: median over the reference time, never below 1. `scaled(ms)` (Python, and `scaled.mjs`) multiplies a timing budget by it; at scale 1 the budget is unchanged. A scale above 3 is a refusal: the probe exits 2, writes state `error` (never `success`), and the budgets are not judged. A bad `DELIVERY_SPEED_SCALE` also refuses. Budgets run in CI only, alone, one probe per job.

**R5.12** — `ci.limits` in `.delivery/config.json` sets `browser_workers`, `integration_workers` and `memory_gib` per CI option. `delivery_config.ci_limits()` returns them with the measured defaults: 2 browser workers and 8.5 GiB.

**R5.13** — `db_per_worker.py` prints (or runs with `psql`) the SQL for one Postgres database per test worker, copied from a migrated template. Names are checked so they cannot carry SQL. Postgres projects only.

**R5.14** — `ci_tool.py tool <name> [--platform P] [--exe NAME] [--dir]` reads `scripts/delivery/tools.json` (env `CI_TOOLS_JSON` overrides the file). A pin is `{"version", "platforms": {<plat>: {"kind", "url", "sha256", "file"?, "bin"?, "bin_dir"?}}}`. Kind `file` downloads once, caches and makes the file executable. Kind `archive` (tar.gz, tar.xz, zip) is verified and unpacked once into `<tool>/<version>/unpacked-<plat>/`; a member that escapes the folder, a link that escapes, or a device is refused. Kind `crate` verifies and unpacks the `.crate`, then builds it once with `cargo install --locked --path <src> --root <tool>/<version>/root-<plat>` (env `CI_TOOL_CARGO` names cargo). Unpack and build go to a unique `.partial` folder that is renamed, so a failure leaves nothing. It prints the absolute path of `bin_dir/<bin>`, of `bin_dir/<exe>` with `--exe`, or of the bin folder with `--dir`. Exit 0 prints the path; 1 is a fetch, checksum, unpack or build failure, or a missing exe or pin; 2 is bad usage. `fetch` and `gitleaks` are unchanged. (DS199)

**R5.15** — `tools_pin.py` has the commands `rustup-init`, `crate` and `entry`; each merges a pin into `tools.json`. The shipped pins are `rustup-init` 1.29.3 (five platforms), `llvm` 20.1.8 (`linux_x64`, `linux_arm64`, `windows_x64`), and `cargo-deny` 0.20.2, `cargo-xwin` 0.23.1 and `sqlx-cli` 0.8.6 (crate sha256, five platforms; see R5.43). Zig 0.17.1 is pinned from the `ziglang` wheels on PyPI (`linux_x64`, `linux_arm64`, `windows_x64`, `darwin_x64`, `darwin_arm64`; sha256 from the PyPI API). Kind `wheel` unpacks the wheel as a zip, refuses a path that escapes, and restores the execute bit stored in the zip entry; `ci_tool.py tool zig` prints `.../unpacked-<plat>/ziglang/zig`. `tools_pin.py entry` accepts `--kind wheel`. Zig is optional for the Linux linker: a system C compiler comes first (D146). (DS199, DS205)

**R5.16** — A gate step in `gate.json` may carry `paths: KEY`. When `scope_map` maps path prefixes to keys, `plan_step` in `delivery_common.py` skips that step if files changed, every changed file lies under some `scope_map` key, and none lies under KEY. An unmapped file, an unknown key or a missing `scope_map` changes nothing. The rust `gate.json` ships the key `rust` only, so a Rust-only change skips JS steps only in a project that adds a `js` key and marks its JS steps `paths: "js"`. (DS201)

**R5.17** — Implements DL-96 (task DL371). Guidance: `references/release-asset-names.md`.

**R5.18** — Implements DL-97 (D105, task DL374) in `hook_pre_tool.py`.

**R5.19** — Implements DL-98 (D104, task DL374) in the shipped templates and `delivery_doctor.py`. `ci.jobs.<id>.fail_fast` is `never-on-release` (default), `never` or `on`.

**R5.20** — After a red run, the next head's run of a test job runs the tests that failed plus the tests of code changed since that run's head (`rerun_tests.py`, task DL375). The failure list comes from the previous run's test report, else its log, for pytest and unittest, vitest and jest, Playwright, go test, cargo test and cargo nextest. It runs the whole job when `ci.jobs.<job-id>.rerun` is `"whole"` (default `"failed+changed"`), the previous run was cancelled or timed out, a valve changed (lockfile, toolchain file, workflow file, a CI script under `scripts/delivery` or `scripts/ci`, a `ci_scope.py` full-run path), the failure list cannot be read, or a changed file maps to no test. After a green run nothing changes. A narrowed green run is not the merge gate; the ready PR's full CI is.

**R5.21** — Implements DL-99 (task DL376) in `test_guardrails.py`, which scans the repository without running a test. `fast_guards.py` runs it on every push.

**R5.22** — `ci_watch.py` never cancels a red run by default (D105, DL-97, task DL378). On the first failed job it prints the job at once, waits until every job of the head's runs has completed, then prints every failed job with its failed steps and exits 1. `ci_watch.cancel_on_red: true` or `--cancel-on-red` cancels only a train head whose failed job or step matches `ci_watch.blocking_job_re` (default `setup|install|lockfile|build|checkout`); any other failure warns and waits. This replaces the DL306 default.

**R5.23** — The shipped workflow templates and this repository's workflows set `timeout-minutes` of 30 or less on every job that runs steps (G2; DL379). `artifact-prune.yml` runs on its daily schedule and by hand only, never after another workflow (DL-22), and keeps the newest artifact of each name. In `spec-lint.yml` the gate mutation pass and the mutation flags of the cleanup and change-note suites never run on a pull request: only the nightly workflow runs them, and pull requests run the scenarios with `--no-mutants` (G6). A project with a job above 30 minutes splits it.

**R5.24** — `delivery_watch.py` cancels an older run of a train branch only when all hold (D105, task DL381): a run of the same workflow exists for the newer head, the newer head commit's author and committer are not bots (login ending in `[bot]`, or `github-actions`; a push by the workflow token starts no run to replace the cancelled one), and the older run has no failed job yet, unless `ci_watch.cancel_on_red` is true. A failed `gh` lookup cancels nothing. Each skip adds a `ci.cancel_skipped` ledger event with the run id and the reason `no_newer_run`, `bot_head`, `red_run` or `unknown`; a real cancel keeps `ci.cancel_superseded`. `runner_plan.cancel_replaced_runs` still switches the whole step.

**R5.25** — Stale trains in `.delivery/ledger.json` are closed, not nagged about (task DL382). No train is recorded without a branch head: an empty name, `None` or a detached `HEAD` is refused. The Stop hook never tells a PR-less train to merge; one DL-03 line names the PR-less trains and the command `delivery_ledger.py close <id> --reason ...`. When the hook or `delivery_ledger.py show` runs, an open train with no `merged_at` whose PR is merged, or whose branch is gone from the remote with no open PR (and is older than a day), becomes state `closed` with reason `merged-elsewhere` or `branch-gone`. It costs one `gh` call per train, at most five trains per run, and a live result is cached for six hours. If `gh` or `git` fails, nothing changes. `delivery_ledger.py close <id> --reason TEXT` closes one train; `close-stale --before YYYY-MM-DD --reason TEXT [--dry-run]` closes every open train last updated before the date and prints each. The Stop output has at most one line per rule, with a count and the PR numbers, for example `DL-18 not smoke-tested (3): PRs 166, 172, 176`.

**R5.26** — Implements DL-LC1 (task DS235c). The contract names the verbs, the state object, the fake update server and the allowed state moves.

**R5.27** — Implements DL-LC2 and DL-LC3 (task DS235c).

**R5.28** — Implements DL-109, DL-110 and DL-111 in `claude/plugins/delivery/templates/lifecycle/os/` (LC-8 to LC-21, LC-29, LC-33). The scripts also check tray, boot and pairing.

**R5.29** — Implements DL-112 and DL-125 in `lifecycle_release_check.py` (DS269; LC-32).

**R5.30** — Implements DL-113 in `lifecycle_optout.py` and the session hook (LC-27).

**R5.31** — `fast_guards.py` runs the guard `docs-index-fresh` on the pushed tree when the push changes a `docs/` file (DL452, D407). It runs the docs plugin's `docs_index.py check`, found the way the join finds docs scripts, and fails when `docs_index.py build` would change a generated doc. The failure names `docs_index.py build` and the stale files. It writes nothing. It skips with one line when the push changes no `docs/` file, the project has no `docs/docs.json`, or the docs plugin is not installed. The agent brief template makes `docs_index.py build`, then `docs_check.py --strict`, the last step before every push.

**R5.33** — A push to the default branch skips CI when the squash merge has the same tree as the pull-request head and every workflow run on that head passed (D408, task DL453). The first step of the `decide` job runs `same_tree_pass.py`: it finds the merged pull request with `gh api repos/<repo>/commits/<sha>/pulls`, compares `<sha>^{tree}` with the head's tree, and requires every run on the head sha to be completed with `success`, with this workflow's `pull_request` run among them. Then it prints `same tree as PR #N at <sha>`, `decide` outputs `skip=true`, and the other jobs are skipped by their `if:`, so the required checks report green. A different tree, no pull request, more than one and none merged as this commit, a run that is not green or missing, a `gh` error or any doubt runs the full CI. The step is `continue-on-error`; a crash leaves `ci_skip_check.py` to decide. `delivery_doctor.py` fails (`same-tree`) when an installed `ci.yml` with `decide` lacks the step or the script. Contract: `CONTRACT.md` (`same_tree_pass.py`).

**R5.34** — Every CI workflow skips draft pull requests and gates pushes to the default branch (D409, task DL455). A workflow with a `pull_request` trigger has a draft guard on each job: a job-level `if` with `!github.event.pull_request.draft` or `github.event.pull_request.draft == false`, or a `needs` on a guarded gate job. A workflow with a `push` trigger that reaches the default branch runs `same_tree_pass.py` or `ci_skip_check.py`, unless `ci.same_tree_allow` in `.delivery/config.json` lists it (publish workflows; default `package.yml`, `release.yml`). `ci.draft_guard_allow` lists pull-request workflows that may run on drafts. `delivery_doctor.py` check `workflow-guards` fails with one line per workflow and the fix; with no `.github/workflows` it is skipped with the reason. The workflows the plugin installs pass. Contract: `CONTRACT.md` (`### DL455`), DELIVERYSPEC DL-134.

**R5.35** — The CI report adds three figures (DL513, D446). `ci_run_times.py` writes gate time per job (the latest end of its `needs` minus the run start; the `needs` come from the workflow file), the cache fallback count (warning annotations that carry the constant `FALLBACK_MARKER`, `delivery-cache: fallback`, which a fallback path prints as `::warning::delivery-cache: fallback <what>`) and the max/mean time ratio of every sharded job (job names ending in `K/N`). All three go into `ci-run-times.json` and the job summary. The script still never fails the run.

**R5.36** — `shard_balance.py check` fails an unbalanced shard set (DL514, D449). It reads the shard ratios of `ci-run-times.json`, prints max/mean per sharded job and exits 1 when one is above `ci_report.shard_ratio_max` (default 1.35, D450), strict on every run. `update` still refreshes the weights from the last timing artifact.

**R5.37** — A run that should upload a timing artifact and did not is reported (DL517). When a run has sharded jobs and no artifact whose name holds `timings`, the CI report prints a `::warning::` line and sets `timingArtifact.missing`. An unreadable artifact list gives no warning.

**R5.38** — The shard check does not pass blind (DL532). A job name needs a trailing `K/N` to count as a shard. `ci_report.sharded_jobs` in `.delivery/config.json` lists globs of job names that are sharded without `K/N` (`e2e shard *`); they are grouped for the ratio. `ci_run_times.py` lists jobs that look sharded (`<group> N`, two or more) but match nothing under `shardUnparsed`, and prints a `::warning::`. `shard_balance.py check` warns, and still exits 0, when sharded jobs are configured or detected and none was parsed. `delivery_doctor.py` check `shard-names` warns per matrix job with a `shard`, `index` or `part` axis and no `K/N` in its name.

**R5.39** — The default `ci_report.shard_ratio_max` is 1.35 (D450), still checked per run. Balanced shards of about 8.5 minutes, with a per-shard standard deviation of 1.0 to 1.5 minutes, put 16% of runs above 1.25.

**R5.40** — A run is not graded when its shards are not a full set (DL532). `ci_run_times.py` writes `shardSkipped` with the reason when a shard failed, was cancelled or timed out, when the run is a rerun (attempt above 1), or when the dispatch was narrowed to failed tests (env `CI_RERUN_FAILED_ONLY`). `shard_balance.py check` prints `skipped: <reason>` and exits 0.

**R5.41** — `delivery_doctor.py` check `run-times-shape` warns when an artifact named `ci-run-times` (a local `ci-run-times.json`, else the newest one found with `gh`) lacks `wallSeconds`, `jobs` or `shards` with numeric ratios, since `shard_balance.py check` cannot read it. It never fails.

**R5.42** — Implements DL-135 (task DL554, D456) in `large_files.py`, which `fast_guards.py` runs on a push and `.githooks/pre-commit` runs on a commit. It reads only the files the commit or push adds or changes, never the history. It refuses a file over `large_files.max_kb` (default 5120 KB) and a build-output binary or archive that `.gitignore` misses, unless a `large_files.allow` glob matches; a Git LFS pointer passes. The full rule is R13.96b of the delivery spec.

**R5.43** — The rust CI templates compile each target once (DL591). The rust `ci.yml` has no `cargo check` step: `cargo clippy --all-targets` covers the same targets, so the gate step `typecheck` is gone from the rust `gate.json` and `lint` is its required step. `sqlx-cli` has no official prebuilt binary, so the integration job builds it once from a pinned, checksum-verified crates.io source (`tools.json` entry `sqlx-cli`, `tools_pin.py crate sqlx-cli <version> --bin sqlx --cargo-args "--no-default-features --features postgres"`) with `ci_tool.py tool sqlx-cli --dir`, and caches the built binary: the tool cache on self-hosted runners, `actions/cache` on GitHub-hosted ones. It is no longer `cargo install`ed from the index each run. A crate entry may carry `cargo_args`, added to `cargo install`. Proof: `test_ds201_rust_workflows.py`, `test_dl187_ci_templates_integration.py`, `test_ds199_tool_fetch.py`.

**R5.44** — The ts workflows restore the pnpm store on a pull request without saving it (DL591). Where setup-node skips its cache on a pull request (DL553), a pull request runs `actions/cache/restore` with the key setup-node writes on a push run, so it starts warm and writes nothing. Proof: `test_dl147_workflow_needs.py`.

## 6. Non-functional requirements

**R6.1** — Every script is Python standard library only and exits 0 pass, 1 failed, 2 usage, 3 join conflict, 4 timed out. `ci_watch.py` and `join.py` also exit 5 (the delivery feature's R5.56 and R5.57).

**R6.2** — The freeze and the log never block on a GitHub outage. They allow the work and warn.

## 7. Design

The scripts live in `luismc-delivery` (`templates/shared/scripts/delivery/`). Its installer writes them into a product. `gate.json` (per track) holds `inert_paths`, steps and `widen_on`. `.delivery/` holds results and logs. `CONTRACT.md` has the details.

## 8. Failure modes

| Dependency | Fails | Why |
|---|---|---|
| GitHub unreachable for the freeze | open, warns | Work must not stop for an outage (D4). |
| Runner list needs admin rights | open, says so | Warnings only (D5). |
| Release notes API fails | log falls back to head-only figures | The log is a report. |
| Stale gate result | closed | An untrusted result never passes. |

## 9. How it is proven

| Requirement | Test |
|---|---|
| R5.1, R5.2, R5.3, R5.5 | `claude/plugins/delivery/tests/test_delivery_gate.py` |
| R5.4, R5.8 | `claude/plugins/delivery/tests/test_smoke_packaged.py`, `tools/template_build_check.py` |
| R5.6, R5.9, R5.10 | `claude/plugins/delivery/tests/test_delivery_ci.py` |
| R5.7 | `claude/plugins/delivery/tests/test_delivery_cleanup.py` |
| R5.11, R5.12, R5.13 | `claude/plugins/delivery/tests/test_delivery_speed.py` |
| R5.17 | `claude/plugins/delivery/tests/test_dl371_versioned_asset_names.py` |
| R5.18, R5.19 | `claude/plugins/delivery/tests/test_dl374_red_run_finishes.py` |
| R5.20 | `claude/plugins/delivery/tests/test_dl375_rerun_narrowing.py` |
| R5.21 | `claude/plugins/delivery/tests/test_dl376_test_guardrails.py` |
| R5.22 | `claude/plugins/delivery/tests/test_dl378_ci_watch_red_finishes.py` |
| R5.23 | `claude/plugins/delivery/tests/test_dl379_templates_guardrails.py` |
| R5.24 | `claude/plugins/delivery/tests/test_dl381_cancel_superseded.py` |
| R5.25 | `claude/plugins/delivery/tests/test_dl382_ledger_stale.py` |
| R5.26, R5.27 | `claude/plugins/delivery/tests/test_ds235c_conformance.py` |
| R5.28 | `claude/plugins/delivery/tests/test_ds235d_os_steps.py` |
| R5.29, R5.30 | `claude/plugins/delivery/tests/test_ds235d_release_optout.py` |
| R5.31 | `claude/plugins/delivery/tests/test_dl452_docs_index_guard.py`, `claude/plugins/delivery/tests/test_brief_template.py` |
| R5.33 | `claude/plugins/delivery/tests/test_delivery_ci.py` (`same_tree_*`, `workflow_checker_detects_each_defect`), `claude/plugins/delivery/tests/test_doctor.py` |
| R5.34 | `claude/plugins/delivery/tests/test_dl455_workflow_guards.py`, `claude/plugins/delivery/tests/test_doctor.py` |
| R5.35, R5.36, R5.37 | `claude/plugins/delivery/tests/test_dl513_ci_report.py` |

## 10. Decisions

| ID | Question | Chosen | Date |
|---|---|---|---|
| D1 | Rewrite the pasted delivery prompt with the review’s fixes and queue it after TC6? | Rewrite and queue | 2026-10-11 |
| D2 | Point 7, a smoke test of the packaged program: MUST or SHOULD? | MUST, STACKSPEC 8.0.0 | 2026-10-11 |
| D3 | Point 8: where is the delivery log kept? | Release notes | 2026-10-11 |
| D4 | Point 4: what does the pre-push hook do when it cannot reach GitHub? | Allow and warn | 2026-10-11 |
| D5 | Point 5: no online runner for a job’s labels before the ready PR opens? | Warn, don’t block | 2026-10-11 |
| D6 | Point 3: which tests run at the join when branches affect overlapping packages? | Union plus dependents | 2026-10-11 |
| D7 | Should dev-standards adopt the delivery log in its own releases? (asked as one multi-select question) | Yes | 2026-10-11 |
| D8 | Should dev-standards adopt the train freeze? (same multi-select question) | Yes | 2026-10-11 |
| D9 | Point 4: how is the train freeze overridden on purpose? | Env variable, logged | 2026-10-11 |
| D10 | dev-standards is public: create a public GitHub release per train for the delivery log? | Yes, public releases | 2026-10-11 |
| D11 | Install the train freeze in this repo’s own git hooks? | Yes | 2026-10-11 |
| D12 | Merge this release on green CI without asking again? | Merge on green | 2026-10-11 |
| D13 | Turn hooks on here (core.hooksPath .githooks), which also activates the pre-commit secret check? | Yes, both hooks | 2026-10-11 |
| D14 | How should the runner load gate be reinstalled, now that PowerShell refuses unsigned scripts for the runner's account? | Runner account only | 2026-10-26 |
| D15 | Stop train-cleanup creating a GitHub release on every merge to main? | Stop release per merge | 2026-10-26 |
| D16 | Fix ci_watch.py: right default workflow, repeated gh errors fail instead of green? | Fix ci_watch.py | 2026-10-26 |
| D17 | DELIVERYSPEC Source cells named after another project's memory notes: make generic or keep? | Make them generic | 2026-10-26 |
| D18 | Commit the uncommitted artifacts record and docs/drafts? | Commit both | 2026-10-26 |
| D19 | docs/drafts/delivery-inventory.md is an older copy of DELIVERYSPEC full of another project's paths and rules: what happens to it? | Delete it | 2026-10-26 |
| D20 | The ledger never marks a finished cloud agent done. Close it from branch signals, from a session check, or both? | Both: branch signals first (DL-32a), the session check only as the fallback | 2026-11-02 |

Decisions in MADR form: [0032](../../architecture/decisions/0032-delivery-speed-plan.md), [0033](../../architecture/decisions/0033-packaged-smoke-test-must.md), [0034](../../architecture/decisions/0034-delivery-log-in-release-notes.md), [0039](../../architecture/decisions/0039-generic-ci-speed-for-products.md).

## 11. Not built yet

Nothing from the plan is open. Late branches ride the next train by design.

## 12. Code map

Source: claude/plugins/delivery/templates/shared/scripts/delivery/
Source: claude/plugins/delivery/templates/shared/.githooks/pre-push
Source: claude/plugins/delivery/templates/lifecycle/

## Versions

Written by the release fold. Do not edit by hand.

| Version | Date | Release | What changed | Tasks |
|---|---|---|---|---|
| 0.25.1 | 2027-01-02 | RELEASE-269 | The CI secret scan reads the commits a push or pull request added and fails closed to full history; a nightly full scan ships for every track (delivery R5.371). | DL592 |
| 0.25.0 | 2027-01-02 | RELEASE-267 | R5.43 and R5.44: the rust CI templates drop cargo check beside clippy and pin sqlx-cli (source build, checksum, cached binary); pull requests restore the pnpm store without saving. | DL591 |
| 0.24.1 | 2026-12-17 | RELEASE-261 | D462: the smoke gate runs the whole e2e suite when a UI path changed and the specs cannot be named. | DL567 |
| 0.24.0 | 2026-12-17 | RELEASE-257 | The push guard fast_guards.py also refuses a large file or a build-output binary (R5.42). | DL554 |
| 0.23.4 | 2026-12-15 | RELEASE-255 | The removed-test WARN (test_budget.py --dup-check, D445) is gone; D452 supersedes it (delivery R5.212, R5.364). | DL550 |
| 0.23.3 | 2026-12-10 | RELEASE-253 | join.py --into X --create starts a stale X from the default branch, or refuses when X has its own commits; change_notes.py check --staged ignores what a merge of the default branch brings in (delivery R5.363). | DL543 |
| 0.23.2 | 2026-12-10 | RELEASE-251 | same_tree_pass.py prints its lines as 'same-tree check:' so the pre-commit secret pattern scan passes (delivery R5.341); the skip decision is unchanged. | DL540 |
| 0.23.1 | 2026-12-10 | RELEASE-248 | Tests no longer leave a delivery_wake writer or delivery_watch process on a temp root. The test helper sets DELIVERY_NO_SPAWN, and a last-running guard test fails when one is left. | DL530 |
| 0.23.0 | 2026-12-10 | RELEASE-249 | R5.36 default 1.35 (D450); R5.38 to R5.41: shard check no longer passes blind (ci_report.sharded_jobs, unparsed warning, doctor shard-names), skipped runs, run-times-shape doctor warning. | DL532 |
| 0.22.1 | 2026-12-09 | RELEASE-245 | The CI scope scripts write their outputs through ci_output.py (delivery R5.302); no behaviour change. | DL522 |
| 0.22.0 | 2026-12-09 | RELEASE-246 | R5.35: ci_run_times.py adds gate time per job, the cache fallback count (marker `delivery-cache: fallback`) and the max/mean shard ratio to ci-run-times.json and the job summary.<br>R5.36: shard_balance.py check prints max/mean per sharded job and fails above ci_report.shard_ratio_max (default 1.25, new config key).<br>The PR test-budget line runs by default (timing file paths default in config-schema.json) and a removed test warns without a Dup-test line (D448, D445).<br>R5.37: the CI report warns when a run with sharded jobs uploaded no timing artifact. | DL513, DL514, DL516, DL517 |
| 0.21.8 | 2026-12-09 | RELEASE-241 | Cross-reference: delivery now ships test_budget.py (delivery R5.190 to R5.194), a test-minute budget check. | DL495 |
| 0.21.7 | 2026-12-08 | RELEASE-236 | join.py carries only a branch's own commits past a squash-merged PR (delivery R5.108).<br>The test guardrails step skips gitignored paths (R5.120 of the delivery spec). | DL480, DL481 |
| 0.21.6 | 2026-12-08 | RELEASE-233 | Shorter static session text (DL475); rules keep their meaning. | DL475 |
| 0.21.5 | 2026-12-08 | RELEASE-230 | The watcher's close pass (watcher.auto_close) records cleanup and smoke for merged PRs; tests cover it. | DL467 |
| 0.21.4 | 2026-12-08 | RELEASE-228 | Token plan: quiet hours cost no model turn (daily fail-safe, script overdue sweep, --status, publisher module, cloud reader). | DL460 |
| 0.21.3 | 2026-12-08 | RELEASE-229 | Tracker: a release merged into another no longer needs the registry edited by hand. | DL465 |
| 0.21.2 | 2026-12-08 | RELEASE-227 | Wake: a cloud run's result is read by the session on a CHECK RUN line; shared-branch agents are watched by their row.<br>Wake status file, status line segment and Watcher pane join the delivery plugin. | DL458, DL459 |
| 0.21.1 | 2026-11-29 | RELEASE-217 | R5.17 to R5.19, R5.21 and R5.26 to R5.30 cite their DL rows and keep only this repository's detail (D359). R5.18 drops the clause about the removed cancel_joined_runs.py. | DS337 |
| 0.21.0 | 2026-11-29 | RELEASE-216 | change_notes.py is a thin caller of docs_fold.py with the same command line and exit codes; alone it runs its own code (D357).<br>Front matter apps lists luismc-delivery and luismc-project-setup (D371). | DS333, DS335 |

Older rows are in [history.md](history.md).
