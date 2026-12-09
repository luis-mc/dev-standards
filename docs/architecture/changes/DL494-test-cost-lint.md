---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: minor
task: DL494
---
Add `test_cost_lint.py` to the project templates: a no-model lint for cross-product test loops (TC-1), time waits (TC-2) and missing test time limits (TC-3). Warn by default; `--strict` or `test_cost.lint: "strict"` exits 1.
