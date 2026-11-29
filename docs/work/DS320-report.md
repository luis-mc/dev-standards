# DS320 report: delivery review fixes

Source: `origin/DS312-delivery-spec-review:docs/work/DS312/delivery.md`. Paths below are under `claude/plugins/delivery/` unless they start with `docs/`.

Owner decision applied (RD-N1, RD-C1): a version edit is refused on every branch. Only the fold commit on the default branch may change a version. `change_notes.py check` marks the fold commit as a change on the default branch that deletes a change note.

Change notes: `docs/architecture/changes/DS320-delivery-fixes-plugin.md` (plugin.json, minor) and `docs/architecture/changes/DS320-delivery-fixes-spec.md` (DELIVERYSPEC, patch).

## Applied

| ID | File | Old | New |
|---|---|---|---|
| RD-N1, RD-C1 | `templates/shared/scripts/delivery/change_notes.py` | It is folded into the version and the change log on the release branch (change_notes.py fold). | It is folded on the default branch after the release merges (DL-24). |
| RD-N1, RD-C1 | `change_notes.py` (check) | release = is_release_branch(names, cfg); a release branch skips every check | fold = is_fold(...): only on the default branch, and only in a change that deletes a change note (the fold commit), are the checks skipped. Every other branch, release and integration branches too, is checked in full. |
| RD-N1, RD-C1 | `change_notes.py` (messages) | ...on a feature branch. / Fold them: change_notes.py fold (on a release branch), then push. / help: fail on a version or change-log edit off a release branch | ...on any branch. / Fold them: change_notes.py fold (on the default branch, after the release merges), then push. / help: fail on a version or change-log edit (only the fold commit on the default branch may make one) |
| RD-N1, RD-C1 | `templates/shared/scripts/delivery/CONTRACT.md` U7 | on a branch that is not a release branch, fails when the diff ... Release branches: `gate.json` `release_branches` (globs; default `["*-integration", "release/*"]`). / refuses a `"version"` edit in a listed manifest off release branches | on every branch, fails when the diff ... The one exception is the fold commit: on the default branch, a change that deletes a change note is the fold, and only its notes are checked. A release or integration branch has no exemption (DS320). / refuses a `"version"` edit in a listed manifest on every branch except in the fold commit |
| RD-S10 | `CONTRACT.md` | ## Tests (in `tools/` of this repository) | ## Tests (in `claude/plugins/<plugin>/tests/`) |
| RD-N4 | `claude/plugins/delivery/references/deliveryspec.md` | The claude-setup asset is a byte copy, kept equal by a plugin test. | claude-setup writes this file only at user level; for a project target it writes no copy (D339). |
| RD-D4 | `claude/plugins/delivery/references/deliveryspec.md` | The ready PR's CI is the one full run (DL-80). The join does not fold | CI scope on the ready PR is DL-80's rule. The join does not fold |
| RD-D4 | `claude/plugins/delivery/references/deliveryspec.md` | a path in no list runs everything (and fails the pull request's area check, DS287 R5.94), and a release pull request runs everything on its first run unless `release_full` is false; with `--carry` a later head runs only the areas changed since each job's last passing head (DS287; DL-97, DL-98 unchanged). The first-run full run and the carry are DL-80's rule. | a path in no list runs everything (and fails the pull request's area check, DS287 R5.94). The first-run full run (off when `release_full` is false) and the carry (`--carry`, DS287; DL-97, DL-98 unchanged) follow DL-80. |
| RD-D4 | `claude/plugins/delivery/references/deliveryspec.md` | \| DL-122 \| One full run per change (DL-80); agents test as DL-12 says. | \| DL-122 \| CI scope is DL-80's rule; agents test as DL-12 says. |
| RD-D5 | `claude/plugins/delivery/references/deliveryspec.md` | - `watcher.merge_mode` (DL-03): `auto` (default) or `manual`. In `manual` the watcher never merges (`merge_on_green` is forced off), PreToolUse refuses a session's merge as in `auto`, Q-4 skips green PRs and the Stop hook says once per session that a green PR waits for the owner. Any other value reads as `auto`. | - `watcher.merge_mode`: `auto` (default) or `manual`. Any other value reads as `auto`. `manual` forces `merge_on_green` off. The rule is DL-03. |
| RD-D5 | `claude/plugins/delivery/references/deliveryspec.md` | - D5 The watcher pushes the next train, opens its ready PR (DL-08) AND merges the previous train | - D5 (14 Oct) The watcher pushes the next train, opens its ready PR (DL-08) AND, as DL-03 says, merges the previous train |
| RD-D6 | `claude/plugins/delivery/references/deliveryspec.md` | G3 no retries in CI (DL-121). | G3 no retries in CI (see DL-121). |
| RD-D6 | `claude/plugins/delivery/references/deliveryspec.md` | \| DL-120 \| Retry infrastructure errors once, never a test. With | \| DL-120 \| Retry infrastructure errors once. A test is never retried (DL-121). With |
| RD-D7 | `claude/plugins/delivery/references/deliveryspec.md` | LC-32: artifact names are `<Product>-<version>-<os>-<arch>.<ext>`, and public packages | LC-32: artifact names follow DL-96, and public packages |
| RD-D8 | `claude/plugins/delivery/references/deliveryspec.md` | (owner decision 26 Nov, DS269). This replaces the every-target reading of DL-112. Each target | (owner decision 26 Nov, DS269). Each target |
| RD-D13 | `claude/plugins/delivery/references/deliveryspec.md` | \| DL-66 \| Show times in the owner's zone, labelled (Lisbon). Stamp | \| DL-66 \| Show times in the owner's zone, labelled (Lisbon). Use `tz`; the artifacts manifest `timezone` must name the same zone. Stamp |
| RD-D14 | `claude/plugins/delivery/references/deliveryspec.md` | \| Q-1 \| Ask every open question at once; never trickle (Q-5). When the owner asks for questions, ask every pending question in one go, in back-to-back dialogs of up to 4 questions each, without waiting to be asked again. \| | \| Q-1 \| Ask every open question at once, in back-to-back dialogs of up to 4 questions each, without waiting to be asked again. \| |
| RD-S1, RD-D15 | `claude/plugins/delivery/references/deliveryspec.md` | ## 4. Build split: four parts by file ownership  Commit the shared contract to the integration branch before any part is built. The contract is section 2 of this file as `claude/plugins/delivery/references/ledger-schema.json` (JSON Schema) and the config shape `.delivery/config.json` (caps, work_root, tz, brief_markers, train_label_re, measure_globs, eta_table, outbound_deny). The home is the plug ... (whole section  … | ## 4. Build split: four parts by file ownership  Built. Code lives in `claude/plugins/delivery/`. |
| RD-C3 | `claude/plugins/delivery/references/deliveryspec.md` | the branch holds a report (`agents[].report`, else `docs/work/<task>*.md`) | the branch holds a report (`agents[].report`, else a file under `docs/work/` whose path contains the task ID) |
| RD-C5 | `claude/plugins/delivery/references/deliveryspec.md` | \| PRE on launch injects as additionalContext the open To do/Waiting tasks with the same app/owner, and any overlap with running agents' `owns[]`. It denies only when a running agent owns the same paths (DL-41). DS270 (DL-126) adds one deny per launch that names a task when another open To do or Waiting task shares its area; the hook injects no context \| | \| Deny once per launch when another open task shares the area (DL-40, DL-126). Deny a launch whose paths a running agent owns (DL-41) \| |
| RD-S2 | `claude/plugins/delivery/references/deliveryspec.md` | \| TEXT (proxy DL-34) \| | \| TEXT (proxy DL-32a) \| |
| RD-S3 | `claude/plugins/delivery/references/deliveryspec.md` | \| ~ `change_notes.py`; marker check not confirmed \| | \| Y `change_notes.py`; `.githooks/pre-commit` marker check \| |
| RD-S4 | `claude/plugins/delivery/references/deliveryspec.md` | ## 6. Project config: `.delivery/config.json` (plugin 0.2.0) | ## 6. Project config: `.delivery/config.json` |
| RD-S5 | `claude/plugins/delivery/references/deliveryspec.md` | - D6 Runner orchestration by the watcher. It cancels CI runs that a newer push to the same PR replaced. It holds dependabot and other non-train CI runs (cancel, then re-run after) while a train's CI runs. | - D6 (14 Oct) The watcher cancels replaced runs and holds non-train runs while a train's CI runs (`runner_plan`). |
| RD-S7 | `claude/plugins/delivery/references/deliveryspec.md` | `checks_off` may list `DL-124` (DS303 fixed the key; the hook used `DL-123`). | `checks_off` may list `DL-124`. |
| RD-S9 | `claude/plugins/delivery/references/deliveryspec.md` |     "state": "queued\|running\|pushed\|done\|empty\|stalled\|failed\|stopped"   // stalled: DL-32   }], |     "state": "queued\|running\|pushed\|done\|empty\|stalled\|failed\|stopped",  // stalled: DL-32     "done_by": "merged\|deleted\|report-ready\|report-not-ready\|session\|…",  // DL-32a     "result": "ready\|not-ready\|failed", "needs_check": false, "done_at": ISO,     "trigger_id": "trig_…",                        // routine id, for list_runs (DL-32a)     "report": "docs/work/DV152/report.md"          // report pat … |
| RD-S9 | `claude/plugins/delivery/references/deliveryspec.md` | \| `agents[].last_checked` \| POST hook | \| `agents[].done_by`, `done_at`, `needs_check` \| watcher (`branch_signal`, DL-32a); `delivery_ledger.py agent-done` \| \| `agents[].result` \| `delivery_ledger.py agent-done` and the shipped-train close (`agents_done`) \| \| `agents[].trigger_id`, `agents[].report` \| no plugin writer: the row's creator may set them; the watcher reads `report`, the Stop hook reads `trigger_id` \| \| `agents[].last_checked` \| POST  … |
| RD-S13 | `claude/plugins/delivery/references/deliveryspec.md` | only under the work root (`C:\Work\...`), never | only under `work_root` (`.delivery/config.json`), never |
| RD-G1, RD-G2, RD-G4, RD-G5, RD-G7 | `claude/plugins/delivery/references/deliveryspec.md` | A retired row keeps its ID as one line that says where the rule went (`Merged into Q-4.`). Its ID is never reused.  | A retired row keeps its ID as one line that says where the rule went (`Merged into Q-4.`). Its ID is never reused.  Terms used in the rules:  - **Task agent**: a session that does one task on its own branch. - **Orchestrator**: the main session. It launches task agents and joins their branches. - **Watcher**: the delivery plugin's watcher script. It pushes trains and merges (DL-03). - **Owner**: the person who owns t … |
| RD-G5 | `claude/plugins/delivery/references/deliveryspec.md` | Do not re-run the full gate after a join fix. | Do not re-run the full local gate after a join fix. |
| RD-G6 | `claude/plugins/delivery/references/deliveryspec.md` | Each rule has an ID (`DL-nn`, `Q-n`, `D-n`) that hooks | Each rule has an ID (`DL-nn`, `Q-n`) that hooks |
| RD-G6 | `claude/plugins/delivery/references/deliveryspec.md` |  - D1  |  - D1 (14 Oct)  |
| RD-G6 | `claude/plugins/delivery/references/deliveryspec.md` |  - D2  |  - D2 (14 Oct)  |
| RD-G6 | `claude/plugins/delivery/references/deliveryspec.md` |  - D3  |  - D3 (14 Oct)  |
| RD-G6 | `claude/plugins/delivery/references/deliveryspec.md` |  - D4  |  - D4 (14 Oct)  |
| RD-G6 | `claude/plugins/delivery/references/deliveryspec.md` |  - D7  |  - D7 (14 Oct)  |
| RD-G6 | `claude/plugins/delivery/references/deliveryspec.md` |  - D8  |  - D8 (14 Oct)  |
| RD-G6 | `claude/plugins/delivery/references/deliveryspec.md` |  - D9  |  - D9 (14 Oct)  |
| RD-E1 | `claude/plugins/delivery/references/deliveryspec.md` | one line `LC-n PASS\|FAIL` per check | one line `LC-n PASS\\|FAIL` per check |
| RD-E1 | `claude/plugins/delivery/references/deliveryspec.md` | one `<area>=true\|false` per area | one `<area>=true\\|false` per area |
| RD-E4 | `claude/plugins/delivery/references/deliveryspec.md` | it never waits for the slowest cargo. \| owner lesson \| G \| STOP (warn) \| | it never waits for the slowest cargo. \| owner lesson \| G \| TEXT \| |
| RD-E5 | `claude/plugins/delivery/references/deliveryspec.md` | \| `trains[].phases.actual` written only by events \| N (hand-drawn chart) \| | \| `trains[].phases.actual` written only by events \| ~ `CI_SERIAL` (CONTRACT.md U8), DL-01 \| |
| RD-E6 | `claude/plugins/delivery/references/deliveryspec.md` | run `reach_check.py`; fetch locally on failure. \| rules \| G \| PRE `RemoteTrigger` (when prompt has URLs) \| | run `reach_check.py`; fetch locally on failure. \| rules \| G \| TEXT \| |
| RD-E10 | `claude/plugins/delivery/references/deliveryspec.md` | Never merge mid-round to see it deployed. \| CLAUDE.md \| G \| | Never merge mid-round to see it deployed. \| CLAUDE.md \| P \| |
| RD-C3 | `scripts/delivery_watch.py` | os.path.basename(x).startswith(str(a["task"])) | re `(?:^\\|/)<task>(?![0-9])` on the whole path: `docs/work/DL9/delivery.md` and `docs/work/reports/DL9.md` are found; `DL90` is not |
| RD-E3 | `scripts/delivery_watch.py` `pr_body` | Train T-1: DV1, DV2 | Train T-1: DV1, DV2 / Carries: #409, #411 (from `cargo[].pr`; no line when no cargo has a PR) |
| RD-E3 | `claude/plugins/delivery/references/deliveryspec.md` DL-15 | PRE `gh pr create` (ready) \\| `--body` text vs `trains[].cargo[].pr` \\| N | WATCH \\| `trains[].cargo[].pr` \\| Y `delivery_watch.py` (`pr_body` writes the line) |
| RD-E9 | `scripts/delivery_doctor.py` | (no check) | `tz-match`: WARN DL-66 when `tz` and the artifacts manifest `timezone` differ; no row when they agree or either is unset |
| RD-E9 | `claude/plugins/delivery/references/deliveryspec.md` DL-66 | POST stamps \\| clock \\| ~ artifacts script stamps | POST stamps + doctor \\| clock; `tz` vs the manifest `timezone` \\| ~ artifacts script stamps; `delivery_doctor.py` `tz-match` warns |
| RD-E11 | `scripts/hook_pre_tool.py` | (no check) | `branch_name_warning`: an Agent or RemoteTrigger launch whose delivery block `branch:` is not `^[A-Z]{2,5}\d+-` warns (call allowed); a release or integration branch passes; `checks_off: ["DL-132"]` turns it off. RemoteTrigger now prints launch notes too. |
| RD-E11 | `claude/plugins/delivery/references/deliveryspec.md` DL-132 | TEXT + POST (reads it) \\| branch name \\| N (the hooks read the name; nothing refuses another name) | TEXT + POST (reads it) + PRE warn \\| branch name, the delivery block's `branch:` \\| W `hook_pre_tool.py` (warns on a launch whose `branch:` is not `<task-id>-<slug>`; a release or integration branch passes) |
| RD-E1 | `tests/test_rule_ids.py` | (no cell-count check) | A live row must have exactly 7 cells; self-test proves an unescaped pipe is reported. Counts line rewritten by `--fix`: old `Today: 76 Y, 3 W, 8 ~, 9 N`, now `Today: 80 Y, 4 W, 8 ~, 6 N`. |
| RD-S9 | `references/ledger-schema.json` agents | (no done_by, result, needs_check, done_at, trigger_id, report) | the six properties, each with its writer in the description |
| RD-C6 | `README.md`:90 | (`--base`, default `origin/master`; | (`--base`, default the target of `origin/HEAD`, else `origin/main`; |
| RD-C7 | `README.md`:48 | `manual`: the owner merges; the watcher never merges and the hooks refuse an agent's `gh pr merge` (DP16) | `manual`: the owner merges and the watcher never merges. The hooks refuse a session's `gh pr merge` in both modes (DL-03) |

Notes on how some rows were applied:

- RD-D5: D5 now says the watcher merges "as DL-03 says"; the section 6 `watcher.merge_mode` bullet lists the key, values and default and cites DL-03.
- RD-D14: applied to Q-1 in DELIVERYSPEC. `rules/clarifying-questions.md` already says it the same way, so it is unchanged.
- RD-G6: `D-n` dropped from the rule ID list; section 5 items read `D1 (14 Oct)` and so on. The IDs themselves do not change, so `checks_off` aliases like `D4` still work.
- RD-E10: of the two options, DL-19 became Scope P (no code).
- RD-E4, RD-E6: DL-16 and DL-43 Kind became TEXT.
- RD-G1 terms: placed as a list under "Reading the rules", no new section number.

## Not applied

| ID | Reason |
|---|---|
| RD-N2 | not mine: `claude/plugins/project-setup/skills/claude-setup/assets/.claude/rules/agents-and-integration.md` |
| RD-N3 | not mine: `claude/plugins/project-setup/skills/claude-setup/assets/.claude/rules/delivery-timing.md` |
| RD-N5 | not mine: `agents-and-integration.md` (project-setup) |
| RD-D1 | decision |
| RD-D2 | later: it is the merge RD-M1; the AGENTS.md half is not mine: `AGENTS.md` |
| RD-D3 | later: the merge is RD-M2. DL-81 already says "tests as DL-12 says". The rule-file half is not mine: `agents-and-integration.md`, `docs/guides/testing.md` |
| RD-D9 | later: medium churn, and it is the merge RD-M7 |
| RD-D10 | later: medium churn, and it is the merge RD-M8 |
| RD-D11 | later: it is the merge RD-M3 |
| RD-D12 | later: it is the merge RD-M6 |
| RD-D16 | decision |
| RD-C2 | not mine: `agents-and-integration.md`, `delivery-timing.md` (project-setup) |
| RD-C4 | decision |
| RD-C8 | later: medium churn |
| RD-S6 | not mine: `claude/plugins/docs/scripts/docs_check.py` (`REMOVED_DELIVERY_IDS`) and `docs/guides/removed-delivery-ids.md`. DELIVERYSPEC already lists DL-09. |
| RD-S8 | not mine: the sentence moves to a guide or STACKSPEC (`docs/guides/`, `claude/plugins/project-setup/references/stackspec.md`); cutting it here alone would lose it |
| RD-S11 | rule: `README.md:76` `## 0.3.0 (folded on the release branch)` is a change-log entry, and a change log is never edited by hand |
| RD-S12 | decision; also not mine: `docs/architecture/lifecycle-contract.md` |
| RD-G3 | later: medium churn (tied to RD-C8) |
| RD-E2 | not mine: the test would compare against `claude/plugins/docs/scripts/docs_check.py`, which still lacks DL-09 (RD-S6), so it would fail until that file changes |
| RD-E7 | later: it is the merge RD-M4 |
| RD-E8 | decision |
| RD-E12 | not mine: `agents-and-integration.md`, `delivery-timing.md` (project-setup) |
| RD-M1 to RD-M11 | later: section Minimal rule set. RD-M11 text matches the RD-D14 fix already applied to Q-1 |

Follow-ups the owner should know about (outside my paths):

- `docs/architecture/changes/README.md` still says "`main` and any `*-integration` branch are exempt". `.github/workflows/spec-lint.yml` (change-notes job comment) still says a `*-integration` branch may edit versions. Both are now wrong: an integration branch is checked in full. `tools/change-notes.json` `release_branches` no longer affects `change_notes.py check`.
- `docs_check.py` reports M1 for `docs/features/delivery/spec.md` and `docs/features/delivery-speed/spec.md`: the mapped code changed. Both feature specs are outside my paths. The commit that adds this report says `Docs: none, <reason>`. The owner may want the feature specs to cite the new `check` rule.

## Tests run

From `claude/plugins/delivery/tests/`:

| Test | Result |
|---|---|
| `python3 test_change_notes.py` | PASSED: 141 checks in 23 scenarios. The first run included this file's built-in mutant pass by mistake (all 33 mutants caught); later runs used `--no-mutants`. |
| `python3 test_rule_ids.py` | PASSED: 79 code files, 115 rows |
| `python3 test_rule_tags.py` | PASSED: 55 rule lines in 5 files |
| `python3 -m unittest test_watch` | OK, 87 tests |
| `python3 -m unittest test_doctor` | OK, 13 tests |
| `python3 -m unittest test_ds270_bundling` | OK, 13 tests |
| `python3 -m unittest test_pre_tool` | OK, 31 tests |
| `python3 -m unittest test_ledger` | OK, 41 tests |
| `python3 -m unittest test_questions test_config` | OK, 16 and 18 tests |
| `python3 -m unittest test_delivery_hooks test_dl171_hook_rules test_dl96_cloud_create test_delivery_cloud test_dl307_guards_on_input test_brief_template test_dp16_merge_mode test_dl212_doctor_same_content test_dl236_scripts_current_after_install test_smoke_packaged test_session_guard test_delivery_shared_fixes test_ds274_release_fold` | all OK |
| `python3 claude/plugins/docs/scripts/docs_check.py` | before the `Docs: none` commit: 2 errors (M1, feature specs not mine, see above) and 1 warning (README has no mapping doc). After it: 0 errors, 0 warnings |

`tools/ci_areas.py --branch-advice` says heavy (`delivery`). I did not start branch CI: the brief says never start GitHub Actions workflows. The orchestrator can run `gh workflow run spec-lint.yml --ref DS320-delivery-fixes -f areas=delivery`.

READY
