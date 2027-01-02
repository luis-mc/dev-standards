---
plugin: claude/plugins/docs/.claude-plugin/plugin.json
change: minor
---
DL623: `docs_check.py` groups its text output by code and shows the first 5 of each, with a count. The full list goes to `docs/_site/check-report.txt`; `--full` prints all and `--json` stays complete. `docs_index.py check` now covers `docs/index.html`, ignoring its date-driven stale marks, and every generated file is written with LF on every OS. The README names the two opt-in paths that write git or publish.
