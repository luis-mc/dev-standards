---
plugin: claude/plugins/docs/.claude-plugin/plugin.json
change: patch
task: DS330
---
Hook scripts follow one name pattern, `hook_<event>.py` or `hook_<event>_<purpose>.py` (D355): hook_stop_docs.py, hook_stop_artifacts.py, hook_session_start_docs.py, hook_post_tool_use.py and hook_user_prompt_submit.py. hook_session_start_artifacts.py keeps its name.
