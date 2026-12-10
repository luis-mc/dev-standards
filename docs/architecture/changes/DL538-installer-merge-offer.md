---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: minor
task: DL538
---
`delivery_ci_install.py update` now offers a reviewable `<file>.new` for each project-owned file that differs, even with no install record: a structural union for JSON and TOML that keeps every project entry, else a 3-way merge or the template. It prints one `review` line per file with the compare and apply commands and never writes the project file.
