---
description: Build or audit authentication per AUTHSPEC in a repo set up by tech-stack-setup. Use to add authentication, login, signup, sessions, passkeys, MFA or admin access, for an auth audit, or on /luismc-project-setup:auth-setup. Refuses a repo that tech-stack-setup has not set up.
model: opus
effort: medium
---

# Auth setup — build and check

Builds authentication and authorization to **`AUTHSPEC`**, the binding
specification at the plugin's `references/authspec.md`. Its version is the
one on the spec's `**Version:**` line. It governs authentication flows, authorization, sessions, MFA and
step-up, account recovery, consent, data-subject rights, abuse prevention,
notifications, audit, and retention.

**Read the spec before acting on it.** It is long. This file does
not summarize it. Read the sections a step needs. Never generate against a
clause you have not read. Some `AUTHSPEC` requirements depend on their
rationale. `R15.12` forbids soft-delete as an erasure mechanism. `R16.4` forbids
personal data in audit metadata *because* audit records must survive erasure.
Code written from a paraphrase gets these wrong.

## Step 0 — Preflight. Do this before anything else

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/preflight.py" --require stack --for-skill auth-setup
```

**If it exits non-zero, stop and report its message verbatim. Write nothing.**

It checks for `docs/architecture/stack-profile.md` (or the old `docs/specs/stack-profile.md`), the track's root file (`pnpm-workspace.yaml`, `go.work` or `go.mod`, `Cargo.toml`, or a `.sln`), and a
`packages/` or `apps/` directory. `tech-stack-setup` produces these. The Stack
Profile is required: `AUTHSPEC §2.1` resolves the technology stack by reading
it. Without it, this skill does not know the database, the runtime, the package
layout, or the language version.

This guard prevents a quiet, expensive failure. On an empty repository, an agent
invents a plausible structure, such as a `src/auth/` here and an Express app
there. The user accepts it because it looks reasonable. The repository then has
two competing layouts. Undoing that costs far more than running the skills in
order.

**Do not offer to set the stack up yourself.** Tell the user to run
`tech-stack-setup`, and stop. That skill interviews for a dozen decisions. This
skill must not default them.

## Setup pattern — how this skill talks to you

This setup follows section 13 of `docs/guides/shared-self-hosted-runners.md`.

1. **Plan first.** After the interview (Mode 1, step 2) and before anything is written, show one plan: the migrations, packages and endpoints it will write (with paths), the installs it will run, what it changes outside the repository (nothing), what needs the owner (a yes, the interview answers, a secret or key) and about how long it takes. Ask for one yes.
2. **Do the heavy lifting.** After the yes, build in the order of step 3 and run the installs, the migrations and the `§27.2` test gate yourself. Leave to the owner only what you cannot do (a key or secret for production, a provider setting in a web page). Give each an exact step and check it afterwards.
3. **One line per step.** While it runs, print one line per step: what you are doing, then done, or failed with the reason and the fix.
4. **Finish with three parts.** **Done** (what was built, with paths, and the test gate result). **Left for you** (numbered, exact steps, the Stack Profile waivers that need a named approver). **What you can do now**: `/luismc-project-setup:auth-setup` in Mode 2 audits the implementation; the auth endpoints in `apps/api` accept sign-up and sign-in (example: call the sign-in route with the documented body); `pnpm test` runs the auth suites. Each with a one-line example.
5. **Safe to run again.** A second run says which steps are already built and builds only what is missing. It never overwrites code you changed.

## Mode 1 — Build the auth stack

Follow `AUTHSPEC §0.2`. The steps below split its steps 3 to 5 into build
steps. Each step is a dependency of the next.

1. **Resolve the stack.** Read `docs/architecture/stack-profile.md` (else the old `docs/specs/stack-profile.md`) fully
   (`AUTHSPEC §2.1`). Note the database, runtime, package manager, and the
   `AUTHSPEC` version it claims. If it claims a version older than
   `references/`, say so before generating. The difference is a finding.
   Generating code for a newer version into a repo that declares an older
   conformance makes the profile wrong without any warning.

2. **Interview for the decisions the spec does not default.** Do not guess any
   of these. `AUTHSPEC` states them as choices, not as defaults:
   - which authentication methods the user plane offers (`§7.2` — password,
     passkey, magic link / email OTP, social OIDC, enterprise SAML)
   - whether an admin plane exists at all. If it does, `§4.5` and `§9.4` are
     mandatory and non-negotiable: **passkey-only, no password attribute of any
     kind, ≥2 authenticators before enrollment completes**
   - the grace period for erasure (`§15.4`, default 30 days, configurable 0–30)
   - retention windows where `§23.2` allows a range
   - whether service accounts are needed now (`§13`)

3. **Build in this order.** Follow "How to generate" below at every step.

   | Step | What | Spec |
   |---|---|---|
   | 1 | The `§4` entity tables as migrations in `packages/db` — every entity, with the `[ENC]` / `[BIDX]` / `[HASH]` classifications | `§4`, `§5` |
   | 2 | `packages/auth`: crypto (`§5`), sessions (`§6`), flows (`§7`), MFA and step-up (`§8`), recovery (`§9`) | `§5`–`§9` |
   | 3 | Authorization: the permission catalog declared **in code** (`R4.13`), the ownership predicate (`R4.16`) | `§11` |
   | 4 | The auth endpoints in `apps/api` per `§19.4`, each with its rate-limit bucket (`§17.3`) and explicit authorization declaration | `§19`, `§17` |
   | 5 | Admin plane, if step 2 said yes | `§12` |
   | 6 | Consent and legal-document versioning | `§14` |
   | 7 | Data-subject rights: export, rectification, erasure — including `§15.4.1`'s per-entity disposition | `§15` |
   | 8 | Audit trail, hash-chained and append-only | `§16` |
   | 9 | Notifications, the `§18.2` `security_event.kind` table | `§18` |
   | 10 | Retention jobs into the existing `packages/jobs` (`§23.3`) | `§23` |
   | 11 | The `§27.2` test gate — every suite it names | `§27` |

4. **Do not weaken a `MUST` to make a step easier.** If a requirement cannot be
   met with the stack the profile declares, stop and say so. `§0.1` defines only
   `MUST` / `MUST NOT`, `SHOULD`, and `MAY`. A `MUST` you cannot satisfy is a
   matter to raise with the user, not a judgement call to make silently.

5. **Wire into what `tech-stack-setup` already built.** Do not create parallel
   structures:
   - notifications go through the existing `packages/mail` adapter
   - retention pruners join the existing `packages/jobs`
   - the route-authorization coverage test harness already exists in
     `apps/api`; your new routes must satisfy it, and it should fail as soon as
     a route ships without a declaration

6. **Update the Stack Profile.** Record the `AUTHSPEC` version now implemented,
   plus every `SHOULD` not followed and every `MUST` waived, each with a named
   approver (`§0.1`, `§26.4`). A profile that still claims no auth after this
   skill has run is out of date.

7. **Run Mode 2 against what you built** and report the result, using the three parts of the setup pattern: Done, Left for you, What you can do now. Then say what
   remains: default UX pages for the user and admin apps are **not** part of
   this skill.

### How to generate

These rules govern how this skill writes the code. They were `AUTHSPEC`
R2.1 to R2.5 (D371); the spec keeps those IDs as removed rows.

- **Follow the project's conventions.** Match its naming, file layout, module
  boundaries, error handling, logging and dependency injection. When `AUTHSPEC`
  and the project's conventions conflict on style, the project wins. When they
  conflict on a `MUST` of behaviour or security, `AUTHSPEC` wins, and you record
  the conflict in the configuration reference. (was R2.1)
- **Prefer the project's libraries.** Add a new dependency only for a
  capability that cannot be responsibly hand-rolled: password hashing (KDF),
  WebAuthn attestation and assertion verification, SAML XML signature
  verification, JWT/JWS signing and verification, and constant-time comparison.
  Hand-rolling any of these is a defect. (was R2.2)
- **Use precise native types.** Map every abstract type in `§4` to the
  engine's most precise native equivalent (`§4.3`). Do not fall back to a
  generic string type when a precise type exists. (was R2.3)
- **Be idempotent and deterministic.** Re-running the generation on an
  unchanged project produces no diff. Sort generated declarations, routes,
  migrations and catalog entries in a stable, explicit order. Never depend on
  hash-map iteration order. (was R2.4)
- **Generate one self-contained module.** Give the framework an explicit public
  interface. Application code depends only on that interface. Internals (schema,
  session records, credential material, KDF invocation) are not reachable from
  application code. (was R2.5)

## Mode 2 — Check an existing implementation

1. **Preflight with `--require stack --require auth`**, using the step 0 script path. If auth does not exist,
   there is nothing to audit. Say it is absent and stop.

2. **Work `§27.4`'s coverage map**, clause by clause. It is the spec's own
   index of what must be demonstrable. Mark each clause **conforms**,
   **violates**, **absent**, or **not applicable** with the reason. Cite file and
   line for every violation.

3. **Check the controls that fail silently when absent.** When these are
   missing, nothing visibly breaks. The gap shows up only in an incident:
   - every `§4` entity has a `§15.4.1` erasure disposition — an entity nobody
     answered for is personal data that survives an erasure request
   - `§23.2` retention windows have a `§23.3` job actually pruning them
   - every `§19.4` route maps to a `§17.3` rate-limit bucket
   - audit records carry no personal data (`R16.4`) — the reason erasure and the
     6-year retention obligation do not conflict
   - lockout invalidates live sessions, not just the login path (`R4.8`)
   - `pending_verification` and `locked` fail session validation at stage 7 of
     `§3.4` (`R4.8`, `R4.8a`)

4. **Report severity-ranked findings grouped by spec section, and do not edit
   while surveying.** A check that repairs as it goes cannot show you what the
   repo looked like.

5. **Then offer to fix, opt-in and never automatic.** Most auth findings are
   not mechanical. A missing erasure disposition is a compliance decision, not
   a template. Offer only what is mechanical, list it explicitly, and re-run the
   check afterwards. A repair that was not re-verified is a claim.

## What this skill does not do

- **The tech stack.** That is `tech-stack-setup`, and it runs first.
- **UX.** Login screens, account settings, admin consoles, and the flows that
  wire them to these endpoints are out of scope on purpose. A future
  `auth-ux-setup` skill covers them. It will preflight with
  `--require stack --require auth`, that is, on what this skill produces.
- **Editing `AUTHSPEC`.** The spec is maintained in the `dev-standards`
  repository, which gates every edit. A product never carries a copy of it
  (`STACKSPEC §16`). It carries a Stack Profile that names the version it
  conforms to.
