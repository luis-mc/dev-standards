---
plugin: claude/plugins/audits/.claude-plugin/plugin.json
change: minor
---
Add `scripts/ci_audit.py`, a read-only collector for CI optimization audits. It measures runs with `gh api` (wall time, job sum, needs chain, queue, duplicates, reruns, caches) and detects the rule part of the 12 checks from files. It prints a short ranked summary and one JSON, and works with no gh access.
