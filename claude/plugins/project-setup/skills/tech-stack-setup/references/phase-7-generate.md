# tech-stack-setup: Phase 7 in detail

Part of the `tech-stack-setup` skill. Read it at the start of Phase 7, before step 1.

### Step 1 in detail — what is copied where

Paths and owners are fixed by `CONTRACT.md` in `luismc-delivery` (`templates/shared/scripts/delivery/CONTRACT.md`).
This skill carries no CI logic. It picks technologies and copies the linters, guards and the `pre-commit` hook below. At the end of step 1 it calls the delivery installer, which writes the delivery scripts, the workflow files, the per-track `gate.json` and `smoke.json`, the `.gitleaks.toml` the CI secret scan reads (written only when the project has none; this skill carries no copy, DL186), the `pre-push` and `commit-msg` hooks, `.delivery/config.json` and the `session_guard` entry in `.claude/settings.json` (DL172):

`python3 <luismc-delivery>/scripts/delivery_ci_install.py install --track <track> --root .`

Copy the tooling with the script, not by hand: `python3 <plugin>/scripts/scaffold.py apply --track <track> --root .`. It writes `assets/tooling/shared/` and `assets/tooling/<track>/` to the same paths, makes `.githooks/pre-commit` executable and records the SHA-256 of each file in `.dev-standards/scaffold.json`. Later, `scaffold.py update` replaces a file only when it still matches what was written, lists the files the owner edited (`keep`) and never replaces the files an owner edits after the first copy (`seed`: lockfile, workspace manifest, quarantine list, lint configs). `scaffold.py status` lists them without writing. The table below names what is copied and which clause it serves.

Do it in the first commit, so the first branch is already gated:

| Into the repository | From `assets/tooling/` | Clause |
|---|---|---|
| `scripts/delivery/*`, `.github/workflows/*`, `scripts/delivery/gate.json`, `smoke.json`, `.gitleaks.toml` | the delivery installer (`luismc-delivery`, `templates/`). Afterwards set `default_branch` in `gate.json` to the repo's own and `ui_paths` to the apps that exist. `CONTRACT.md` is not copied. | `§13.5`, `§13.6`, `§13.1`, `§11.2` |
| `e2e/quarantine.json` (TypeScript track only) | `ts/e2e/quarantine.json` | `§11.2` |
| `.githooks/pre-push` | the delivery installer (`templates/shared/.githooks/pre-push`), beside `pre-commit`; an existing different hook becomes `pre-push.local` | `§13.5` |
| `.githooks/commit-msg` | the delivery installer (`templates/shared/.githooks/commit-msg`); does nothing unless `.delivery/config.json` sets `no_attribution: true` (DL-74). `pre-commit` also refuses staged conflict markers (DL-24) | DELIVERYSPEC |
| `.gitattributes` | `shared/.gitattributes` — LF for shell scripts, hooks and the delivery scripts, so a CRLF checkout cannot break them | `§13.5` |
| the guard-test starter, TypeScript | `ts/guards/*.guard.test.ts` and `ts/vitest.config.ts` (its `guard` project) | `§13.5` item 1 |
| the guard-test starter, Go | `go/guards/` (`TestGuard*`) | `§13.5` item 1 |
| the guard-test starter, Rust | `rust/crates/guards/` — a member crate (`guard_*` tests); add `crates/guards` to the workspace `members` in the root `Cargo.toml` | `§13.5` item 1 |
| the guard-test starter, .NET | `dotnet/tests/Guards/` (`Category=Guard`); add `Guards.csproj` to the solution and match its `TargetFramework` to `global.json` | `§13.5` item 1 |
| the `.gitignore` lines `.delivery/*` and `!.delivery/config.json` | no asset: append it to the generated `.gitignore` | `§13.5` |

Turn on the repository setting that deletes a merged pull request's head
branch, so the platform does its part of the `§13.6` cleanup:
`gh api -X PATCH repos/{owner}/{repo} -F delete_branch_on_merge=true`. It is a
repository setting the user owns: ask before changing it on an existing
repository.

