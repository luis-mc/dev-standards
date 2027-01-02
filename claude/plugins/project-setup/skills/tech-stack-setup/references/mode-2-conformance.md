# tech-stack-setup: Mode 2, check conformance

Part of the `tech-stack-setup` skill. Read it when the target already holds a product, and in Phase 8.

# Mode 2 — Check conformance

`STACKSPEC §19` is the checklist. Until a script implements it, this mode is that
check, performed by reading.

1. **Find the declared standard.** Read `docs/architecture/stack-profile.md`, or the old `docs/specs/stack-profile.md` when the repo has not moved it (say so in the audit: moving it is a finding). Note the
   `STACKSPEC` version it claims. If it is behind the version in `references/`,
   say so first. Every finding is relative to the version the product claims.
   The difference between versions is itself a finding.

   A profile claiming **5.x** (5.2.0 and earlier) predates `STACKSPEC` 6.0.0's
   four new `MUST`s, listed in the spec's `§0.1` 6.0.0 entry: the `§11.2` E2E
   gate, the `§13.1` default-branch skip, the `§13.5` branch gate and pre-push
   hook, and the `§13.6` integration flow. Report the product as conforming to
   its claimed version and list each of the four as an upgrade item. Upgrading is
   the repair pass in step 7 plus a profile edit: change the claimed version to
   6.0.0 only after the re-check passes, never before.

   A profile claiming **7.x** predates `STACKSPEC` 8.0.0's one new `MUST`,
   `§13.7`: a product that ships a packaged program has CI start the packaged
   form and exercise every worker it starts (`smoke.json` plus a `package.yml`
   job). List it as an upgrade item only for such a product. A product that
   ships none conforms to 8.0.0 as it stands. Offer the 8.0.0 improvements as
   suggestions: `inert_paths` and `lockfile_scope` in `gate.json`, the light join
   check, the train freeze in pre-push, runner-health warnings, path-filtered
   build-artifact workflows and the delivery log in release notes.

   A profile claiming **7.0.x** conforms to 7.1.0 as it stands (7.1.0 adds no
   `MUST`). Offer the 7.1.0 improvements as suggestions, not findings: the
   current delivery scripts (the gate fetches its base, pre-push compares with
   the fork point, pinned scanner checksums, the default-branch skip for
   ignored paths), runner labels as a setting, an `e2e_map`, change notes, and
   one-at-a-time ready-PR CI on shared runners.

   A profile claiming **6.x** predates `STACKSPEC` 7.0.0's new `MUST`s, listed
   in the spec's `§0.1` 7.0.0 entry: `§13.1` keeps only the newest build
   artifact of each name, the `§13.5` gate installs from the lockfile in frozen
   mode first, stops at the first failure and has a time limit, and `§13.6`
   removes a merged train automatically. Report each as an upgrade item, the
   same way; the repair is copying the current delivery scripts, the two new
   workflows and the setting above.

   A profile claiming **4.x or earlier** predates the technology-neutral split.
   Report that its technology clauses no longer exist as requirements, and that
   its recorded vendor deviations are now `CHOICE`s needing recording, not
   approval. That conversion is the main finding for such a product.

   Check the profile's `AUTHSPEC` version too, but do not audit auth here.
   Report only whether the product claims one.

2. **If there is no profile, that is finding number one.** `§16` and `§18` make
   it mandatory. Without it there is no declared engine, no RPO/RTO, no pinning
   decision, no capability-gap record and no deviation record. So most clauses
   cannot be evaluated. Report it and continue with what is checkable.

