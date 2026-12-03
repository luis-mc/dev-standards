---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: patch
task: DL444
---
join.py resolves conflicts in generated docs (takes the integration side) and in additive docs (union merge), aborts only on other files, and ends with docs/work strip, index build, next-version gallery rebuild and a strict docs check on a detached HEAD that sets the exit code.
