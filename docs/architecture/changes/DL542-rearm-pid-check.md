---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: patch
task: DL542
---
R5.362: session start stops an old watcher pid only when the process's command line (read on Windows with Get-CimInstance or wmic) names delivery_watch; an unreadable command line is refused with one line. A stopped or dead watcher row is marked ended and never tried again. rearm_old_watchers with watcher_min and no at no longer crashes.
