---
plugin: claude/plugins/docs/.claude-plugin/plugin.json
change: minor
task: DL465
---
`project_artifacts.py set-task-status` takes `--release none` (removes a release number and the release-only fields) and `--merge-into <release>` (merges a release into another: riders move to the target, the number goes, the merge is recorded as `merged_into`).
