---
plugin: claude/plugins/audits/.claude-plugin/plugin.json
change: patch
task: DL612
---
`scripts/audit_common.py` sets UTF-8 output with `errors='replace'` once, and all five audit scripts import it. A piped cp1252 stdout on Windows no longer crashes with UnicodeEncodeError on non-Latin text in a finding. The plugin and marketplace descriptions now say five audit skills. No version is edited.
