# DS323 report: AUTHSPEC low-churn fixes

Task: apply the low-churn rows of the DS312 AUTHSPEC review (`origin/DS312-auth-spec-review:docs/work/DS312/auth.md`) that need no owner decision. Branch `DS323-auth-fixes`. No PR, no merge, no workflow started.

Short names follow the review: A = authspec.md, SK = auth-setup SKILL.md, CHK = tools/authspec_check.py, MAP = tools/route-ratelimit-map.json, SA / CA = the security and compliance audit skills.

## Summary

- 64 text fixes in A, 7 in SK, 3 in SA and CA, 3 in MAP, 6 comment fixes in CHK.
- CHK check 11 now compares the §24.2 ceiling column (RA-N1). It found two real gaps: R22.17 and R22.21 did not state their ceilings (5 s, 5). Both now do.
- CHK check 10 now holds a ratchet (RA-E1). Ungated IDs: 221 on origin/main today, 206 after this branch. `UNCITED_CEILING = 206` is stored in CHK.
- One new requirement ID: R27.12 (RA-E6). No ID moved or renumbered. No `**Version:**` line, change log or plugin version edited.
- Change notes: `docs/architecture/changes/DS323-authspec-fixes.md` (minor), `DS323-auth-fixes-project-setup.md` and `DS323-auth-fixes-audits.md` (patch, each names its plugin.json).

## Applied

Each entry: finding ID, file, old text, new text. Where one finding needed several edits, each edit is listed.

### 1. RA-C5 — A (authspec.md)

Old:

    evicted and recorded as a security event.

New:

    evicted, recorded as an audit event and raised as an operational alert.

### 2. RA-C5 — A (authspec.md)

Old:

    the assertion **MUST** be rejected and a security event emitted.

New:

    the assertion **MUST** be rejected, with an audit event and a staff alert.

### 3. RA-C5 — A (authspec.md)

Old:

    the check fails **open** (permit), with a logged security event and a metric.

New:

    the check fails **open** (permit), with an audit event, an operational alert and a metric.

### 4. RA-C15 — A (authspec.md)

Old:

    This is the one deliberate fail-open in the specification.

New:

    This is a deliberate fail-open.

### 5. RA-C4 — A (authspec.md)

Old:

    6. Emit a final `user.erased` audit event with the tombstone identifier only.

New:

    6. Emit the `account.erased` audit event (R16.13) and the `user.erased` outbound event (R18.8), with the tombstone identifier only.

### 6. RA-C1 — A (authspec.md)

Old:

    (old record revoked with reason `rotation`)

New:

    (the old record is superseded, `revoked_reason = rotation`)

### 7. RA-C3 — A (authspec.md)

Old:

    `outcome` records which: `success` or `failure`.

New:

    `outcome` is `success`, `failure` or `denied` (R11.12).

### 8. RA-C7 — A (authspec.md)

Old:

    The request goes to the administrative exception path (§15.6), with identity verification, full audit and user notification.

New:

    The request goes to the §12.4 "Reset MFA" action with the R15.18 safeguards: out-of-band identity verification, step-up, full audit and a notice to the verified address.

### 9. RA-C10 — A (authspec.md)

Old:

    - **R7.15** — TTL ≤10 minutes (default 5 minutes).

New:

    - **R7.15** — For `login_otp` and `magic_link`: TTL ≤10 minutes (default 5 minutes).

### 10. RA-C9 — A (authspec.md)

Old:

    - **R24.2** — Configuration may **tighten** but never **loosen** past the ceilings in §6.3, §8.5 and §17.3. Code enforces the ceilings, not convention.

New:

    - **R24.2** — Configuration may **tighten** but never **loosen** past any ceiling in §24.2. Code enforces the ceilings, not convention.

### 11. RA-S1 — A (authspec.md)

Old:

    `rotation` is the tenth value.

New:

    `rotation` is the ninth value.

### 12. RA-S2 — A (authspec.md)

Old:

    It **MUST** be deleted during erasure (§15.5).

New:

    It **MUST** be deleted during erasure (§15.4, phase 3 step 2).

### 13. RA-S3 — A (authspec.md)

Old:

    tolerant client-side response parsing (§20.7).

New:

    tolerant client-side response parsing (R20.18).

### 14. RA-S4 — A (authspec.md)

Old:

    Both are defects, and R18.8 makes that binding.

New:

    Both are defects, and R18.6a makes that binding.

### 15. RA-S5 — A (authspec.md)

