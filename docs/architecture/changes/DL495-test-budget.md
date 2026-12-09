---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: minor
task: DL495
---

Add `test_budget.py` to the project templates: per spec file test and test-minute deltas against main, a WARN on growth, a PR-body line, an optional hard cap with a `Test-cost:` escape, and an unmapped-paths guard. Config keys `test_budget.warn_pct`, `min_delta_min` and `hard_cap_min`.
