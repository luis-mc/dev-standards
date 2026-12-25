---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: minor
---
D466: every shipped `ci.yml` runs the test cost lint after the secret scan, with `--base origin/<base>` on pull requests, so CI and the branch gate judge the same thing.
