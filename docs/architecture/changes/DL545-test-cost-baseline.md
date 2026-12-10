---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: minor
task: DL545
---
The installer writes the test cost findings a project already has as a dated baseline (`scripts/delivery/test-cost-baseline.json`), and the strict test cost lint fails only on new findings or findings on changed lines. The baseline only shrinks.
