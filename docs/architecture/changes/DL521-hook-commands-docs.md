---
plugin: claude/plugins/docs/.claude-plugin/plugin.json
change: patch
task: DL521
---

The docs plugin's hooks match host commands (`gh pr merge`, `gh run watch` and the others) from `adapters/<service>/commands.json`, for the service named by `ci.service`, instead of from text in the code. Behaviour is unchanged (R5.301).
