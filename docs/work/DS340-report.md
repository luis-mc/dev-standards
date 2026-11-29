# DS340 report: pool leftovers

Status: done.

## Applied

1. D367 leftovers in the delivery plugin.
   - `skills/delivery-ci-setup/SKILL.md`: removed section "3a. Option 1: offer the guided path" whole. None of its commands exist: `scripts/` has no `pool-detect`, `pool-plan`, `pool-run` or `pool-refresh` (`delivery_ci_setup.py` takes only `facts`, `apply`, `checklist`, `confirm`). The `--only linux|windows`, `--windows-repos`, `--yes-delete`, the `pool` layers key and `.delivery/pool.apt` went with it. No command of that section still works, so no step was kept. Sections now run 1, 1a, 2, 3, 4, 5 with no gap.
   - `templates/rust/.github/workflows/ci.yml`, `templates/ts/.github/workflows/ci.yml`: removed the `integration-pool` job, the pool test in the `integration` job's `if:`, the DL190 comments, and every `integration-pool` reference in `carry-ok` (rust) and `e2e` (ts): `needs`, `if:`, `IGNORE`/`ign`, the dispatch condition and the status `RESULTS`. Two "Pool runners keep the tool cache" comments now say "Self-hosted runners".
   - `templates/ts/.github/workflows/ci.yml`, `templates/ts/.github/workflows/nightly-full.yml`: the self-hosted Playwright echo no longer names the pool's `POOL_BROWSERS` layer.
   - `templates/shared/.github/workflows/windows-msi-check.yml`: the DL191 comment no longer names the pool image layer. Behaviour unchanged.
   - Tests: deleted `tests/test_dl187_ci_templates_pool.py`; its non-pool tests (rust migrations and test targets, ts steps) moved to `tests/test_dl187_ci_templates_integration.py`. In `tests/test_delivery_ci.py` removed `POOL_TEST`, `POOL_CLAUSE`, `check_pool_pair` and its call in `check_workflow` (the twin allowance used by `workflows_conform`), and `integration-pool` from `FAMILY_JOBS`, `E2E_AGGREGATE_COND` and the e2e `needs` check and mutation case. Job lists updated in `test_dl181_ci_rerun_first.py`, `test_dl183_rerun_first_pending.py`, `test_ds287_verify_wiring.py`, `test_ds287_rerun_wiring.py`, `test_dl245_multi_track.py`. `test_dl192_rust_templates.py` counts 2 toolchain PATH exports in rust `ci.yml` (verify, integration), not 3.
   - `scripts/delivery_doctor.py`: the `workflows.windows_pool_labels` warning told the owner to "Run the pool setup with --windows-repos", a removed command. It now says to set `CRSP_RUNS_ON_WINDOWS` to the runner's labels. The check itself stays (it is the shared Windows runner, not the Linux pool).
   - Note: `docs/architecture/changes/DS340-pool-leftovers.md` names `claude/plugins/delivery/.claude-plugin/plugin.json`. It says the job is no longer shipped and a project can delete it.
3. Root `README.md`: the record folder sentence now says `<record_dir>` is `docs/project` by default, or `docs/artifacts` where an older record lives. The second mention drops its wrong default. Checked against `artifact_queue.record_rel` (called by `project_artifacts.py`): `.claude/artifacts.json` record_dir, else `docs/docs.json` record_dir, else `docs/artifacts` when only it has a manifest, else `docs/project`. The brief's "docs/docs.json exists" summary is close but not exact; the README line follows the code.

## Not applied

- 2. The CI step `Check the record of this repository (ARTIFACTSPEC R13.3)`. `python3 claude/plugins/docs/scripts/project_artifacts.py check` does not print `record is clean` on current main (checked in a clean worktree of `origin/main`, after a full unshallow fetch). It prints 4 `INV-3` lines: `feature-delivery-speed.html`, `feature-model-and-effort-profiles.html`, `feature-transcript-folds.html`, `full-progress-dev-standards.html` differ from a fresh render. A local render shows why: the committed files carry the generator badge `luismc-docs 2.32.1 latest`, a fresh render carries `luismc-docs 2.35.0` (the repo's docs plugin), plus newer stamps and the live agent and release lines. This is not a shallow-clone effect, so the step would fail on every run. Per the brief the step is not added. Fix first: re-render and commit `docs/project/` (on main, by the record's owner), then add the step.
- Plugin `pool` mentions left on purpose: `ci_runs.py` (runner kind `pool` in run reports, read from runner names), `README.md` line 210 (same runner kind), `ci_watch.py`, `branch_gate.py`, `hook_pre_tool.py`, `CONTRACT.md` 217 ("larger pool cap" for an exit 137 install), `ci_tool.py` (DL194 shared cache), `vm_check.py`, `delivery_doctor.py` `pool-` labels of the shared Windows runner (DL341). These are code that still reads runner names and labels, or the shared self-hosted runner, not the removed Linux pool setup. `db_per_worker.py`, `shard_table.py`, CONTRACT.md 660, `lifecycle-lanes.yml` use "pool" in other senses. `config-schema.json` has no pool key.

## Not mine

- None. DELIVERYSPEC has no text on `integration-pool`, `pool-plan`, `pool-run`, `pool-refresh`, `pool.apt` or `windows-packaging` (searched).

## Tests run

- `python3 -I -m unittest discover -s claude/plugins/delivery/tests -t claude/plugins/delivery/tests`: OK, 1612 tests, 6 skipped. One earlier run had 1 failure while other commands ran beside it; two later runs were clean, so it was not traced further.
- `python3 claude/plugins/delivery/tests/test_delivery_ci.py`: 76 passed, 0 failed.
- `python3 -I claude/plugins/delivery/tests/test_delivery_hooks.py`: 59 passed, 0 failed.
- `python3 -I claude/plugins/delivery/tests/test_rule_ids.py`: PASSED (79 code files, 116 rows).
- `python3 -I claude/plugins/delivery/tests/test_rule_tags.py`: PASSED (48 rule lines tagged).
- `python3 -I claude/plugins/delivery/tests/test_kit_suite_sim.py`: OK (1 skipped).
- `python3 tools/plugin_smoke.py`: 6 plugins, 0 failed.
- `change_notes.py check --config tools/change-notes.json`: ok.
- `docs_check.py`: 0 errors, 0 warnings.
- `tools/ci_areas.py --branch-advice` says heavy (`areas=delivery,profiles`). Branch CI was not started: common.md says never start a GitHub Actions workflow. The join should run it.
- `project_artifacts.py check`: 4 INV-3 findings on main too (see Not applied).

NOT READY: the R13.3 CI step was left out because `project_artifacts.py check` is not clean on main (stale render, docs plugin 2.32.1 vs 2.35.0); every other item is done and tested
