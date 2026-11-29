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

## Not applied

## Not mine

## Tests run
