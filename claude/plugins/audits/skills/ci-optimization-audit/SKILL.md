---
description: CI speed and cost audit of the current repo: time per job, test and build waste, caches, runner placement, with ranked findings and no auto-fix. Use for a slow CI or CI cost review, or on /luismc-audits:ci-optimization-audit.
model: opus
effort: medium
---

# CI Speed & Cost Audit

Find the fastest CI run that keeps good coverage. This skill **measures, ranks and reports. It does not change code, tests or workflows**. A person triages the findings first.

## Process

1. **Measure real runs first.** Take the last 20 green runs on the default branch and the last 20 on pull requests. Use a script, not the model, to add up times:
   `gh run list --workflow <file> --status success --limit 20 --json databaseId,createdAt,updatedAt`
   `gh api repos/{owner}/{repo}/actions/runs/{id}/jobs --jq '.jobs[] | {name, runner_name, labels, steps: [.steps[] | {name, started_at, completed_at}]}'`
   Split each job into setup, compile, test and upload. Mark the critical path (the longest chain of `needs`, not the longest job). Compare a cold run (cache miss) with a warm one.
2. **Read the top 50 tests by duration** from the timing artifacts or the test reports. Read them before any other test.
3. **Trace reachability** of packages, scripts, recorders and fixtures from shipped apps, build scripts, CI lists, hooks and native file reads. Imports between dead modules do not count.
4. **List coverage per feature** before you propose a test deletion. Never rank by count per file.
5. **Label every number.** Measured from a run: give the run id. Otherwise write `estimate` and the basis. Say what you could not measure or verify (for example GitHub cache rules you did not re-read).
6. Keep output short. Use native file tools and scripts. Do not print logs.

## Severity Rubric

- **P0 (Critical):** over 25% of the critical path, or a cache that can never hit, or a wrong-runner spend that passes the budget.
- **P1 (High):** 10 to 25% of the critical path, or a double compile, or a job that repeats work another job did.
- **P2 (Medium):** 3 to 10%, or waste that grows with the repo.
- **P3 (Low):** under 3%, or hygiene.

A finding that lowers coverage the repo needs (guard, security, data safety, installer, release behaviour) is not a saving. Report it as rejected, with the reason.

## Checklist

### 1. Time
- Time per job and per step, split into setup, compile, test, upload.
- Critical path against the longest job. Cold against warm.
- Shard balance: max over mean per sharded job. Above 1.35 the weights are stale.
- Jobs that wait on `needs` for no reason.

### 2. Tests
- Slowest 50 tests.
- Migration-parity tests (new code against recorded output of old code) after the move is done.
- Duplicates across levels (unit, integration, end-to-end).
- Cross products: viewport x page x state. One viewport per behaviour.
- Trivia and literal-text checks of workflow and config files.
- Tests of unreachable code.
- Tests that skip when their fixture server fails: silent dead weight. Count skips per run.
- Coverage per feature, before and after the proposed change.
- Keep: guard tests, security, data safety, installer and release behaviour. Before a data-safety check is dropped, show the shipped code still has one.

### 3. Dead weight
- Dead packages, scripts, recorders and fixtures.
- Heavy build dependencies that nothing needs in CI.
- Traps: guard documents that name enforcing tests; CI list files (shards, platform sets, timing files) with stale paths; guards reading `git ls-files` that fail until deletions are staged; dead-code removal that needs several passes; parallel agents sharing a scratch folder; lockfile bumps that break platform-only code; delete lists with CRLF.

### 4. Compile
- Compile time against test time, per job.
- Rust: `[profile.test.package."*"] opt-level = 2` when tests do heavy work. It costs cold compile time: give both numbers.
- Job and thread limits meant for a shared home PC that also apply on hosted runners (`RUNNER_ENVIRONMENT=github-hosted`).
- Double compiles. Build once and reuse artifacts.
- A second lint pass on another OS that compiles nothing the first cannot.

### 5. Caches
- What is cached: Rust target and registry, pnpm store, turbo, lint, typecheck.
- Hit rate per cache from the run logs. Keys that can never hit: a path or key with the runner name, a key that carries the commit and has no restore prefix, a path with `..`.
- Keys carry lockfile, manifest and toolchain. Restore by prefix.
- Hosted runners start empty: check the hosted path, not only the self-hosted one. A composite action gated on `runner.environment == 'github-hosted'` leaves self-hosted runs unchanged.
- Size against the 10 GB per-repository limit (`gh api repos/{owner}/{repo}/actions/cache/usage`). Only default-branch caches are shared across pull requests. A failed job saves no cache by default. Check these against the GitHub docs; say what you could not verify.

### 6. Placement and money
- Which job runs on which system, and why.
- Cost per minute by system. Windows costs more than Linux: Windows only for tests that check the platform.
- A split that is free on own machines but slower and dearer hosted.
- Path filters, affected-only runs, docs-only skips.
- Timeouts: longer for hosted only. A spend stop below the included budget.
- What can be checked locally before push.

## Output Formatting

**No Conversational Fluff.** Omit greetings and post-audit commentary. Go directly to the ranked findings, highest saving first (P0 to P3). If nothing survives verification, output: `[CI OK] No material CI speed or cost waste found.`

For each finding, output exactly this layout:

*   **Finding [ID]: [Short, Quantitative CI Waste Name]**
    *   **Severity:** [P0 / P1 / P2 / P3]
    *   **Area:** [Time / Tests / Dead weight / Compile / Caches / Placement and money]
    *   **Location:** `[File path]:[Line number]` or the job and step name
    *   **Defect Statement:** One sentence naming the waste.
    *   **Saving:** [N minutes per run, measured from run <id>] or [N minutes per run, estimate: <basis>]
    *   **Coverage Risk:** What coverage is lost, or `none`, with the check that shows it (coverage list before and after).
