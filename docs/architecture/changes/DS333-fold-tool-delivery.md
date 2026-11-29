---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: minor
task: DS333
---
`change_notes.py` is a thin caller of the luismc-docs `docs_fold.py` with the same command line and exit codes (D357). A project copy that finds no `docs_fold.py` runs its own code.
