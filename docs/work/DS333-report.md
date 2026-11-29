# DS333 report: one change-note tool, a shorter change log, project decisions

Status: done. Three commits, one per decision, plus one test fix.

## Applied

### D357 one change-note tool

- `claude/plugins/docs/scripts/docs_fold.py` gains `check` and the shipped mode of `fold` and `pending` (`--shipped`, or `--config PATH`; `--shipped` alone reads `scripts/delivery/gate.json`). The code is a port of `change_notes.py` with its own stdlib git helpers; it does not import `delivery_common.py`. Doc-note `fold` still needs `--release`.
- `change_notes.py` is a thin caller. It prints `change_notes.py: the tool is docs_fold.py (<path>)` and runs `docs_fold.py <cmd> --shipped <args>`, returning its exit code. It keeps its own code as the fallback.
- How it finds `docs_fold.py`, in order: `$LUISMC_DOCS_FOLD` (a path; an empty value forces the own code), the docs plugin beside it in a dev-standards checkout (`claude/plugins/docs/scripts/`), `<repo>/.dev-standards-tools/claude/plugins/docs/scripts/`, `$DEV_STANDARDS_SCRIPTS`, the newest luismc-docs copy in `~/.claude/plugins/cache`, the marketplace checkout. It uses only a file that carries `CHANGE_NOTES_API = 1`, so an older docs plugin is never called.
- Text: CONTRACT.md U7 gets a D357 bullet; DOCSPEC R7.1 and R7.6 name the one tool; `docs/architecture/changes/README.md` names it. No owned text said notes fold on a release branch; the README line now says the fold runs on `main` after the merge.
- Tests: `test_change_notes.py` runs every scenario twice (own code, and via `docs_fold.py`) and has a new `delegate` scenario. New `claude/plugins/docs/tests/test_ds333_shipped_notes.py`.
- Notes: `docs/architecture/changes/DS333-fold-tool-docs.md`, `DS333-fold-tool-delivery.md`; feature notes for `docs` and `delivery-speed`.

### D360 the fold keeps the last 20 rows

- `docs_fold.py`: `trim_table` (doc notes, the `## Versions` or `Change log` table) and `trim_entries` (shipped notes, `**X.Y.Z ...**` entries under the change-log heading). Over 20 rows, the oldest move unchanged to `history.md` (feature folder) or `<name>.history.md` (beside the doc), newest first. A later fold inserts its rows on top. One link line stays under the table: `Older rows are in [history.md](history.md).` / `Older entries are in [...]`. In a shipped change log, any text below the oldest entry in the section moves with it; a trailing `---` stays. `--dry-run` of a shipped fold names the history file it would write.
- `docs_lib.is_binding` excludes history files (new `docs_lib.is_history`); `docs_check.py` R1 skips them. `spec_check.py` skips a `*.history.md` file with a note on stderr (its references point into the spec beside it).
- DOCSPEC new R7.7 (next free ID in section 7). Not run on the real specs.
- The `change_notes.py` fallback (own code) does not trim; R7.7 says so.
- Tests: `claude/plugins/docs/tests/test_ds333_history.py` (20 stay; 25 -> 20 + 5; second fold appends; docs_check, R1 and spec_check accept the file and link). The R1 case fails with the R1 skip removed (checked).
- Notes: `docs/architecture/changes/DS333-history.md`; the `docs` feature note covers it.

### D358 repository-wide decisions

- `render_artifacts.py`: `load_project_decisions` reads `content/project/decisions.json` with the R5.14 row format. Its IDs must rise in file order and may leave gaps. `load_decisions` takes `skip` (the project file's ID numbers), so a feature's D1, D2, ... series steps over them; `load_content` passes it. Full Progress draws a `Project decisions` section with the same decision cards.
- `project_artifacts.py`: `export-content project` and `edit-content project` (owner `project`, the form `task-add --owner project` already uses). The folder holds `decisions.json` (and `assets/`) only, needs no manifest entry, and keeps the R5.15 edit rules (no removal, no change to a decided choice). `check` and `edit-content` refuse an ID that is in the project file and in a feature file (R5.67), and check project decision tasks (R5.18). `check` no longer flags `content/project/` as an orphan folder (R4.1).
- `docs_index.py`: `decisions.md` already collected every `decisions.json` under the record; project rows now sort right after cross-cutting ones and the intro names the file.
- ARTIFACTSPEC new R5.67; R5.15 says its series steps over project IDs. Old decisions stay where they are.
- How the series works in this repository: `delivery-speed` holds D1 to D380. A first project decision takes D381; the next `delivery-speed` decision is then D382.
- Tests: `claude/plugins/docs/tests/test_ds333_project_decisions.py` (7 cases).
- Notes: `docs/architecture/changes/DS333-project-decisions.md`; feature note `artifacts`.

## Not applied

- I did not run the fold on the real specs (as the brief says). DOCSPEC's change log is not a list of entries, and ARTIFACTSPEC (45 entries in `0.4 What changed`) and STACKSPEC (19) get trimmed at the next release fold on `main`. In ARTIFACTSPEC the text below the oldest kept entry in 0.4 (the original 1.1.0 explanation) moves to `artifactspec.history.md` with the older entries. It is moved unchanged, not lost.
- The `change_notes.py` fallback (its own code, used when it finds no `docs_fold.py`) keeps its old behaviour. It does not trim to 20 rows. DOCSPEC R7.7 says so.
- `docs_fold.py fold` with no `--shipped` or `--config` still folds only doc notes. The two kinds are separate modes of one tool, so every existing caller keeps working.
- Generated files are not rebuilt. `docs_check.py` reports G1 for `docs/architecture/decisions.md` because `docs_index.py` now has a new intro sentence. The join rebuilds it.
- I started no branch CI run (common.md forbids it). `ci_areas.py --branch-advice` says heavy: specs, delivery, artifacts, docs.

## Not mine

None. Every change is inside the owned paths.

## Tests run

- `python3 -I -m unittest discover -s claude/plugins/docs/tests -t claude/plugins/docs/tests`: 450 tests OK, including the new `test_ds333_shipped_notes`, `test_ds333_history` and `test_ds333_project_decisions` (23 tests).
- `test_change_notes.py --no-mutants`, run as named groups through `run_suite.py change-notes <case>` because the session guard refuses a full local run. All 24 scenarios pass in both modes (own code and via `docs_fold.py`). The new `delegate` scenario passes too. No mutation pass was run.
- `run_suite.py --measure spec-check` (24/24) and `--measure render-artifacts` (163 passed).
- `run_suite.py project-artifacts` with 20 named cases on export-content, edit-content, decisions, check, render and retire: 20 passed. The full suite has `measure: false` and runs in CI only, so I did not run it whole.
- `run_suite.py --measure` for each `artifacts-*` suite: all passed (18 suites). I did not run `project-artifacts-hooks` (CI only).
- `spec_check.py` with the default specs, on `docspec.md` and on `artifactspec.md`: 0 errors. The one warning was already there.
- `change_notes.py check --config tools/change-notes.json`: ok, through `docs_fold.py`.
- `python3 claude/plugins/docs/scripts/docs_check.py`: 1 error, G1 stale `decisions.md` (generated; left for the join, see above).
- `python3 tools/plugin_smoke.py`: 6 plugins, 0 failed.
- I did not run `test_model_profiles.py` or `test_kit_suite_sim.py`. No skill or shipped script was added, moved or renamed; only test files are new.

READY
