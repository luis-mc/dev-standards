---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: minor
task: DL498
---

The test cost lint is strict by default (R5.200). A `test-cost: allow <reason>` comment exempts a line, and an empty reason is TC-0 (R5.201). A PostToolUse hook runs the lint on each test file the agent writes (R5.202). `branch_gate.py` runs the lint and prints the test budget line (R5.203, R5.204). The hints name the fix.
