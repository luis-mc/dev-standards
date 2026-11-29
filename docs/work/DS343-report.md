# DS343 report: record check mode for CI

Owner decision D381. ARTIFACTSPEC R13.3.

## Applied

- `project_artifacts.py check --no-render` (`claude/plugins/docs/scripts/project_artifacts.py`). It runs every record check and warning that `check` runs today, except `fresh_render_findings` (the INV-3 comparison of committed HTML with a fresh render). It adds one note: `render comparison skipped (--no-render): committed HTML was not compared with a fresh render (INV-3)`. The note is in `notes` with `--json`. Without the flag nothing changes. Exit codes are unchanged. The missing-file INV-3 finding comes from `check_html_findings` and still runs.
- Tests `claude/plugins/docs/tests/test_artifacts_ds343.py` (4 cases): a stale page gives INV-3 on `check` and not on `check --no-render`; the skip note shows once and in JSON; a U+FFFD in the registry (DL269) is reported by both. Without the flag 3 of 4 fail (checked against the main version of the script).
- `.github/workflows/spec-lint.yml`, artifacts job, after the artifacts tests and before the hooks test: a step that runs the new test, and the step `Check the record of this repository (ARTIFACTSPEC R13.3)` that runs `python3 claude/plugins/docs/scripts/project_artifacts.py check --no-render`.
- `claude/plugins/docs/skills/project-artifact-check/SKILL.md`: step 1 names `--no-render` beside `--record`. The README does not list `check` flags, so it is unchanged.
- Change note `docs/architecture/changes/DS343-record-check.md` (minor, names the docs plugin.json).

## Record check on current main

- Full clone: `check` without the flag reports INV-3 for `feature-delivery-speed.html`, `feature-model-and-effort-profiles.html`, `feature-transcript-folds.html`, `full-progress-dev-standards.html` (exit 1), as the brief says.
- Full clone: `check --no-render` prints `record is clean` and the skip note, exit 0. No warnings.
- Shallow clone (`--depth 1`, as `actions/checkout@v4` makes): same result, exit 0.

## Not applied

- Branch CI (`gh workflow run spec-lint.yml ...`): `ci_areas.py --branch-advice` says heavy (delivery, artifacts). common.md forbids starting a workflow, so I ran the artifacts job suites locally instead. Full `test_ci_areas.py` is refused locally by the session guard (heavy suite); not run.

## Not mine

- `claude/plugins/docs/references/artifactspec.md`, section 14, after the line `` `project_artifacts.py check` reports, each with its requirement ID: ``. Suggested new text after the table: `` `check --no-render` runs every check above except the INV-3 comparison with a fresh render, and says that it skipped it. spec-lint runs it on the record of this repository (R13.3), whose pages are rendered by the installed plugin. ``
- `claude/plugins/docs/references/artifactspec.md` R13.3 could add: `` spec-lint also runs `check --no-render` on the repository's own record on every pull request that touches the artifacts area. `` Optional; the owner decides.

## Tests run

- All artifacts job suites, run as spec-lint runs them (`python3 -I ...`): test_render_artifacts 163 passed; test_project_artifacts 152 passed, 1 skipped; ar59 9; ar60 6; ar63 7; ar66 3; ar67 3; dp7 4; ds219 7; ds256 6; dl429 12; ds258 4; ds272 14; ds278 8; dl173 8; dl251 5; dl259 6; dl260 4; dl264 3; dl269 6; ds343 4; test_project_artifacts_hooks 103. 0 failed.
- `python3 tools/plugin_smoke.py`: 6 plugins, 0 failed.
- `change_notes.py check --config tools/change-notes.json`: ok.
- `docs_check.py`: 0 errors, 0 warnings.
- `ci_areas.areas_for` maps the new test to `artifacts`.

READY
