# DS333 report: one change-note tool, a shorter change log, project decisions

Status: in progress.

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

## Not mine

## Tests run
