---
plugin: claude/plugins/docs/.claude-plugin/plugin.json
change: minor
task: DS343
---
DS343 (D381): `project_artifacts.py check --no-render` runs every record check except the INV-3 comparison of committed HTML with a fresh render, and says in one line that it skipped it. spec-lint runs it on the record of this repository (ARTIFACTSPEC R13.3).
