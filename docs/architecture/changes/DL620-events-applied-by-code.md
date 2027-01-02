---
spec: claude/plugins/docs/references/artifactspec.md
plugin: claude/plugins/docs/.claude-plugin/plugin.json
change: minor
task: DL620
---
The end-of-turn hook applies a merged pull request and a failed CI watch to the record by code, with no model turn (R8.22, `artifact_events.py`), and leaves one line in the system message. Other queued events still wait for the session. `set-task-statuses` takes any status, with optional `reason` and `into`, and drops the queued events of the tasks it sets. The block reason names it when several events wait. INV-4 names the one exception.
