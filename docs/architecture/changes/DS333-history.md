---
spec: claude/plugins/docs/references/docspec.md
plugin: claude/plugins/docs/.claude-plugin/plugin.json
change: minor
task: DS333
---
New R7.7 (D360): a fold keeps the newest 20 change-log or Versions rows and moves the oldest to a history file beside the doc, with one link line. `docs_check.py` and `spec_check.py` accept the history file.