Old:

    | `fips_mode` | false | — | §5.5 |

New:

    | `fips_mode` | false | — | R5.5 |

### 16. RA-S6 — A (authspec.md)

Old:

    required permission present in the resolved permission set (§11.3).

New:

    required permission present in the resolved permission set (R11.2).

### 17. RA-S19 — A (authspec.md)

Old:

    Keystore-backed EncryptedSharedPreferences or equivalent

New:

    Keystore-backed encrypted storage

### 18. RA-S18 — A (authspec.md)

Old:

    Check these locations in order: `docs/architecture/stack-profile.md`, `docs/specs/stack-profile.md`,

New:

    Check these locations in order: `docs/architecture/stack-profile.md`, then these older locations: `docs/specs/stack-profile.md`,

### 19. RA-N2 — A (authspec.md)

Old:

    They **MUST NOT** reveal which limit was hit, the remaining budget or whether the account exists.

New:

    They **MUST NOT** reveal which limit was hit, the remaining budget or whether the account exists. They send no other rate-limit header.

### 20. RA-N1 — A (authspec.md)

Old:

    Every pool **MUST** define an acquisition timeout (default 2 s).

New:

    Every pool **MUST** define an acquisition timeout (default 2 s, ceiling 5 s).

### 21. RA-N1 — A (authspec.md)

Old:

    a hard retry cap (default 3), and a circuit breaker.

New:

    a hard retry cap (default 3, ceiling 5), and a circuit breaker.

### 22. RA-D2 — A (authspec.md)

Old:

    15-minute idle, 8-hour absolute, 5-minute step-up freshness, non-persistent cookie, `SameSite=Strict`.

New:

    See §6.3, R6.13, R6.15 and R8.11.

### 23. RA-D6 — A (authspec.md)

Old:

    Retention pruning (§23.3) runs under a separate, restricted maintenance principal.

New:

    Retention pruning (§23.3) runs under a separate, restricted maintenance principal. This narrows STACKSPEC §5.7.

### 24. RA-D10 — A (authspec.md)

Old:

    These are the **only** unauthenticated, publicly cacheable endpoints (§22.7).

New:

    These are the **only** unauthenticated, publicly cacheable endpoints (R22.26).

### 25. RA-D10 — A (authspec.md)

Old:

    Only `/.well-known/*` is publicly cacheable (§22.7).

New:

    Only `/.well-known/*` is publicly cacheable (R22.26).

### 26. RA-D16 — A (authspec.md)

Old:

    populate the cache with TTL = min(60 s, remaining idle window).

New:

    populate the cache with the TTL R22.24 sets.

### 27. RA-D19 — A (authspec.md)

Old:

    Any other installed app can claim the scheme and intercept the authorization code (§20.6).

New:

    Any other installed app can claim the scheme and intercept the authorization code (§20.6). This narrows STACKSPEC §9.8.

### 28. RA-D25 — A (authspec.md)

Old:

    | Verify email → `active`; 7 days → purge |

New:

    | Verify email → `active`; purge per R7.42 |

### 29. RA-D25 — A (authspec.md)

Old:

    | Unverified registrations | 7 days | Data minimization |

New:

    | Unverified registrations | Per R7.42 | Data minimization |

### 30. RA-D33 — A (authspec.md)

Old:

    | Signing keys 90 d, pseudonym key 90 d, DEK rotation as configured |

New:

    | Signing keys (R5.30), pseudonym key (R5.22), DEK rotation as configured |

### 31. RA-D33 — A (authspec.md)

Old:

    | Service credential 30/7/1-day warnings |

New:

    | Service credential expiry warnings (R13.11) |

### 32. RA-D33 — A (authspec.md)

Old:

    | Alerts on activations unreviewed >7 days |

New:

    | Alerts on activations still pending review (R12.17) |

### 33. RA-D33 — A (authspec.md)

Old:

    | Flags credentials unused >90 days |

New:

    | Flags unused credentials (R13.10) |

### 34. RA-D34 — A (authspec.md)

Old:

    A documented policy with no job is not a control.

New:

    A documented policy with no job is not a control. This narrows STACKSPEC §7.4.

### 35. RA-D35 — A (authspec.md)

Old:

    Uncapped retries against a degraded dependency multiply load just when the system can least absorb it.

New:

    Uncapped retries against a degraded dependency multiply load just when the system can least absorb it. This narrows STACKSPEC §8.4.

### 36. RA-D37 — A (authspec.md)