If the product adds a workflow that uploads a build artifact (an installer such
as an MSI, a bundle, a report), give each kind a stable name, with no version,
run number or commit in it. Add the workflow to `artifact-prune.yml`'s
`workflows:` list (`§13.1`).

**CI option, per OS (DL15).** Ask the owner where CI runs, once for each OS the product tests on (linux, windows, macos). There is no default and no assumed answer. The choices are (a) GitHub self-hosted runners, (b) GitHub-hosted runners, (c) Claude cloud sessions. Record each answer with `python3 <luismc-delivery>/scripts/delivery_ci.py set --os <os> --option a|b|c`, then run `delivery_doctor.py` and fix what its `ci` check reports. The owner changes the choice later with the same command. Everything about the options (shard table, runners, cloud sessions, statuses) is in `luismc-delivery`.

**Runners (`§13.1`).** For option (a) or (b): ask whether CI runs on hosted or self-hosted runners.
Every workflow template reads its runner labels from the repository variable
`CI_RUNS_ON` (a JSON string or list; unset means `ubuntu-latest`). For
self-hosted or shared runners, set it and turn on one-at-a-time ready-PR CI
(`§13.6`): `gh variable set CI_RUNS_ON --body '["self-hosted","linux"]'` and
`gh variable set CI_SERIAL --body true`. These are repository settings the user
owns: ask before changing them on an existing repository.

Warn against requiring a label that only one runner carries (`gh api
repos/{owner}/{repo}/actions/runners` lists them when the user has admin rights; else ask):
if that runner is offline, every job waits. Suggest a second runner with the label, or a
fallback job on hosted labels. Warn; never block. `join.py` and `ci_watch.py` warn at
run time when no online runner carries a job's labels (`§13.6`).

**Splitting the dominant CI job (`§13.1`, SHOULD).** The ts template already runs the
browser suite as two Playwright shards behind the unchanged `web E2E (§11.2)` check (one
`shard:` list sets the count). For any track, once CI has run, read the slowest-job summary
that `ci_watch.py` prints. If one job or test step takes most of the run, give it its own job
or shards. Leave small steps together, because every job repeats setup.

**End-to-end selection (`§13.5`).** When the product has more than a handful of
end-to-end specs, add an `e2e_map` to `gate.json` (specs to source paths, plus
`full_on` for shared configuration and the API contract), so a branch gate runs
only the affected specs. Without a map the gate runs them all.

**Change notes (`§13.6`, DOCSPEC R7.1).** Branches add a note instead of
editing a version or change log. `change_notes.py fold` runs on the default
branch after the merge. The `change-notes` gate step checks it. If the product's
specs number their change-log headings, set `changelog_headings` in
`gate.json`.

Install the pre-push hook so a project's existing check survives:

- Find the existing pre-push hook: in `.githooks/`, in the directory `core.hooksPath` points to, or `.git/hooks/pre-push` when `core.hooksPath` is unset.
- The installer moves a different hook to `pre-push.local` in `.githooks/` before it writes its own; it never overwrites it. When `core.hooksPath` points elsewhere, do the same by hand there.
- The template runs `pre-push.local` after its own guards pass, with the same arguments and stdin, and fails the push if it fails.
- If `core.hooksPath` already points at another directory (for example `.husky`), install both hooks into that directory; do not change `core.hooksPath`.
- If `core.hooksPath` is unset, copy into `.githooks/` and set it: `git config core.hooksPath .githooks`; say so in the repo's setup notes.

Mark
`agent_setup.sh` and every hook (`pre-commit`, `pre-push`, `commit-msg`) executable. Run
`chmod +x` on each file first (git ignores a hook whose file is not executable, and
that includes the secret scan in `pre-commit`), then `git update-index --chmod=+x`
once they are staged. Otherwise a checkout on another machine cannot run them. Copy `.gitattributes` before the
first commit, so those files are never stored with CRLF. If the repo already has
one, append the four lines. Do not replace it.

