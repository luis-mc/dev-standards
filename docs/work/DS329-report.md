# DS329 report: delivery plugin

Branch `DS329-delivery-plugin`, one commit per decision. No PR, no merge, nothing pushed but this branch.

## Applied

1. **D349 commands become skills.** `git mv` of `commands/delivery-ci-setup.md` and `commands/delivery-onboard.md` to `skills/delivery-ci-setup/SKILL.md` and `skills/delivery-onboard/SKILL.md`. Front matter: `name`, `description`. Script paths use `${CLAUDE_PLUGIN_ROOT}/scripts/`. The empty `commands/` folder is gone. The README "What it adds" list says Skill. The `delivery_ci_setup.py` docstring names the skill file. plugin.json lists no commands, so it is unchanged. Notes: `docs/architecture/changes/DS329-delivery-skills.md`, `docs/features/delivery/changes/DS329.md`.
2. **D352 hooks are portable.** The official hooks reference (code.claude.com/docs/en/hooks, "Command hook fields") lists `shell` with the values `"bash"` and `"powershell"`. Every command hook in `hooks/hooks.json` now has `"shell": "bash"`. `claude plugin validate claude/plugins/delivery` passes (CLI 2.1.332). Note: `DS329-delivery-hook-shell.md`.
3. **D353 owner values.** `hook_cloud_setup.py` now **derives** `DEFAULT` from `ds_scripts.CHECKOUT`. It does not read the config. The value is the same as before (`.dev-standards-tools/claude/plugins/docs/scripts`). Section 3a of the delivery-ci-setup skill now opens with an "Optional (D353)" line. It says the runner pool, WSL (`.wslconfig`) and shared Windows runner steps are only for projects that use self-hosted runners. Note: `DS329-delivery-owner-values.md`.
4. **D356 shared helpers.** `delivery_common.py` is in `templates/shared/scripts/delivery/`, not in `scripts/`. Only copies with equal behaviour were merged:
   - `now_iso` in `cloud_shard.py`, `pass_records.py` and `run_suite.py` is now `dc.utc_now` from the sibling `delivery_common.py` (same format string). These are template scripts that import a sibling template, never the plugin. `pass_records.py` and `run_suite.py` add `sys.path.insert` (needed under `python -I`) and set `sys.dont_write_bytecode` before the import, so no `__pycache__` appears in `scripts/delivery/`.
   - `delivery_eta._ts` in the plugin is now `hooklib.parse_ts` (same checks, strip and UTC default).
   - Note: `DS329-delivery-shared-helpers.md`.
5. **D366 runner rules.** In `references/deliveryspec.md`, DL-21 and DL-85 are removed rows: "removed (D366): where CI runs is the project's `ci.options`". Neither had enforcement (Today `N`), a hook key or a `checks_off` entry. The counts line now reads 96 live rules (91 DL), 19 retired or removed, 4 N, the line `test_rule_ids.py` wants. The README heading drops "runner split (DL-85)" and its advice sentence. A comment in `test_delivery_gate.py` drops DL-85. Note: `DS329-deliveryspec-runner-rules.md` (spec and plugin, minor).
6. **D346 kit suite sim.** `.github/workflows/spec-lint.yml`, job `delivery-plugin`, has a new step that runs `python3 -I claude/plugins/delivery/tests/test_kit_suite_sim.py`. It needs no Docker and runs in under 1 s. `.claude/suites.json` already lists it, so it is unchanged. Note: `docs/features/test-cost/changes/DS329.md`.

## Not applied

