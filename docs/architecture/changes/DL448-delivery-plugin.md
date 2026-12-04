---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: patch
task: DL448
---
cleanup.py closes the open pull requests into a merged release's head with `gh pr close --delete-branch` and no comment. A new `--sweep` (also run by `--pr N`) removes remote branches of Live tasks with no open pull request and of Dropped tasks, keeps the keep list (`cleanup.keep_branches`), and keeps pull requests into a branch whose files are not on the default branch.
