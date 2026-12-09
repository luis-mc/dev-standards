---
plugin: claude/plugins/docs/.claude-plugin/plugin.json
change: patch
task: DL509
---

The docs hooks (`ci_live.py`, `hook_session_start_artifacts.py`, `hook_post_tool_use.py`) read the pull request host through the neutral functions of `forge.py` instead of starting `gh` themselves. Behaviour is unchanged (R5.30).