3. **Work `§19`'s checklist**, section by section: Repository and layering ·
   Contract · Data · Jobs and integrations · Caching · Clients · Observability ·
   Testing and CI · Configuration and compliance. For each item resolve one of:
   **conforms**, **violates**, **absent**, **not applicable** (with the reason).
   Cite file and line for every violation. A finding without a location is not
   actionable.

   **When the repo has Rust components,** read each against the same list with
   this wording. Pinned tool (`§2.2`): `rust-toolchain.toml` names an exact
   version, never `stable`. Frozen install (`§2.2`): `Cargo.lock` is committed
   and every cargo command uses `--locked`. Lint and format (`§13.1`):
   `cargo clippy --locked --workspace --all-targets -- -D warnings` and
   `cargo fmt --all --check`. Test (`§13.1`): `cargo test --locked --workspace`.
   Supply chain (`§12`): `cargo deny check`. Boundaries (`§3.2`, `§3.3`): crate
   boundaries plus `deny.toml` bans. Polyglot (`§2.3`): the crates build with
   plain `cargo`, and the root task runner is a thin shim. Contract: a wire
   protocol between Rust and another language has one source file per side and a
   test in the other language that reads it. Also report a component with no
   recorded reason, a napi addon with no build matrix, a cross target with no
   licence note, and a second `Cargo.lock`. Cite file and line as for any finding.

