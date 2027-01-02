# Delivery scripts: contract

The scripts that implement STACKSPEC §11.2, §13.1 (default-branch skip), §13.5
and §13.6 in a generated repository. Every script is Python 3.11+, standard
library only, and runs the same on Linux, macOS and Windows (Git Bash or
PowerShell). This file is the contract the scripts, their tests and the skills
are built against; change it first, then the code.

## Where things land in a generated repository

Sources named `templates/...` are in `luismc-delivery` (`claude/plugins/delivery/templates/`) and are written by
`delivery_ci_install.py install|update --track <track>`. Sources named `tooling/...` are in `luismc-project-setup`
(`tech-stack-setup/assets/tooling/`): repo tooling only (formatters, linters, `.gitattributes`, the `pre-commit`
hook, language guard tests). tech-stack-setup and claude-setup carry no CI or delivery logic: they call the installer
(DL15, DL172). Moved to delivery in DL172, written at the same project paths as before: `.githooks/pre-push`,
`.githooks/commit-msg`, `.delivery/config.json` and the `session_guard.py` entry in `.claude/settings.json`.

| Repository path | Source in this plugin | Owner |
|---|---|---|
| `scripts/delivery/branch_gate.py` | `templates/shared/scripts/delivery/` (`luismc-delivery`) | gate |
| `scripts/delivery/gate_verify.py` | same | gate |
| `scripts/delivery/e2e_push_check.py` | same (called by the `pre-push` hook: refuses a push of changed e2e specs that were not run and passed; DL-88, DS35) | gate |
| `scripts/delivery/gate_push_check.py` | same (called by the `pre-push` hook: refuses a push after a failed or stale gate result; DL546) | gate |
| `scripts/delivery/fast_guards.py` | same | gate |
| `scripts/delivery/join.py` | same | gate |
| `scripts/delivery/agent_setup.sh` | same | gate |
| `scripts/delivery/cloud_setup.sh` | same (cloud sessions: fetches the pinned dev-standards checkout, installs gitleaks from `tools.json`, prints `DEV_STANDARDS_SCRIPTS`; DS296) | gate |
| `scripts/delivery/delivery_common.py` | same (shared helpers: git, JSON, gate.json loading) | gate |
| `scripts/delivery/ci_watch.py` | same | ci |
| `scripts/delivery/fallback_launch.py` | same (Option 4: measures shard waits, starts the cloud or hosted fallback once per shard over X; `sweep` is the hourly routine; `launch` starts one by hand; DL24) | ci |
| `scripts/delivery/fallback_run.py` | same (what a fallback job runs: HEAD check, claim last, shard, one status; DL24) | ci |
| `.github/workflows/ci-fallback.yml` | `adapters/github-actions/shared/workflows/ci-fallback.yml` (hosted fallback, started only by `workflow_dispatch`) | ci |
| `routines/ci-fallback-watch.json` | `templates/shared/routines/` (template of the hourly safety-net routine; never created by a script) | ci |
| `scripts/delivery/train_freeze.py` | same (called by the `pre-push` hook) | gate |
| `scripts/delivery/ci_skip_check.py` | same | ci |
| `scripts/delivery/same_tree_pass.py` | same (DL453: first step of `decide`; imports `ci_skip_check.py`) | ci |
| `scripts/delivery/reach_check.py` | same | ci |
| `scripts/delivery/secret_scan_range.py` | same (DL592: prints the `gitleaks git --log-opts` value for the CI secret scan: `<base>..HEAD` for the commits a push or pull request added, or `HEAD` (full history) for a new branch, a zero or missing base, a force push, a shallow clone, an empty range, a `.gitleaks.toml` change in the range or any error; always exit 0) | ci |
| `scripts/delivery/test_cost_lint.py` | same (DL494: lints test files for cross-product loops, time waits and missing time limits; warn only unless `--strict`; no model. DL545: findings listed in `scripts/delivery/test-cost-baseline.json`, which the installer writes once, do not fail until their line changes) | ci |
| `scripts/delivery/cleanup.py` | same | cleanup |
| `scripts/delivery/artifact_prune.py` | same | ci |
| `scripts/delivery/shard_balance.py` | same (balanced test shards from a timings file; `update` refreshes it from a runner's JSON report; DS9) | ci |
| `scripts/delivery/area_select.py` | same (changed paths + the project's area map -> the jobs and test areas a change needs; DS9) | ci |
| `scripts/delivery/ci_scope.py` | same (changed paths + the project's scope rules -> `full`, `ci-smoke`, `rust-release` or `affected` and the named smoke set; a manual run plans `origin/<default>...HEAD`; DELIVERYSPEC DL-80, DS26) | ci |
| `scripts/delivery/ci-scope.json` | `templates/ts/scripts/delivery/` (release PR pattern, `full_files`, `ci_files`, `docs`, `smoke`, `agent_ci`; the project edits it; deleting it opts out) | ci |
| `scripts/delivery/agent_ci.py` | same (starts one `workflow_dispatch` CI run per agent branch head when its report has a `CODE DONE` line; that run is the agent's gate; DL-81, DS26) | ci |
| `scripts/delivery/ci_run_times.py` | same (the last CI job: wall time and per-job queue/run times as a job summary and the artifact `ci-run-times`; report only; DL-82, DS26) | ci |
| `scripts/delivery/test_budget.py` | same (two per-test timing files, base and head: tests and test-minutes per spec file, WARN on growth, the PR-body line `tests: N (+d), test-min: M (+d) vs main`, `--strict` hard cap unless `Test-cost:`; config `test_budget`; DL495) | ci |
| `scripts/delivery/ci-areas.json`, `scripts/delivery/ci-timings.json` | `templates/ts/scripts/delivery/` (the area map and the shard timings; the project edits them) | ci |
| `.github/workflows/nightly-full.yml` (ts only) | `adapters/github-actions/ts/workflows/nightly-full.yml` | ci |
| `scripts/delivery/delivery_log.py` | same | cleanup |
| `scripts/delivery/smoke_packaged.py` | same | ci |
| `scripts/delivery/run_suite.py` | same (declared suites, named cases, per-machine times in `.delivery/suite-times.json`; STACKSPEC 13.8) | gate |
| `scripts/delivery/session_guard.py` | same (Claude Code PreToolUse hook for Bash: test guard and ready-PR guard; exit 2 refuses; STACKSPEC 13.8) | gate |
| `scripts/delivery/suites.json` | per product (`suites`: name, `full`, `cases` with `{cases}`, `full_args`, `ci_step`, `measure`); or `.claude/suites.json`, or `$SUITES_JSON` | gate |
| `scripts/delivery/smoke.json` | `templates/<track>/scripts/delivery/smoke.json` | ci |
| `.github/workflows/package.yml` | `adapters/github-actions/<track>/workflows/package.yml` | ci |
| `.github/workflows/secret-scan-full.yml` | `adapters/github-actions/shared/workflows/secret-scan-full.yml` (DL592: full-history gitleaks every night and on `workflow_dispatch` (a `.gitleaks.toml` change is caught by `secret_scan_range.py` in the run that carries it, which then reads full history); no `continue-on-error`; a red run is a failed scheduled run, visible like `nightly-full.yml`) | ci |
| `.github/workflows/train-cleanup.yml` | `adapters/github-actions/shared/workflows/train-cleanup.yml` | cleanup |
| `.github/workflows/artifact-prune.yml` | `adapters/github-actions/shared/workflows/artifact-prune.yml` | ci |
| `scripts/delivery/tools.json` | same | gate |
| `scripts/delivery/gate.json` | `templates/<track>/scripts/delivery/gate.json` | gate |
| `.githooks/pre-push` | `templates/shared/.githooks/pre-push` (`install` moves a different existing hook to `pre-push.local`; DL172) | gate |
| `.githooks/pre-commit` | `templates/shared/.githooks/pre-commit` (runs `large_files.py --staged`, then `pre-commit.local`; DL-135) | gate |
| `.githooks/commit-msg` | `templates/shared/.githooks/commit-msg` (acts only when `.delivery/config.json` sets `no_attribution`; DL172) | gate |
| `.delivery/config.json` | `templates/shared/.delivery/config.json`, written without its `_` keys; written when absent, never overwritten, also by `update` (DL172) | gate |
| `.claude/settings.json` | not copied: `delivery_ci_install.py` merges the `session_guard.py` PreToolUse entry for `Bash`; other entries stay; added once (DL172) | gate |
| `.gitattributes` | `tooling/shared/.gitattributes` (LF for scripts and hooks) | gate |
| guard starter, TS | `tooling/ts/guards/*.guard.test.ts`, run by the Vitest `guard` project in `vitest.config.ts` | gate |
| guard starter, Go | `tooling/go/guards/` | gate |
| guard starter, Rust | `tooling/rust/crates/guards/`, a member crate; add `crates/guards` to the workspace `members` | gate |
| guard starter, .NET | `tooling/dotnet/tests/Guards/`; add the project to the solution | gate |
| `e2e/quarantine.json` (ts only) | `tooling/ts/e2e/quarantine.json` | ci |
| `.github/workflows/ci.yml` | `adapters/github-actions/<track>/workflows/ci.yml` | ci |
| `scripts/delivery/cloud_shard.py` | `templates/shared/scripts/delivery/` (CI option c: runs one shard in a cloud session and writes its result JSON; starter, see "CI options") | ci |
| `scripts/delivery/shard_table.py`, `scripts/delivery/shard_guard.py` | same (DL19: resolves the shard table to test files per shard; the guard that every test file is in exactly one shard and every shard fits its limits) | ci |
| `scripts/delivery/cloud_status.py` | same (CI option c: lists the heads that need shards and posts the results as commit statuses; starter) | ci |
| `scripts/delivery/pass_records.py` | same (inputs key and pass records: a shard whose inputs already passed is skipped; see "Pass records") | ci |
| `scripts/delivery/affected_targets.py` | same (DL-125: which lifecycle targets a change affects, from `inputs` in lifecycle.json; `lane`, `unmapped`, `scaffold`) | ci |
| `scripts/delivery/ci-shards.json` | per product (the shard table, see "CI options"; `ci-shards.example.json` is the format) | ci |
| `scripts/delivery/speed_probe.py`, `scaled.mjs` | `templates/shared/scripts/delivery/` (speed probe and `scaled(ms)` for timing budgets, see "Speed probe") | ci |
| `scripts/delivery/db_per_worker.py` | same (one Postgres database per test worker from a template; Postgres projects only) | ci |

`.delivery/*` (local results and step logs) is added to the generated `.gitignore`, with `!.delivery/config.json`: the config is shared policy and is committed.

Repository setting, applied by tech-stack-setup (GitHub Actions adapter: with
`gh api -X PATCH repos/{owner}/{repo} -F delete_branch_on_merge=true`): the
host deletes a merged pull request's head branch. `train-cleanup.yml` covers
the branches that setting cannot see (drafts merged into an integration branch).

Exit codes are shared by every script: `0` pass, `1` checks failed or result not
trusted, `2` usage or configuration error, `3` join stopped at a conflict, `4`
timed out. A script never exits 0 when it could not decide.

## `gate.json` (per track)

```json
{
  "schema": 1,
  "track": "ts",
  "default_branch": "main",
  "setup": ["pnpm install --frozen-lockfile"],
  "timeout_minutes": 30,
  "packages": {"kind": "pnpm-workspace"},
  "widen_on": ["package.json", "turbo.jsonc", ".github/", "scripts/delivery/"],
  "lockfile_scope": "pnpm-importers",
  "inert_paths": ["docs/**"],
  "ui_paths": ["apps/web/", "apps/admin/", "packages/ui/"],
  "steps": [
    {"name": "typecheck", "scope": "changed+dependents",
     "run": "pnpm turbo run typecheck --continue --filter=...[{base}]",
     "run_full": "pnpm turbo run typecheck --continue",
     "requires": ["turbo"], "fallback": {"run": "pnpm run typecheck", "requires": ["script:typecheck"]}},
    {"name": "lint", "scope": "changed+dependents",
     "run": "pnpm turbo run lint --continue --filter=...[{base}]",
     "run_full": "pnpm turbo run lint --continue",
     "requires": ["turbo"], "fallback": {"run": "pnpm run lint", "requires": ["script:lint"]}},
    {"name": "unit", "scope": "changed+dependents",
     "run": "pnpm vitest run --project unit --passWithNoTests {affected_dirs}",
     "run_full": "pnpm vitest run --project unit"},
    {"name": "guards", "scope": "always", "pre_push": true,
     "run": "pnpm vitest run --project guard"},
    {"name": "secret-scan", "scope": "always", "pre_push": true,
     "run": "gitleaks git --log-opts={base}..HEAD --redact --no-banner"},
    {"name": "e2e", "scope": "ui-changed",
     "run": "pnpm exec playwright install chromium && pnpm exec playwright test"}
  ]
}
```

- `required_steps` (optional, default `["typecheck", "lint"]` limited to the steps
  the file defines): steps a trusted result must have run. Order is enforced when
  gate.json loads: every step that is not `always`-scoped and not required comes
  after the last required step, so the order is always-on guards, then
  typecheck + lint, then unit / integration / e2e (STACKSPEC 13.5, DL-84). A
  required step is never skipped because the time limit is used up (one that starts
  with the limit spent gets 10 minutes), and `gate-result.json` records `required_steps`. `gate_verify.py`
  refuses a result in which a required step is absent or was skipped for a reason
  that does not start with `no ` (`no package changed`, `no ui_paths change`).
  Steps with `"pre_push": true` also run in the pre-push hook: the template marks
  `typecheck` and `lint` that way, and they skip themselves (`no package changed`)
  on a documentation-only push.
- `scope`: `always` runs every time; `changed` and `changed+dependents` run
  `run` with placeholders filled, or `run_full` when the gate is widened (or
  `--full`), and are skipped (outcome `skip`) when no package changed;
  `ui-changed` runs only when a changed file is under a `ui_paths` prefix or the
  gate is widened.
- `when_changed` (optional, DL304): a non-empty list of path patterns, matched
  like `widen_on` entries. The step runs only when a changed file matches one;
  otherwise it is skipped with the reason `no change under when_changed (...)`.
  It narrows the step's `scope`; it never widens it. A step without it is
  unchanged. A time-limited run still runs the step when its paths changed.
- `requires` (optional, DL539): a non-empty list of what the step's `run` needs. An entry
  `script:NAME` needs a `NAME` script in the root `package.json`; any other entry is a tool
  that must be on `PATH` or in the root `node_modules/.bin` (what `pnpm <tool>` finds). It is
  checked after `scope` and `when_changed` decide the step runs. When an entry is missing,
  the step's `fallback` runs; with no `fallback` (or one whose own `requires` are missing)
  the step is skipped, not failed, with one line: `no <what> in this repository (step
  skipped, not failed)`. That reason starts with `no `, so `gate_verify.py` accepts it for
  a required step. A step without `requires` is unchanged.
- `fallback` (optional, DL539, needs `requires`): `{"run": ..., "requires": [...]}`, the
  command used when the step's `requires` are not met, for both scoped and widened runs
  (no placeholders are needed). The TS template's `lint` and `typecheck` need `turbo` and
  fall back to the repository's own `pnpm run lint` / `pnpm run typecheck`, so a
  repository without turbo runs its own scripts, or skips the step when it has none.
- `widen_on` entries: one ending in `/` is a path prefix; one containing `*` is a
  glob over the full path; anything else is a root-level file only (a nested
  `package.json` does not widen). Per-package lockfiles use globs (`*go.sum`,
  `*packages.lock.json`).
- `local_gate` (optional, default `full`; DS264, DL-12): `smoke` makes the local gate run
  only the suites of the touched areas. A `ui-changed` step (the e2e suite) runs only when
  its specs can be named (`e2e_map` or the dependency graph); when a UI path changed and they
  cannot be named, it runs the step's full command (`run_full`, else `run`) with the reason
  `smoke gate: specs not derived, whole e2e suite` (D462). Only a gate with no UI change skips
  e2e. `branch_gate.py` prints one line saying CI is the one full run for the other suites. `--full` still runs
  everything. `full` changes nothing.
- `lockfile_scope` (optional, default `widen`): how a lockfile change is scoped.
  `widen`: the lockfile is whatever `widen_on` says (an entry there widens the gate
  to every package; a gate.json written before this key keeps working, and a
  lockfile still listed in `widen_on` widens whatever the scope says).
  `pnpm-importers`: `pnpm-lock.yaml` is compared with its version at the base; each
  entry of its `importers:` section whose text differs is a package whose
  dependencies changed, and that package counts as changed (its steps run scoped,
  its dependents are affected, a ui package triggers `ui-changed`). The gate
  widens instead when the change cannot be pinned to a package: the root importer
  (`.`) changed, the lockfile differs only outside `importers:` (a transitive
  resolution), or the lockfile was added or removed. `per-package`: the lockfiles
  live next to their package (`go.mod`/`go.sum` per Go module, `packages.lock.json`
  per .NET project), so they are not `widen_on` entries and a change makes just
  that package changed; a root-level file such as `go.work` or `go.work.sum`
  still widens. Per track: `ts` pnpm-importers; `go` and `dotnet` per-package;
  `rust` widen, because `Cargo.lock` is one file for the workspace and mapping
  its changed entries to the crates that depend on them needs a dependency graph
  the gate does not build, so any change to it widens. (The older `lockfiles`
  array is unrelated: it only lists extra files `join.py` may resolve.)
- `fail_fast_order` (optional, shipped by every track): the step names, cheapest first
  (secret scan, change notes, guards, lint, typecheck, unit, e2e). The shipped `steps` run in
  this order so a cheap failure ends the gate before a costly test starts. Nothing reads the key
  at run time; a guard test over the templates checks the order.
- `inert_paths` (optional, default `["docs/**"]`): globs (same rules as
  `widen_on`) for paths whose change cannot affect what a gate result tested.
  `gate_verify.py` keeps a result valid across a move of the base that touches only
  these paths. tech-stack-setup writes the key into each track's `gate.json`; when
  luismc-docs is enabled it adds `docs/artifacts/**` only if `docs/**` is not
  already listed, and the default already covers it.
- `env` (optional, per step): an object of names to string values added to the
  environment of that step's command, e.g. `"env": {"CI": "true"}` for a test
  runner whose timeouts depend on it. Inline `VAR=x cmd` does not work in
  `cmd.exe`; this does everywhere.
- Placeholders: `{base}` (base commit sha), `{changed_dirs}` (space-separated
  package directories that changed, POSIX paths relative to the root),
  `{affected_dirs}` (the changed directories plus every workspace package that
  depends on one of them, directly or not; computed from each `package.json` in a
  `pnpm-workspace`, equal to `{changed_dirs}` for the other kinds). Use
  `{affected_dirs}` for a test command that must also run the tests of the
  packages that import the change; a tool with its own dependency filter
  (`turbo --filter=...[{base}]`) does not need it. When the gate is widened both
  placeholders are every package.
- `packages.kind`: `pnpm-workspace` (globs under `packages:` in
  `pnpm-workspace.yaml`), `go-modules` (dirs holding `go.mod`), `cargo-workspace`
  (`[workspace] members` in `Cargo.toml`), `dotnet-sln` (project dirs of the
  `.sln`). Tracks without per-package filtering use the same command for `run`
  and `run_full`; the changed set still decides `changed` scopes and e2e.
- A guard test is selected by convention, per track: TS a Vitest project named
  `guard`; Go tests named `TestGuard*`; Rust tests named `guard_*`; .NET
  `Category=Guard`.
- `pre_push: true` marks the steps `fast_guards.py` runs.
- `always_on_guards` (optional list, DL307): project guards that are not gate steps, such as
  the boundary check (dependency-cruiser) or a guard test. Each is
  `{"name": ..., "command": ..., "inputs": [globs]}`. `fast_guards.py` runs, after the
  `pre_push` steps, each guard with an input glob that matches a file changed since the
  base, one at a time, with its time printed. Others are skipped with one line each.
  Globs: `*` stays in one directory, `**` crosses directories; `["**"]` always runs. A failed
  guard fails the run with its name and the tail of its output. Without the key, nothing
  changes.
- `setup`: commands that install dependencies from the lockfile in frozen mode
  (`pnpm install --frozen-lockfile`, `go mod download` with `-mod=readonly`
  builds, `cargo fetch --locked`, `dotnet restore --locked-mode`).
  `branch_gate.py` runs them, in order, as its first step, named `setup`; a
  stale lockfile fails there, and so does an install killed for memory (exit code 137; the fix is a larger pool cap or fewer parallel jobs). `agent_setup.sh` and `join.py` run the same
  commands. Never a non-frozen install: a branch that changes dependencies
  commits the regenerated lockfile.
- `timeout_minutes` (optional, integer >= 1, default 30): the wall-clock limit
  for one `branch_gate.py` run, setup included.
- Temporary agent docs (DOCSPEC R10.3): after the last merge `join.py` runs the luismc-docs `docs_work.py strip --apply` when that plugin is present (`$LUISMC_DOCS_WORK`, the plugin cache, or the marketplace checkout), commits the removal, and records each report summary in `join-result.json` (`docs_summaries`, `docs`) and `.delivery/docs-summaries.md` for the ready pull request body; without the plugin it skips and says so.
- Join conflicts and last steps (DL444): `join.py` resolves a merge conflict in a generated doc (`docs/index.html`, `docs/llms.txt`, `docs/features/index.md`, `docs/docs-map.json`, `docs/architecture/decisions.md`, `docs/reference/`, any `review-visuals/index.html`) by taking the integration branch's side, and one in `docs/**/CHANGES.md`, `docs/features/*/spec.md` or `docs/design-system/next-version/*.md` by a union merge. Any other conflicting file aborts that branch's merge and is named. The last steps of a full join are: strip `docs/work`, build the docs index, rebuild the next-version gallery (when `docs/design-system/next-version` exists) and run `docs_check.py --strict` on a detached HEAD, as CI sees it. A failing strict check exits 1 and pushes nothing. A step whose script is not in the project is skipped with a printed reason.
- Task PRs after the push (DL449): once the join has pushed the integration branch, it closes the open pull request of each joined task branch through the host contract (GitHub Actions adapter: `gh pr close`) (no comment, branch kept; cleanup deletes it after the release). It never closes a pull request based on the default branch. A forge failure prints `join: could not close PR for <branch>: <reason>` and changes neither the exit code nor the push. `join-result.json` lists them under `closed_prs`.
- DL480: `join.py` carries only a branch's own commits when the branch is built on a squash-merged PR head (`git rebase --onto`), and with `--create` prints that a pnpm worktree with no `node_modules` needs `pnpm install --frozen-lockfile`; `.delivery/config.json` `join_pnpm_install: true` runs it (default false).
- `join_guards` (optional, boolean, default `true`): whether `join.py`'s light check also runs
  the `pre_push` steps (`fast_guards.py`). A step's optional `"join": true|false` adds it to,
  or drops it from, that check (default: `typecheck` and `lint` are in, the rest out).
- .NET has one `typecheck` step (build with warnings as errors, analyzers
  included) and no separate `lint` step.
- Lockfiles `join.py` recognises: `pnpm-lock.yaml`, `package-lock.json`,
  `yarn.lock`, `go.sum`, `go.work.sum`, `Cargo.lock`, `packages.lock.json`, plus
  an optional `lockfiles` array in `gate.json`.

## `tools.json`

`{"gitleaks": "8.30.1"}` — the exact scanner versions CI installs (8.19 or newer,
for `gitleaks git`). `ci.yml` and `agent_setup.sh` read the same file, so the
gate and CI run the same scanner.

## Result: `gate-result.json`

```json
{
  "schema": 1,
  "kind": "branch-gate",
  "branch": "AR5-artifactspec",
  "head": "<40-hex sha>",
  "base": "<40-hex sha>",
  "base_ref": "origin/DS6-agent-delivery",
  "widened": false,
  "partial": false,
  "changed_dirs": ["apps/web"],
  "steps": [
    {"name": "setup", "outcome": "pass", "seconds": 6.0, "command": "pnpm install --frozen-lockfile",
     "reason": null, "exit_code": 0, "log": ".delivery/logs/setup.log"},
    {"name": "typecheck", "outcome": "pass", "seconds": 41.2, "command": "pnpm turbo ...",
     "reason": null, "exit_code": 0, "log": ".delivery/logs/typecheck.log"}
  ],
  "required_steps": ["typecheck", "lint"],
  "pass": true,
  "timed_out": false,
  "ui_changed": true,
  "e2e_only": false,
  "e2e": {"required": true, "step": "e2e", "outcome": "pass", "selection": "affected",
          "specs": ["e2e/checkout.spec.ts"], "changed_specs": []},
  "started_at": "2026-10-10T10:12:03Z",
  "finished_at": "2026-10-10T10:19:47Z",
  "tool": "branch_gate.py 1"
}
```

`outcome` is `pass`, `fail` or `skip`. `reason` says why a step was skipped or
failed; `exit_code` is the command's exit code; `command` is null for a skipped
step. `log` is the step's combined output, relative to the root (absent for a
skipped step). `pass` is true only when no step failed, the `setup` step passed,
at least one other step ran, and `timed_out` is false. `timed_out` is true when
the time limit stopped the gate.
`widened` is true when a `widen_on` entry changed or `--full` was given. A run
with `--only` or `--skip` is `"partial": true`: it is written to
`.delivery/gate-result.json`, never published, and never trusted by
`gate_verify.py`. Written to `.delivery/gate-result.json`.

**Publishing.** The result travels as a ref, never as a commit on the branch and
never as a pull-request comment: a parentless commit whose tree holds only
`gate-result.json`, at `refs/gate-results/<branch>`, force-pushed to the remote.
One ref per branch, so parallel agents never contend.

**Trust rule** (`gate_verify.py`): a result is trusted when `head` equals the
branch's current head on the remote, `base` equals the current head of the branch
it joins, `pass` is true and `partial` is not. `--allow-older-base` relaxes the second condition
to "`base` is an ancestor of the current head" (used by `join.py`, which runs its light check
on the joined head unless its tree equals a trusted joined branch's tree).

**Inert moves of the base.** Without `--allow-older-base`, a `base` that is not the
current head still passes when it is an ancestor of the current head and the
difference between them (`git diff --name-only base current`) touches only
`inert_paths`. The net difference decides, so a merge commit counts by its diff
and a change made and reverted inside the range counts as nothing. The verdict
gets `"inert_commits": N` (the commits in `base..current`; `null` otherwise) and
the output says `base moved only by inert commits: N`. A base that is not an
ancestor (a rewound branch) is stale as before. `--strict-base` turns the
exception off. The exception is safe because the ready pull request's CI still
tests the real merge, and it SHOULD be used, not required.

## Command lines

```
branch_gate.py [--base-ref REF] [--full] [--only a,b] [--skip a,b] [--no-publish]
               [--keep-going] [--no-setup] [--timeout-minutes N]
```
`--base-ref` defaults to `origin/<default_branch>`; the base commit is
`git merge-base HEAD <base-ref>`.

- **Setup first.** Runs `gate.json`'s `setup` commands as the step `setup`
  before any other. When it fails, every other step is `skip` with reason
  `setup failed`, and the summary names the two usual causes: a stale lockfile, or an install killed for memory (exit code 137 comes first).
  `--no-setup` skips it and makes the run partial (never trusted), for repeated
  local runs.
- **Fail fast.** Stops at the first failed step; the steps after it are `skip`
  with reason `an earlier step failed`. `--keep-going` runs every selected step
  (a failed setup still stops the run). `--fail-fast` is still accepted and
  does nothing.
- **Time limit.** `--timeout-minutes` overrides `timeout_minutes` (default 30).
  When the limit is reached, the running step's whole process tree is killed
  (a new process group on POSIX; `taskkill /T /F` on Windows), that step is
  `fail` with reason `timed out after N min`, the rest are `skip` with reason
  `gate timed out`, `timed_out` is true, the result is written and published,
  and the exit code is 4.
- **Logs.** Each step's combined output goes to the terminal and to
  `.delivery/logs/<step>.log`. A failed step prints
  `FAIL <step>: <reason> (exit N, Ns) - log: <path>` and the last 40 lines of
  its output after the summary table.

`--only`/`--skip` select steps by name and make the run partial. Prints a
summary table, writes the result, publishes it unless `--no-publish` or
partial. Refuses (exit 2) on a dirty working tree. Exit 0 pass, 1 a step
failed, 2 usage, 4 timed out.

```
gate_verify.py BRANCH [--base-ref REF] [--remote origin] [--allow-older-base] [--strict-base] [--json]
```
Fetches the branch, the base ref and `refs/gate-results/BRANCH`; prints why a
result is or is not trusted. Exit 0 trusted and passing, 1 otherwise, 2 no result.

```
fast_guards.py [--base-ref REF] [--commit SHA]
```
Runs the `pre_push: true` steps, continuing past a failure. With `--commit SHA`
different from `HEAD`, it checks that commit out in a temporary detached
worktree under `.delivery/push-check/` (shared object store, no install: the
main checkout's dependency directories, such as every `node_modules`, are
linked into it with a symlink or a Windows junction, and Rust builds share the
main checkout's target directory through `CARGO_TARGET_DIR`), runs the steps
there, and always
removes the worktree afterwards, also on failure or interruption. Without
`--commit`, or when it equals `HEAD`, it runs in place as before.

A failure that a missing or too-old tool explains (exit 127, "command not found", "not recognized as an internal or external command", "built with go1.N", "requires go >= ") also prints `ENVIRONMENT: <tool> is missing or too old. Fix: <command>` (DL446). The exit code stays non-zero and a missing secret scanner is still an error on every branch. The doctor check `agent-setup-pins` compares the tool pins in `agent_setup.sh` (and `tools.json` for gitleaks) with the workflow files: a difference fails, a pin on one side only warns.

**Known limit (accepted).** The temporary worktree borrows the checkout's
dependency directories instead of installing. A workspace package imported by a
guard therefore resolves to the checked-out version of that package, not the
pushed one. Guards scan files and rarely import workspace code; a guard that
does must not rely on the pushed version of that package at pre-push time (the
branch gate, which installs, checks it properly). Each step has a limit of 5 minutes (killed like a
gate step, outcome `fail`, reason `timed out after 5 min`). A failure is
reported the way the gate reports one (`FAIL <step>: ...`, the log path, the
last 40 lines), so a blocked push always says which check failed and why. The `pre-push` hook calls it once per pushed ref,
passing the pushed sha as `--commit` and the remote sha as `--base-ref` on an
update; it skips tags, deletions
and every ref outside `refs/heads/`. A first push with no `origin/<default>`
exits 2. Never publishes a result.

After the guards pass, the `pre-push` hook runs `pre-push.local` from its own
directory when that file exists, with the same arguments and the same stdin (it
reads the ref lines once and feeds both); a non-zero exit fails the push.

**Gate result at push** (`gate_push_check.py --commit SHA --branch NAME [--local-ref REF]`,
DL546). The hook calls it for every pushed `refs/heads/*` ref, after the train freeze and
before the guards. It reads the last gate result: `.delivery/gate-result.json` of the pushing
checkout, or the newest one in another worktree whose `head` is SHA (as `e2e_push_check.py`).
It refuses the push (exit 1) with one line, `pre-push: blocked: <why>. Run the gate on <sha>,
then push again: python3 scripts/delivery/branch_gate.py`, when:
- the result's `branch` is neither the pushed branch nor the local branch (no result);
- `pass` is not true (a FAIL result, for this head or an older one);
- `head` is another commit and `git diff --name-only <head> SHA` names a file outside
  `inert_paths`, or that commit is not in the repository.
A result for another head whose diff to SHA touches only `inert_paths` is accepted. Not
checked: a repository without `gate.json`; a push to `default_branch` or a `release_branches`
branch (the watcher's pushes); a push whose source is a bare commit, not a branch or `HEAD`
(the marker and record commits delivery scripts push to helper branches). With
`"ci_gate": true` a missing result is allowed (DL-83); a failed or stale one is still refused.
A hook copy without the script skips the check. There is no bypass flag; `git push
--no-verify` stays the one bypass of the whole hook.

**Train freeze** (`train_freeze.py --branch NAME`, called by the hook for every pushed
`refs/heads/*` ref before the guards). A branch is *frozen* when an open, non-draft pull
request has it as head (an integration branch, `*-integration`, or whatever head the ready
pull request has) and a CI run of that pull request's head commit has not completed.
A frozen branch refuses the push (exit 1), naming the pull request and the run. Allowed:
CI finished, passed or failed (fix forward works); the ready pull request closed unmerged
(the train is abandoned); a draft pull request; no pull request; no run listed yet. When
the host cannot say (offline, host CLI missing, an API error, no answer within 8 s) the push is
allowed with a warning (D4): the ready pull request's CI still decides the merge.
`DELIVERY_FREEZE_OVERRIDE=1` allows the push and prints that the running CI will restart
(D9). A branch that is late rides the next train. The hook stays fast: one call that lists the open pull requests of the branch, and a second, for the CI runs of the commit, only when a ready
pull request exists (GitHub Actions adapter: `gh pr list --head NAME --state open` and `gh run list --commit SHA`). Tags, deletions and refs outside `refs/heads/` are not checked.
`pre-push.local` is the project's own pre-push check, moved there at install so
the template never overwrites it.

```
join.py --into INTEGRATION BRANCH [BRANCH ...] [--no-gate] [--push]
```
Fetches, checks out INTEGRATION at its remote head, and for each BRANCH in order:
requires a trusted, passing result (`--allow-older-base`), then
`git merge --no-ff -m "Join BRANCH"`. For an untrusted branch it exits with
`gate_verify.py`'s code (1, or 2 for no result). A conflict touching only the
lockfile is resolved by taking INTEGRATION's version and re-running `setup`; if
`setup` fails, or the conflict touches anything else, the merge is aborted and
join exits 3 (the conflict goes to one agent). `.delivery/join-result.json`
(`{"joined": [...], "stopped_at": BRANCH|null, "conflicts": [paths]}`, plus a
`reason` when a branch is refused or a step fails) is written on success and on
failure. After the last merge it runs a **light check** on the joined head (unless `--no-gate`): the
`setup` commands, then the steps of `gate.json` named `typecheck` and `lint` (a step's own
`"join": true` or `false` overrides the name, so a project may add or drop one), each with its own
scope against `origin/<default_branch>` (`delivery_common.build_context`), so `{changed_dirs}` is the
set of packages the merges touched (a widened join runs the `run_full` commands); then the fast
guards (`fast_guards.py`, the `pre_push` steps), unless `gate.json` sets `"join_guards": false`
(default `true`). It is never the branch gate: no test, build, scan beyond the guards or
end-to-end step, no result is written to `refs/gate-results/`, no sandbox gate is awaited before
the ready pull request, and a fix made after a failed check is not re-gated. The ready pull
request's CI is the one full suite. Each step's time is printed and written to
`join-result.json` as `quick_check` (`pass`, `seconds`, `changed_dirs`, `affected_dirs`, and `steps` with
`name`, `outcome`, `seconds`, the guards as `fast-guards`); a package-less join (only docs changed)
passes after the install and the guards. A failed check exits 1 (4 on timeout) and pushes nothing.
`--push` pushes INTEGRATION. **The check is skipped, and the output says so,
when the joined tree equals the tree of a joined branch's head whose gate result
`gate_verify.py` trusts for that head and for the same base the join would use
(`origin/<default_branch>`, without `--allow-older-base`)**: those files were
already gated against that base. Neither publishes a result for INTEGRATION.
Before the first fetch it runs `cleanup.py --local` (best effort:
its failure is printed and never stops the join), so worktrees of trains
already merged are gone before new ones are made.

```
cleanup.py [--pr N] [--remote NAME] [--local] [--remote-only] [--dry-run] [--json] [--repo OWNER/NAME]
```
Removes what a merged train leaves behind (STACKSPEC §13.6). A branch is
**finished** when it is not the default branch, has no open pull request, and
either (a) a pull request with it as head is merged, or (b) it is the head of a
draft whose base is a finished integration branch and whose commits are
contained in that branch. A branch whose pull requests were all closed without
merging is **kept** and listed. For each finished branch:

- remote (skipped with `--local`): delete the branch and
  `refs/gate-results/<branch>` (`git push --no-verify REMOTE --delete ...`; a
  ref already gone is not an error);
- local (skipped with `--remote-only`): remove every worktree checked out on it
  (`git worktree remove`, with `--force --force` for a locked one) unless the
  worktree has uncommitted changes or commits not on the remote, in which case
  it is kept and listed; then delete the local branch (`git branch -D`, since
  squash merges are not ancestors) unless a kept worktree still holds it;
  finally `git worktree prune`.

**Scaffolding branches.** A local branch with no pull request is finished
when it has no commits outside the default branch on the remote
(`git rev-list --count <remote>/<default>..<branch>` is 0) and no worktree
holds it, or the only worktree holding it is clean; agent tools leave such
branches behind (e.g. `worktree-agent-<id>`). It is removed locally only (it was
never pushed); a scaffolding branch whose name exists on the remote is
classified like any other branch. Every mode that touches local branches
(default, `--local`) removes them, also without the host CLI, since the rule needs no
pull-request state.

**Closing a release's PRs and sweeping stale branches (DL448, D404-D406).** `cleanup.py --pr N` closes every open pull request whose base is the merged head branch and deletes its branch, never with a comment (GitHub Actions adapter: `gh pr close <n> --delete-branch`); a head on the keep list is closed without deleting the branch; a host error keeps the pull request. `cleanup.py --sweep` (also run by `--pr N`, never with `--local`) deletes remote branches whose task is Live in `docs/project/registry.json` (and has no open pull request), and for a Dropped task closes its open pull requests first; without the record it does nothing. Keep list: the default branch, `ci-pass-records`, the names or `*` globs in `.delivery/config.json` `cleanup.keep_branches`, and any branch linked from `docs/project/` or `.claude/artifacts-publish/`. On-main check: pull requests into a swept branch are closed only when the branch's changes are on the default branch; otherwise the row is `kept: N file(s) not on <default>`. New rows: `pr #N closed`, `would close pr #N`.

**Stalled agents (DL564).** `agent-check` clears a stall when its check finds the agent alive: a newer `--last-event-at` or a `--note` (not with `--stalled`). The row goes back to `running`, `stalled` is false and the event is `agent.stall_cleared`. The Stop hook does not block on a stall older than that check.

**Stale reports (DL450).** `agent-check` closes an open agent row whose task is Live or Dropped in the record (`done_by` `task-live` or `task-dropped`, event `agent.closed_by_record`). The doctor check `stale-prs-branches` counts open pull requests and remote branches of Live or Dropped tasks (the keep list above is skipped) and warns with the fix `cleanup.py --sweep`; the SessionStart summary adds one line when the count is above 0 (cached in .delivery/stale-cache.json for 60 minutes).

**Stale push-check folders.** `cleanup.py` (default and `--local`) also sweeps
`.delivery/push-check/*` left by a pre-push check that was killed: for each
entry whose owning process (the `<pid>` suffix) is not running, it removes the
dependency links first (never their targets), then the worktree
(`git worktree remove --force`, or the folder plus `git worktree prune` when git
no longer knows it). Rows: `push-check <name>  deleted` or `kept: <reason>`.

Never touches the default branch, a detached worktree (such as
`.claude/worktrees/artifacts-record`), the main working tree, or a branch it
cannot classify (a host error keeps the branch). With `--pr N` only the
train of that pull request is considered (exit 2 unless N is merged into the
default branch) (its head branch and every
branch whose pull request had that head as base, and every **joined** branch:
a remote or local branch whose tip is an ancestor of the merged pull request's
head commit, `headRefOid`, which is not the default branch, not an ancestor of
`<remote>/<default>` (a branch with no work of its own), and has no open pull
request; a branch with any commit outside that head, on the remote or locally, is
not touched, and a host error keeps it. A squash merge leaves the integration
branch's joined branches behind otherwise. They are then removed like any
finished branch, worktree rules included); without it, every branch on
the remote. `--local` treats only local branches and worktrees: after
`git fetch --prune`, a local branch is finished when its pull request is merged.
Without a working host CLI (GitHub Actions adapter: `gh`), `--local` deletes nothing: it lists each branch whose
upstream is gone as `would delete (needs gh to confirm)` and exits 0.
Prints one row per branch: `deleted`, `kept: <reason>`, or `would delete` with
`--dry-run`. Exit 0 when it ran (kept branches are not a failure), 1 when a
deletion it attempted failed, 2 usage or no repository.

```
artifact_prune.py [--repo OWNER/NAME] [--keep 1] [--dry-run] [--json]
```
Lists the repository's CI build artifacts (GitHub Actions adapter: with
`gh api --paginate "repos/{repo}/actions/artifacts?per_page=100"`), ignores
expired ones, groups the rest by `name`, keeps the newest `--keep` of each name
(by `created_at`, then `id`, descending) and deletes the others (GitHub Actions adapter: with
`gh api --method DELETE repos/{repo}/actions/artifacts/{id}`). `--repo`
defaults to `GITHUB_REPOSITORY`, then `gh repo view --json nameWithOwner`.
Prints one row per name: kept id(s), deleted count, bytes freed. Exit 0 done,
1 a deletion failed, 2 the host failed to list, or usage.

```
ci_watch.py SHA [--workflow ci.yml] [--timeout 3600] [--interval 30] [--repo OWNER/NAME]
```
Polls the CI runs of the commit for one workflow (GitHub Actions adapter: `gh run list --workflow WORKFLOW --commit SHA --json databaseId,workflowName,status,conclusion,event,headSha`).
Waits until at least one run of the workflow exists for SHA and every run of it
for SHA is completed. Exit 0 all `success` (or `skipped`), 1 any other
conclusion (prints the failed jobs; GitHub Actions adapter: `gh run view --json jobs`), 2 after 5
consecutive host failures, 4 timeout. It never reads a pull request's check list.
Post-run hooks (DS30): when the verdict is decided (exit 0 or 1), the commands in
`.delivery/config.json` `ci_watch.post_run` (list of strings; `ci_watch.post_run_timeout_seconds`,
default 900) run for each run, in list order, from the repository root. A command is split with
shlex (no shell), then `{run_id}`, `{head}` (full sha), `{conclusion}`, `{workflow}` are replaced
in each word. A non-zero exit, a timeout, a command that cannot start or a malformed config is
logged on stderr, the next hook still runs, and the exit code is never changed. `--no-post-run`
skips them; `--config FILE` names another config. Nothing runs after exit 2 or 4.
Red runs finish (DL378, replaces the DL306 default; D105, DL-97): ci_watch never cancels a red run by
default. On the first failed job (`failure`, `timed_out` or `cancelled`) of any run for SHA it prints the
job at once, keeps waiting until every job of every run for SHA has completed, then prints every failed job
with its failed steps and exits 1. `ci_watch.cancel_on_red: true` or `--cancel-on-red` cancels again
(it cancels every other run of SHA that is not completed, never other commits or branches; GitHub Actions adapter: `gh run cancel RUN_ID`),
but only when SHA is a train head (branch matching top-level `train_branch_re`, default `^release/`) and the
failed job or failed step matches `ci_watch.blocking_job_re` (default `setup|install|lockfile|build|checkout`,
case-insensitive). Any other failure warns that D105 keeps the run going and waits. The push freeze is read
from the live runs, so it lifts when the runs complete or the cancelled runs end. Agent branches are never
cancelled. `--no-cancel-on-red` never cancels.
A run that executed no job (conclusion `skipped`, or a push run whose jobs were all skipped, "already
tested on the pull request") is not a pass when SHA is the head of an open pull request
(the host's pull requests of the commit, read only when such a run is the whole answer; GitHub Actions adapter: `gh api repos/{owner}/{repo}/commits/SHA/pulls`): it keeps
waiting ("no real run yet", exit 4 on timeout) until a run that executed jobs, the pull_request run,
has completed. Green needs every executed run to succeed and at least one to have executed; without an
open pull request `skipped` still counts as success.
While it waits (`--queue-warn-seconds`, default 600) it reads the jobs of each unfinished run
(GitHub Actions adapter: `gh api repos/{owner}/{repo}/actions/runs/ID/jobs`) and warns **once per job** that has been
queued longer, that the job has been queued 10+ min. Host-provided runner label sets are not reported.
A warning never changes the exit code (D5).
Slowest job (TC8): once every run is complete, whether it passed or not, it prints one summary
after the verdict: per run, the wall time (first job start to last job end), the slowest job with
its share of the wall time, and that job's two slowest steps (GitHub Actions adapter: from `gh run view ID --json jobs`).
It is information for §13.1's split-the-dominant-job advice; it never changes the exit code,
and when the jobs cannot be read or lack times it prints nothing extra.

```
ci_skip_check.py
```
For the `decide` job on a default-branch push. Reads `GITHUB_SHA`,
`GITHUB_REPOSITORY`, `GITHUB_WORKFLOW_REF`; uses `gh api` to find the pull
request(s) merged as this commit, their head sha, and a successful
`pull_request` run of the same workflow file for that head, with at least one
passed job and no failed job (a draft's all-skipped run reports `success`).
Query parameters go as `gh api --method GET -f key=value` fields. If
`tree(GITHUB_SHA) == tree(head)`, writes `skip=true` and the reason to
`$GITHUB_OUTPUT`; otherwise, or on any error, `skip=false`. Always exits 0
(failing open means running the suite).

```
same_tree_pass.py
```
DL453 (D408). The first step of the `decide` job on a default-branch push. Reads
`GITHUB_SHA`, `GITHUB_REPOSITORY`, `GITHUB_WORKFLOW_REF`. What it checks:
- `gh api repos/<repo>/commits/<sha>/pulls` finds the merged pull request. One
  merged pull request is used when its `merge_commit_sha` is `GITHUB_SHA` (or not
  given). With more than one, only the one merged as `GITHUB_SHA` is used.
- `git rev-parse <sha>^{tree}` equals the tree of the pull-request head
  (fetched from `refs/pull/<N>/head` when it is not local). A squash merge made
  with `gh pr merge --squash --match-head-commit` has that tree unless the
  default branch moved first.
- Every workflow run on the head sha (`actions/runs?head_sha=<head>`) is
  `completed` with conclusion `success`: none failed, cancelled, skipped or still
  running. The listing is complete (`total_count` equals the runs read), and it
  holds a `pull_request` run of this workflow file with at least one passed job
  and no failed job.

All hold: writes `passed=true` and `reason=same tree as PR #N at <head sha>` to
`$GITHUB_OUTPUT` and prints `same tree as PR #N at <head sha>`. The `decide`
output `skip` is then true, the `ci_skip_check.py` step does not run, and every
other job is skipped by its `if:`, so the required check names report green.

Fail closed: anything else is `passed=false` and the full CI runs. That covers a
different tree, no pull request, more than one and none merged as this commit, a
run that is not green, a missing run, a `gh` or `git` error, `gh` not installed,
missing environment and any unexpected error. The step is `continue-on-error`,
so a crash leaves `passed` unset and `ci_skip_check.py` decides as before.
Always exits 0. `pass_records.py` is not used. The doctor check `same-tree`
fails when an installed `ci.yml` with `decide` lacks this step or the script.

```
reach_check.py URL [URL ...] [--timeout 10]
```
GETs each URL from wherever it runs (an agent sandbox) and prints a table of
status or error. Exit 0 when all answered with a status below 500 (a 4xx means
the host answered), 1 otherwise.

```
agent_setup.sh
```
Installs Python 3.11+ if missing (apt, brew or a clear message), the scanners
pinned in `tools.json` (gitleaks from its release archive, checksum verified),
then runs `gate.json`'s `setup` commands. Idempotent.

## CI (`ci.yml`, every track)

- New first job `decide` (name: `decide: skip a tree already tested`), only on
  `push` to the default branch: checkout with `fetch-depth: 0`, run
  `python3 scripts/delivery/same_tree_pass.py` (step `id: same`,
  `continue-on-error: true`), then `python3 scripts/delivery/ci_skip_check.py`
  (step `id: check`, `if: ${{ steps.same.outputs.passed != 'true' }}`), output
  `skip: ${{ steps.same.outputs.passed == 'true' && 'true' || steps.check.outputs.skip }}` (DL453).
- Every other job: `needs: decide` and
  `if: ${{ !cancelled() && needs.decide.outputs.skip != 'true' && (github.event_name != 'pull_request' || !github.event.pull_request.draft) }}`.
  A skipped or failed `decide` therefore runs the suite.
- Concurrency unchanged: cancel superseded pull-request runs, never
  default-branch runs.
- TS `e2e` job: name `web E2E (§11.2)`, no `continue-on-error`; runs on ready
  pull requests; specs in `e2e/quarantine.json`
  (`[{"spec": "path", "owner": "name", "since": "YYYY-MM-DD", "reason": "..."}]`,
  `spec` relative to the repository root) run in a separate non-blocking step.
  It becomes a required check.
- Gitleaks in CI installs the version in `tools.json` (checksum verified).
- `artifact-prune.yml` (every track): `on: workflow_run` (`workflows:` lists
  every workflow of the repository that uploads an artifact: `CI` and `Package` in the
  template; a product that adds a release workflow adds its name here),
  `types: [completed]`; plus a daily `schedule` and `workflow_dispatch`. One
  job, `permissions: actions: write`, `GH_TOKEN: ${{ github.token }}`, runs
  `python3 scripts/delivery/artifact_prune.py`. Artifact names are stable per
  kind (no version, run number or sha in the name), or pruning cannot group
  them.
- `train-cleanup.yml` (every track): `on: pull_request: types: [closed]`, job
  `if: github.event.pull_request.merged && github.event.pull_request.base.ref == github.event.repository.default_branch`
  (a draft into an integration branch also closes as merged when `join.py`
  pushes; the train goes only when the ready pull request merges),
  `permissions: contents: write,
  pull-requests: read, actions: read`, checkout with `fetch-depth: 0`, then
  `python3 scripts/delivery/cleanup.py --remote-only --pr ${{ github.event.pull_request.number }}`
  with `GH_TOKEN: ${{ github.token }}`.

### DS9 — generic CI speed-ups (`shard_balance.py`, `area_select.py`, `nightly-full.yml`)

- `shard_balance.py --shard K/N [--timings FILE] [--glob PATTERN]... [--files-from FILE|-] [FILE...] [--join SEP]`
  prints the test files of shard K, longest first onto the lightest shard, sorted, deterministic. The
  timings file (default `scripts/delivery/ci-timings.json`, `{"seconds": {"path": s}}` or a flat map)
  is committed; a file without a figure gets the median of the measured files in the list (the whole
  file's median, then 1 s), a missing file weighs every file the same. `shard_balance.py update --report
  FILE... [--timings FILE] [--format auto|vitest|playwright] [--root DIR] [--prune-missing]` folds a
  vitest/jest or Playwright JSON report in (a file in several reports is averaged, an unmeasured file keeps
  its figure). Exit 0, 2 usage or unreadable file, 3 nothing to split.
- `area_select.py [--map FILE] [--base REF | --changed-file FILE|- | PATH...] [--all] [--github-output] [--json]`
  reads the changed paths and the committed map (default `scripts/delivery/ci-areas.json`: `jobs`,
  `always_jobs`, `run_everything`, `docs`, `areas` -> `paths`, `jobs`, `tests`). Per path: `run_everything`
  -> mode `all`; `docs` -> nothing; an area's `paths` -> that area; no match -> `all` (an unknown path is never
  skipped). No path at all is `all`; only documentation is `none`; `--all` forces `all`. Output `mode`,
  `areas`, `tests`, `<job>=true|false`, `reason`; `--github-output` appends them to `$GITHUB_OUTPUT`. Exit 0, 2.
- ts `ci.yml`: a `plan` job (`runner plan: which jobs this change needs`) runs `area_select.py --base <PR base>`
  on pull requests and `--all` otherwise. `integration` and `e2e-shard` add `needs.plan.outputs.<job> != 'false'`
  to the decide-aware condition (so a failed or empty plan runs them); the `e2e` summary accepts a planned skip
  and still fails when a shard that ran failed. `verify` is never planned away. The e2e shards run the files
  `shard_balance.py` assigns (fallback: Playwright's `--shard`).
- ts `nightly-full.yml`: `schedule` + `workflow_dispatch`; runners from `NIGHTLY_RUNS_ON`, else `CRSP_RUNS_ON_LINUX`, else `CI_RUNS_ON`,
  else `ubuntu-latest`; job `changed` (default branch only) compares the default branch head with the
  `head_sha` of the last successful run of this workflow and outputs `run=false` when equal; the integration
  and browser jobs (every file, every spec) need `run == 'true'` and test the compared commit. go, rust and
  dotnet get none: their `ci.yml` has no area selection to catch up on.

## CI options (DL15)

The same contract for all three places CI can run. A product gives a **shard table** and its test commands; the
CI option decides only where a shard runs and how its result comes back. Which option a product uses is set per OS
in `.delivery/config.json` `ci.options` (`self-hosted` = Option 1, `github-hosted` = Option 2, `cloud` = Option 3). There is no default.
`delivery_ci.py set --os <os> --option 1|2|3` changes it. Option 4 (own runners first, a fallback after a wait) is the
`ci.fallback` block of the config; its schema is empty until the Option 4 step is built. The full rules are `docs/features/delivery/spec.md`, section 13.

### Shard table: `scripts/delivery/ci-shards.json`

```json
{"schema": 1,
 "tests": {"unit": "pnpm test"},
 "shards": [{"id": "unit-linux", "os": "linux", "context": "unit (linux)", "commands": ["@unit"]}]}
```

- `id` (unique), `os` (`linux`, `windows`, `macos`) and `commands` (a non-empty list run in order from the repository
  root, stopping at the first failure) are required. A command `@name` is replaced by `tests.name`.
- `context` is the check name the shard reports under. It is what branch protection requires. It falls back to the
  `id`. Two shards of one cloud OS never share a context.

#### Suites, parts, sizes and the guard (DL19)

```json
{"schema": 1,
 "limits": {"cpus": 4, "memory_gib": 8, "timeout_min": 15},
 "timings": "scripts/delivery/ci-timings.json",
 "discover": ["**/*.test.ts", "**/*.spec.ts"],
 "suites": {"unit": {"globs": ["packages/**/*.test.ts"]}, "budget": {"globs": ["budgets/*.budget.ts"]}},
 "shards": [
  {"id": "unit-1", "os": "linux", "suite": "unit", "part": "1/2", "size": {"workers": 4}, "commands": ["pnpm vitest run {files}"]},
  {"id": "unit-2", "os": "linux", "suite": "unit", "part": "2/2", "size": {"workers": 4}, "commands": ["pnpm vitest run {files}"]},
  {"id": "budget", "os": "linux", "suite": "budget", "members": ["budgets/*.budget.ts"], "commands": ["pnpm budgets {files}"]}]}
```

- `suites` name the test files of one kind (`globs`, optional `exclude` and `timings`). A shard with `suite` takes
  its files either as `part` `"K/N"` (a share cut by recorded seconds, longest file first onto the lightest shard,
  the same cut `shard_balance.py` makes; this works for every suite, not only e2e) or as `members` (explicit globs).
  Files that a `members` shard claims leave the pool the `part` shards share. Each OS is cut on its own.
- `timings` is the seconds-per-file file (default `scripts/delivery/ci-timings.json`; a suite may set its own).
  `shard_balance.py update` refreshes it; `shard_balance.py --table T --shard-id ID` prints one shard's files.
- `limits` is the machine a shard runs on. `size` (`cpus`, `memory_gib`, `workers`, `timeout_min`) fills from
  `limits`; `workers` defaults to 1. `cloud_shard.py` sets `CI_SHARD_WORKERS`, `CI_SHARD_CPUS` and
  `CI_SHARD_MEMORY_GIB`, expands `{files}` and `{workers}` in a command, reads the largest child peak after each
  command into `peak_memory_gib` (null on Windows) and fails the shard when it is over `memory_gib`. A `size` over
  `limits` is state `error`; nothing runs.
- **Guard.** `shard_guard.py check` exits 1 when a test file of a suite, or a file matched by `discover` (every
  test file of the repository, minus `discover_exclude`), is in no shard; when a file is in two shards of one OS
  (overlapping `members`, a repeated `part`, two suites); when a suite has no shard, matches no file, or its
  `part`s do not cover `1..N` once; when a `members` glob matches nothing; when a `size` is over `limits` or has
  more workers than cpus; or when a shard's estimate (recorded seconds over its workers) is over its timeout. Run it
  in the product's fast tests so a new test file that no shard names fails the pull request that adds it.

- `inputs` (optional, per shard) lists the paths (files or folders) the shard depends on: its workspaces and their
  dependencies. `root_files` (optional, whole table) lists files that change every shard's key, such as the lock
  file. A shard with no `inputs` is never skipped. The product owns both lists.

### Where a shard runs

| Option | Runs on | Result comes back as | The watcher reads |
|---|---|---|---|
| Option 1 `self-hosted` | a GitHub Actions job on your own self-hosted runners, on any machines you run, listed in `runners` | the job's check | the newest `ci.yml` run of the head |
| Option 2 `github-hosted` | a GitHub Actions job on a GitHub runner | the job's check | the same workflow runs |
| Option 3 `cloud` | one Claude cloud session per shard (no Actions, no webhooks) | `result.json` on the branch `ci-result/<sha>/<shard id>`, then a commit status | the commit statuses of the head |

### Option 3 (cloud)

- **Launcher.** A cloud session started for a head runs `cloud_status.py pending`, then starts one session per
  missing shard through the routines API (`RemoteTrigger` create, run, then disable). Each shard session checks out the
  head and runs `cloud_shard.py run --shard <id> --sha <sha> --push`.
- **Watcher.** A scheduled cloud routine runs `cloud_status.py pending` with plain git, hands the heads that need
  shards to the launcher, and for every sha whose shards have all pushed a result runs
  `cloud_status.py post-ready --sha <sha>`.
- **Result JSON**, written by `cloud_shard.py`: `schema` (1), `shard`, `context`, `os`, `sha` (all 40 characters),
  `state` (`success`, `failure`, `error`), `started`, `finished`, `commands` (`command`, `exit`, `seconds`, `tail`),
  `summary`. `error` means the shard could not run (wrong OS, wrong HEAD, bad table); it is never a pass.
- **Commit status.** The one host dependency (GitHub Actions adapter: `POST /repos/{owner}/{repo}/statuses/{sha}`) with `context` = the
  shard's context, `state` = the result's state, `description` = the summary (140 characters). The token is read from
  the environment variable named by `ci.cloud.status_token_env`; the owner creates a statuses-only token. A status is
  posted only for the sha in the result, never for a branch name or a later head.
- A new head needs new results. A result of an older sha is never reused.
- `cloud_shard.py` and `cloud_status.py` are starters. A product may contribute a proven runner; it keeps the result
  JSON, the result branch name and the status rules above.

### Pass records (DL20)

`pass_records.py` skips a shard whose inputs already passed. `cloud_shard.py run --records` uses it; a workflow can
call `pass_records.py check|write` itself.

- **Inputs key.** SHA-256 of the shard id, its OS, its expanded commands and the git blob id of every committed
  file under the shard's `inputs` and the table's `root_files` at HEAD. No `inputs`, a path that matches nothing, or
  uncommitted changes under those paths give no key, and a shard with no key always runs.
- **Records.** One orphan branch (default `ci-pass-records`), one file `<branch>/<shard>/<key>.json` per record
  (`schema`, `shard`, `key`, `state`, `sha`, `branch`, `seconds`, `at`). Shards write different files; a push that
  loses a race is fetched and retried (5 tries).
- **Skip rule.** Only a `success` record with the same key and shard skips. A `failure` record never skips, and an
  `error` is never recorded. A skipped result is `success`, with `"skipped": true`, the `inputs_key` and the
  `record` it relied on, and no commands. No reachable records branch means the shard runs.
- **Read rule.** A ready pull request to the base branch (`--ready`) reads only the base branch's records, never
  its own branch's. Any other run reads its own branch's records and the base branch's. `--all` ignores records.
  Each run writes records only under its own branch.
- **Cleanup.** `pass_records.py cleanup` drops the records of branches that no longer exist on the remote and keeps
  the newest `--keep` (20) records of each branch and shard. It removes nothing when it cannot list the remote's
  branches. `cleanup.py` drops a branch's records when it deletes the branch, and never deletes the records branch.

### Reading results

`delivery_watch.py` counts a train green when, for the PR head, the newest result of every required check is
`success`: each CI workflow of `watcher.ci_workflows` (a, b) and each cloud context from the shard table (c). A missing
result is not green. `ci_watch.py SHA --context NAME ...` waits for statuses with the same exit codes as the
workflow watch (0, 1, 4).

## Tests (in `claude/plugins/<plugin>/tests/`)

- `claude/plugins/delivery/tests/test_delivery_gate.py` — branch_gate, gate_verify, fast_guards, join (light check,
  train freeze)
  against throwaway git repositories with a local bare remote and a `gate.json`
  whose steps are small Python commands. Every trust-rule branch and every exit
  code is exercised.
- `claude/plugins/delivery/tests/test_delivery_ci.py` — ci_watch, ci_skip_check and same_tree_pass with a stub `gh` on
  `PATH`, reach_check against a local HTTP server, and a structural check of the
  four `ci.yml` files (decide job, job conditions, e2e not advisory).
- `claude/plugins/project-setup/tests/test_model_profiles.py` — every SKILL.md's `model` and `effort` match
  the profile table.
- `claude/plugins/delivery/tests/test_delivery_cleanup.py` — cleanup.py against throwaway repositories
  with a local bare remote, linked worktrees and a stub `gh`: finished, kept,
  locked, dirty and detached cases, `--pr`, `--local`, `--remote-only`,
  `--dry-run`, join.py's best-effort call, and the structure of
  `train-cleanup.yml`.
- `claude/plugins/delivery/tests/test_smoke_packaged.py` — smoke_packaged.py against a fake packaged program
  that starts workers: all up, one missing, the program exiting, health probes,
  the declaration's errors, the process tree stopped on every path, and the
  structure of the tracks' `package.yml` and `smoke.json`.
- `claude/plugins/delivery/tests/test_artifact_prune.py` — artifact_prune.py with a stub `gh` serving
  artifact pages: grouping, ties, expired, `--keep`, `--dry-run`, a failed
  deletion, pagination, and the structure of `artifact-prune.yml`.

- `claude/plugins/delivery/tests/test_shard_guard.py` — shard_guard.py and shard_table.py on a sample project (it passes and fits its limits;
  a file in no shard, a file in two shards, a missing or repeated part, a stale `members` glob, sizes and timeouts
  over limits fail), the cut of every suite by timings, `shard_balance.py --table`, `cloud_shard.py` sizing,
  `{files}` and the memory limit, and guard mutants that must each fail a scenario.
- `claude/plugins/delivery/tests/test_ci_speedups.py` — shard_balance.py (greedy split, median for unknown files, glob and
  stdin input, `update` from vitest and Playwright reports), area_select.py (areas, shared, unknown,
  docs-only, `--base` on a throwaway git repository, `$GITHUB_OUTPUT`), the starter files, the structure
  of `nightly-full.yml` and its compare step run with bash against a stub `gh`; scripts with one rule
  broken must each fail a scenario.

Each test proves its check can fail, like `claude/plugins/docs/tests/test_spec_check.py`.

## STACKSPEC 7.1.0 additions

### U1 — affected end-to-end specs (`gate.json` `e2e_map`, optional)

```json
"e2e_map": {
  "specs": [{"spec": "e2e/checkout.spec.ts", "paths": ["apps/web/src/checkout/", "packages/cart/"]}],
  "full_on": ["playwright.config.ts", "packages/contract/", "apps/web/app.config.ts"]
}
```
When the e2e step runs at the gate (scope `ui-changed`) and `e2e_map` exists:
every changed file under a `ui_paths` prefix must match some spec's `paths`
(same prefix/glob rules as `widen_on`), and no changed file may match
`full_on`; then the step's command gets `{e2e_specs}` = the matched specs,
plus every tracked spec file (`e2e_spec_paths`) that no map entry names (DL558:
the gate cannot know which screens it visits), space-separated, sorted. The
gate prints those unnamed specs, and `delivery_doctor.py` warns of them
(`gate.e2e_map`). Otherwise (no map, an unmapped UI file, a `full_on`
hit, a widened gate) `{e2e_specs}` is empty and the step runs `run_full` (the
whole suite). The result entry for e2e adds `"selection": "affected"|"full"` and
`"specs": [...]`. The ready PR's CI is untouched: it always runs every spec.
Template TS `gate.json`: `"run": "pnpm exec playwright install chromium && pnpm exec playwright test {e2e_specs}"`,
`"run_full"` without the placeholder, and an example `e2e_map` commented in the
README (not in gate.json; a product writes its own).

**Without an `e2e_map` (DL4), `pnpm-workspace` only.** When the e2e step has the
`{e2e_specs}` placeholder and the gate is not widened, the specs come from the
workspace dependency graph. The ui packages the change affects are the changed
packages under `ui_paths` (a file there that is in no package, or a lockfile
change that touches a ui package, counts) and every ui package that depends on
one of them. Each affected ui package contributes its spec directory:
`<package>/e2e` or, failing that, `e2e/<last segment of the package path>`, when it
exists. The placeholder becomes those directories (sorted, space-separated,
Playwright takes them as path filters), and the result records
`"selection": "affected"`. It is the whole suite instead (placeholder empty) when
any changed ui package neither has a spec directory nor is imported by an affected
ui package that has one, when a ui file is in no package, or for any other kind of
workspace. A present `e2e_map` wins and is applied exactly as above.

### U8 — agents run the e2e of the screens they change (DS35; DL-86..DL-89)

- A changed e2e spec file (gate.json `e2e_spec_paths`, default `["e2e/*.spec.*", "*/e2e/*.spec.*"]`, `widen_on` match rules) counts as a UI change and is always among the specs the e2e step runs. A change of only spec files runs just those; a widened gate or a `full_on` hit still runs the whole suite.
- `gate-result.json` adds `ui_changed`, `e2e_only` and `e2e`: `required` (the e2e step is planned to run), `step`, `outcome` (`pass`, `fail`, `skip`, `none`), `selection` (`affected`, `full`, `none`), `specs`, `changed_specs`.
- `branch_gate.py --e2e-only` runs setup and the e2e step alone, writes a partial result and publishes it at `refs/gate-results/<branch>`; with no UI change or spec change it says so and exits 0. `gate_verify.py` still refuses a partial result as a whole; `gate_verify.e2e_gate_check()` judges only the e2e record for the branch head, and `agent_ci.py` calls it (`agent_ci.require_e2e`, default true) before it starts a CI run. When no result is published, it reads the local `.delivery/gate-result.json` if that file is for the branch head. `join.py` calls it too (D462): a branch that changes a UI path or an e2e spec and whose e2e did not pass for its head is skipped and listed (`skipped <branch>: e2e not passed ...`), naming `E2E_COMMAND` (`--no-publish` in a cloud session); the other branches still join.
- `gate_verify.py` refuses a result when the branch changed `ui_paths` or an e2e spec and the record is absent, or `required` with an outcome other than `pass`.
- `e2e_push_check.py --commit SHA --base-ref REF` (the pre-push hook passes the same range as `fast_guards.py`): for the e2e spec files the push adds or changes it needs `.delivery/gate-result.json` with `head` equal to SHA and a passing `e2e` record that ran each spec (or `selection` `full`). Else exit 1, naming the specs and `branch_gate.py --e2e-only`.
- Workers: a step that needs a cap sets it through its `env` (for example `E2E_WORKERS=2` read by `playwright.config`); on a PC at most 2.

### U2 — the gate fetches its base

`build_context` runs `git fetch --quiet --no-tags <remote> <branch>` for the
base ref (`origin/<x>` → remote `origin`, branch `x`) before the merge base.
On failure (offline, no remote) it warns `base not fetched: <reason>; using the
local ref` and continues. The result adds `"base_fetched": true|false`.
`gate_verify` is unchanged (it already compares with the remote head).
`fast_guards.py` fetches the same way.

### U3 — pre-push base by fork point

For a ref the remote does not have yet (remote sha all zeros), the hook passes
`--base-ref auto`. `fast_guards.py --base-ref auto` picks, among the remote's
branches (`refs/remotes/<remote>/*`, excluding `HEAD` and the pushed branch
itself), the one whose merge base with the pushed commit is nearest to it
(fewest commits in `<merge-base>..<commit>`; ties → the default branch, then
name order), and prints `base: <ref> (fork point)`. No candidates → the default
branch.

### U4 — pinned scanner checksums (`tools.json`)

```json
{"gitleaks": {"version": "8.30.1",
  "sha256": {"linux_x64": "...", "linux_arm64": "...", "darwin_x64": "...", "darwin_arm64": "...", "windows_x64": "..."}}}
```
`agent_setup.sh` and every `ci.yml` read version and the platform's SHA-256
from here and verify the downloaded archive against it; they no longer download
the release's checksums file. The old form `{"gitleaks": "8.30.1"}` is still
read, with a warning, and then falls back to the checksums file.
`scripts/delivery/tools_pin.py gitleaks <version>` (maintainer use) downloads
the release's checksums once and rewrites `tools.json` with the five SHA-256
values. The shipped `tools.json` carries real values for 8.30.1.

### U5 / U6 — runners as a setting

Every workflow template's runner choice (GitHub Actions adapter: `runs-on`, in `adapters/github-actions/`) reads repository variables, in this order:
first the per-job variable `RUNNER_JOB_<JOB>` (then its earlier name `CRSP_<JOB>`), then the variable for the job's OS (`RUNNER_LINUX`, `RUNNER_WINDOWS`, `RUNNER_MACOS`; a Windows job that declares a size reads `RUNNER_WINDOWS_<SIZE>` first; then the earlier names `CRSP_RUNS_ON_*`), then the oldest variable (`CI_RUNS_ON`, `CI_RUNS_ON_WINDOWS`), then the GitHub-hosted default:
`runs-on: ${{ fromJSON(vars.RUNNER_JOB_LINT || vars.CRSP_LINT || vars.RUNNER_LINUX || vars.CRSP_RUNS_ON_LINUX || vars.CI_RUNS_ON || '"ubuntu-latest"') }}`
for a job whose key is `lint`. `<JOB>` is the workflow job key uppercased with every non-alphanumeric
character turned into `_` (job `linux-suites` reads `RUNNER_JOB_LINUX_SUITES`). A matrix job keeps its job key, not its matrix values.
Each value is a JSON string or array of labels, e.g. `["self-hosted","linux","x64","example-label"]`.
An unset variable falls through to the next. When a new and an earlier variable
are both set, the new one wins. The way back is to delete the `RUNNER_*` variables.
`delivery_doctor.py` reports which variable each OS resolves to, lists the per-job overrides it finds set, and warns when a new and an earlier variable are set to different values. `delivery_ci_setup.py`
writes `RUNNER_LINUX` for a new setup, with `gh variable set RUNNER_LINUX --body '<json>'`
(asks before changing an existing repository). A Windows job reads
`vars.RUNNER_WINDOWS || vars.CRSP_RUNS_ON_WINDOWS || vars.CI_RUNS_ON_WINDOWS || '"windows-latest"'`.

### U8 — one ready-PR CI at a time

Every track's `ci.yml` concurrency becomes:
```yaml
concurrency:
  group: ${{ vars.CI_SERIAL == 'true' && github.event_name == 'pull_request' && 'ci-ready-serial' || format('ci-{0}', github.ref) }}
  cancel-in-progress: ${{ github.event_name == 'pull_request' && vars.CI_SERIAL != 'true' }}
```
With `CI_SERIAL=true` (set by tech-stack-setup for self-hosted or shared
runners) ready PRs' runs queue one at a time and are never cancelled; drafts
still skip. Default-branch runs keep their own group.

### U9 — Windows-safe guard starters

Every guard starter normalises paths to `/` before matching (TS
`replaceAll('\\', '/')`, Go `filepath.ToSlash`, Rust `.replace('\\', "/")`,
.NET `.Replace('\\', '/')`). `template-build.yml` runs its Go, Rust and .NET jobs
on `windows-latest` as well as `ubuntu-latest`.

### U7 — change notes (`scripts/delivery/change_notes.py`)

A change note is `docs/specs/changes/<task-id>-<slug>.md`:
```markdown
---
spec: docs/architecture/stack-profile.md   # the spec file it changes
change: minor                          # patch | minor | major
---
One or two sentences for the change log.
```
- `change_notes.py check [--base-ref REF]` (a `gate.json` step `change-notes`,
  scope `always`, `pre_push: true`): on every branch, fails when the diff against the base changes a spec's `**Version:**` line or
  its change-log section, or any `CHANGELOG*` file, and names the files and the
  fix ("add a change note instead"). A spec is any file listed in `gate.json`
  `specs` (default: `docs/specs/*.md`); its change-log section is the heading
  named in `gate.json` `changelog_heading` (default: a heading starting
  `What changed`). The one exception is the fold commit: on the default branch,
  a change that deletes a change note is the fold, and only its notes are
  checked. A release or integration branch has no exemption (DS320).
- `change_notes.py check --staged`: the same check on the staged changes (index
  against HEAD), run by the pre-commit hook so the edit is refused at commit time
  (STACKSPEC §13.8); a repository with no commit yet or no change-note settings
  passes.
- `plugin_notes_required: true` (with `plugins`): `check` on a branch diff (not
  `--staged`) also fails when a file of a listed plugin (the folder holding its
  `.claude-plugin/plugin.json`) changes and no note names that manifest; paths
  matching `plugin_note_exempt` globs (for example `plugins/*/tests/**`) need no
  note. Off by default.
- `notes_dir` (`gate.json` or `--config`): the folder holding the notes, a
  relative path inside the repository (default `docs/specs/changes`); `check`,
  `pending` and `fold` read only that folder, and files in it are never specs.
- `change_notes.py pending` (run on every push to the default branch): fails
  and names each note while any note waits to be folded, so a merged note can
  not leave a version unraised unnoticed; passes when there are none.
- `change_notes.py fold` (run on the default branch after the release merges, DL-24): for
  each spec with notes, bumps `**Version:**` by the highest change kind, writes
  one change-log entry under the change-log heading (new version, date, one
  bullet per note), deletes the folded notes, prints a summary. Idempotent; no
  notes → nothing to do.
- `--config PATH` (both commands) reads the settings from that JSON file
  (relative to the repository root; no `schema` or `steps`) instead of
  `gate.json`. It takes the same keys and two more, both also valid in
  `gate.json`: `changelog_headings` (spec path → heading, overriding
  `changelog_heading` for that spec; `""` = the spec has no change log, so only
  its version is guarded and bumped) and `plugins` (globs of plugin manifests).
  A note may also carry `plugin: <path of plugin.json>` (with or without
  `spec:`); `check` refuses a `"version"` edit in a listed manifest on every
  branch except in the fold commit, and `fold` bumps that `"version"` by the highest kind of the notes
  naming it (no change-log entry).
- Template `gate.json`s get the step; the README documents notes and fold.
- One tool (D357): the luismc-docs `docs_fold.py` does this work (`docs_fold.py check|fold|pending --shipped`,
  or `--config PATH`). `change_notes.py` is a thin caller with the same command line and exit codes. It
  prints `change_notes.py: the tool is docs_fold.py (<path>)` and runs it. It looks in this order:
  `$LUISMC_DOCS_FOLD` (empty means its own code), the docs plugin beside it in a dev-standards checkout,
  `.dev-standards-tools/claude/plugins/docs/scripts/`, `$DEV_STANDARDS_SCRIPTS`, the newest luismc-docs
  plugin cache copy, the marketplace checkout. It uses only a copy that carries `CHANGE_NOTES_API = 1`.
  When it finds none, it runs its own code, which does the same.

### DS39 — skip a merge that differs only in ignored paths

`ci_skip_check.py` today skips a default-branch run only when the pushed tree
equals a passed PR head's tree. Commits that land on the default branch between
the PR's last run and its merge (docs, the luismc-docs record, Markdown,
mobile apps with their own workflows) make the trees differ, so the full suite
ran again for nothing. New rule: skip when `git diff --name-only <head> <sha>`
is empty **or every changed path matches the workflow's own push
`paths-ignore` list** (read from the workflow file at `GITHUB_WORKFLOW_REF`; a
minimal parser for that one list, no YAML library), so "safe to skip" means
exactly "CI would not have run for these files". An optional `gate.json`
`ci_skip_paths` list replaces it when present. Glob semantics follow GitHub's
filter patterns (`**`, `*`, trailing `/**`). The reason line names the PR, the
head and the ignored paths that differed. Anything else, a parse failure, or no
`paths-ignore` list → `skip=false` (fail open, as now). Every track's `ci.yml`
lists at least `docs/**` and `**/*.md` under push `paths-ignore` (plus the
mobile app folders when those have their own workflows), so docs-only pushes,
such as the record commits, start no run at all.

## STACKSPEC 8.0.0 additions

### DL5 — build-artifact workflows run only when their inputs change

A workflow that builds a shipped artifact (installer, bundle, package, image) is
its own workflow, not a job of `ci.yml`, so the paths that feed it can filter it.
`adapters/github-actions/<track>/workflows/package.yml` (workflow name `Package`) is the
template: `on: pull_request` (types as `ci.yml`, drafts skipped by the job-level
`if`) and `push` to the default branch, both with a `paths:` list of the
directories and manifests that feed the packaged program, the workflow itself and
`scripts/delivery/smoke.json`, followed by the exclusions `'!docs/**'` and
`'!**/*.md'` (a documentation-only or record-only merge never builds); and
`workflow_dispatch:` so a build can always be started by hand. The runner is
`vars.CRSP_RUNS_ON_LINUX`, then `vars.CI_RUNS_ON`, like every workflow. Its artifact has one stable name
(`packaged-program`) and `artifact-prune.yml` lists `Package`. A product adjusts
the `paths:` list to its own layout; a product with no packaged program deletes
`package.yml` and its `artifact-prune.yml` entry.

### DL9 — `smoke_packaged.py` and `smoke.json`

```
smoke_packaged.py [--config scripts/delivery/smoke.json] [--start CMD] [--expect TEXT ...]
                  [--health URL ...] [--timeout SECONDS] [--cwd DIR]
```

`scripts/delivery/smoke.json` declares the check:
`{"smoke": {"start": "./dist/app", "expect": ["api ready", "worker-queue ready"], "health": ["http://127.0.0.1:8080/healthz"], "timeout_s": 60, "cwd": "."}}`.
`start` runs the PACKAGED program (executable, installed bundle, `docker run` of
the image). `expect` holds one readiness line per process the program starts,
itself included; each must appear in its combined output, in any order. `health`
URLs must answer 2xx. The script exits 0 when everything was seen, 1 when the
program exited first or a line never came (naming each one missing and showing
the last output), 4 on the time limit, 2 for a declaration it cannot use: no
file, invalid, or a `start` with nothing in `expect` and `health`. An empty
`start` means "this product ships no packaged program" and exits 0 with a
notice; it is the template's default until the product fills it. The whole
process tree is stopped at the end on every path; only processes the script
started are touched. `package.yml` runs it after the build.

### DL8 — `delivery_log.py`, the delivery log in the release notes

```
delivery_log.py publish --pr N [--remote origin] [--repo OWNER/NAME] [--dry-run]
delivery_log.py live    --pr N [--at ISO] [--remote origin] [--repo OWNER/NAME] [--dry-run]
```

`cleanup.py --pr N` collects, before it deletes anything, one row per change of
the train (the ready pull request's branch and every branch joined into it):
finished (the branch's last commit), joined (the merge commit that brought it into
the integration branch), CI start (the earliest start among the runs on the ready pull
request's branch created at or after the pull request was created, from
`gh run list --branch` and `gh pr view --json createdAt`, so an earlier fix-forward
round counts; the final head's runs when that listing fails), CI end (the latest
end of the runs on the final head, from `gh run list --commit`), queued (the
longest created-to-started wait among the runs of CI start) and merged (`mergedAt`).
Every time in the table is UTC and its headers say so.
After the deletions it writes the table into the train's GitHub release notes
(`--no-delivery-log` skips it; `--dry-run` writes nothing). The deploy job calls
`delivery_log.py live --pr N` after its smoke test; it sets `live` on every row
that has none. Time to live is live minus finished and is split into testing (CI
end minus CI start), queueing, and waiting (the rest: before CI, in the train,
the merge and the deploy). The release is the one whose tag points at the merge
commit; without one, `train-<merge date>-<N>` is created for the merge commit.
The table sits between `<!-- delivery-log:start -->` and `<!-- delivery-log:end -->`
with its rows as JSON in a comment, so a second call replaces the table, keeps
every value already recorded, and leaves the rest of the notes alone. Nothing is
committed to the default branch. A missing timestamp is `unknown` and so is every
figure that needs it; offline, without `gh`, without permission, or on any error
the script warns on stderr and exits 0, because the log must never fail a cleanup
or a deploy.

### Guards for agent sessions (STACKSPEC 13.8)

`suites.json` declares the suites; `run_suite.py NAME [CASE ...]`, `--measure NAME`,
`--list` and `--record-ci NAME --seconds S` run and time them. Local times go to
`.delivery/suite-times.json` (git-ignored with `.delivery/`), CI times apart from them;
`ci_watch.py` stores the step named by a suite's `ci_step` when it prints its summary.
Heavy: last full local run over 180 s, no local measurement, or `"measure": false`.
`session_guard.py` is the Claude Code `PreToolUse` hook for `Bash`
(`python scripts/delivery/session_guard.py`; `--check "CMD"` tests a command by hand).
It exits 2 with the reason on stderr to refuse: a full local run of a heavy suite or of
a suite that passed on the same tree (local or CI record), `--measure` under 30 days
after a measurement, `gh pr create` without `--draft` and `gh pr ready` from a branch
not matching `release_branches` of `tools/change-notes.json` (default `*-integration`).
Named-case runs are always allowed. `join.py` works without `gate.json`: it says the gate
is not configured and writes `"gate": "not configured"` to `join-result.json`.

## Speed probe, limits and database per worker (CIR10 L7, L8)

- `speed_probe.py [--runs 5] [--reference-ms MS] [--max-scale 3] [--json] [--result FILE] [--export-env]` times a fixed
  workload and prints the scale (median / reference, never below 1). `calibrate` writes the reference to
  `scripts/delivery/speed-probe.json` (`{"reference_ms": N}`); without it a built-in reference is used and the
  output says so. A scale above 3 is a refusal: exit 2, `--result` gets `"state": "error"`, never `success`.
  Exit 0 ok, 2 refused, 64 usage. Run it once at the start of the job that runs budgets and export
  `DELIVERY_SPEED_SCALE` (`--export-env` prints the line for `$GITHUB_ENV`).
- `scaled(ms)`: in Python `speed_probe.scaled`, in JavaScript `scaled.mjs`. Both read `DELIVERY_SPEED_SCALE`.
  At scale 1 the result is `ms` unchanged; above 1 it rounds up. An unreadable value or a scale above 3 raises;
  it is never treated as 1. Without the variable, `scaled.mjs` uses 1 (a developer machine) and Python probes.
- Naming: a test file with a timing budget is named `*.budget.test.*`, and runs only in the job that runs budgets,
  alone, on one runner. Which budgets exist is the project's.
- `ci.limits.<option>.{browser_workers, integration_workers, memory_gib}` in `.delivery/config.json`
  (`delivery_config.ci_limits()`): defaults `browser_workers` 2, `memory_gib` 8.5; `integration_workers` has none.
- `db_per_worker.py setup|teardown|name --base NAME [--workers N] [--phase template|workers|all] [--run]`: the
  template `<base>_tpl` is migrated once, then `<base>_w<K>` is created from it for each worker. Names are letters,
  digits and underscore only. Exit 0, 1 psql failed, 2 usage.

### DL25 — Windows learnings (CIR10 W1 to W5)

- `windows_real.py check|files` and `windows-real.example.json`: the table of tests that need a real Windows
  machine, with a `cap`, a `max_minutes` and a `marker` per file. `check` fails for a missing file, a file that
  lost its marker, a count over the cap, and any `os: windows` shard that is not `"set": "windows-real"` running
  only `@windows-real`. Nothing else runs on Windows.
- `artifact_prune.py --hold NAME --hold-workflow FILE`: every artifact of NAME is kept while the newest run of the
  workflow has not succeeded (failed, cancelled, running, or unreadable). Use it for the installer artifacts.
- `publish_token.py`: asks the publish service for a token, retries 5xx and no answer after 1, 2, 4 s, never a 4xx.
- `smoke.json` `"installer": true` needs `"rollback_check"`: the command that proves an update leaves a verified copy
  of the running version. It runs after the readiness checks.
- `rerun_args.py`: re-run files as paths relative to the test root with forward slashes, option values kept, and a
  re-run that crashed before running a test is a crash, not a second failure.
- `rerun_tests.py` (DL375, D312): rerun narrowing for every test job. After a red run, the next head's run of a job
  runs the tests that failed on that run plus the tests of the code changed since that run's head. The failure list
  is read from the previous run's test report (JUnit XML, Playwright JSON, `go test -json`) when there is one, else
  from the job log (pytest and unittest, vitest and jest, Playwright, go test, cargo libtest, cargo nextest); an
  unknown or unreadable format is "whole". Output is `mode` (`narrow`, `whole` or `current`), a `reason` and the
  runner arguments: pytest node ids, vitest `FILE -t REGEX`, Playwright `FILE:LINE` (or `--grep`), go `PKG -run
  REGEX` per package, cargo `--lib|--test T|--bin B -- --exact NAMES` per binary, nextest `-E FILTERSET`. Changed
  code maps to test files with `area_select.py` (`areas.*.tests`); a changed file with no area, or an area with no
  `tests`, is whole. Cargo and nextest select by name only, so changed code there is whole. `mode` is `whole` when:
  `ci.jobs.<job-id>.rerun` is `"whole"` (default `"failed+changed"`); the previous run was cancelled, timed out or
  ended in any state but failure; a valve changed (a lockfile, a toolchain file, a workflow file, a CI script under
  `scripts/delivery` or `scripts/ci`, or anything `ci_scope.py` does not call `affected`); or the failure list
  cannot be read. After a green previous run (or none) `mode` is `current`: today's behaviour. `ci_rerun_first.py`
  still orders jobs; this script narrows the tests inside one job. A narrowed green run is not the merge gate: the
  ready PR's full CI is.
- `windows-msi-linux.sh` and `windows-msi-check.yml`: the optional Linux MSI recipe. A CI check only; the shipped
  MSI is built on Windows (decision 10). Wine cannot write LZX, so the cabinet level is `mszip` off Windows.

### DL376 — Test guardrails guard (DL-99, D312 and D313)

- `test_guardrails.py [--root DIR] [--config FILE] [--json] [--mode warn|block]` reads the repository (it runs no
  test) and prints, per guardrail, `PASS`, `OFF (reason)`, or a count of breaks with up to 10 `file:line` offenders.
  `--json` gives `{mode, results: {G1..G7: {title, state, count, breaks: [{file, line, message}]}}, notes}`.
  `scan(root, cfg)` and `load_config(root)` are the importable parts. Exit 0 (warn mode, or block with no break),
  1 (block mode with a break), 2 (unreadable config or an unknown `mode`).
- Guardrails: G1 per-test timeout within unit 10 s, integration 60 s, e2e 120 s (vitest/jest `testTimeout` and
  per-test overrides, Playwright `timeout`, pytest-timeout, Go `-timeout`, nextest `slow-timeout` with
  `terminate-after`; plain `cargo test` is a break); G2 every workflow job has `timeout-minutes` of 30 or less;
  G3 no retries (Playwright `retries`, `--reruns`, flaky plugins, `retryTimes`, nextest `retries`, a re-run of failed
  files); G4 no sleeps or deadline-less loops in test files (counted per file); G5 at most 20 cases per test
  (`.each`, `parametrize`, Go table rows, rstest `#[case]`); G6 no mutation run and no property test with many runs
  (fast-check `numRuns` over 100, hypothesis `max_examples` over 100, proptest cases over 256) in a workflow triggered
  on `pull_request` or on a push to a non-default branch; G7 some workflow uploads test times (`ci-run-times`, a
  JUnit report or a timing JSON).
- Config in `.delivery/config.json`: `ci.test_guardrails.mode` (`warn` default, or `block`), `ci.test_guardrails.off`
  (guardrails turned off) with `ci.test_guardrails.reasons.<id>` (a guardrail turned off without a reason is
  reported and still scanned), `ci.jobs.<id>.timeout_minutes` (G2, lowers the 30) and
  `ci.jobs.<id>.test_timeout_s.{unit,integration,e2e}` (G1; lowers a limit, a higher value is a break).
- `fast_guards.py` runs it after the gate steps and the project's always-on guards, every push, no matter which
  files changed. In `warn` mode it never fails the run; in `block` mode a break fails it.

### DL455 — Workflow guards (D409, DELIVERYSPEC DL-134)

- `delivery_doctor.py` check `workflow-guards` reads every `.github/workflows/*.yml|yaml` with a small text parser.
- A `pull_request` trigger FAILS when a job can run on a draft. A job is guarded by an `if` with
  `!github.event.pull_request.draft` or `github.event.pull_request.draft == false`, an `if` that admits only other
  events, or a `needs` on a guarded job (without `always()`, `cancelled()` or `failure()` in its `if`). A trigger
  with only `types: [closed]` is exempt.
- A `push` trigger that reaches the default branch FAILS unless a step runs `same_tree_pass.py` or
  `ci_skip_check.py`, or `ci.same_tree_allow` lists the file (default `package.yml`, `release.yml`).
- `ci.draft_guard_allow` lists pull-request workflows that may run on drafts. A non-list value is a config error.
- Each finding is one line with the fix. No `.github/workflows`: ok, skipped with the reason.
- The workflows the plugin installs pass.

### DL452 — Docs index guard (D407)

- `fast_guards.py` runs the guard `docs-index-fresh` after the test guardrails, on the pushed tree (the
  `run_in_push_worktree` worktree, or the checkout itself when the pushed commit is checked out).
- It runs only when a changed file is under `docs/`. It skips with one printed line when no file is, when the tree has
  no `docs/docs.json`, or when no luismc-docs `docs_index.py` is found. The script is found as the join finds docs
  scripts (`join.find_docs_script`): `$LUISMC_DOCS_WORK`, the tree's own `claude/plugins/docs/scripts/`, the plugin
  cache, the marketplace checkout.
- It runs `docs_index.py check --root <tree>`, which only reads. Exit 1 with stale files fails the push with
  `FAIL always-on guard docs-index-fresh: generated docs are stale: <files>. Run docs_index.py build ...`. Any other
  failure of the check prints `not run` and does not block.
- It never writes to the real working tree or the pushed tree.

## Declared stack (DL406, DELIVERYSPEC R5.66)

- `stack.py` (stdlib only, importable by the other scripts) reads the optional `stack` block of `.delivery/config.json`: `e2e`, `unit`, `build` (arrays of tool names), `package_manager` (string), `e2e_spec_globs`, `test_globs` (arrays of globs). Any other field is a fault.
- `detect_tools(root) -> {tool: evidence_path}` reads files up to two folders deep (not `node_modules`, `target`, `.git`, `vendor`, build folders). `declared(cfg)` returns the block. `resolve(root, cfg)` gives each tool `known`, `declared` or `unchecked`; the declaration wins over detection.
- `KNOWN` lists the tools the checks handle today, each with the code that handles it: playwright, vitest, jest, pytest (`test_guardrails.py`), go, dotnet, pnpm (`delivery_common.py` package kinds), cargo (`test_guardrails.py`, `delivery_common.py`). With no `stack` block, the track preset (`PRESETS`: ts, go, rust, dotnet) stands as the declaration, so a default project sees no change.
- `delivery_doctor.py` check `stack.tools` fails at once, whatever `enforcement.mode` says, for a detected tool that is neither known nor declared. A declared tool that is not known is ok and prints `declared; delivery runs its commands but cannot judge them`.

## Flake quarantine (DS264, DELIVERYSPEC DL-121)

`.delivery/quarantine.json` lists the tests that are out of the blocking step: `{"tests": [{"test": "TestX", "task": "DS300", "review": "2026-12-05", "reason": "...", "suite": "go"}]}`. `test`, `task` (the task that fixes the flake) and `review` (YYYY-MM-DD) are required. A quarantined test is never retried until it passes (DL-99 G3). The project's blocking step leaves it out and a non-blocking step runs it and reports; `quarantine_check.py names` prints the test names for the step to use (for example `go test -skip`). `quarantine_check.py check` fails an entry with no task ID or a past review date and prints one plain line per entry saying what it loses; `quarantine_check.py line` prints the one line the session hook shows while any entry exists.
