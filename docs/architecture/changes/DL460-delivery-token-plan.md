---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: minor
task: DL460
---
`scripts/delivery_wake.py` runs `overdue-sweep` itself (every 10 minutes at most) and has `--status`, one line for the whole status. The SessionStart text drops the hourly check-in. From the peer's work (DL462): the pane module reads cloud agent results with no model and writes `.delivery/state/cloud-results.json`; `CLOUD` wake lines; a clearer status line with a 50-character short form; no wake for the session's own `agent-done`.
