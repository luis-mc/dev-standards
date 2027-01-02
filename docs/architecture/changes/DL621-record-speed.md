---
plugin: claude/plugins/docs/.claude-plugin/plugin.json
change: minor
task: DL621
---
A status change on a large record takes under a second, and a refresh or render with nothing to do takes about a third of that. The record scripts index a page once instead of walking it for each query, read each content folder once per command, count release numbers once, check a page that is already up to date once, ask git for the repository's shape once, and keep the findings of an unchanged record in `.claude/artifacts-publish/findings-cache.json` for the same minute. The files written are the same, and every file the record writes has LF line endings.
