---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: minor
task: DS350
---
The GitHub Actions workflow templates move into `adapters/github-actions/` (D391 to D395). The installer and the doctor read them there; a project still gets `.github/`. Every `runs-on` reads `RUNNER_JOB_<JOB>` and `RUNNER_LINUX`, `RUNNER_WINDOWS` or `RUNNER_MACOS` before the older names, the doctor reports and compares them, and setup writes `RUNNER_LINUX`.
