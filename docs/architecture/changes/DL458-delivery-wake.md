---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: patch
task: DL458
---
`scripts/delivery_wake.py` prints `CHECK RUN <task> <id>` for an open cloud agent row with no verdict told, every `wake.cloud_check_min` minutes (default 12, up to 4), so the session reads the run once instead of the row getting a false NO PUSH. An agent row whose `branch` is a shared branch (a join agent on an integration branch) is watched by that row. New config key `wake.cloud_check_min`.