D356 copies that differ in behaviour stay. The differences:
- `git()` in templates: `agent_ci` (`*args`, returns stdout, no strip, never raises), `carry_plan` (`-C repo`, 300 s timeout, raises `Undecided`), `ci_fallback._git` (no prompt, timeout, returns 124/127), `cloud_shard` / `cloud_status` / `fallback_launch` / `pass_records` (return `CompletedProcess`, locale text decoding, different cwd defaults and kwargs), `run_suite` (returns `(code, stdout)`, 30 s timeout), and `delivery_common.git` (list args, UTF-8 replace decoding, raises `DeliveryError`, strips). Merging any of them changes return types or failure modes.
- `fallback_launch.py` must stay importable alone: `test_dl112_install_imports.WatcherError` and `test_delivery_ci.py` copy it into a temp dir without `delivery_common.py`.
- `agent_ci.py`, `image_reuse.py` and `test_guardrails.py` say Python 3.8+. `delivery_common` imports `tomllib` (3.11+), so they do not import it.
- `load_config`: `hooklib` merges with DEFAULTS; `delivery_ledger` reads the raw file; `delivery_ci_install` reads `ci-install.json` and raises; `change_notes`, `image_reuse`, `smoke_packaged` and `test_guardrails` read other files. All differ.
- `find_root` / `repo_root`: `hooklib` (hook input, opts in on `.delivery/`), `delivery_ledger` (worktree to main checkout, `.git` fallback), `delivery_report` (plain `.delivery/` walk), `hook_design_edit` (`docs/design-system`), `run_suite.repo_root` (falls back to cwd), `delivery_common.repo_root` (raises). All differ.
- Time parsing: `delivery_ledger.parse_iso` does not strip whitespace and `ci_runs.parse_time` coerces non-strings with `str()`, so both differ from `hooklib.parse_ts`. `ci_runs.iso` equals `delivery_ledger.iso` for every call, but `ci_runs.py` has no sibling import today. Adding the ledger module only for a one-line helper was not worth the coupling.
- `gh` helpers (`cancel_old_run.gh`, `delivery_log.gh`, `ci_watch.gh_json`, `cleanup.gh_json`, `train_freeze.gh_json`, `artifact_prune.run_gh`, `fallback_launch.run_gh`, `hooklib.gh`) differ in arguments, timeouts and return shapes.

## Not mine

- `docs/features/delivery/spec.md` front matter, line 13: old `  - claude/plugins/delivery/commands/*.md`, new `  - claude/plugins/delivery/skills/*/SKILL.md`. The join then rebuilds `docs/docs-map.json`.
- `docs/features/delivery/spec.md` R13.12: old "`/delivery-ci-setup` (command of `luismc-delivery`)", new "`/delivery-ci-setup` (skill of `luismc-delivery`)".

## Tests run

All runs are on this branch unless noted. Suites ran the way spec-lint runs them, with `--no-mutants` where a suite has that flag.
- `python3 -I -m unittest discover -s claude/plugins/delivery/tests -t claude/plugins/delivery/tests`: OK (skipped=6).
- `test_delivery_hooks.py` 59 passed; `test_delivery_watch_post_merge.py` 4 passed; `test_delivery_report.py` OK; `test_kit_suite_sim.py` OK (skipped=1, no pytest); `test_rule_tags.py` passed; `test_session_guard.py` 18 cases, 0 failed; `test_rule_ids.py` passed.
- `test_delivery_gate.py --no-mutants` 816 checks, 0 failed; `test_delivery_ci.py` 76 passed; `test_ci_speedups.py` 24 passed; `test_shard_guard.py` OK; `test_delivery_records.py` OK; `test_delivery_speed.py` 11/11; `test_delivery_fallback.py` OK; `test_delivery_fallback_launch.py` OK; `test_delivery_cloud.py` OK; `test_delivery_cleanup.py --no-mutants` 298 checks, 0 failed; `test_artifact_prune.py` 23 passed; `test_delivery_shared_fixes.py` all passed; `test_delivery_windows.py` all passed; `test_change_notes.py --no-mutants` 141 checks passed; `tools/test_ci_areas.py` passed.
- `test_smoke_packaged.py`: 73 checks, 2 failed ("the program and both workers are stopped", "the tree is stopped on failure too"). The same 2 fail on a clean `origin/main` worktree in this sandbox, so they come from the environment (process-tree stop), not from this branch.
- `python3 tools/plugin_smoke.py`: 6 plugins, 0 failed. `claude plugin validate claude/plugins/delivery`: passed.
- `change_notes.py check --config tools/change-notes.json`: ok. `docs_check.py`: 0 errors, 0 warnings (T2 skipped: shallow clone).

READY
