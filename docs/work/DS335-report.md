# DS335 report

Task: retired pool text, lifecycle O-1, small spec items (D367, D370, D371).

## Applied

1. **D367: runner pool text retired.**
   - Deleted `docs/guides/windows-packaging.md` and its link in `docs/README.md`. No other guide linked it.
   - `docs/features/delivery/spec.md`: R5.53 is a removed row with one line. R13.76 is a removed row with one line too: the brief lists it as retired, and its only source was the deleted guide. R13.89 drops the `pool-refresh` kind (`--kind agent|ci|join`).
   - `docs/guides/rust-beside-js.md`: the Linux linker line no longer names the runner pool image.
   - `docs/guides/set-up-ci.md`: step 9 no longer offers the runner pool.
   - Change-log rows still say pool-refresh and windows-packaging. That is expected.
   - Notes: `docs/features/delivery/changes/DS335.md`, `docs/guides/changes/rust-beside-js/DS335.md`, `docs/guides/changes/set-up-ci/DS335.md`.
2. **D370: lifecycle O-1.** In `docs/features/lifecycle/spec.md`, O-1 is now marked decided (D370, option A) and points to the new rule R1.7. R1.7: after a remove, the uninstaller writes one line to the Windows Event Log, journald or the macOS unified log. The line holds the product, the version, the result (including kept or deleted data) and the time. The leftover scan does not count it. Test table: R1.7 has "No test yet". Note: `docs/features/lifecycle/changes/DS335.md`.
3. **D371 item 1: user-level questions hook.** `claude/plugins/project-setup/skills/claude-setup/assets/.claude/hooks/questions_stop.py` exits 0 with no output when a `.delivery/` folder exists in `cwd` or `CLAUDE_PROJECT_DIR`, or up to 6 folders above them. The ledger lookup uses the same range.
   - Tests in `claude/plugins/project-setup/tests/test_questions_stop.py`:
     - New silent cases for a `.delivery/` project: parked text with no ledger, agents done, a subfolder `cwd`, found by `CLAUDE_PROJECT_DIR`, and a soon-due agent with no note.
     - New cases for a project without `.delivery/`: parked text blocks, a question passes, a statement passes.
     - The old Q-5 and DL124 ledger cases now call `decide()` in-process. The subprocess can no longer reach them, because a ledger implies `.delivery/`.
     - `run()` now removes `CLAUDE_PROJECT_DIR` from the environment.
     - Without the hook change, 5 cases fail.
   - Spec: `docs/features/project-setup/spec.md` R5.13 now says Q-1 and Q-5 (Q-2 is the delivery hook's since DL171) and points to the new R5.27. The test table lists R5.27.
   - `claude-setup/SKILL.md` says the hook is silent in a project with `.delivery/`.
   - Notes: `docs/features/project-setup/changes/DS335.md` and `docs/architecture/changes/DS335-questions-stop-skip.md` (plugin: project-setup plugin.json).
   - Side effect: R5.14's "questions wait" note can no longer show from the installed hook. It needs a ledger, and a ledger means `.delivery/`. The code and its in-process test stay.
4. **D371 item 2: lifecycle contract.** `docs/architecture/lifecycle-contract.md` front matter now says `status: final`. The header is two lines: what the file was, and that the live rules are in `docs/features/lifecycle/spec.md` (and DELIVERYSPEC). Nothing else in `docs/`, `claude/` or `tools/` cites it as a draft.
5. **D371 item 6: apps front matter.**
   - `delivery-speed` now has `apps: [luismc-delivery, luismc-project-setup]`.
   - `test-cost` now has `apps: []`. `docs_check.py` and `docs.json` accept it with no error or warning. `docs_index.py build` lists it under "Gaps" ("no apps in front matter") but still builds. Test-cost still shows under its topics.
   - `docs/overview/apps.md` links lifecycle under luismc-delivery and luismc-docs. Test-cost moved to a new "This repository" heading.
   - Notes for both specs, made with docs_fold.

## Not applied

- The generated files were not rebuilt (`docs/features/index.md`, `docs/llms.txt`). The join rebuilds them.
- `docs/project/` (registry.json, decisions.json) still mentions pool-refresh. It is record history, not owned, and not live text.
- `docs/architecture/decisions.md` mentions the runner pool. It is a generated file.
- `docs/features/artifacts/spec.md` line 103 and `docs/guides/shared-self-hosted-runners.md` line 23 still say `Linux pool`. They describe a label the renderer still prints (`render_artifacts.py` CI_KINDS), so I left them as is. See Not mine.

## Not mine

1. `claude/plugins/delivery/skills/delivery-ci-setup/SKILL.md` steps 2 to 5 still drive the removed pool (`pool-plan`, `pool-run`, `--only linux`, "the Linux pool").
   - Old (step 5): `Yes: set "pool": {"layers": ["windows-packaging"]} in .delivery/config.json (about 1 GB more in the pool image; never in the default image). ... Then run pool-refresh --yes (it refuses while a pool runner is busy; --force overrides).`
   - New: remove step 5. The Linux pool and its layers are gone (D367). Steps 2 to 4 need the same review by a delivery task.
   - Plugin note: `claude/plugins/delivery/.claude-plugin/plugin.json`.
2. R5.53 is retired, but the delivery templates still have the `integration-pool` twin job: `claude/plugins/delivery/templates/rust/.github/workflows/ci.yml` line 459, and the ts `ci.yml`. The test `claude/plugins/delivery/tests/test_dl187_ci_templates_pool.py` and the twin allowance in `workflows_conform` (`test_delivery_ci.py`) are still there too. A delivery task should remove the twin, or the owner should keep R5.53.
3. DELIVERYSPEC (`claude/plugins/delivery/references/deliveryspec.md`), Today cells:
   - Q-1 old: `~ rules text, delivered by SessionStart`
   - Q-1 new: `~ rules text, delivered by SessionStart; the user-level questions_stop.py checks a parked question only in a project without .delivery/ (D371)`
   - Q-2 old: ``Y `hook_stop.py` ``
   - Q-2 new: ``Y `hook_stop.py` (the user-level `questions_stop.py` skips a project with `.delivery/`, D371)``
   - Check these against `test_rule_ids.py`, which reads the Today column.
4. `claude/plugins/docs/scripts/render_artifacts.py` line 2268 sets CI_KINDS `'pool': 'Linux pool'`. ARTIFACTSPEC (`claude/plugins/docs/references/artifactspec.md` line 1409) shows the example `Linux pool · host1`. If the label should change, a docs-plugin task changes the code, the tests (`test_render_artifacts.py` lines 3119 and 3146) and the two doc lines together.

## Tests run

- `test_questions_stop.py` (via `run_suite.py --measure questions-stop`, then `run_suite.py questions-stop`): 0 problems. Without the hook change, 5 cases fail.
- model-profiles, claude-setup-plugins, project-setup-fixes, setup-pattern, preflight, project-setup-dl263, rule-ids, rule-tags (run_suite, each a full run): all passed.
- `python3 -I -m unittest discover -s claude/plugins/project-setup/tests -t claude/plugins/project-setup/tests`: 18 tests OK.
- Not run: `test_check_stack_rust.py`. The session guard allows it only in CI (measure=false), and I did not touch it. `test_kit_suite_sim.py` was not needed, because no skill or shipped script was added, moved or renamed.
- `python3 tools/plugin_smoke.py`: 6 plugins, 0 failed.
- `change_notes.py check --config tools/change-notes.json`: ok.
- `python3 claude/plugins/docs/scripts/docs_check.py`: only the 2 expected G1 stale-generated errors (`docs/features/index.md`, `docs/llms.txt`), 0 warnings.

READY
