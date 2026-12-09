---
plugin: claude/plugins/docs/.claude-plugin/plugin.json
spec: claude/plugins/docs/references/artifactspec.md
change: minor
task: DL484
---

`project_artifacts.py init` and `feature-new` take `--progress-branch yes|no`; new `progress-setting` writes `progress_branch.enabled` in an existing manifest. The docs-setup and full-progress-artifact-new skills ask the question (default yes). A missing key stays off. ARTIFACTSPEC R4.13 and R4.28 name the `progress` branch as the one exception; new R4.39, R4.40.
