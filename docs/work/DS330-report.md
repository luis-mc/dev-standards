# DS330 report: docs plugin

Status: done.

## Applied

### D355 one hook naming pattern

Files: `claude/plugins/docs/scripts/hook_*.py` (git mv), `hooks/hooks.json`, `README.md`, `rules/project-artifacts.md`, `references/artifactspec.md` (3.1 table, R8.20), `references/docspec.md` (R8.7), script docstrings and imports, 12 test files. Notes: `docs/architecture/changes/DS330-hook-names-{plugin,artifactspec,docspec}.md`, `docs/features/{artifacts,docs}/changes/DS330.md`.

| Event | Old | New |
|---|---|---|
| Stop (docs map warning) | hook_stop.py | hook_stop_docs.py |
| Stop (Full Progress, background, plan rows) | hook_end_of_turn.py | hook_stop_artifacts.py |
| SessionStart (docs rule) | hook_session_start.py | hook_session_start_docs.py |
| SessionStart (artifacts rule) | hook_session_start_artifacts.py | unchanged |
| PostToolUse and PostToolUseFailure | hook_after_command.py | hook_post_tool_use.py |
| UserPromptSubmit | hook_turn_start.py | hook_user_prompt_submit.py |

The delivery plugin's own `hook_stop.py` and `hook_session_start.py` are a different plugin and were not touched. Change-log entries that name old files were left as history.

### D352 portable hooks

Files: `claude/plugins/docs/hooks/hooks.json`. Note: `docs/architecture/changes/DS330-hook-shell-plugin.md`.

The installed CLI (2.1.332) hook schema has `shell` with values `bash` and `powershell` on command hooks ("Defaults to bash (powershell on Windows without Git Bash)"). All 7 command hooks now declare `"shell": "bash"`. `claude plugin validate claude/plugins/docs` passes.

### D350 shorter skill descriptions

Files: the 13 `claude/plugins/docs/skills/*/SKILL.md` description lines. Note: `docs/architecture/changes/DS330-skill-descriptions-plugin.md`.

Use case first, then when to use it. Trigger words kept. No `&lt;`, no `disable-model-invocation`. `claude plugin validate` passes.

| Skill | Old chars | New chars |
|---|---|---|
| design-system-setup | 532 | 266 |
| docs-check | 505 | 293 |
| docs-index | 377 | 255 |
| docs-note | 334 | 263 |
| docs-setup | 396 | 270 |
| feature-artifact-new | 721 | 296 |
| feature-spec-new | 540 | 303 |
| full-progress-artifact-new | 387 | 296 |
| project-artifact-check | 329 | 290 |
| spec-check | 490 | 289 |
| spec-new | 760 | 300 |
| task-add | 365 | 273 |
| task-status-update | 458 | 298 |

### D363 generated files

Files: `claude/plugins/docs/references/docspec.md` (R2.5). Notes: `docs/architecture/changes/DS330-generated-files-{docspec,plugin}.md`.

`docs/README.md` already said the right thing on `origin/main` ("Run `docs_index.py build` and commit the generated files with your change"; DS321 fixed it), so it is unchanged. DOCSPEC did not say who commits them. R2.5 now says a branch that changes the docs rebuilds and commits them, except `docs/_site/`.

### D364 a replaced doc is deleted

Files: `references/docspec.md` (layout tree, R2.7, R4.3, R15.1; IDs unchanged), `scripts/docs_setup.py`, `scripts/design_system.py`, `templates/docs-readme.md`, `templates/design-system/guards/typescript-vitest/{design-system.ts,design-system-layout.test.ts,design-system-freeze.test.ts}`, `tests/test_setup.py`, `tests/test_check.py`, `tests/test_design_system.py`. Notes: `docs/architecture/changes/DS330-no-archive-{docspec,plugin}.md`, `docs/features/docs/changes/DS330.md` (now minor).

- R2.7: a replaced doc is deleted; git keeps it; no doc moves to `docs/archive/`; an existing `docs/archive/` passes and is never binding.
- R2.1 itself never named `archive/`; the layout tree under it did, and that line is gone.
- R4.3: `retired` means the feature is gone and the spec is then deleted.
- R15.1: an old design-system version may be deleted when its `approvals.json` entry gets `"retired": "<date>"`; then the missing number is not a gap. A version moved to `docs/archive/` earlier still counts. An explicit mark keeps the old "deleted without a reason is a gap" tests true.
- `docs_setup.py init` no longer creates `docs/archive/`. `migrate` no longer moves `docs/design/specs/` and `docs/guides/research/` to `docs/archive/`; it leaves them in place with a "left in place ... delete it" finding (setup never deletes).
- `docs_check.py` and `docs_lib.is_binding` still skip `docs/archive/`, so an old one does not fail. New test `test_old_archive_folder_does_not_fail`.
- `design_system.retired()` and TS `isRetired()` are new; `archived()`/`isArchived()` include them. New tests: `test_deleted_version_marked_retired_is_not_a_gap`, `test_deleted_version_without_mark_is_a_gap`, `test_retired_mark_on_a_present_version_changes_nothing`.