4. **Check the structural gates specifically.** These fail silently when absent:
   - layer-boundary check (`§3.2`) and the adapter rule (`§3.3`) — every vendor
     SDK confined to one module
   - route-coverage test exists and runs (`§11.1`) — authorization *and*
     rate-limit declarations. Whether the *auth* routes declare authorization is
     `auth-setup`'s finding, not this skill's
   - contract drift: all generated clients regenerated and committed (`§4.1`)
   - a test suite finding zero tests fails rather than passes (`§11.3`)
   - secret scan covers the added commits of each run, full history nightly and on a config change, and a range scan fails closed to full history (`§12`)
   - CI cost (`SHOULD`, `§13.1`'s CI-cost clause) — drift findings at `SHOULD`
     severity, so each needs a recorded reason or it is a violation (step 5):
     a separate secret-scan job where a step in another job would do; the
     gitleaks step without `pull-requests: read` (it 403s on a PR before
     scanning); `cancel-in-progress: true` that also applies to the default
     branch; no draft-PR skip; no task-runner result cache
   - field classification, retention declaration, export inclusion (`§5.7`)
   - data-collection inventory vs. generated artifacts (`§9.7`)
   - **E2E gate (`§11.2`)** — the web E2E job runs on ready pull requests and is
     not advisory (no `continue-on-error`, and it is a required check); a
     committed quarantine file exists (`e2e/quarantine.json` on the TS track),
     each entry with an owner, a date and a reason; quarantined specs run in a
     separate non-blocking step; nothing retries a spec until green
   - **Default-branch skip (`§13.1`)** — a `decide` job runs first on a push to
     the default branch, every other job needs it and runs unless it says skip,
     `ci_skip_check.py` is present, and a skipped or failed `decide` still runs
     the suite. Default-branch runs are never cancelled
   - **Branch gate (`§13.5`)** — `scripts/delivery/` holds the gate scripts;
     `gate.json` parses and its steps cover typecheck, lint, unit, guards (scope
     `always`), secret scan and E2E (scope `ui-changed`), with `widen_on` naming
     the lockfile, the task-runner config and the CI workflows; a guard-test
     suite exists and is selected by the track's convention; `.githooks/pre-push`
     exists in the hooks directory `core.hooksPath` points at (`.githooks` unless
     the project already used another), and any earlier pre-push hook it
     replaced is kept as `pre-push.local` beside it; `agent_setup.sh` installs
     the scanner at the version in `tools.json`, and CI installs that same
     version; `.delivery/` is git-ignored except `config.json`, which is committed; `.gitattributes` forces LF on `*.sh`,
     `.githooks/*` and `scripts/delivery/*.py`, so the hooks run on every OS
     (a CRLF shebang line fails on Linux and macOS). The guard starter is
     registered: the Rust `crates/guards` is in the workspace `members`, the
     .NET `tests/Guards` project is in the solution. `gate.json`'s `setup`
     installs in frozen or locked mode, and its `timeout_minutes`, when set, is
     a positive integer. A branch result that is not tied to the current head
     and base is not a result
   - **Build artifacts (`§13.1`)** — `artifact-prune.yml` is present and its
     `workflows:` list names every workflow that uploads an artifact; every
     `upload-artifact` name is stable for its kind (no version, run number or
     commit in it)
   - **Train cleanup (`§13.6`)** — `train-cleanup.yml` and
     `scripts/delivery/cleanup.py` are present; the repository setting
     `delete_branch_on_merge` is on (`gh api repos/{owner}/{repo} --jq
     .delete_branch_on_merge`)
   - **Integration flow (`§13.6`)** — advisory, because it is process: read the
     repo's rules and agent instructions for task-ID branches, draft pull
     requests into an integration branch, the merge script, one ready pull
     request, and CI watched by commit with no queued merge (`gh pr merge --auto`, DL-05). Report documented or
     not documented; do not infer a violation from the absence of a file

5. **Classify divergence correctly.** This is where Mode 2 most often produces
   false positives, and 5.x changed the rules:

   | Kind | Test | Verdict |
   |---|---|---|
   | `MUST` violated | No waiver in the profile | **violation** |
   | `MUST` waived | Reason + named approver recorded | conforming |
   | `SHOULD` not followed | Reason + named approver recorded | conforming |
   | `SHOULD` not followed | Not recorded | **violation** |
   | `CHOICE` | Recorded in profile item 2 | **conforming — always** |
   | `CHOICE` | Not recorded | **unrecorded**, not a violation |
   | Capability gap | Compensating control in item 14 | conforming |
   | Capability gap | No control recorded | **violation** |

   **A vendor is never a violation.** Postgres vs. MySQL, Sentry vs. Bugsnag,
   Neon vs. RDS, Drizzle vs. Prisma, Vercel vs. Fly — all `CHOICE`s. The only
   question is whether the profile records them. Do not import 4.x's graded
   `SHOULD`s for Neon, Upstash or Vercel Blob; they no longer exist.

   **The tools are also never a violation.** `§13.1` requires twelve gates to run
   and fail the build. It names no tool. A repo on Biome instead of ESLint, or
   `go test` instead of Vitest, conforms perfectly.

6. **Report severity-ranked findings, grouped by section. Edit nothing while
   surveying.** A check that repairs as it goes cannot show you what the repo
   looked like.

7. **Then offer to fix the mechanical findings — opt-in, never automatic.** Some
   violations are decisions (a missing RPO, a layering breach needing code
   moved). Others are absent files this plugin carries. Offer the second kind,
   listed explicitly, as one confirmation:

   - `.gitleaks.toml`, pre-commit hook missing → `§12` secret scanning
   - CI workflow missing or short of `§13.1`'s twelve gates, or drifting from
     its CI-cost clause (the `SHOULD` findings from step 4)
   - boundary-check config missing → `§3.2` has no enforcement, so the layer
     rules decay by default
   - lint, format, test and task-runner configs missing
   - `scripts/delivery/`, `gate.json`, `tools.json` or `.githooks/pre-push`
     missing → `§13.5`; the `.delivery/*` or `!.delivery/config.json` line missing from `.gitignore`;
     `.gitattributes` missing or not forcing LF on the hooks and scripts
   - `ci.yml` without the `decide` job or its job conditions → `§13.1`; E2E
     advisory or `e2e/quarantine.json` missing → `§11.2`
   - `artifact-prune.yml` missing, or an upload with a per-run name → `§13.1`;
     `train-cleanup.yml` or `cleanup.py` missing → `§13.6`

   Copy the hooks and guards from `assets/tooling/`, and the delivery assets with
   `delivery_ci_install.py update` (paths per `CONTRACT.md` in `luismc-delivery`), keep the repo's own
   `default_branch` in `gate.json`, and leave the `§13.6` documentation to the
   user: offer to draft the text for the repo's rules file, as a diff.

   Rules for the repair pass:

   - **Diff before replacing.** If the file exists but differs, show the diff and
     ask. An existing CI workflow may carry project-specific jobs that a blind
     overwrite destroys. Generation and repair MUST NOT touch those jobs, only
     the gates and CI-cost settings the template owns. An existing
     `.gitleaks.toml` may carry allowlist entries added for real false positives.
   - **Never touch a conforming file**, even if it differs from the template. The
     template is one way to satisfy a clause, not the only one.
   - **Re-run the check afterwards.** A repair that was not re-verified is a
     claim, not a fix.
   - If the user declines, leave everything untouched and say which findings
     remain open.
