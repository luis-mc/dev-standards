---
plugin: claude/plugins/project-setup/.claude-plugin/plugin.json
change: minor
---
claude-setup asks which CI service the project uses. The GitHub Actions workflow moved to `assets/ci/github-actions/` and takes its runner from repository variables; another service gets no workflow and a list of the checks to run.
