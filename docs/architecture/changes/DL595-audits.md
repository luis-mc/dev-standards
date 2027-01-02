---
plugin: claude/plugins/audits/.claude-plugin/plugin.json
change: minor
---
DL595: `ci_audit.py` checks builds per job: a build nothing uses, a workspace-wide build in a test job, a Rust or Go compile with no build cache, cache copies with no shared key. It lists steps over 60 s per job and does not count runs with every job skipped as duplicates. A finding the rules cannot decide is tagged `[judgment]`. The skill and README say so, and the skill asks for seconds per test module before a move to another runner OS.
