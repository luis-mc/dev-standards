---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: minor
task: DS353
---
New `scripts/delivery_wake.py`: it watches every agent and pull request with git and gh only, on its own 5-minute timer (`wake.every_s`). It exits with one line per change, so the session wakes once per piece of news and needs no cron. It catches report verdicts, quiet branches, finished agents that removed their work files, agents with no push, CI on ready and active draft pull requests, and ledger events. It runs a watcher pass when no `delivery_watch` is alive. The SessionStart text now starts it instead of asking for an hourly cron.
