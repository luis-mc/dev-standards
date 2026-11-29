---
spec: claude/plugins/project-setup/references/authspec.md
change: minor
task: DS326
---
Owner decisions D372-D376, D378 and D379. R5.12 holds the one password rejection list and R17.11 points to it (D372). Admin login failures give a 15-minute temporary block and a staff alert, with no admin lock state (D373). Section 22.1 states a deviation from STACKSPEC section 14: session validation 10 ms on a cache hit, 30 ms on a miss (D374). Section 4.13 `service_account` replaces `owner_admin_id` with `owner_principal_type` and `owner_principal_id` in the R4.15 form (D375). Revoking one session needs no step-up; the §19.4 route row now agrees with R8.12 (D376). Section 17.3 gains a public-metadata row for `/.well-known/*` (300 per minute per source) under new R17.7a, and the route map uses it (D378). Web browsers get `device` rows, recognised by a device cookie under new R6.23b; every session references a device (D379). R19.19 cites STACKSPEC section 12 for HSTS `preload` and states no condition of its own (D377).
