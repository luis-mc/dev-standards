---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: patch
task: DL528
---

`hooklib.release_name` names the release of an entry that has no release number and no cargo from the task its branch is named for, and loads the record itself when the caller did not. The watcher fold commit reads `Release RELEASE-n`.
