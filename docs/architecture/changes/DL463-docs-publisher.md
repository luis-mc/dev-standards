---
plugin: claude/plugins/docs/.claude-plugin/plugin.json
change: minor
task: DL463
---
The Full Progress fail-safe is 24 hours (`STALE_MINUTES` 1440), not 60 minutes. New `hooks/full-progress-publisher.ts` (a modules entry in `hooks/hooks.json`, `types/index.d.ts`, `types` in `plugin.json`) publishes Full Progress with no model turn and keeps `.claude/artifacts-publish/auto-publish.alive`. `hook_stop_artifacts.py` does not ask the model to publish while the publisher is alive and its log shows no failure.
