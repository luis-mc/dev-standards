# DS326 report: AUTHSPEC decisions D372-D379

Branch: `DS326-authspec-decisions`. Spec: `claude/plugins/project-setup/references/authspec.md` (AUTHSPEC). One commit per applied decision.

Change notes:

- `docs/architecture/changes/DS326-authspec-decisions-authspec.md`, `change: minor`.
- `docs/architecture/changes/DS326-authspec-decisions-plugin.md` names `claude/plugins/project-setup/.claude-plugin/plugin.json`, `change: minor`.

Why minor: DOCSPEC R7.3 is the version rule (AUTHSPEC states none of its own). It says minor when a note adds or changes behaviour, and major only when a note is breaking. Every decision changes or adds behaviour. None removes a rule or an endpoint, or renumbers an ID. One judgment call: D375 renames a column. A project built to 3.4.0 needs a migration for it. I did not call that breaking for two reasons. R13.12 already promised these columns. And no API field or route changes. If the owner counts a schema rename as breaking, change both notes to `major`.

## Applied

### D372 password policy (commit "D372 one password rejection list in R5.12")

R5.12, last bullet. Old:

> reject a password only if it is on a breach list (§17.4) or contains the account identifier.

New:

> reject a password only if it is on a breach list (§17.4), contains the account identifier or contains the service name.

R17.11. Old:

> **R17.11** — Passwords **MUST** also be rejected if they contain the account identifier or the service name.

New:

> **R17.11** — The full list of password rejection reasons is in R5.12.

§27.2 test gate, Abuse. Added:

> A password that contains the account identifier or the service name is rejected (R5.12).

R5.12 was already gated, so the ungated count did not change.

### D373 admin brute force (commit "D373 admin login uses a temporary block, not a lock")

§17.3 table, Admin login row, "On exceed" cell. Old:

> Lock + **staff alert**

New:

> Temporary block that self-releases after 15 min + **staff alert**. The block is the failure counter only: `admin` has no `locked` state and gains no field

The stated time is 15 min. That is the row's own counter window. §4.5 `admin` is unchanged. §18.3 already lists "admin login failures above the threshold" as a staff alert.

### D374 session-check time budget (commit "D374 session-check budget states its STACKSPEC deviation")

§22.1 intro. Old:

> These budgets narrow STACKSPEC §14.

New:

> These budgets narrow STACKSPEC §14, with one deviation. STACKSPEC §14 gives session validation 10 ms. Here a cache hit keeps 10 ms and a cache miss gets 30 ms. The reason: a miss needs one session-store read (§6.6.1).

Table rows. Old:

> | Session validation (cache hit) | ≤5 ms | Hot path on every request |
> | Session validation (cache miss) | ≤30 ms | Single indexed lookup |

New:

> | Session validation (cache hit) | ≤10 ms | Hot path on every request; equals STACKSPEC §14 |
> | Session validation (cache miss) | ≤30 ms | Single indexed lookup. Deviation from STACKSPEC §14 (10 ms): a miss needs one store read |

Note for the owner: the cache-hit budget was 5 ms. The decision says 10 ms, so the hit budget is now looser than before. I applied the decision as written. If 5 ms was meant to stay, revert that one cell. 5 ms is still inside STACKSPEC's 10 ms. STACKSPEC was not edited.

### D375 token owner (commit "D375 service_account owner is a principal pair")

§4.13 `service_account`. Old:

> `status` (`enum(active, suspended, retired)`), `owner_admin_id`, `created_at`, `last_used_at?`.

New:

> `status` (`enum(active, suspended, retired)`), `owner_principal_type` (`enum(user, admin)`), `owner_principal_id`, `created_at`, `last_used_at?`. The owner pair has the R4.15 form. Today the owner is always an admin; `user` is the R13.12 seam. Index on (`owner_principal_type`, `owner_principal_id`).

§15.4.1 `service_account` row. Old:

> No natural person. `owner_admin_id` is repointed by R15.15b, not erased

New:

> No natural person. The owner (`owner_principal_type`, `owner_principal_id`) is repointed by R15.15b, not erased