## Not applied

Nothing. All five decisions are applied.

## Not mine

The join must apply these. Without the `Source:` fixes `docs_check.py` reports missing paths.

- `docs/features/artifacts/spec.md`
  - line 20: `  - claude/plugins/docs/scripts/hook_after_command.py` -> `  - claude/plugins/docs/scripts/hook_post_tool_use.py`
  - line 21: `  - claude/plugins/docs/scripts/hook_end_of_turn.py` -> `  - claude/plugins/docs/scripts/hook_stop_artifacts.py`
  - line 349: `Source: claude/plugins/docs/scripts/hook_after_command.py` -> `Source: claude/plugins/docs/scripts/hook_post_tool_use.py`
  - line 350: `Source: claude/plugins/docs/scripts/hook_end_of_turn.py` -> `Source: claude/plugins/docs/scripts/hook_stop_artifacts.py`
  - line 414 is a change-log row: leave it.
- `docs/features/docs/spec.md`
  - line 55: `` `hook_stop.py`, `hook_session_start.py`. `` -> `` `hook_stop_docs.py`, `hook_session_start_docs.py`. ``
  - line 137: `  lib --> hs[hook_stop.py]` -> `  lib --> hs[hook_stop_docs.py]`
  - line 138: `  lib --> hss[hook_session_start.py]` -> `  lib --> hss[hook_session_start_docs.py]`
  - line 199: `Source: claude/plugins/docs/scripts/hook_stop.py` -> `Source: claude/plugins/docs/scripts/hook_stop_docs.py`
  - line 200: `Source: claude/plugins/docs/scripts/hook_session_start.py` -> `Source: claude/plugins/docs/scripts/hook_session_start_docs.py`
- `tools/ci_areas.py` line 174: `r"|hook_after_command|hook_end_of_turn)\.py"` -> `r"|hook_post_tool_use|hook_stop_artifacts|hook_user_prompt_submit)\.py"`. Today `hook_turn_start.py` was not in the artifacts area either; adding `hook_user_prompt_submit` is optional.
- `claude/plugins/delivery/references/deliveryspec.md` line 188 (DL-60): `` artifacts `hook_end_of_turn.py` (R8.3) `` -> `` artifacts `hook_stop_artifacts.py` (R8.3) ``. Needs a deliveryspec change note.
- `claude/plugins/project-setup/references/stackspec.md` line 1749 (section 16): `- Archive: DOCSPEC R2.7. Agent work docs:` -> `- Replaced docs are deleted, not archived: DOCSPEC R2.7. Agent work docs:`. Needs a stackspec change note.
- `docs/features/docs/spec.md` line 248 is a change-log row about docs/archive/: leave it.
- `docs/docs-map.json` is generated: the join rebuilds it.
- `docs/project/registry.json` task details name old files as history: leave them.

## Tests run

Run the way `.github/workflows/spec-lint.yml` runs them, on the final head:

- `python3 -I claude/plugins/docs/tests/test_<x>.py` for render_artifacts, project_artifacts, artifacts_ar59/ar60/ar63/ar66/ar67, artifacts_dp7, artifacts_ds219/ds256/ds258/ds272/ds278, artifacts_dl173/dl251/dl259/dl260/dl264/dl269/dl429, project_artifacts_hooks, ds_guard_templates (vitest, real), ds_enforcement, spec_check: all pass.
- `python3 -I -m unittest discover -s claude/plugins/docs/tests -t claude/plugins/docs/tests`: pass (includes the 4 new tests).
- `spec_check.py` on docspec.md and artifactspec.md: 0 errors (1 warning in docspec, there before this task).
- `claude plugin validate claude/plugins/docs`: passed.
- `python3 tools/plugin_smoke.py`: 6 plugins, 0 failed.
- `change_notes.py check --config tools/change-notes.json`: ok.
- `python3 claude/plugins/docs/scripts/docs_check.py`: 4 S1 errors, all the old hook paths in the `Source:` lines of `docs/features/artifacts/spec.md` and `docs/features/docs/spec.md`. The fixes are under Not mine. No stale generated file was reported.

NOT READY: the join must apply the Not mine `Source:` fixes in docs/features/{artifacts,docs}/spec.md, or docs_check fails S1
