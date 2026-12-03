---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: patch
task: DL446
---
fast_guards.py names a missing or too-old tool as `ENVIRONMENT: <tool> is missing or too old` with its install command (the run still fails), and the doctor gains `agent-setup-pins`, which compares the tool pins of agent_setup.sh with the ones in the CI workflows.
