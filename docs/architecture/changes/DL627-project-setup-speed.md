---
plugin: claude/plugins/project-setup/.claude-plugin/plugin.json
change: patch
task: DL627
---
The shipped `statusline.sh` parses its input once with bash regex and starts no process (from 1.9 s to under 300 ms). The shipped `pre-commit` hook scans the staged set with one `git grep --cached` per check (from 31 s to a few seconds for 100 files). The shipped `dev-standards.yml` gets a concurrency group and a job timeout. The `vitest.config.ts` and `playwright.config.ts` assets write a JUnit report in CI. They now give no finding in `ci_audit.py`. No version is edited.
