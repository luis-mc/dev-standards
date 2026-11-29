# DS337 report: one home per rule, DELIVERYSPEC

Status: done (time box reached). Owner decision D359 applied to the delivery, delivery-speed and lifecycle feature specs. test-cost needs no change.

## Applied

### `docs/features/delivery/spec.md` (commit 7de6b57)

Each row keeps its ID and now cites the DL row. Only this repository's detail (file names, commands, event names, tests) stays.

| Row | Now held by | Detail kept in the row |
|---|---|---|
| R5.36c | DL-114 | `cancel_old_run.py` usage, test |
| R5.36d | DL-115 | the suffix list, the skip reason text, test |
| R5.36e | DL-88 (the DL426 worktree reading) | `git worktree list`, test |
| R5.74 | DL-116 | test |
| R5.75 | DL-117 | test |
| R5.76 | DL-118 (and DL-112 for the release check) | the `lifecycle_release_check.py` acceptance, test |
| R5.77 | DL-119 | compare call, `merge.update_failed`, test |
| R5.78 | DL-120 | class names, default patterns, `ci.retry_failed`, test |
| R5.79 | DL-121 | file format and required fields, `names`, session line text, test |
| R5.80 | DL-122 | e2e scope `ui-changed`, skip reason text, test |
| R5.81 | DL-123, DL-124 | hook files, test |
| R5.82 | DL-125 | `affected_targets.py` commands, `scaffold`, doctor check name, test |
| R5.83 | DL-126, DL-127 | the DS270 task list, test |
| R5.85 | DL-129 | hook files, test |
| R5.86 | DL-130 | hook file, test |
| R5.87 | DL-131 | command, test |
| R5.89 | DL-80 (first-run rule) | `ci_scope.py`, `changed_areas.py`, `--carry` |

RF-M1, Option 4 stated three times. The survivors are R13.30 to R13.36, R13.41, R13.43 and R13.44, as the review named them. The extra detail went into them. The other rows keep their IDs and say "Removed (DS337): stated once in ...":

| Removed row | Now held by | What moved |
|---|---|---|
| R13.40 | R13.31 | the wait starts at `created_at`; a GitHub-hosted job does not count; a job belongs to the shard named in its job name |
| R13.42 | R13.41 | the fallback starter, the routine template, no watchdog job, up to an hour late |
| R13.45 | R13.35 | one warning per commit and launch kind when a cap is hit |
| R13.51 | R13.30 | Option 4 name, Windows only `github-hosted`, 10 as an example, `only_for`, hosted Windows scope (owner answers 6, 7) |
| R13.52 | R13.31 | now minus `created_at`, only waits for a runner count (owner answer 5) |
| R13.53 | R13.32, R13.33 | git refuses a second create (owner answer 9), the main job claims first, `cleanup.py` deletes old claims, `cloud_status.py post` same-sha check |
| R13.54 | R13.41 | the starter (owner answer 1), `runner_health.py` and `after_min_if_offline` |
| R13.55 | R13.34 | (same rule) |
| R13.56 | R13.35, R13.30 | caps optional (owner answer 4), the run waits when a cap is hit, the GitHub spending limit as a by-hand step |

The sentence "Option 4 ... (R13.51)" in section 7 now cites R13.30.

### `claude/plugins/delivery/references/deliveryspec.md` (commit 7de6b57)

- DL-80 now says what a first run is: "a head with no earlier completed run of this workflow on this pull request". Only R5.89 said it before, and a project must follow it. No ID moved. The table format is unchanged.
- Change note: `docs/architecture/changes/DS337-one-home-delivery.md`. It names the spec and `claude/plugins/delivery/.claude-plugin/plugin.json`.

### `docs/features/delivery-speed/spec.md` (commit 23f0b76)

| Row | Now held by | Detail kept |
|---|---|---|
| R5.17 | DL-96 | guidance file |
| R5.18 | DL-97 | hook file |
| R5.19 | DL-98 | the three `fail_fast` values |
| R5.21 | DL-99 | `test_guardrails.py`, `fast_guards.py` on every push |
| R5.26 | DL-LC1 | what the contract names |
| R5.27 | DL-LC2, DL-LC3 | |
| R5.28 | DL-109, DL-110, DL-111 | folder; tray, boot and pairing checks |
| R5.29 | DL-112, DL-125 | script name |
| R5.30 | DL-113 | script name, session hook |

### `docs/features/lifecycle/spec.md` (commit 6ceaf9e)

- R1.3 cites DL-LC2 and DL-LC3. R1.4 cites DL-109, DL-110, DL-112, DL-125 and DL-96. R1.6 cites DL-113. Each names the delivery-speed row that builds it. Before, they pointed only at the delivery-speed rows; the shipped rows are the home (D359).

### Feature notes

`docs/features/delivery/changes/DS337.md`, `docs/features/delivery-speed/changes/DS337.md`, `docs/features/lifecycle/changes/DS337.md` (written by `docs_fold.py note`).

## Stale text found (kept the true side)

- f/del R5.74 said "A release pull request runs everything unless `release_full` is false". DL-116 and DL-80 say the first run is full and later heads are carried (DS287, R5.88, R5.89). The old R5.74 text was stale. DL-116 holds the rule now.
- f/dsp R5.18 said "`cancel_joined_runs.py` skips such runs unless `--blocks-all`". The script was removed (D324; f/del R5.22). The clause is gone (RF-S2).

## Not applied

- f/del rows that restate other DL rows were not reached in the time box: R5.14 (DL-86), R5.16 (DL-31), R5.18 (DL-93), R5.24 (DL-94), R5.34 (DL-53), R5.56 (DL-95), R5.71 and R5.99 (DL-03, DL-05). Each needs the same pair check.
- f/del R5.84 already cites DL-128 (DS324). Unchanged.
- f/del R5.88 (carry plan) holds the carry mechanics. DL-80 states only the outcome. It is plugin detail, not a duplicate. Kept.
- f/del R5.95 (merge push carries what the PR proved) is close to DL-76 but not the same text. Not changed. Worth an owner look: DL-76 may want to cite the carry.
- f/dsp R5.5 (train freeze) against DL-01, and R5.22 and R5.24 (run cancels), were not compared in the time box.
- test-cost: R5.2 and R5.3 state this repository's own deviations from DL-80 and DL-99 G6, with reasons. The other rows are about this repository's CI. No change, as the brief expected.
- Review items inside DELIVERYSPEC only (RD-D2 to RD-D16, RD-M1 to RD-M11) are not feature-spec pairs, so they are out of D359 scope.

## Not mine

None.

## Tests run

- `spec_check.py` (all specs, and `deliveryspec.md` alone): 0 errors, 0 warnings.
- `docs_check.py`: 0 errors, 0 warnings.
- `test_rule_ids.py` (`run_suite.py rule-ids`): passed, 79 code files, 116 rows. Run after each change.
- `test_rule_tags.py` (`run_suite.py rule-tags`): passed, 48 of 48 rule lines tagged. Run after each change.
- `test_ds_enforcement.py` (`run_suite.py --measure ds-enforcement`): 33 passed, 0 failed.
- `change_notes.py check --config tools/change-notes.json`: ok.
- The session guard refused the full suites until they were measured. Each one ran once with `run_suite.py --measure`, which took under 3 s. No workflow was started.

READY