**`scripts/delivery/agent_setup.sh` is the first step for any cloud agent.** It
installs Python 3.11+ if missing, the scanners pinned in `tools.json` (the version
CI installs, so the gate runs the scanner CI runs) and `gate.json`'s `setup`
commands. It is idempotent. Put one line in the repo's agent instructions:
run it before the first gate.

Do not write the delivery scripts yourself. Do not edit them in the
generated repo to fit a product. They belong to `luismc-delivery` and carry its
version. Product differences belong in `gate.json`.

**Hosting.** A change that touches only `docs/` has nothing to deploy, so
configure the host to skip it, using whatever the host offers for deciding
whether to build (an ignored-build-step command, a path filter). For example, a
host that runs a command and skips the build on exit 0 can be given
`git diff --quiet HEAD^ HEAD -- . ':!docs'`. This is a hosting setting, not a
repository file; record it in the Stack Profile's environment inventory.

**Delivery log (`§13.6`).** The deploy job, after its production smoke test,
runs `python3 scripts/delivery/delivery_log.py live --pr <N>` (the merged PR
number) with `contents: write`, so the train's release notes record when each
change went live. A failure there warns and never fails the deploy.

**Packaged programs (`§13.7`, a `MUST`).** A product that ships a packaged
program (single executable, installer, app bundle, container image) declares
its start command and every worker's readiness line in
`scripts/delivery/smoke.json`; the track's `package.yml` builds the packaged
form and runs `scripts/delivery/smoke_packaged.py` on it. An empty `start` means
the product ships no packaged program.

### Step 1 addition — the Rust workspace (only when a component was chosen)

Keep the JS packages as they are and add beside them:

```text
Cargo.toml              workspace, resolver 2, [workspace.package], [workspace.dependencies], release profile
Cargo.lock              committed
rust-toolchain.toml     exact version (never "stable"), minimal profile, rustfmt + clippy, needed targets
rustfmt.toml  deny.toml
crates/
  app1-core/            pure logic, no I/O (also built to WASM when chosen)
  app1-platform/        OS traits + windows/ and unix/ modules (host service only)
  app1-cli/  app1-worker/  app1-napi/   (only the chosen parts)
  guards/               the guard_* starter crate
packages/native-app1/   JS wrapper that loads the napi or WASM build (thin task shim, §2.3)
```

- One workspace and one lockfile. Do not leave a second `Cargo.lock` in a
  sub-package.
- The root `pnpm run lint|test|typecheck|build` calls `cargo` for the Rust part.
  A developer who touches only Rust uses plain `cargo`.
- The Rust steps live in `scripts/delivery/rust_ci.py`, so CI, the pre-push hook
  and the agent gate run the same commands.
- Add `xtask` only if needed.
- Generate the skeleton and the guards crate only. No product code.

### The seam is at steps 4 and 5 — do not paper over it

- **Step 4 is entirely `auth-setup`'s.** Do not create the auth module, not even
  an empty one with a README. An empty auth package makes `auth-setup`'s
  preflight see a requirement as met when it is not.
- **Step 5 splits.** Create the API app, its bootstrap, its health route, its
  error envelope and the `§11.1` route-coverage test **harness**. Leave the auth
  endpoints out. The coverage test over zero auth routes is correct here. It
  starts to fail, usefully, as soon as `auth-setup` adds routes without
  declarations.
- **Step 7's mail adapter is a dependency of auth**, not of it. Build it here;
  `auth-setup` wires notifications into it.
- **Step 6's job set** is `§7.4`'s. `AUTHSPEC`'s pruners belong to `auth-setup`,
  which adds them to the same jobs module.

**Do not create modules speculatively.** `§2.1`: a shared module MUST NOT exist
before it has a second consumer or a clear adapter role. Generating eleven
packages for a product with one app is a defect.
