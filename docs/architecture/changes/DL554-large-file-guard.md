---
spec: claude/plugins/delivery/references/deliveryspec.md
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: minor
task: DL554
---
The commit and push guards refuse a file over `large_files.max_kb` (default 5 MB) or a build-output binary or archive that `.gitignore` misses; `large_files.allow` lets a path through (DL-135).
