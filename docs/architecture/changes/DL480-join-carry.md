---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: minor
task: DL480
---
R5.108, R5.109: join.py carries only a branch's own commits when it is built on a squash-merged PR head, and says when a fresh pnpm worktree needs an install (runs it with the new join_pnpm_install key, default off).
