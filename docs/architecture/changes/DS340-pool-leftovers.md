---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: minor
task: DS340
---
The rust and ts `ci.yml` templates no longer ship the `integration-pool` twin job, and `/delivery-ci-setup` drops the removed Linux pool steps. A project that already has the `integration-pool` job keeps working; it can delete that job and its `needs` entries.
