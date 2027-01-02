---
plugin: claude/plugins/docs/.claude-plugin/plugin.json
change: minor
task: DL622
---
Two branches that each add or change tasks merge without hand work. `project_artifacts.py record-merge` merges registry.json, manifest.json and a feature's history.json by meaning, keeps the file format, and gives the same result whichever branch is merged into which. It is also a git merge driver, and `install-merge-driver` registers it in a clone (`--remove` takes it out); nothing installs it by itself. A task ID that both branches took goes to the row changed first, and the other row gets the next free ID. `record-merge --resolve` merges the record files a plain merge left unmerged; then run `render`. The Full Progress publisher asks `project_artifacts.py path` for the record folder instead of assuming `docs/project`.
