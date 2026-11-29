---
spec: claude/plugins/docs/references/artifactspec.md
plugin: claude/plugins/docs/.claude-plugin/plugin.json
change: minor
task: DS342
---
ARTIFACTSPEC takes the rules the artifacts feature spec alone stated (D359, D382): read-only `gh` calls (R4.13), a missing accent token is refused (R5.11), UTF-8 in the first 1024 bytes of every page (R5.29), the RELEASE-n lede warning (R5.37), the `--local` folder forms and `CLAUDE_ARTIFACTS_NO_OPEN` (R9.7), the `--pr` clear and tie order (R5.55, R5.56), live CI runs (new R5.68 to R5.70) and the default Expected by task type (new R6.16). R13.3 now says CI runs `check --no-render` on this repository's record (D381).
