---
plugin: claude/plugins/docs/.claude-plugin/plugin.json
change: minor
task: DL619
---
The docs hooks cost less. A project that never adopted the plugin (no `docs/docs.json`, `.claude/artifacts.json` or record manifest) now exits on a file test before any git call and gets no state file. The launcher in `hooks.json` starts Python with `exec` and no pipe. Stop and SessionStart each start one process (`hook_dispatch.py`) that runs both handlers. The Stop hook reads `pending` once. The session state file is written under a lock and keeps parallel writes. The docs rule at session start is one line when `AGENTS.md` already holds the docs section. The session-start pull request list is cached for 10 minutes, and `migrate` runs only when the old record worktree exists.
