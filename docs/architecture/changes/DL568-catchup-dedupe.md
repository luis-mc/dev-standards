---
plugin: claude/plugins/docs/.claude-plugin/plugin.json
spec: claude/plugins/docs/references/artifactspec.md
change: patch
---
The session-start catch-up no longer queues a merge event again after the session cleared it (R8.5a). A release task, or a task riding a release that is not Live, gets Built instead of Live from a merge (R8.5b).