Old:

    `nbf` (with ≤60 s clock skew)

New:

    `nbf` (with ≤60 s clock skew, `clock.max_skew` in §24.2)

### 37. RA-D37 — A (authspec.md)

Old:

    `exp`/`iat` within ≤60 s skew;

New:

    `exp`/`iat` within ≤60 s skew (`clock.max_skew`, §24.2);

### 38. RA-D37 — A (authspec.md)

Old:

    Clients **MUST** tolerate ≤60 s clock skew

New:

    Clients **MUST** tolerate ≤60 s clock skew (`clock.max_skew`, §24.2)

### 39. RA-D37 — A (authspec.md)

Old:

    | `fips_mode` | false | — | R5.5 |

New:

    | `clock.max_skew` | 60 s | 60 s | R5.29 |
    | `fips_mode` | false | — | R5.5 |

### 40. RA-T1 — A (authspec.md)

Old:

    | Principal type | Identity store | Credential types | Session type | Purpose |

New:

    | Principal type | Identity store | Credential types | Credential at rest | Purpose |

### 41. RA-T1 — A (authspec.md)

Old:

    | `service` | n/a | ≤15 minutes per token | Re-issued from client credentials (§13) |

New:

_(nothing)_

### 42. RA-T2 — A (authspec.md)

Old:

    opaque bearer tokens for mobile and native;

New:

    an opaque bearer session secret for mobile and native;

### 43. RA-T2 — A (authspec.md)

Old:

    ### 6.2 Session secret

New:

    ### 6.2 Session secret
    
    This document calls the bearer credential the session secret.

### 44. RA-T6 — A (authspec.md)

Old:

    ### 17.1 Placement

New:

    ### 17.1 Placement
    
    Auth endpoints are every route in §19.4.

### 45. RA-T8 — A (authspec.md)

Old:

    ### 14.1 Model

New:

    ### 14.1 Model
    
    Consent here means acceptance of a legal document version. Purpose consent (§14.5) and tracking consent (§25.4) are named as such.

### 46. RA-T9 — A (authspec.md)

Old:

    ### 15.4 Right to erasure — grace period then cryptographic erasure

New:

    ### 15.4 Right to erasure — grace period then cryptographic erasure
    
    Deletion is the request and the grace window. Erasure is phase 3.

### 47. RA-T10 — A (authspec.md)

Old:

    Staff alerts are immediate and go through a channel outside the application (R12.14). They fire for:

New:

    An operational alert goes to the on-call channel. A staff alert is the subset listed here.
    
    Staff alerts are immediate and go through a channel outside the application (R12.14). They fire for:

### 48. RA-T7 — A (authspec.md)

Old:

    | Tenant scoping on mutations |

New:

    | Account scoping on mutations |

### 49. RA-E2 — A (authspec.md)

Old:

    - Idle expiry is enforced.

New:

    - Idle expiry is enforced (R6.5).

### 50. RA-E2 — A (authspec.md)

Old:

    - A state-changing cookie request without a valid CSRF token is rejected.

New:

    - A state-changing cookie request without a valid CSRF token is rejected (R6.18).

### 51. RA-E2 — A (authspec.md)

Old:

    - Every `is_sensitive` permission enforces step-up freshness server-side.

New:

    - Every `is_sensitive` permission enforces step-up freshness server-side (R8.11, R8.14).

### 52. RA-E2 — A (authspec.md)

Old:

    - Recovery-code attempts are limited on their own counter.

New:

    - Recovery-code attempts are limited on their own counter (R8.10).

### 53. RA-E2 — A (authspec.md)

Old:

    - Outbound send caps engage.

New:

    - Outbound send caps engage (R17.12).

### 54. RA-E2 — A (authspec.md)

Old:

    - The export download credential is single-use and expires.

New:

    - The export download credential is single-use and expires (R15.6).

### 55. RA-E2 — A (authspec.md)

Old:

    - Chain verification detects a modified record, a deleted record and a resequenced record.

New:

    - Chain verification detects a modified record, a deleted record and a resequenced record (R16.7, R16.11).

### 56. RA-E2 — A (authspec.md)

Old:

    - Erasure destroys the DEK, and previously encrypted values are unrecoverable afterward.

New:

    - Erasure destroys the DEK, and previously encrypted values are unrecoverable afterward (R15.16).

### 57. RA-E3 — A (authspec.md)

Old:

    Limiting after the expensive work is done prevents nothing.

