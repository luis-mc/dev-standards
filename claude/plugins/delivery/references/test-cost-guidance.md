# Test cost guidance

Read this when you add or change tests, or when CI test time grows. The goal: tests that follow the code (first), fewer tests per CI run (A) and tests that cost less (B).

## Tests follow the code

- When a change makes a test obsolete or wrong, change the test or delete it in the same branch. No proof, twin or approval is needed. Never stop a task because a test must change.
- Keep the set lean: the fewest tests that prove each feature and its UX work. A test that adds CI time but catches nothing another test does not is deleted.
- Do not weaken a test only to make it pass while the behaviour it proves is still wanted. Fix the code instead.

## A. Fewer tests per run

- A PR proves only what it touches. Map paths to test targets (the path map). A PR runs the targets its diff reaches. An unmapped path runs everything, so keep the map complete.
- The full suite runs once per release, on the release PR's first run. Later pushes run the failed jobs and the jobs the fix touches. The rest is carried.
- No CI on main after a green merge of the same tree. A squash merge of a green head gives the same tree, so cancel that run.
- Balance shards by measured time, not by file count. Upload per-test timings every run. Update the weights when tests are regrouped.
- Workers match cores. Run 4 workers on a 4-core runner.
- Run format and other cheap checks before push, not in CI.
- Do not run a suite less often to save time. Which runs a suite gets is an owner decision. Every saving here keeps every check on every run.
- A gate that applies to some runs only (lint before e2e on task branches, none on a release run) is two callers, not one `needs:` chain. `needs:` waits whatever `if:` says. Gate time is the longest chain of `needs`, not the longest job.
- A cache key carries the lockfile hash, a family name and a time bucket (week or month). A key frozen by the lockfile never refreshes. Log a `::warning::` when a restore falls back, so a silent fallback is counted.
- An expensive fixture becomes a once-per-process template that each test copies. Count the helper calls before and after.
- Before deleting a duplicate CI step, map its trigger paths to the copy that stays.
- When CI time grows, read the per-job times and the shard max/mean ratio first. A ratio above 1.35 (`ci_report.shard_ratio_max`) means the shard weights are stale; balanced shards still put about 16% of runs above 1.25. Name sharded jobs `<name> K/N`, or list them in `ci_report.sharded_jobs`, or the ratio is not checked. A run with a failed or cancelled shard, or a rerun narrowed to failed tests, is skipped.

## B. Cheaper tests

- Load once, check many. A test opens a page or fixture once and runs every check on it: widths by resizing, themes by switching the attribute. The failure message names the width, theme and check. Use soft asserts so one failure does not hide the rest.
- Never generate tests from a cross product of cheap dimensions. Loops over widths, themes and modes go inside a test, not around `test()`. Only a dimension that needs a fresh setup (signed in or out, another mocked backend, a setting that needs a reload) makes separate tests.
- A new dimension is a cost review. When a change adds a value to a list that multiplies tests (a look, theme, width, state, locale), report the change in test count and test minutes in the PR. A file that grows over 25% in test minutes needs a line saying why.
- Wait on the page's own ready signal (the heading, the data shown), never on time or `networkidle`.
- Set time limits per tier: a per-test and a per-job limit, so a hang fails in minutes.
- Keep tables small. A table over about 20 rows is split or justified. It is often a cross product in disguise.
- Unit first. A check that needs no browser is a unit test. End-to-end tests are for flows and what only a real page shows.

## C. Fewer tests to keep (DL581)

These come from real runs. Delete with proof, not by count.

