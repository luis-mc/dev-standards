---
spec: claude/plugins/project-setup/references/authspec.md
change: minor
task: DS326
---
Owner decisions D372-D379. R5.12 holds the one password rejection list and R17.11 points to it (D372). Admin login failures give a 15-minute temporary block and a staff alert, with no admin lock state (D373). Section 22.1 states a deviation from STACKSPEC section 14: session validation 10 ms on a cache hit, 30 ms on a miss (D374).