New:

    Limiting after the expensive work is done prevents nothing. Every route in §19.4 maps to one §17.3 row. The route-coverage test fails otherwise (STACKSPEC §4.6).

### 58. RA-E4 — A (authspec.md)

Old:

    - **R27.9** — No non-constant-time comparison is applied to a secret, digest or token.

New:

    - **R27.9** — No non-constant-time comparison is applied to a secret, digest or token (R5.3).

### 59. RA-E4 — A (authspec.md)

Old:

    or a session secret, password, token or raw IP address.
    - **R27.11**

New:

    or a session secret, password, token or raw IP address (R5.20, R6.3, R16.4).
    - **R27.11**

### 60. RA-E7 — A (authspec.md)

Old:

    **Performance:**
    - Every hot path

New:

    **Schema:**
    - Storage rejects a `password` or `totp` credential for an admin (R4.9, §4.6).
    - The migrations declare every §4 index and constraint.
    - No auto-increment identifier appears in any response or URL (R4.5).
    
    **Cryptography:**
    - A ciphertext moved to another row fails to decrypt (R5.15).
    - The development key provider refuses to start in a deployed environment (R5.7, R24.4).
    
    **Performance:**
    - Every hot path

### 61. RA-E13 — A (authspec.md)

Old:

    - An audit write failure on a PII read fails the request (R16.12).

New:

    - An audit write failure on a PII read fails the request (R16.12).
    - Every emitted audit action is in the R16.13 catalog.

### 62. RA-E16 — A (authspec.md)

Old:

    - No ceiling in §24.2 can be exceeded by configuration (R24.2).

New:

    - No ceiling in §24.2 can be exceeded by configuration (R24.2).
    - The data inventory (R25.1) and the outbound-flow register (R25.9) exist in the repository.

### 63. RA-S7 — A (authspec.md)

