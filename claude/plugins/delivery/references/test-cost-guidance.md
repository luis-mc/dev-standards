# Test cost guidance

Read this when you add or change tests, or when CI test time grows. The goal: tests that follow the code (first), fewer tests per CI run (A) and tests that cost less (B).

## Tests follow the code

- When a change makes a test obsolete or wrong, change the test or delete it in the same branch. No proof, twin or approval is needed. Never stop a task because a test must change.
- Keep the set lean: the fewest tests that prove each feature and its UX work. A test that adds CI time but catches nothing another test does not is deleted.
- Do not weaken a test only to make it pass while the behaviour it proves is still wanted. Fix the code instead.

## A. Fewer tests per run

- A PR proves only what it touches. Map paths to test targets (the path map). A PR runs the targets its diff reaches. An unmapped path runs everything, so keep the map complete.
- The full suite runs once per release, on the release PR's first run. Later pushes run the failed jobs and the jobs the fix touches. The rest is carried.
- No CI on main after a green merge of the same tree. A squash merge of a green head gives the same tree only if the base did not move. Compare tree hashes (`git rev-parse <sha>^{tree}`) before you cancel that run. Keep one job that saves the caches pull requests read.
- Balance shards by measured time, not by file count. Upload per-test timings every run. Update the weights when tests are regrouped.
- Workers match cores. Check the runner's CPU count, set workers to it, then measure: the app server and database use the same cores.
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
- A unit test must not need a browser. Assert on the rules or the markup without one, or move the test to e2e. Never install a browser in the unit job: the test passes on a runner that kept a browser cache and fails on a fresh one.

## C. Fewer tests to keep (DL581)

Delete with proof, not by count.

- Delete migration-parity tests (new code against recorded output of old code) once the move is done.
- Delete packages, scripts, recorders and fixtures that nothing runs. Trace reachability from shipped apps, build scripts, CI lists, hooks and native file reads. Imports between dead modules do not count.
- Delete duplicates across levels and viewport x page x state cross products. One viewport per behaviour.
- Before you delete a test, name the behaviour and the test that stays. Break the behaviour on purpose and see the test that stays fail. Then delete in a small separate change.
- Keep guard, security, data-safety, installer, release and regression tests. Never delete one on speed alone.
- Rank tests by duration and read the top 50 first. Report time saved in seconds, not tests deleted.

## D. Faster runs that stay correct (DL581)

- Measure compile time and test time apart, per job. A saving off the longest `needs` chain does not make the run faster.
- A cache that restores is not a cache that helps: the step after the restore must get faster. A key of only a lockfile hash never refreshes. A runner name in a key never hits on hosted runners.
- Never use an ESLint cache with type-aware rules: a cached run can pass a file that an uncached run fails.
- Never set all file times to one value to get Go test-cache hits: a changed file of the same size then reports `ok (cached)`.
- Do not compile the same code twice. One `cargo clippy` covers `cargo check`. Use `--no-build` only in the job that built.
- Sign in once with `storageState`, not in every `beforeEach`. Do not share one page between tests.
- Turn parallel workers on only after a run with `--repeat-each`, `-count` or `-shuffle=on` shows no shared state.
- Do not hide flakes with retries. Report flaky tests, then fix them. Record a trace `on-first-retry`, not for every test.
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
