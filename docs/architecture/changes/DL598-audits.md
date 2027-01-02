---
plugin: claude/plugins/audits/.claude-plugin/plugin.json
change: minor
---
DL598: `ci_audit.py` and the `ci-optimization-audit` skill report a unit test that needs a browser (check 14). A test file in a unit test project that imports `@playwright/test`, `playwright` or `puppeteer`, or calls `chromium`, `firefox` or `webkit` `.launch`, is a P1 finding. The script decides unit or e2e from the runner configs. The fix is to test without a browser or move the test to e2e, never to install a browser in the unit job.