Old:

    | Ownership predicate indirection | It puts the account isolation boundary in one reviewable place. Future tenancy then becomes a change in one place, not an audit of every query. |
    ```

New:

    | Ownership predicate indirection | It puts the account isolation boundary in one reviewable place. Future tenancy then becomes a change in one place, not an audit of every query. |

### 64. RA-E6 — A (authspec.md)

Old:

    - **R27.11** — **Retired identifier registry.** A requirement identifier that is withdrawn is recorded here and **MUST NOT** be cited or redefined anywhere in this document. Numbering is append-only: a retired number is never reused for new meaning, because a stale citation that resolves to the *wrong* requirement is worse than one that fails to resolve. Retired to date: *none*. `tools/authspec_check.py --only retired` reads this list, so an entry added here is enforced from the next run; an empty registry is the correct state for a document that has retired nothing, not a missing one.

New:

    - **R27.11** — **Retired identifier registry.** A requirement identifier that is withdrawn is recorded here and **MUST NOT** be cited or redefined anywhere in this document. Numbering is append-only: a retired number is never reused for new meaning, because a stale citation that resolves to the *wrong* requirement is worse than one that fails to resolve. Retired to date: *none*. `tools/authspec_check.py --only retired` reads this list, so an entry added here is enforced from the next run; an empty registry is the correct state for a document that has retired nothing, not a missing one.
    - **R27 …

### 65. RA-S15 — CHK (tools/authspec_check.py)

Old:

        "user_id",           # R4.18 cites it as the anti-pattern to avoid

New:

        "user_id",           # R4.15 cites it as the anti-pattern to avoid

### 66. RA-S15 — CHK (tools/authspec_check.py)

Old:

        "tenant_id",         # tenancy is unbuilt by D9

New:

        "tenant_id",         # tenancy is out of scope (§1.2)

### 67. RA-S15 — CHK (tools/authspec_check.py)

Old:

        "gating_bypass",     # R10.12 route annotation

New:

_(nothing)_

### 68. RA-S15 — CHK (tools/authspec_check.py)

Old:

        "biometric_passed",  # R20.17a — a request field that MUST be ignored

New:

        "biometric_passed",  # R20.17 — a request field that MUST be ignored

### 69. RA-S16 — CHK (tools/authspec_check.py)

Old:

    """#8 — every §19.4 route resolves to a bucket. advisory"""

New:

    """#8 — every §19.4 route resolves to a bucket. exact"""

### 70. RA-S16 — CHK (tools/authspec_check.py)

Old:

    """#9 — R22.7's inventory and §4's declarations agree. advisory"""

New:

    """#9 — R22.7's inventory and §4's declarations agree. exact"""

### 71. RA-N4 — MAP (tools/route-ratelimit-map.json)

Old:

    "Route -> §17.3 rate-limit bucket, required by R17.7g. This mapping cannot",

New:

    "Route -> §17.3 rate-limit bucket, required by R17.1. This mapping cannot",

### 72. RA-N4 — MAP (tools/route-ratelimit-map.json)

Old:

    "is what makes R17.7g's CI assertion possible.",

New:

    "is what makes R17.1's CI assertion possible.",

### 73. RA-N4 — MAP (tools/route-ratelimit-map.json)

Old:

    "inherits the registration bucket (5/hour/source) per R17.7g. A list means",

New:

    "inherits the registration bucket (5/hour/source). A list means",

### 74. RA-N1/RA-E1 tests — tools/test_authspec_check.py

Old:

         AC.check_config_keys, "does not resolve"),
    ]

New:

         AC.check_config_keys, "does not resolve"),
        # RA-N1: the ceiling column is compared too, not only the default.
        ("config: a clause that drifts from the §24.2 ceiling",
         mutate("10 s for background jobs", "30 s for background jobs"),
         AC.check_config_keys, "ceiling of 10 s"),
        # 300 s matches "5 minutes" in the clean run; another value must not.
        ("config: a ceiling the clause does not state in any unit",
         mutate("| `assertion.lifetime` | 120 s | 300 s |",
                "| `assertion.lifetime` | 120 s | 420 s |"),
         AC.check_config_keys, "ceiling of 420 s"),
    
        # …

### 75. RA-S10 — SK (auth-setup/SKILL.md)

Old:

    specification at the plugin's `references/authspec.md`. Version
    3.1.0. It governs

New:

    specification at the plugin's `references/authspec.md`. Its version is the
    one on the spec's `**Version:**` line. It governs

### 76. RA-S10 — SK (auth-setup/SKILL.md)

Old:

       Generating 3.1.0 code into a repo that declares 1.0.0 conformance makes the
       profile wrong without any warning.

New:

       Generating code for a newer version into a repo that declares an older
       conformance makes the profile wrong without any warning.

### 77. RA-S11 — SK (auth-setup/SKILL.md)

Old:

    It has about 3,800 lines. This file does

New:

    It is long. This file does

### 78. RA-C16/RA-S12 — SK (auth-setup/SKILL.md)

Old:

    `AUTHSPEC` has no generation order of its own, unlike `STACKSPEC §26`. Use this
    one. Each step is a dependency of the next.

New:

    Follow `AUTHSPEC §0.2`. The steps below split its steps 3 to 5 into build
    steps. Each step is a dependency of the next.

### 79. RA-S12 — SK (auth-setup/SKILL.md)

Old:

    (`STACKSPEC §23`)

New:

    (`STACKSPEC §16`)

### 80. RA-S13 — SK (auth-setup/SKILL.md)

Old:

    `§0.2` defines only

New:

    `§0.1` defines only

### 81. RA-S14 — SK (auth-setup/SKILL.md)

Old:

    approver (`§27` item 13).

New:

    approver (`§0.1`, `§26.4`).

### 82. RA-C17 — SA (security-audit/SKILL.md)

Old:

    or verifies that native PostgreSQL Row-Level Security (RLS) is enabled on the schema.

New:

    or verifies that native PostgreSQL Row-Level Security (RLS) is enabled on the schema. Where the project follows AUTHSPEC, check AUTHSPEC R11.8 and R11.10 instead.

### 83. RA-C18 — SA (security-audit/SKILL.md)

Old:

    `VACUUM` alone does not erase data and is not accepted.

New:

    `VACUUM` alone does not erase data and is not accepted. Where the project follows AUTHSPEC, only key destruction (AUTHSPEC R15.16) passes.

### 84. RA-C19 — CA (compliance-audit/SKILL.md)

Old:

    - **Absolute & Idle Session Timeouts:** Audit session wrappers

New:

    - **Absolute & Idle Session Timeouts (every project, whether or not it declares FedRAMP):** Audit session wrappers

### Code changes in CHK (not text swaps)

- **RA-N1 / RA-E17** — `check_config_keys` reads the Ceiling column and compares it with the clause, like the default. Equal durations in another unit match (300 s matches "5 minutes"). The INFO line now reports `25 default(s) and 21 ceiling(s) compared`.
- **RA-E1** — new `uncited_ids()` and `check_uncited_ratchet()`, run inside check 10 (`gate-citations`). An ID counts as gated when §27.2 or §27.3 cites it (ranges `Rn.a–Rn.b` included), or §27.4 cites it or a section that holds it. The check fails when the count exceeds `UNCITED_CEILING` (206) and says to lower the number when it falls.
- Tests added in `tools/test_authspec_check.py`: ceiling drift in R22.18 (10 s to 30 s) fires; a ceiling in no unit (420 s) fires; a new uncited requirement fires the ratchet; a ratchet set one below today's count fires.

Notes on scope inside rows:
- The RA-E7 entry also holds RA-E8 (the Cryptography group with R5.15 and R5.7 tests).
- RA-D6 and RA-D19: only the "This narrows STACKSPEC" sentence is applied. Retiring R16.2, R20.12 and R20.14 is RA-M5 and RA-M16, not applied.
- RA-D33: job rows now cite R5.30, R5.22, R13.11, R12.17 and R13.10 instead of repeating numbers.
- RA-T2 used "session secret" in §1.1 and added the defining sentence to §6.2.
- RA-N4: the MAP comment cites R17.1. The meaning of the `default` bucket stays as is, because that is RA-S17 (owner decision).

## Not applied

| Rows | Reason | Note |
|---|---|---|
| RA-C2, RA-C6, RA-C8, RA-C11, RA-C12, RA-C14, RA-S17, RA-T3, RA-E5 | decision | Marked `yes` (owner decision); brief says these ship later. |
| RA-M1 to RA-M27 | later | Minimal rule set section, excluded by the brief. |
| RA-D1, RA-D3, RA-D4, RA-D5, RA-D7, RA-D8, RA-D9, RA-D11, RA-D12, RA-D13, RA-D14, RA-D15, RA-D17, RA-D18, RA-D20, RA-D21, RA-D23, RA-D26, RA-D27, RA-D28, RA-D29, RA-D30, RA-D31 | later | The change is an ID retirement or merge defined by an RA-M row. RA-D1's §12.2 part is covered by RA-D2. |
| RA-D6, RA-D19 (retirement part) | later | Retirements belong to RA-M5 and RA-M16. The narrows sentence is applied. |
| RA-D22, RA-D24, RA-D32, RA-C13, RA-E9, RA-E10, RA-E11, RA-E12, RA-E14, RA-E15 | later | Churn is `medium`, not `low`. |
| RA-D36, RA-S8, RA-S9 | later | The fix moves text to a non-binding annex or a decision record. Neither exists yet, and creating one is not a low-churn text fix. |
| RA-E18 | later | Moot once RA-D32 lands. Comparing index columns now would fail on RA-C13, which is medium churn. |
| RA-N3, RA-T4, RA-T5 | no change | The review proposes no change. |
| RA-E13 (second sentence) | later | "Others become guidance" names no text. The catalog test is applied. |

No applied row needed a file outside the owned paths, so no row is `not mine`. STACKSPEC was not edited.

## Tests run

| Command | Result |
|---|---|
| `python3 tools/authspec_check.py "$AUTHSPEC" --route-map tools/route-ratelimit-map.json --only <check>` for the 9 checks in spec-lint.yml | pass: 9 of 9, 0 errors, 0 warnings. INFO: 25 defaults and 21 ceilings compared; 206 ungated IDs (ratchet 206) |
| `python3 tools/test_authspec_check.py` (as spec-lint.yml runs it; the file is a script, not unittest), via `run_suite.py authspec-check` | pass: 29/29 cases (25 before, 4 new) |
| `python3 claude/plugins/docs/skills/spec-check/assets/spec_check.py` | pass: 0 errors, 0 warnings (AUTHSPEC 439 definitions) |
| `run_suite.py setup-pattern` | pass: 5 skills, 0 problems |
| `run_suite.py project-setup-fixes` | pass: 0 problems |
| `python3 claude/plugins/docs/scripts/docs_check.py` | pass: 0 errors, 0 warnings (T2 date check skipped: shallow clone) |
| `change_notes.py check --config tools/change-notes.json` | pass |

`ci_areas.py --branch-advice` said `light`, so no branch CI was needed. No workflow was started. No mutation runs, no Docker.
The session guard blocked a full local run of `spec-check` (unmeasured heavy suite). spec_check.py was not changed, so that suite was left to CI.
`authspec-check` was measured once with `run_suite.py --measure`, as the guard suggests.

READY
