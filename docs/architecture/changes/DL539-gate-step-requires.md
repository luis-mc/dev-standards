---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: minor
task: DL539
---

A `gate.json` step can carry `requires` and a `fallback`: the TS `lint` and `typecheck` steps run turbo when present, else the repository's own `pnpm run lint` / `pnpm run typecheck`, else skip with one line instead of failing every pre-push (R5.340 of the delivery spec).
