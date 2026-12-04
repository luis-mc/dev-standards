---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: patch
task: DL449
---
join.py closes the open pull request of each joined task branch after it pushes the integration branch, with no comment and without deleting the branch. It never closes a pull request based on the default branch, and a forge failure prints one line and keeps the exit code. join-result.json lists them under closed_prs.
