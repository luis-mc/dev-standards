---
plugin: claude/plugins/docs/.claude-plugin/plugin.json
change: minor
task: DL452
---
`docs_fold.py note` runs the docs index build after it writes a note, and `project_artifacts.py` runs it after a change that makes a generated file stale (`edit-content`, `decisions-migrate` and other writers). A failed build keeps the change and exits 1.