- Delete migration-parity tests (new code against recorded output of old code) once the move is done.
- Delete packages, scripts, recorders and fixtures that nothing runs. Trace reachability from shipped apps, build scripts, CI lists, hooks and native file reads. Imports between dead modules do not count.
- Delete duplicates across levels, viewport x page x state cross products, trivia, and literal-text checks of workflow and config files. One viewport per behaviour.
- Never trim by count per file. List coverage per feature before and after.
- Keep guard tests, security, data safety, installer and release behaviour. Before you delete a data-safety check, prove the shipped code still has one.
- Rank tests by duration and read the top 50 first.
- Traps: guard documents name the tests that enforce them. CI list files (shards, platform sets, timing files) keep stale paths. Guards that read `git ls-files` fail until the deletions are staged. Dead-code removal needs several passes. A test that skips when its fixture server fails is silent dead weight. Parallel agents must not share a scratch folder. A lockfile bump can break platform-only code another platform never compiles. A delete list written on Windows carries CRLF, and `xargs` then deletes nothing.

## D. Faster compiles and caches on hosted runners (DL581)

- Measure compile time and test time apart, per job.
- Rust: when tests do heavy work, optimize dependencies in test builds (`[profile.test.package."*"] opt-level = 2`). It costs cold compile time, so measure both.
- Job and test-thread limits meant for a shared home PC must not apply on hosted runners. Detect `RUNNER_ENVIRONMENT=github-hosted`.
- Keep a second lint pass on another OS only for code the first cannot compile.
- Hosted runners start empty. Self-hosted ones hide a missing cache.
- Cache the Rust target folder and crate registry, keyed on lockfile, manifests and toolchain. A target path that holds the runner name never hits on hosted: use a fixed name.
- Cache the pnpm store keyed on the lockfile. Cache turbo, lint and typecheck per job and restore them by prefix.
- One composite action, `.github/actions/ci-cache`, does this and runs only when `runner.environment == 'github-hosted'`. Self-hosted runs are unchanged. It uses `runner.workspace`, because a cache path must not contain `..`.
- Set longer timeouts for hosted only. The shipped templates keep literal job timeouts (15 and 30 minutes) because a guard test caps them at 30. Raising them is an owner decision: change the guard and the template together.
- Cache rules, as GitHub documents them (not re-checked in this task, no network to the docs): only caches of the default branch are shared across pull requests. A failed job saves no cache by default. The limit is 10 GB per repository.

## E. Placement and money (DL581)

- When the runner type changes, re-plan job placement. A split that is free on own machines can be slower and dearer hosted.
- Windows costs more per minute than Linux. Run Windows only for tests that check the platform.
- Check as much as possible locally. Set a spend stop below the included budget.
- To audit all of this, use the skill `luismc-audits:ci-optimization-audit`.

## Allow comment and defaults

- `test_cost.lint` is `strict` by default: any finding fails the gate. Set `warn` to print only, `off` to skip.
- When a cost is justified, put `test-cost: allow <reason>` in a comment on that line or the line above (`#`, `//` or `/* */`). The reason must say why. An allow with no reason is reported as TC-0 and exempts nothing.
- A write-time hook runs the lint on each test file you write and returns the findings in the same turn. Fix them there.
- Findings that existed when the installer brought in the lint are in a dated baseline, `scripts/delivery/test-cost-baseline.json`. Strict does not fail on them until their line changes. Only the installer adds to it; fixed entries drop out (`test_cost_lint.py --prune-baseline`, or the next update).

## The measured case

One project, per-test durations summed across shards (test minutes, not wall time).

| Step | e2e tests | e2e test minutes | Slowest shard |
|---|---|---|---|
| Before regrouping | about 3,800 | not measured (job sum 31 to 41 min) | 8 to 14 min |
| Route file regrouped (load once) | 1,829 | 45.6 | 6 to 9 min |
| One more "look" added to one file | 2,290 | 61.2 | 12 min |

Tests were generated as page x check x state x width x theme x look, and each loaded its page. One new look took a file from 304 to 640 tests and from 8.1 to 19.7 test minutes. No new behaviour was tested.

## How to measure

1. Pick one full green run before the growth and one after.
2. Download the per-test timing artifacts of both.
3. Sum duration per spec file.
4. Sort by delta.
5. Read the loop structure of the top file. It usually explains most of the change. This took about 5 minutes and pointed at one file for 75% of the growth.
