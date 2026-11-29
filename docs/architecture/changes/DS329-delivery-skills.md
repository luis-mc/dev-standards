---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: patch
task: DS329
---
D349: the commands `/delivery-ci-setup` and `/delivery-onboard` are now skills under `skills/`. The slash names stay the same, and the skill bodies call scripts through `${CLAUDE_PLUGIN_ROOT}/scripts/`.
