---
plugin: claude/plugins/audits/.claude-plugin/plugin.json
change: minor
task: DL625
---
The audit scripts read only git-visible files (tracked and untracked, not ignored), so generated and ignored files raise no finding. The security audit drops scanner hits outside that list, counts them, and folds the same rule and snippet in many files into one finding with a file count. The model pass picks only files with a content hit and a minimum score. The audit skill front matter is quoted YAML with the use case first, and a strict test checks it.