R15.15b. Old:

> First, `service_account.owner_admin_id` **MUST** be repointed to a surviving admin **before** erasure,

New:

> First, a `service_account` that the admin owns (`owner_principal_type` = `admin`, `owner_principal_id` = that admin) **MUST** be repointed to a surviving admin **before** erasure,

I added the index on the owner pair because R15.15b looks up service accounts by owner. The `indexes` check passes with it. No other file names `owner_admin_id`. R13.12 needed no edit: it now matches the table.

### D376 revoking one session (commit "D376 revoking one session needs no step-up")

§19.4. Old:

> | DELETE | `/v1/me/sessions/{id}` | `session.revoke` | **yes** |

New:

> | DELETE | `/v1/me/sessions/{id}` | `session.revoke` | no |

R8.12 is unchanged. It lists "Revoke all sessions or a device", so `POST /v1/auth/logout/all` and `DELETE /v1/me/devices/{id}` keep step-up. Open point, not changed: R8.12 says step-up operations have "permission rows" with `is_sensitive = true`. But user-plane permissions have no sensitivity column (§11.2). `session.revoke` now serves one route with step-up and one without. In practice the route table decides step-up. A later task could make R8.12 say so.

### D378 /.well-known/* (commit "D378 public-metadata rate-limit row for /.well-known/*")

§17.3 table. Added after the Session validation row:

> | Public metadata, `/.well-known/*` (R17.7a) | — | 300 / min | Reject |

New rule after R17.7:

> **R17.7a** — The public-metadata row covers every `/.well-known/*` route in §19.4. These routes need no identity and change only at key rotation (R5.30), so clients cache them. Their limit is per source only. It is high enough for a relying party that refetches on a cache miss, and it still bounds scraping.

§27.2 test gate, Abuse. Added:

> `/.well-known/*` routes use the public-metadata bucket, not the registration bucket (R17.7a).

`tools/route-ratelimit-map.json`. Old: `"/.well-known/openid-configuration": "default"` and `"/.well-known/jwks.json": "default"`. New: both `"public_metadata"`.

Why the ID is R17.7a: the last ID of the R17 series is R17.17 (§17.7). I tried R17.18 first. `spec_check.py` then failed: "R17.8 is defined after R17.18 — definitions must be in ascending order". A §17.3 rule must sort between R17.7 and R17.8. The spec's convention for such an insert is a letter suffix (R17.4a, R6.23a). R17.7a was free and is in no retired list.

Why 300 per minute per source: §17.3 has no other public read row. The nearest read row is "Session validation (authenticated)", at 1000 per minute per identifier. Public metadata has no identifier, so only a per-source limit fits. Clients cache these documents (§19.4 calls them cacheable). A verifier refetches only on a cache miss or a key rotation. So 5 per second per source covers a busy relying party behind one address. It is also 3600 times the old registration limit (5 per hour), which had blocked normal JWKS refetches. Exceeding it rejects, like the other read rows.

Brief mismatch: the brief says the route map cites R17.7g. The map on `main` cites no ID. It has `"default"`, and its comment says that means the registration bucket. No file in the repository names R17.7g.

### D379 web devices (commit "D379 web browsers get device rows")

Mechanism: AUTHSPEC had no way to recognise a browser across sessions. The session cookie ends at logout. `session.user_agent_hash` and `ip_hash` are not stable, and using them to recognise a browser would be the fingerprinting R4.11 forbids. So I wrote the smallest rule that works: a device cookie that holds only the server-generated `device.id`. This mirrors R6.23 for native apps.

New rule after R6.23a:

> **R6.23b** — A web browser is recognised by a device cookie. No mechanism in this document already did this, so this rule adds the smallest one.
> - At the first sign-in on a browser with no valid device cookie, the server creates a `device` row with `platform = web` and sets the cookie.
> - The cookie holds only the server-generated `device.id`. It has its own `__Host-` name and the R6.13 attributes.
> - The cookie is persistent, for no longer than the `device` retention in §23.2. Logout does not clear it.
> - A cookie that names an unknown or revoked device, or another principal's device, is ignored. The server then creates a new row and replaces the cookie.
> - The cookie is not a credential. It authenticates nothing and is not a credential source under §6.5.3.
> - It is a strictly necessary security cookie, not tracking (§25.4).
> - No other signal recognises a browser: not the user agent, not the address, not any fingerprint (R4.11).

