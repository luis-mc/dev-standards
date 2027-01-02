---
plugin: claude/plugins/audits/.claude-plugin/plugin.json
change: minor
---
DL589: `ci_audit.py` gives each finding a severity P0 to P3 and ranks by severity, then seconds. It reads test code with comments and strings blanked, skips fixture folders and lists template folders apart. It reports fixed sleeps in tests with summed seconds. It runs `gh` calls in parallel, names its default JSON after the repository, and reads test reports with `--reports DIR`. The CI audit skill runs the script first and judges its output; it is much shorter and adds a "do not propose" list.
