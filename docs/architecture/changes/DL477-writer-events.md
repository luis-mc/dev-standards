---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: minor
task: DL477
---
delivery_wake.py gains one writer per repo (--writer, writer.lock), an events file with per-session read marks (--read-events, --catchup), claims, a wake loop (--wake), a fix for the false no-push news, and a waiting-on-you status. The SessionStart and Stop hooks start and check the wake. Changes claude/plugins/delivery/.claude-plugin/plugin.json.