R6.24. Old: "Every native session **MUST** reference a `device` row." New: "Every session, web and native, **MUST** reference a `device` row."

§4.7 `session.device_id`. Old: `` `id?` `` with "FK → `device`. Required for native clients (§6.7)". New: `` `id` `` with "FK → `device`. Required for every session, web and native (§6.7)".

§4.8 intro. Old: "Per-principal device registry, enabling …". New: "Per-principal device registry for native apps and web browsers, enabling …".

§15.4.1 `device` row. Old plane: `user`. New: `both`. The admin plane is web, so admins now get device rows too. That also gives the existing §18.3 alert "admin login from a new device" something to read.

§27.2 test gate, Session. Added:

> A web sign-in without a valid device cookie creates a `device` row and emits `new_device_login`. A sign-in with a valid device cookie does neither (R6.23b, R6.25).

Known limit: a browser shared by two accounts holds one device cookie. When the second account signs in, the server replaces the cookie. The first account's next sign-in then counts as a new device. That is a false "new device" notice, not a missed one. I kept the rule small instead of storing one id per account.

## Not applied

### D377 HSTS preload: not applied, conflicts with STACKSPEC as it stands

The decision is: preload after verification, and R19.19 cites STACKSPEC §12 with no condition of its own. But STACKSPEC §12 states no verification condition. Its text, on `main` and on every remote branch:

> **Security headers** go on all browser-facing responses: HSTS with preload, a restrictive CSP …

So if R19.19 only cited STACKSPEC §12, AUTHSPEC would say preload always. That is the opposite of the decision. AUTHSPEC's R19.19 already says what the decision wants:

> **R19.19** — `Strict-Transport-Security: max-age=31536000; includeSubDomains` (with `preload` once verified).

STACKSPEC is not owned by this task, so I left R19.19 unchanged. To finish D377: first add "only after the domain is verified" to STACKSPEC §12 in a task that owns STACKSPEC. Then R19.19 can become "`Strict-Transport-Security` per STACKSPEC §12 (`max-age=31536000; includeSubDomains`)".

### auth-setup skill: no change needed

`claude/plugins/project-setup/skills/auth-setup/SKILL.md` states none of the eight old rules. It cites sections, not these rules' text.

## Tests run

`tools/ci_areas.py --branch-advice` said `light: test locally only`. No branch CI was started, per the brief.

- `python3 tools/authspec_check.py claude/plugins/project-setup/references/authspec.md --route-map tools/route-ratelimit-map.json --only <check>`, run once for each of the nine spec-lint checks: retired, attributes, enum-values, erasure, retention, routes, indexes, gate-citations, config. Result: 0 errors and 0 warnings for every check.
- `tools/test_authspec_check.py`, the workflow's command `python tools/test_authspec_check.py`. The session guard refused a direct run because the suite had no local time yet. So it ran through the guard's sanctioned path: `run_suite.py --measure authspec-check`. Result: 29/29 cases behaved as specified, passed in 0.3 s.
- `spec_check.py` on AUTHSPEC: 0 errors (after the move from R17.18 to R17.7a). On STACKSPEC: 0 errors.
- `change_notes.py check --config tools/change-notes.json`: ok.
- `docs_check.py`: 0 errors and 0 warnings. T2 was skipped because the clone is shallow.

Ungated-ID ratchet: 206 before, 205 after. Two new IDs, R17.7a and R6.23b, are both gated in §27.2. The new D379 gate line also cites R6.25, which was ungated before. So the count fell by one. Following the check's own note, I lowered `UNCITED_CEILING` in `tools/authspec_check.py` from 206 to 205.

No generated file was edited or rebuilt. No mutation runs, no Docker.

NOT READY: D377 not applied, STACKSPEC section 12 states no verification condition for HSTS preload
