# Product Invariants Specification

**Spec ID:** `STACKSPEC`
**Version:** 8.12.0
**Status:** Binding
**Applies to:** every new product built by this organization

---

## At a glance

### In one paragraph

STACKSPEC binds the architecture of every new product this organization builds to properties, not to products. It is for the people and Claude Code sessions who design, build and review a product. It sets the rules for the repository, the API contract, data, jobs, outbound integrations, clients, observability, testing, security and CI and release. It does not name a language, framework, database or host.

### Why

Teams that choose a stack first and write rules later get the same costly mistakes: business logic copied into each client, untyped API surfaces, hardcoded strings and undeclared data collection. These cannot be fixed cheaply afterwards, so the rules apply from day one.

- **Goals:** one server that owns every business rule (§1); one machine-readable API contract; checks that CI can run on any stack; a recorded Stack Profile per product (§18).
- **Non-goals:** picking vendors, microservices, bidirectional realtime channels, offline-first sync, and shared UI code across web and native (§17). A product may still need one of these, but only through a recorded deviation with its own design.

### How it works

```mermaid
flowchart TD
    C["Thin clients: web, admin, iOS, Android"] -->|"generated client"| A["API: owns all business logic"]
    A --> D[("Data: the only path to the datastore")]
    W["Worker: scheduled and queued jobs"] --> D
    A -->|"enqueue with the write"| W
    W --> O["Outbound integrations: mail, storage, push"]
    CI["CI and release: gates, branch gate, promotion"] -.->|"checks and ships"| A
    CI -.-> W
    CI -.-> C
```

1. The API contract is written first. Clients, request validation and response types are generated from it.
2. Clients render data, collect input and call the API. The API computes every rule and talks to the datastore.
3. The worker shares the API's domain code. A job is enqueued atomically with the write that causes it (§7.2).
4. External services sit behind adapters, one per SDK, so a vendor can change without touching the core.
5. Requirement words show how strict each clause is: `MUST`, `SHOULD`, `MAY`, or `CHOICE` for a technology the product picks (§0.2).
6. Each product records its choices, pinned versions and deviations in a Stack Profile (§18).
7. CI enforces the rules with gates, and the conformance checklist (§19) shows how a product is graded.

---

## 0. Purpose

This document binds product architecture to **properties**, not to products.

Every requirement here holds for any stack. It holds for TypeScript on Vercel
with Postgres, Go on Fly with MySQL, .NET on Azure with SQL Server, and Rust in a
container with anything. If a clause below can only be met by one named
technology, that clause is defective and MUST be raised against this spec.

**Technology selection lives elsewhere.** The selection catalog that comes with
this spec is where each product chooses its concrete stack: language, frameworks,
database engine, host, cache, storage, mail and error tracking. The product
records the choice in its Stack Profile (§18). This document does not name or
rank vendors.

### 0.1 What changed

**8.12.0 — 2026-11-30.**

- Section 13 says a host merge, the host and the CI runs in place of GitHub commands, and that another CI service meets the same rule through its own adapter.

**8.11.0 — 2026-11-29.**

- Section 20 gives the reason a promotion from `CHOICE` is always major: it always grades products that were conforming (D369).
- Section 16: a replaced doc is deleted, not archived; git keeps its history. A product needs no `docs/archive/` folder (D364).

**8.10.0 — 2026-11-29.**

- Section 12: HSTS `preload` is sent only after the domain is verified for the preload list (D377). AUTHSPEC R19.19 cites this rule.

**8.9.1 — 2026-11-29.**

- Duplicate rules become citations (§6, §8.1, §10.1, §10.3, §12.1, §13.5, §13.6, §16). The §19 checklist matches §4.1, §5.7 and §8.1. Release asset names cite DL-96 only, and "queued merge", "heavy suite", "integration branch" and "branch gate" each have one sense. No rule is added or removed.

**8.9.0 — 2026-11-27.**

- STACKSPEC moves to `project-setup/references/stackspec.md`. Auth endpoints send only `Retry-After` (AUTHSPEC R17.7); a one-way hash (AUTHSPEC §5.3) meets the `secret` rule; a new MUST is a major version only when it breaks a conforming product (§20); branches MUST NOT edit a spec's version (DOCSPEC R7.1); §12 owns secret scanning; the §2.1 tree points to DOCSPEC §2; §0.1 is "What changed".

**8.8.0 — 2026-11-27.**

- A later push to a pull request reruns only the jobs its changes reach and carries the rest; the ready pull request's first CI run is the one full run; every tracked file belongs to an area.

**8.7.1 — 2026-11-01.**

- Full wording pass of the stack spec in plain, short English; rules, strengths and IDs are unchanged.

**8.7.0 — 2026-10-31.**

- Adds the reader preamble ("At a glance") before section 0 and a wording pass; every section number and requirement ID is unchanged.

**8.6.0 — 2026-10-31.**

- §13.5: the branch gate runs the always-on guards, then type check and lint of the touched packages and their dependents, then the test steps; a time limit never skips lint or types, the verifier refuses a result where a required step did not run, and the pre-push hook SHOULD also run lint and type check; §13.1 adds advice to run OS-neutral CI jobs on another runner in parallel when ready-PR CI shares one Linux runner.

**8.5.0 — 2026-10-31.**

- Section 16 (Documentation) points to DOCSPEC for the layout, feature specs, temporary agent docs and checks instead of restating a `docs/specs/` and `docs/notes/` layout (DOCSPEC R12.2).
- Section 18: the product Stack Profile lives at `docs/architecture/stack-profile.md` (a cross-feature normative document, DOCSPEC R12.2), not `docs/specs/stack-profile.md`.

**8.4.0 — 2026-10-26.**

- A release join is light: `join.py` merges, resolves conflicts, then runs typecheck and lint of the touched packages and the fast guards (`gate.json`: `"join"` on a step, `join_guards`), never the tests or a branch gate on the joined head; the ready PR's CI is the one full run, with no sandbox gate awaited and no re-gate after a join fix (DL-11, DL-13, §13.6). The agents-and-integration rule says so.

**8.3.0 — 2026-10-17.**

- STACKSPEC §13.1 gains two SHOULDs, planned job selection by a committed area map (a planned skip is never a failure; the full suite still runs on the default branch each night it moved) and test shards balanced by measured seconds; the ts template ships them as `area_select.py`, `shard_balance.py` (with a timings refresh from a runner's JSON report), a `plan` job in `ci.yml` and a `nightly-full.yml`.

**8.2.0 — 2026-10-11.**

- §13.8 Guards for agent sessions: measured suite times (heavy = over 3 minutes locally or unmeasured), a test guard that refuses full local runs of heavy suites and repeat full runs of a tested tree, the change-note check at commit, ready pull requests only from release branches, the join working without a gate config, and every shipped rule line tagged with its check or as advice.

**8.1.0 — 2026-10-11.**

- STACKSPEC §13.1 gains a SHOULD: split the job or step that dominates CI wall time into its own job, and run a splittable test step as parallel shards. The ts template runs its Playwright suite as two shards behind the same required check, and `ci_watch.py` prints a slowest-job summary (slowest job, its share of the run, its two slowest steps) when the runs complete.

**8.0.0 — 2026-10-11.**

- The gate scopes more tightly (STACKSPEC §13.5): `gate.json` gains `inert_paths` (default `docs/**`), and `gate_verify.py` keeps a result valid when the base moved only by commits under those paths (`--strict-base` turns that off); a new `lockfile_scope` key lets a pnpm lockfile change count as a change to the packages whose dependencies moved instead of widening the whole gate (Go and .NET per-package lockfiles stop widening, Cargo.lock still widens); and without an `e2e_map` the end-to-end specs of the apps that import a changed shared UI package come from the workspace dependency graph.
- The join runs a quick check (install, build, typecheck and the tests of the joined branches' affected packages plus their dependents) instead of a second full gate, and records each step's time; the pre-push hook freezes a branch while its ready PR's CI runs (override with DELIVERY_FREEZE_OVERRIDE=1; offline it allows the push with a warning); join.py and ci_watch.py warn when no online runner carries a label CI needs, and the runner question in tech-stack-setup warns against a label only one runner carries.
- New requirement STACKSPEC §13.7 (a MUST): a product that ships a packaged program has CI start the packaged form and wait for a readiness signal from the program and from every worker it starts, failing when one does not come up; the tracks get a `package.yml` workflow (path-filtered, never for docs-only merges, startable by hand) and a `smoke.json` declaration, and a new `smoke_packaged.py` runs the check. Build-artifact workflows run only when their inputs change (§13.1, SHOULD). `cleanup.py --pr N` appends a delivery log, the time to live of each change split into waiting, testing and queueing, to the train's release notes through the new `delivery_log.py`, whose `live` command the deploy calls (§13.6, SHOULD).
- The shipped delivery scripts change: `cleanup.py --pr N` also removes every branch joined into the merged train (tip an ancestor of the merged pull request's head, no open pull request), and `join.py` skips the gate on the joined head when its tree equals a joined branch head whose gate result is trusted for the same base (STACKSPEC §13.6 states the join can skip that run).
- Upgrading from 7.x: the only new `MUST` is §13.7, and it applies only to a product that ships a packaged program (add `smoke.json` and a `package.yml` job). Everything else is a `SHOULD` or comes with the new delivery scripts; a product that ships no packaged program conforms to 8.0.0 as it stands.

**7.1.0 — gates that check the right thing on any runner.** Learned on a
product: the branch gate diffed against a stale base and its result was then
rejected; a new branch's pre-push check re-checked other branches' commits; one
UI change ran every end-to-end spec; workflows assumed hosted runners; parallel
branches each bumped a spec's version and conflicted at every join; and ready
pull requests of different trains overloaded a shared runner.

- §13.1: the "no sub-minute job" cost point applies to runners billed per
  minute; runner labels are a repository setting, not written into workflows.
- §13.5: the gate fetches its base first; end-to-end tests at the gate run the
  specs a change affects; the pre-push hook compares with the branch the push
  forks from.
- §13.1: a default-branch run also skips when the merge differs from the tested
  pull-request head only in paths the workflow ignores (docs, Markdown, apps with
  their own workflows), so docs committed meanwhile do not re-run the suite.
- §13.6 (SHOULD): branches add change notes and the release folds them; on
  shared runners, one ready pull request's CI runs at a time.

No new `MUST`, so this is a minor version (§20). A product conforming to 7.0.0
still conforms.

**7.0.0 — nothing left behind, and a gate that cannot hang.** Under 6.0.0 the
branch gate trusted whatever dependencies were already installed, so a stale
lockfile passed it and failed later; a hung step held a gate open with no end;
and a failed step still let the slow steps behind it run. Merged trains left
their branches, gate-result refs and agent worktrees behind, and build outputs
uploaded to the CI platform (installers, bundles, reports) piled up and were
billed for storage.

- §13.1: the CI platform keeps only the newest build artifact of each name;
  older ones are deleted after every workflow run.
- §13.5: the gate installs from the lockfile in frozen mode before any step, has
  a time limit, and stops at the first failed step unless asked to go on.
- §13.6: once a train merges, its branches, gate-result refs and worktrees are
  removed automatically.

These are new `MUST`s, so this is a major version (§20). A product conforming to
6.0.0 needs the artifact pruning, the gate's install step and time limit, and
the train cleanup to conform to 7.0.0.

**6.0.0 — one full CI run per release, and the checks that make it safe.** On
one product each change passed up to four full suites: an agent's branch check,
the integration run, a local copy of CI, then pull-request CI. Failures still
reached pull-request CI. Lint stopped at the first failing package, a guard that
scans all source ran only when its own package changed, and agents reported
"green" for a base that later merges had changed. The default-branch run
re-tested trees that pull-request CI had already passed, and was cancelled by
hand fourteen times.

6.0.0 makes the ready pull request's CI the only full suite, and moves the rest
to fast, scoped checks with a result that can be verified:

- §11.2: end-to-end tests of the critical web journeys gate the ready pull
  request; flaky specs go to a committed quarantine list.
- §13.1: a default-branch run skips its suite when the merged tree is one a
  pull-request run already passed.
- §13.2: the per-PR preview is for ready pull requests only; draft pull
  requests never deploy a preview.
- §13.5 (new): a branch gate with a machine-readable result, and fast guards as
  a pre-push hook.
- §13.6 (new): the integration flow — task-named branches, a merge script, one
  ready pull request, CI watched by commit.

These are new `MUST`s, so this is a major version (§20). A product conforming to
5.2.0 needs the §13.5 gate and hook, the §11.2 gate and the §13.1 skip to
conform to 6.0.0.

**5.2.0 — CI cost became a SHOULD.** §13.1 now says how to keep CI cheap: fold
short checks into the job that runs beside them, cancel superseded pull-request
runs but never default-branch runs, skip drafts, and cache installs and the task
runner's results. The twelve §13.1 gates are unchanged, and no existing MUST moved.

This is a minor version because §20 reserves a major version for a new MUST. A
product conforming to 5.1.0 still conforms; one that does not follow the new
SHOULD needs a recorded reason, as with any SHOULD.

**5.1.0 — the last four technology mandates became properties.** 5.0.0 removed
every vendor name but left four clauses that still constrained technology
directly: the contract format had to be OpenAPI, mail had to avoid raw SMTP,
push had to go straight to the platform transports, and no client could carry a
third-party analytics SDK. Each is now stated as the property it was protecting —
generator coverage for every client language, an authenticated bounce-and-
complaint feedback loop, device tokens never held outside the sub-processor
register, and non-essential events gated on server-side consent at an ingestion
point the product controls.

Nothing is weaker. The excluded cases are still excluded, but by consequence
rather than by name, so a technology that satisfies the property qualifies
instead of being ruled out for not being on a list. A product conforming to
5.0.0 conforms to 5.1.0 unchanged, which is why this is a minor version.

Versions 1.x–4.x were an organization-level Stack Profile: they named
PostgreSQL, TypeScript, Next.js, pnpm, Drizzle, Neon, Upstash and Vercel Blob
as requirements. That served a single-stack organization and stopped serving a
multi-stack one.

Three problems forced the split:

1. **Ungraded declaratives.** Clauses like "Drizzle ORM" and "the job queue is a
   table in the product's own database" carried no requirement level at all, so
   a product diverging from them could not be graded as conforming *or*
   violating. §0.2 now closes that hole.
2. **Vendor `SHOULD`s produced meaningless deviation records.** A product on a
   different cloud accumulated deviation entries that recorded a preference, not
   a risk, which devalued the deviation register for the cases that mattered.
3. **The checklist was unusable off the blessed stack.** Most of the 4.x
   conformance checklist tested for Postgres and TypeScript artifacts, so
   auditing a Go product returned noise.

What survives is what was always the point: the properties that make a product
correct, private, operable and changeable. Those are stack-independent, and
this document is now only those.

### 0.2 Requirement levels

| Level | Meaning |
|---|---|
| `MUST` / `MUST NOT` | Absolute. Violation is non-conformant. |
| `SHOULD` / `SHOULD NOT` | Deviation requires a recorded justification and a named approver (§18). |
| `MAY` | Optional. |
| `CHOICE` | Resolved per product by the selection catalog and recorded in the Stack Profile. Never graded, never a deviation. |

`CHOICE` is new in 5.0.0. It gives questions such as "which database engine" and
"which mail provider" a defined, checkable status. A conformance check reports a
`CHOICE` as **recorded** or **unrecorded**. It never reports one as conforming or
violating.

### 0.3 What a product is, structurally

Every product is one system with up to five deployables and up to four client
surfaces:

| Deployable | Role |
|---|---|
| **API** | The only thing that talks to the database. Owns all business logic. |
| **Worker** | Scheduled and queued work. Shares the API's domain code. |
| **Web app** | Customer-facing browser client. |
| **Admin app** | Operator-facing client. |
| **iOS / Android apps** | Native customer-facing clients. |

Mobile MAY be absent. Web MAY be server-rendered from the API deployable rather
than deployed separately. Admin MAY be a route group inside web. The rules here
apply from day one, whichever surfaces ship. The expensive mistakes cannot be
fixed cheaply later: untyped API surfaces, business logic in clients, hardcoded
strings and undeclared data collection.

### 0.4 Capability requirements, not product requirements

Several clauses below require a *capability* of a chosen technology, not a named
technology. If a product's `CHOICE` cannot supply the capability, the clause
states the compensating control the product needs. Two examples:

- §7.2 requires enqueue to be atomic with the write that causes it. A datastore
  with multi-statement transactions satisfies this directly; one without MUST
  use an outbox with a relay.
- §5.5 requires point-in-time recovery. A managed engine offering PITR satisfies
  it; one without MUST document an equivalent recovery position and prove it in
  a drill.

The catalog records which technologies supply which capabilities. The wizard
shows the compensating control at selection time. The cost is visible before the
choice is made, not found during an incident.

---

## 1. The governing doctrine: thin clients

**The server owns every business rule.** This is the most important rule in this
document. Every other rule follows from it.

A product with a browser client, an iOS client and an Android client implements
each client-side rule three times, and the three copies will diverge. A
divergence in a calculation, an eligibility check, a validation threshold or a
state transition is a correctness bug. It shows on one platform only, months
later, and is nearly impossible to reproduce.

Therefore:

- Clients render data, collect input, and call the API. Nothing else.
- Every calculation, eligibility decision, validation rule, state transition,
  authorization check, price, score, threshold and derived value MUST be
  computed server-side and delivered in the response.
- Clients MUST NOT re-derive a value the server already sent. If a screen needs
  a number, the API returns that number.
- Client-side input validation is permitted **only** as a UX affordance and MUST
  be mirrored by authoritative server-side validation. The server MUST NOT trust
  any client-side check.
- Formatting is not business logic. Date, number and currency rendering, string
  interpolation and layout are client concerns.

**Consequence to accept:** more round trips and richer response payloads. Design
endpoints around screens, not around tables. An endpoint SHOULD return
everything one screen needs in one call.

**Escape hatch:** if a genuine requirement cannot be met with a server round trip
(a real-time interaction loop, a hard offline requirement), it MUST be raised as
a deviation (§18) and MUST be accompanied by a shared test-vector fixture set
that every implementation runs against in CI.

**Server-rendered architectures.** A product whose web client is rendered by the
server (server-side templates, hypermedia, or a server-interactive component
model) meets this doctrine for web with no extra work, because there is no second
implementation of anything. The doctrine binds again as soon as a second client
surface exists. If mobile ships, the business rules MUST be reachable through
the API contract (§4) and MUST NOT exist only in the rendering path.

---

## 2. Repository

### 2.1 One repository per product

A product is one repository that holds every deployable and every shared module.
Splitting a product across repositories without a measured reason is a
defect: it turns a compile-time contract into a versioning problem.

The layout below is the canonical shape. Directory names MAY differ where a
track's ecosystem has a strong convention. The **roles** MUST be present and
separate:

```
<product>/
├── apps/            deployables: api, worker, web, admin, ios, android
├── packages/        shared modules — see §3
├── docs/            laid out as DOCSPEC §2 sets
├── tools/           codegen, conformance checker, scripts
└── .github/workflows/
```

- A product does not need every module. A shared module MUST NOT be created
  before it has a second consumer or a clear adapter role (§3.3).
- The ecosystem's workspace mechanism links internal modules. Published version
  ranges do not, and internal modules are not published.
- A product MUST NOT contain a copy of this specification. Its Stack Profile
  (§18) names the version it conforms to. A vendored copy silently becomes a
  second, competing authority that no check can compare against the original.

### 2.2 Package management and build orchestration — `CHOICE`

The track resolves the package manager, workspace mechanism and task runner, and
the product records them in the Stack Profile. These are the requirements on
whatever is chosen:

- The tool version MUST be pinned in the repository, not inherited from the
  developer's machine.
- The lockfile (or its ecosystem equivalent) MUST be committed, and CI MUST
  install from it in frozen/locked mode. A CI install that can silently resolve a
  different dependency graph than the developer's is not a build.
- A uniform task vocabulary MUST exist across every workspace that can
  meaningfully implement it: `build`, `test`, `lint`, `typecheck`, `codegen`.
  A single root command MUST run each across the whole repository.
- Task dependencies MUST be declared so `codegen` runs before `typecheck` and
  `build`.
- One root command MUST produce every deployable artifact.
- Where the task runner caches, every environment variable a build reads MUST be
  declared in its task configuration. Otherwise the cache serves artifacts built
  for the wrong environment.

### 2.3 Polyglot and native projects

A repository may hold projects from more than one ecosystem: a native mobile
project, a compiled server beside a JavaScript web app, or any two tracks. Each
project MUST stay natively openable and buildable with its own toolchain. A
developer MUST NOT be required to run another ecosystem's tooling for
day-to-day work in their own project.

To keep one build entry point, each such project MUST expose a thin task shim.
The repository's task runner invokes the shim, and the shim shells out to the
native toolchain. Native dependencies use their own ecosystems.

---

## 3. Layering and adapter boundaries

### 3.1 Declared layers

Dependencies flow in one direction only:

```
   client surfaces (web, admin, ios, android)
                  │  HTTP only, via generated clients
                  ▼
   server deployables (api, worker)
                  │
                  ▼
   service modules (jobs, mail, storage, notify, ...)
                  │
                  ▼
   data module
                  │
                  ▼
   core  ← imports nothing
```

`contract`, `tokens` and `observability` are leaf modules consumable by any
layer. The UI component module depends only on `core`, `contract` and `tokens`.

### 3.2 Hard rules — CI-enforced

- **`core` MUST NOT import** any framework, any I/O, any environment variable,
  any clock, or any module outside `core`. It is pure functions and types. That
  makes it testable, reusable by the worker and by seed scripts, and easy to
  reason about.
- The **data module MUST be the only module** that imports the database driver,
  ORM or query builder.
- **No shared module may import a web framework.** A framework request or header
  API used inside a shared module is the first step of the erosion this rule
  exists to prevent.
- **Client apps MUST NOT import** the data module, the auth module, `core`, or
  any service module. They reach the system exclusively through the generated
  API client. (`core` is tempting and forbidden — see §1.)
- **Circular module dependencies MUST NOT exist.**

A dependency-graph check that fails the build MUST enforce these rules. Review
alone is not enough. A convention without enforcement decays. The checking tool
is a `CHOICE`; the enforcement is not.

### 3.3 The adapter rule — load-bearing

**Every external service SDK MUST be imported inside exactly one module, and
nowhere else.** Mail, object storage, push transports, the cache client, the
error tracker, and any future vendor each get one adapter module.

This rule carries more weight in 5.0.0 than in any earlier version. Every vendor
is now a `CHOICE` rather than a `SHOULD`, so the adapter boundary is the *only*
thing that keeps a wrong choice cheap. It turns "we picked the wrong provider"
from a refactor into a change to one file.

These consequences MUST hold:

- Swapping any vendor in a role MUST be a single adapter implementation plus a
  configuration change. If it is not, the boundary has already leaked.
- No vendor type, error class, or identifier format may appear in a signature
  outside its adapter. The adapter translates to domain types.
- The adapter MUST define the role's degraded behaviour (§8.4), not its callers.

---

## 4. The API contract

### 4.1 Contract-first: one machine-readable contract is the source of truth

The contract document is **authored and reviewed first**, and everything else
derives from it. A change to the contract is a reviewable diff. That matters
because every shipped client binary depends on the contract.

Required pipeline:

1. The contract document is the committed source.
2. **Request and response validation schemas** are generated from the contract
   and used by the API handlers. A handler MUST validate its input against them
   and MUST type its output against them.
3. **A client is generated for every client surface** the product ships, in that
   surface's language, and committed. Generated code MUST be committed so a
   native build never depends on running another ecosystem's codegen.
4. CI MUST regenerate every artifact and fail if the working tree differs.
5. CI MUST run a breaking-change check against the previous released contract.

**Handwritten HTTP calls to product endpoints MUST NOT exist in any client.** If
a client needs an endpoint, the contract gets it first.

The contract format and the generator toolchain are both a `CHOICE`, constrained
by what the pipeline above demands of them:

- The format MUST have a **committed, human-reviewable source document**, and
  MUST have **maintained client generators for every language this product ships
  a client in**. The requirement is not "some schema" but *one schema from which
  clients in unrelated languages are generated*. A format with no generator for
  the product's mobile languages makes step 3 impossible to meet. Choosing it
  means hand-writing the clients that step 3 forbids.
- Verify generator coverage against the actual client languages **before**
  selecting, not after. This is the check the clause exists for.

OpenAPI is the usual answer because its generator coverage is the broadest. It
is not the required one.

### 4.2 API shape

- The API deployable serves route handlers and its generated reference page. It
  has no UI.
- Every handler is thin: parse → authorize → call a service → shape response.
  Business logic lives in `core` and the service modules, never in a handler.
- Every response MUST go through one response helper that applies the standard
  error envelope and sets the declared cacheability (§4.5).
- Any route touching the database, cryptography or a platform-restricted API
  MUST run on a runtime that supports it. Constrained edge runtimes MAY be used
  for genuinely stateless routes only.

### 4.3 Versioning

All endpoints live under an explicit version segment: `/v1/…`, `/v2/…`.

- Within a version, changes MUST be backward compatible. Fields may be added,
  never removed or retyped. Enum values may be added only because clients are
  required to tolerate unknown ones (§9.5). Optional stays optional.
- A breaking change means a new version path. Both versions run side by side.
- Every version MUST have a declared **sunset date** at the moment its successor
  ships, published in the contract and returned in `Deprecation` / `Sunset`
  response headers.
- The API MUST record the client version and platform, from a required client
  header, on every request. Retirement is then a decision based on data, not a
  guess about who is still out there.
- Before a version is retired, remaining traffic MUST be identifiable by client
  version, and those users MUST have been given an upgrade path.
- The server MUST be able to refuse a client below a configured floor. It does so
  with a distinct, machine-readable "upgrade required" response that every
  client renders as a blocking screen. This is the emergency lever for a
  security fix. It MUST exist even if never used.

### 4.4 Endpoint conventions

- Resource-oriented paths, plural nouns, no verbs in paths.
- Every list endpoint is paginated, with a cursor where the set can grow
  without bound. The contract declares a hard maximum page size.
- One error envelope for the whole API, with stable machine-readable codes.
- Every mutating endpoint accepts an idempotency key (§9.4).
- Endpoints are designed per screen, not per table (§1).

### 4.5 Response transport

- **Compression.** Text responses larger than 1 KB MUST be served compressed.
  This MUST be verified, not assumed from platform defaults.
- **Payload budget.** A single response SHOULD stay under 50 KB uncompressed. An
  endpoint that cannot MUST justify it in the contract and MUST be paginated or
  split. Contract examples are the measurement point. CI SHOULD fail when an
  example exceeds the budget.
- **Cacheability is declared per endpoint**, in the contract, as one of:
  - `no-store` — authenticated or principal-specific. **The default.**
  - `private, max-age=N` — per-user but safely reusable by that user's client.
  - `public, s-maxage=N, stale-while-revalidate=M` — shared, non-personal data.
    These MUST be served from a cache or CDN edge on hit, not from a compute
    invocation.

  An endpoint with no declared cacheability defaults to `no-store`.
- **Conditional requests.** Endpoints that return large or slowly changing
  resources SHOULD support `ETag` + `If-None-Match`. Endpoints where concurrent
  edits are possible MUST support `If-Match` optimistic concurrency and return a
  conflict response rather than silently overwriting.
- Public marketing and informational pages MUST be statically generated, not
  rendered per request.

### 4.6 Rate limiting is universal

Rate limiting is not an authentication concern. It is a property of every
endpoint.

- Every endpoint MUST declare a rate-limit bucket in its contract entry, keyed by
  principal, device, IP or resource as appropriate.
- An endpoint with no declared bucket MUST fail the route-coverage test (§11.1).
  The same structural gate enforces authorization declarations.
- Bucket failure mode is declared per bucket: credential and token-issuing
  buckets **fail closed**, everything else **fails open**.
- Limits are configuration, tunable per environment without a code change.
- Responses MUST carry rate-limit headers, and `Retry-After` on rejection.
  Auth endpoints send only `Retry-After` (AUTHSPEC R17.7).

### 4.7 Error hygiene

- Production responses MUST NOT contain stack traces, driver or ORM error text,
  query fragments, file paths, internal hostnames or dependency version strings.
- Unhandled errors MUST be caught at a single boundary that logs full detail
  server-side with the `correlationId` and returns only a stable error code, a
  safe message, and that correlation id.
- A test MUST assert that a deliberately triggered internal error returns no
  internal detail. Verify this. Do not trust framework defaults.

---

## 5. Data

The engine, its host and the data-access library are a `CHOICE` (§0.2). Every
rule below binds whatever is chosen. Where a rule requires an engine capability,
the rule also states the compensating control for engines that lack it.

### 5.1 Access and connections

- The data module is the only module that touches the datastore (§3.2).
- The driver MUST support **real multi-statement transactions** where §5.3
  requires them. A driver that cannot (some HTTP-only and edge-constrained
  drivers) MUST NOT be used for write paths. The resulting read-then-write races
  are a known source of correctness bugs in credential and one-time-token
  handling.
- **Connection management MUST match the execution model.** Serverless and
  per-request execution models MUST use a pooler or a connection-reuse mechanism
  suited to the engine. Opening a connection per request is a defect.
  Long-lived processes MUST declare pool sizing.
- Connection acquisition MUST have a timeout. A request MUST fail fast rather
  than queue indefinitely for a connection.

### 5.2 Schema

- The schema definition MUST be the single source of truth for structure, and
  migrations MUST be derived from or checked against it.
- Every constraint that expresses a domain invariant (referential integrity,
  uniqueness, permitted values) MUST be enforced by the datastore where the
  engine supports it, not only in application code. Where the engine does not
  support a constraint class, the invariant MUST be enforced at a single
  application chokepoint, and the product MUST record that gap in the Stack
  Profile.
- Every field used as a query predicate, sort key or join key MUST be indexed.
  Partial or filtered indexes for soft-state predicates are required, not
  optional, where the engine supports them.
- Money MUST NOT be stored as floating point. Timestamps MUST be timezone-aware
  or stored as unambiguous instants.

### 5.3 Transactions and consistency

- Any operation writing more than one record across more than one collection or
  table MUST be atomic.
- Read-modify-write sequences MUST use a transaction with appropriate locking, or
  a single conditional statement. "Read, decide in application code, write"
  with neither is a race and MUST NOT ship.
- Job enqueue MUST be atomic with the business write it accompanies (§7.2).
- **No external I/O inside an open transaction.** A transaction MUST NOT remain
  open across an HTTP call, a mail or push send, an object-storage operation or
  any other non-datastore await. This rule is load-bearing because atomic
  enqueue is mandatory: enqueue inside the transaction and perform the I/O in
  the handler, never inline.
- Transactions MUST be short. A transaction that spans a long computation holds
  locks. They show up as unexplained latency elsewhere while datastore CPU looks
  healthy.
- Where the engine offers no multi-record atomicity, every operation that would
  need it MUST be restructured so that a single-record write is the commit
  point, with an outbox (§7.2) carrying the rest. The product MUST record this
  restructuring in the Stack Profile, because it changes how every write path is
  reviewed.

### 5.4 Migrations

- Migrations MUST be generated or authored, committed, reviewed and applied in
  order.
- Every migration MUST be reversible, or explicitly marked irreversible with a
  recorded justification.
- Migrations MUST be applied by a **dedicated, reliable runner**. The deploy
  pipeline invokes it. It locks so concurrent deploys cannot race, and it logs
  clearly what ran. Ad-hoc migration scripts MUST NOT be used.
- **Destructive changes MUST be split across sequenced deploys**: stop writing →
  deploy → stop reading → deploy → drop. Shipped mobile binaries make this
  mandatory. A binary may still read a field weeks after the web app stopped.
- Every migration MUST be tested against a non-empty dataset in CI.
- Seed data MUST be idempotent and re-runnable.
- Schema migrations MUST run under a role more privileged than the application's
  own, used by nothing else.

### 5.5 Environments, backups and recovery

- Three persistent tiers: **preview/dev**, **staging** and **production**. Each has
  its own datastore and its own credentials. Production data MUST NOT be
  copied into lower tiers without irreversible anonymization.
- CI integration tests MUST run against an **ephemeral real instance** of the
  chosen engine, seeded through the migration chain. Mocks, an in-memory
  substitute for a different engine, and a shared long-lived test database do
  not qualify.
- **Point-in-time recovery MUST be enabled** with a declared retention window.
  Where the engine or host offers no PITR, the product MUST document its actual
  recovery position and prove it in the drill below.
- Backups MUST be encrypted at rest and access-controlled separately from the
  application's own credentials.
- A **restore drill MUST be performed and recorded at least quarterly**, into an
  isolated environment. An untested backup is not a backup.
- **RPO** and **RTO** MUST be declared in the Stack Profile.
- The restore runbook MUST enforce the erasure **suppression list**. Accounts
  erased since the backup was taken MUST NOT return to life on restore.
- Backup retention MUST be bounded and stated. It is the outer bound on the
  erasure guarantee given to data subjects.

### 5.6 Query discipline

- **Statement timeouts are mandatory** where the engine supports them. Set them
  at the role or connection level, with documented per-query overrides for the
  few operations that legitimately need longer. Without a timeout, one slow query
  pins a pooled connection and stalls every unrelated request behind it. Where
  the engine has no equivalent, the data module MUST impose a client-side
  deadline.
- **Round-trip budget.** A hot-path request handler MUST NOT exceed three
  datastore round trips. Exceeding it requires a recorded justification. Under
  concurrency, each extra trip adds connection, network and datastore CPU
  pressure.
- **No sequential waterfalls.** Independent queries in one handler MUST execute
  concurrently or be consolidated.
- **No N+1.** One query per item of a collection is a defect. Use a batch, a
  join, or a single multi-key query.
- **Push computation down.** Counting, summing, filtering, sorting, grouping and
  deduplication MUST happen in the datastore, not by fetching records into
  application memory to reduce them.
- **Select named fields.** Wildcard selects and full-object-graph fetches MUST
  NOT be used where a subset is consumed downstream.
- Query performance MUST be verified against realistic record counts. A
  development dataset of a hundred rows does not count.

### 5.7 Classification, retention and minimization

Every field in the schema MUST carry a classification, declared alongside the
schema and machine-readable:

| Class | Meaning | Consequences |
|---|---|---|
| `public` | Safe to expose to anyone | None |
| `internal` | Non-personal operational data | Not exported, not logged verbatim |
| `pii` | Identifies or relates to a person | Export, erasure, retention, redaction all apply |
| `phi` | Health data | As `pii`, plus access logging |
| `secret` | Credential or key material | Never exported, never logged, encrypted at rest, never returned by any endpoint |

Derived requirements:

- **Encryption at rest** MUST be enabled for the datastore, object storage and
  backups. Fields classified `secret` MUST *additionally* be encrypted at the
  application layer, so a datastore dump alone does not expose them. A one-way
  hash (AUTHSPEC §5.3) meets this rule.
- **Minimization.** Every field MUST map to a stated purpose in the
  data-collection inventory (§9.7). A field with no purpose MUST NOT be added,
  and an existing one whose purpose has lapsed MUST be dropped. CI MUST
  cross-check the schema against the inventory and fail on an unmapped field.
- **Retention.** Every table or collection MUST declare a retention period. CI
  MUST fail when one has no declaration. An automated job (§7.4) MUST enforce
  each declaration by deleting or irreversibly anonymizing expired records, and
  MUST log what it removed.
- **Export.** Every table containing `pii` or `phi` owned by a principal MUST be
  included in the data export, or explicitly excluded with a recorded reason. A
  test MUST fail when a new table matching that description is neither.
- **Erasure.** The same set defines the erasure inventory. Classification keeps
  export, erasure, retention and redaction from drifting apart as the schema
  grows.
- The application MUST connect with a role that has **no update or delete
  privilege on audit records**. Append-only by convention alone is not
  append-only.
- Production datastore credentials MUST NOT be usable from a developer machine
  without an explicit, logged access path.

---

## 6. Caching and ephemeral state

The cache technology is a `CHOICE`. The rules bind whatever is chosen, including
"no cache at all" where a product has none.

- The cache MUST be treated as **ephemeral and untrusted**: anything read back
  MUST be schema-validated before use, and **no data may exist only in the
  cache**.
- Each use declares its failure policy explicitly. Rate-limit buckets fail as
  §4.6 says. Caches fail open.
- Cache keys MUST be namespaced by product and environment.
- Any cache holding user-derived data MUST be enumerable for erasure.
- **Invalidation is explicit.** A write that changes cached data MUST invalidate
  the affected keys directly. TTL expiry is a backstop against missed
  invalidation, never the primary mechanism. Flushing a whole namespace on write
  is not an invalidation strategy.
- Every cache entry MUST have a TTL. An entry with no expiry is a leak.
- Multiple cache operations in one request path MUST be pipelined or issued
  concurrently, not awaited one at a time.
- **In-process caches** (module-level maps, memoization tables, any long-lived
  collection in application memory) MUST declare a maximum size and an eviction
  policy. An unbounded in-memory collection in a long-lived process is a memory
  leak with a delayed fuse.
- Identical queries or lookups repeated within a single request lifecycle MUST be
  de-duplicated by request-scoped memoization.

---

## 7. Jobs and scheduling

### 7.1 The job contract is independent of its substrate

- The **enqueue API, handler registry and payload schemas** MUST be independent
  of both what stores the queue and what triggers the drain. Swapping either MUST
  be a configuration change, never a rewrite of handlers.
- Handlers MUST be registered with a typed payload schema validated on dequeue.
- **At-least-once delivery MUST be assumed. Every handler MUST be idempotent.**
  This is not advice. Every queue substrate double-delivers eventually.
- Claim MUST be a single atomic operation. Claim-then-update in two steps is a
  race.
- Exponential backoff with jitter, a per-job attempt cap, then a dead-letter
  state that alerts.
- Stuck-job recovery: a job claimed beyond a timeout MUST return to pending.
- Every job MUST be individually invocable and observable (start, end, counts,
  duration, failures) and MUST alert on failure.

### 7.2 Enqueue MUST be atomic with the write that causes it

This is the invariant. It decides the substrate.

- Where the datastore supports multi-statement transactions, **the queue SHOULD
  live in the product's own datastore** and enqueue happens inside the same
  transaction as the business write. This adds no sub-processor, keeps the queue
  inspectable with ordinary queries, and removes the dual-write problem.
- Where the datastore does not, or where an external queue is chosen for another
  reason, an **outbox MUST be used**: the business write and an outbox record
  commit together, and a relay publishes to the queue afterwards with
  at-least-once semantics. Publishing directly to an external queue from
  application code, alongside an uncommitted or separately committed business
  write, is the dual-write bug and MUST NOT ship.

The substrate is a `CHOICE`; atomicity is not.

### 7.3 Polling cost — where the queue is a polled table

A datastore-backed queue drained on a schedule creates constant baseline query
load and lock churn. The cost is accepted on purpose, and MUST be bounded:

- A **partial or filtered index on the claim predicate is required**. Without it,
  every drain is a full scan of a table that only grows.
- Each drain MUST process a bounded batch sized to complete within its execution
  limit, and MUST return rather than loop until empty.
- A drain that finds nothing MUST back off. An idle system then does not pay full
  polling cost around the clock.
- Completed and dead jobs MUST be pruned on a schedule. The queue MUST NOT
  accumulate terminal records indefinitely.
- Drain frequency, batch size and the resulting steady-state load MUST be
  recorded in the Stack Profile, and queue depth and age MUST be alerted on.

### 7.4 Required jobs

Every product MUST implement at minimum: mail dispatch, push dispatch (where
mobile ships), session and token purge, deletion execution, export expiry, audit
verification, retention pruning, orphan sweep, access review, and any
product-specific scheduled work.

### 7.5 Trigger security

Trigger and drain endpoints MUST be authenticated with a dedicated secret
compared in constant time, and MUST NOT be reachable with a user or operator
session.

### 7.6 Bounded concurrency

- Any fan-out over a collection of unknown or unbounded size MUST be throttled to
  a declared concurrency limit.
- Unbounded parallel dispatch MUST NOT be used. It exhausts connection pools and
  breaches downstream provider rate limits. It turns a routine batch into an
  outage for everything that shares the runtime.
- Long-lived listeners, timers and subscriptions MUST have explicit cleanup. Any
  process registering one MUST unregister it on shutdown or completion.

### 7.7 Live updates

Server-pushed live data updates are outside the default architecture. Clients
poll on foreground and at a declared interval. Anything urgent is delivered as a
push notification. A bidirectional realtime data channel is a deviation and
needs its own design.

Bounded, short-lived streams (a progress indicator, a streamed generation) MAY be
used where the stream lifetime fits inside the execution limit. A server-interactive
UI model may use a persistent connection as a **rendering transport**. That is
not a realtime data channel under this clause and does not need a deviation. It
does make the web client stateful, which §13.2 constrains.

---

## 8. Outbound integrations

### 8.1 Transactional mail

The provider and the transport are a `CHOICE`. What binds is the feedback loop:

- **Bounce and complaint feedback MUST reach the product**, be
  signature-verified or otherwise authenticated, and MUST update a suppression
  list the adapter consults before every send. A transport that cannot deliver
  that feedback cannot satisfy this clause. In practice that rules out bare
  SMTP with no event channel, by consequence and not by name.
- The provider MUST sit behind the mail adapter module (§3.3).
- All sends MUST be **enqueued as jobs**, never awaited inline in a request.
- Webhooks MUST be signature-verified.
- Delivery state (queued, sent, delivered, bounced, complained) MUST be
  persisted and exposed through the API. Any interface can then show honest
  status and offer a rate-limited resend.
- Templates MUST live with the adapter, be plain-text-plus-HTML, and **MUST
  escape every interpolated value**. Display names are attacker-controlled.

### 8.2 Object storage

The provider is a `CHOICE`. The rules:

- Storage MUST be accessed exclusively through the storage adapter module.
- Uploads from any client MUST go through **short-lived signed URLs issued by the
  API** after authorization. Clients MUST NOT hold storage credentials.
- Uploaded media MUST be validated server-side by **content sniffing**, not by
  filename or client-declared MIME type, with a size cap and an allow-list.
- Every stored object MUST be attributable to an owning record, so the erasure
  inventory can find it.
- Public and private objects MUST be separated by path convention, and privacy
  MUST be enforced by the adapter, not by obscurity of the URL.
- **Streaming is mandatory for large payloads.** Uploads, downloads, media
  processing and generated artifacts MUST be processed in chunks. Data-subject
  exports are the main case, because they grow with account age. Buffering a
  whole file or export in memory is a defect. It fails when it matters most: the
  largest account, at the busiest moment.
- **Deleting an object MUST also invalidate any CDN cache entry for it.**
  Otherwise the erasure is cosmetic. Where the chosen storage and CDN do not do
  this automatically, the adapter MUST issue the invalidation and the erasure
  path MUST wait on it.

### 8.3 Push notifications

The transport is a `CHOICE`. What binds is who holds the tokens:

- **Device tokens and the principal they belong to MUST NOT be disclosed to any
  party that is not in the sub-processor register (§10.4)** with a signed
  agreement, a declared processing region, and coverage by erasure and export.
  Delivering server-owned, directly to the platform transports, satisfies this
  with no additional processor and is the path of least resistance. A push
  vendor is not forbidden. It has a cost, as the error tracker does.
- Push MUST be implemented in the notify adapter module and dispatched through
  the job queue with per-platform payload shaping.
- Device tokens are stored against the authenticated principal and device record,
  and MUST be deleted on logout, on invalidation feedback from the transport, and
  on account erasure.
- Rejection feedback MUST prune dead tokens automatically.
- **Push payloads MUST NOT contain personal data, credentials or anything
  sensitive.** A notification says *that* something happened and carries an
  identifier the app uses to fetch details over the authenticated API.
- Permission state (granted, denied, never asked) MUST be tracked server-side.
  Campaigns then do not target devices that cannot receive them.
- Transport credentials are secrets under §15 and MUST be rotatable.

### 8.4 Outbound call resilience

This applies to every call that leaves the process: providers, third parties and
internal services alike.

- An explicit timeout is **mandatory**. A call with no timeout is a defect.
- Retries MUST use exponential backoff with jitter and a hard attempt cap.
  Uncapped retries against a degraded dependency multiply load when the system
  can least absorb it.
- A **circuit breaker** MUST short-circuit a repeatedly failing dependency. One
  slow provider then cannot queue inbound requests until the runtime exhausts
  memory or sockets.
- HTTP clients MUST reuse connections rather than performing a fresh handshake
  per call.
- Every dependency MUST have a **declared, tested degraded behaviour** (fail
  open, fail closed, or queue for later), chosen deliberately and recorded.

### 8.5 Outbound requests and SSRF

Any server request to a URL that is user-supplied, user-influenced or derived
from user content is an SSRF vector. Common sources are embedded media URLs, link
previews, webhooks and avatar imports.

- The URL MUST be validated against an **allow-list** of schemes and hosts. A
  deny-list MUST NOT be used.
- Resolved addresses MUST be checked against private, loopback, link-local and
  cloud-metadata ranges, **after DNS resolution and again after any redirect**.
  The rebinding attack lives in the gap between those two checks.
- Redirects MUST NOT be followed automatically for user-supplied URLs.
- Every such request MUST enforce a connect and read timeout, a response size cap
  and a content-type check.
- Responses MUST NOT be echoed back to the caller verbatim.

---

## 9. Clients

### 9.1 Design tokens

- One language-neutral token source holds color, spacing, typography scale, radii,
  elevation, motion and breakpoints.
- A build step MUST emit the per-platform form each client surface consumes.
- Generated outputs MUST be committed, and CI MUST fail if regeneration changes
  them.
- Components remain native per platform. Only the token *values* are shared.
- **Hardcoded colors, spacing values, font names and durations MUST NOT appear in
  any app on any platform.** A lint rule SHOULD enforce this where the toolchain
  allows.
- Products with runtime theming MUST express the runtime theme in the same token
  vocabulary. Generated tokens are the baseline and the runtime payload is an
  override, not a parallel system.

### 9.2 Web clients

- **Authorization MUST be enforced by the API.** Web route guards are UX, never
  security. The API assumes every request is hostile.
- **No secret may ever reach a client bundle.** A build-time check MUST fail on
  any non-public configuration value referenced from client code.
- Each app MUST declare a bundle-size budget; CI MUST fail on regression beyond a
  documented threshold.
- Fonts, icons and images live in **one shared source** consumed by all surfaces.
  Duplicating a font set across web and admin is a defect.
- Web fonts MUST be self-hosted, subset to the characters used, preloaded only for
  above-the-fold usage, and served with `font-display: swap`.
- Images MUST be served in modern formats at appropriate sizes, with explicit
  dimensions to prevent layout shift.
- **Non-critical components MUST be code-split** and loaded lazily. This covers
  modals, charts, editors, pickers, and anything below the fold or behind an
  interaction.
- The build MUST target modern browsers. Legacy transpilation output and
  polyfills MUST NOT be shipped to browsers that do not need them.
- Styling MUST be delivered as pre-compiled CSS. Runtime style computation that
  blocks rendering MUST NOT be introduced.
- Data-heavy routes SHOULD stream or defer non-critical sections, so first paint
  does not block on the slowest query.

### 9.3 Server state vs client state

This separation exists because thin clients poll. It binds any client that holds
state locally. That is every rich client, and no purely server-rendered one.

- **Server state** (anything that came from the API) MUST go through one
  server-state layer. Configure caching, staleness, refetch-on-focus, retry with
  backoff, request de-duplication and loading/error states **once**. Do not
  reinvent them per component.
- **Client state** (open dialogs, form drafts, view preferences) belongs in
  local UI state.
- Server-derived values MUST NOT be copied into a client store, where they
  silently go stale.
- Ad-hoc HTTP calls in components are forbidden; all access is through the
  generated client wrapped by the server-state layer.
- Polling intervals MUST be declared per query, pause when the view is hidden, and
  back off on repeated failure.

A server-rendered or hypermedia client meets this section by construction,
because it has no client-side copy of server state to go stale. It MUST still
declare its polling or refresh intervals and honour the backoff rule.

### 9.4 Idempotency contract

- Every mutating endpoint accepts a client-supplied idempotency key.
- The server stores the key with its response for a documented window. On replay
  it returns the original response and does not perform the action twice.
- The key is generated **when the user takes the action**, not when the request is
  sent. A retry after a timeout MUST carry the same key.

### 9.5 Forward compatibility

Shipped binaries live for years. Every client MUST:

- Tolerate unknown fields in a response without failing to parse.
- Tolerate unknown enum values by mapping them to a defined fallback, never by
  crashing or discarding the record.
- Send its platform and version on every request.
- Render the "upgrade required" response (§4.3) as a blocking screen with a store
  link.
- Degrade gracefully when an optional field is absent.

### 9.6 Localization — mandatory from day one

- No user-facing string may be hardcoded in any client on any platform.
- All copy lives in resource files with a **shared key namespace** across every
  client surface, so one translation set serves all of them.
- Server-supplied user-facing text MUST be either already localized (the client
  sends its locale) or accompanied by a key the client resolves.
- Plurals, dates, numbers and currency use platform locale APIs, never string
  concatenation.
- Layouts MUST tolerate string-length variation; RTL support MUST NOT be
  structurally precluded even if no RTL language ships initially.

It is mandatory now because adding it later means touching every screen on every
platform.

### 9.7 Data-collection inventory as a build gate

A single **declared data-collection inventory** lives in the repository. For
every category of data the product collects, it records the purpose, whether the
data is linked to identity, whether it is used for tracking, and its retention.

From that one source, the product generates its store privacy declarations (where
mobile ships) and its regulatory processing record.

CI MUST fail when code or a dependency collects a category absent from the
inventory, or when generated artifacts differ from the committed ones.

Third-party SDKs that carry their own privacy declarations MUST be reviewed
against the inventory before adoption. This gate exists because a mismatch
between declared and actual collection is both a store rejection and a
regulatory exposure.

### 9.8 Mobile behaviour

Applies to every native client surface.

**Offline.** The last successful response for a screen MAY be cached locally and
displayed when offline, and MUST be **visibly marked as stale** with its age.
Cached data is for display only; clients MUST NOT compute over it (§1). Actions
taken offline are **queued locally** with a client-generated idempotency key and
replayed on reconnect, in order, with backoff. The queue MUST be persistent
across restarts, MUST be bounded, and MUST surface its state to the user.
Conflicts are resolved **server-side** and the client adopts the server's
response; a client MUST NOT merge state itself. Sensitive data MUST NOT be cached
offline unless the product explicitly requires it, and then only in encrypted
platform storage. Actions with real-world consequence — payment, deletion,
irreversible submission — MUST NOT be queued offline.

**Credential storage** MUST use the platform's hardware-backed secure store,
never general-purpose preference storage or a plain file, and MUST be excluded
from unencrypted backups.

**Deep links** MUST be cryptographically verified via association files served by
the web app. Every link target MUST exact-match an allow-list, with no wildcard
and no open redirect. Every deep link MUST have a working web fallback.
Auth-bearing links are single-use and short-TTL. An immediate server-side
redirect consumes them and strips the token.

**Sensitive screens** MUST be masked in the app switcher and excluded from
screenshots and recents previews.

**Lifecycle.** Navigation state MUST be restorable and process death MUST be
handled without data loss, because the OS will terminate the app.

**Transport hardening.** Cleartext HTTP MUST be disabled at the platform level,
with no debug exception in a release build. **Certificate pinning is a declared
decision, not a default**: each product MUST record whether it pins and, if not,
why. If it does, it MUST document the backup-pin and rotation procedure;
unrotatable pins have bricked more apps than they have saved. The API base URL
MUST come from build configuration (§15), never from a value the app can be
persuaded to change at runtime.

### 9.9 Accessibility

WCAG 2.2 AA is the standard for web, with platform parity for native. This is a
`SHOULD` at release-gate strength, not a hard CI gate. Teams are still expected
to build these in as ordinary craft, not as a later remediation project:

- semantic markup
- keyboard and screen-reader operability
- visible focus and labelled controls
- font scaling and minimum touch targets
- honoured reduce-motion settings
- token-guaranteed contrast

Accessibility findings that block a user from completing an account, consent,
payment or deletion flow are defects, not enhancements.

---

## 10. Observability

### 10.1 Required capabilities

The tools are a `CHOICE`. The capabilities are not:

| Capability | Requirement |
|---|---|
| Error tracking | An error and crash reporter on every deployable and every client surface. Unhandled errors MUST reach a human. |
| Structured logs | Machine-parseable, one event per line, with a fixed field set |
| Distributed tracing | A `correlationId` generated at the client, carried on every request, propagated into jobs, and present in every log line and error report |
| Metrics | Request rate, latency and error rate per endpoint; job throughput, failure rate, queue depth and age |
| Alerting | Defined thresholds with named owners for: error-rate spikes, dead-letter jobs, queue-age growth, failed migrations, rate-limiter unavailability, security events |
| Uptime checks | External checks on API health and critical flows |

**Uptime checks MUST NOT run only inside the infrastructure they watch.** A check
that dies with the provider it monitors is not an external check.

**Why an external error tracker clears a bar that most analytics vendors do
not.** §10.3 requires every non-essential event to be gated on server-side
consent, yet §10.4 assumes the error tracker is an external processor. These do
not conflict, because the two rest on different lawful bases:

- Product analytics is **non-essential** processing. Its consent rule is in
  §10.3. A vendor SDK that reports directly
  to a backend the product does not control cannot be gated on consent state that
  backend never sees. The *architecture* fails §10.3, and any vendor whose
  ingestion the product does control passes it.
- Error and crash reporting is **strictly necessary** for service delivery and
  security, so it does not depend on consent to be lawful.

An external error tracker still has costs: an extra sub-processor, an SDK in the
mobile binaries, and retention outside your control. §10.4 does not avoid them.
It prices them, which is why it requires a register entry, a signed agreement,
explicit retention, and erasure and export coverage. The practical reason is
buildability. A first-party event pipeline is an endpoint and a table. A
first-party crash reporter means symbolication, deminification, native crash
capture on two mobile platforms, grouping and alerting.

### 10.2 Redaction

A **never-log list** MUST be declared and MUST apply to every surface, including
mobile crash reports and breadcrumbs. A central redaction utility MUST be applied
at the logging boundary on each platform, and a test MUST assert it works.

Crash reporters MUST be configured to strip user content from breadcrumbs and to
obey the same list.

### 10.3 First-party product analytics

The analytics technology is a `CHOICE`. One property constrains it, and most
vendor SDKs cannot meet that property:

- Any pipeline that meets the consent rule below qualifies.
- In practice this means first-party collection to the product's own API. It
  excludes an SDK that reports directly to a vendor backend, because such an SDK
  cannot be gated on consent state the vendor does not hold. That follows from
  the property. It is not a ban on a named product: a vendor that offers a
  consent-gated ingestion proxy under your control satisfies the clause.
- Where first-party collection is chosen, the accepted costs are no additional
  sub-processor, no SDK in the mobile binaries, full control over retention,
  and dashboards you build yourself.
- Events follow a **declared schema** in the contract; ad-hoc event names MUST NOT
  be emitted, and unknown events MUST be rejected.
- Events MUST carry a pseudonymous principal reference, never an email.
- Analytics data is personal data: it appears in the erasure inventory, the
  export and the collection inventory, and has a declared retention period.

**Consent applies even though the analytics are first-party.** Being your own
processor removes the sub-processor problem. It does not remove the lawful-basis
problem. Therefore:

- Every event type MUST be classified in the contract as **strictly necessary**
  (security, fraud, abuse prevention, service delivery; permitted without
  consent) or **non-essential** (product analytics, engagement measurement,
  experimentation).
- Non-essential events MUST NOT be emitted, buffered or queued by any client
  before affirmative consent has been recorded server-side.
- Consent MUST be withdrawable, and withdrawal MUST stop collection immediately
  and be reflected in the client without requiring a restart.
- The classification MUST be **enforced at the ingestion endpoint**, not merely in
  the client. An event that arrives without a valid consent state for its class
  MUST be rejected, not silently stored.
- Consent state is recorded through the same mechanism as every other consent,
  with history retained.

This clause rules out platform-bundled analytics products, however convenient
their integration is. It is a consent-lawfulness rule, not a vendor preference,
and it MUST NOT be recorded as a deviation.

### 10.4 Vendor and sub-processor register

Every external service that receives, stores or processes product data MUST
appear in a maintained register committed to the repository:

| Field | Content |
|---|---|
| Vendor | Name and service |
| Purpose | Why it exists |
| Data categories | What it receives, by classification (§5.7) |
| Processing region | Where the data physically lives and is processed |
| Agreement | DPA / BAA status and date |
| Owner | Who is accountable for the relationship |

- At minimum this covers: datastore host, hosting platform, cache, object
  storage, mail provider, error tracker, push transports, and any CI service that
  touches production data.
- **The error tracker is a data processor.** It will receive request context, user
  identifiers and, despite redaction, occasional payload fragments. It MUST be
  in the register with a signed agreement, retention configured explicitly, and
  its data covered by erasure and export.
- Adding any new SDK, integration or outbound data flow REQUIRES a register entry
  in the same change. A pull request that introduces an outbound flow without one
  MUST be rejected.
- Consolidating on a single cloud reduces the number of entries. It does not
  remove the obligation for the entries that remain.
- Where a product's scope includes health data, no vendor may receive it without
  an executed BAA recorded here.

---

## 11. Testing

### 11.1 Mandatory

**Contract tests.** Every client and the server verify against the same fixtures
derived from the contract document. CI fails when any client drifts. Generated
clients in unrelated languages share no runtime, so this is the highest-value
control in the repository.

Required coverage: every endpoint's success shape, every documented error code,
pagination envelopes, unknown-field tolerance, unknown-enum tolerance, and the
"upgrade required" response.

**Unit tests.** All of `core`, plus service-module logic. Pure, fast, no I/O.

**Integration tests.** API routes run end to end against an ephemeral real
instance of the chosen datastore, seeded through the migration chain. Mocks do
not count. These tests catch the migration, index, transaction and constraint
bugs that mocks hide.

**Route-coverage tests.** A structural test MUST fail the build when any route
ships without an explicit authorization declaration, and when any route ships
without a declared rate-limit bucket (§4.6).

### 11.2 End-to-end tests

End-to-end tests of the critical web journeys MUST run in the CI of every ready
pull request to the default branch, and MUST fail it. A spec that fails
intermittently is moved to a committed quarantine list, with an owner, a date
and a reason, and is fixed; it is never retried until green (§11.3). A
quarantined spec still runs and reports, but cannot fail the build. Branch gates
(§13.5) run end-to-end tests only when a user-facing app changed.

Mobile smoke journeys are `SHOULD`. Where they are not automated, the release
checklist MUST name the manual journeys verified before each release. An
untested release path is a decision, and it should be a visible one.

### 11.3 Discipline

- Tests run on every pull request; the default branch is always releasable.
- A test suite that finds no tests MUST fail, not pass. This rule exists to catch
  a mis-globbed suite that reports green over zero tests.
- Flaky tests are quarantined and fixed, never re-run until green.
- Every bug fixed gets a regression test.
- There is no coverage-percentage target. What matters is coverage of the
  security suite, the contract and the domain rules.

---

## 12. Security and compliance

- **Secret scanning** runs as a pre-commit hook, a pre-push hook (§13.5) *and* as
  a CI gate. The CI scan of one push or pull request MUST examine every commit
  that push or pull request added, not only the tip commit. It does not have to
  read the whole history each time: full history grows with the repository and
  can outrun a step time limit. Full history MUST be scanned in CI every night
  and whenever the scanner's configuration changes. A range scan MUST fail
  closed: a new branch, a force push, a missing or all-zero base commit, a base
  that is not an ancestor of the head, or a shallow clone makes it scan full
  history, never nothing. A red nightly scan MUST be as visible as any other
  nightly failure. The scanner version stays pinned. This section owns the rule;
  other sections cite it.
- **Dependency scanning** runs in CI on every PR. It fails on known-exploitable
  advisories in production dependencies.
- **Security headers** go on all browser-facing responses: HSTS (with `preload` only after the domain is verified for the preload list), a
  restrictive CSP without inline script execution, content-type options,
  referrer policy and a permissions policy.
- **CORS** uses an explicit origin allow-list per environment. Reflecting an
  arbitrary origin MUST NOT be the default, even when credentials are excluded.
- **TLS 1.2 minimum, 1.3 preferred**, enforced everywhere.
- **Input validation** at every boundary against a generated schema (§4.1).
- **All queries parameterized.** String-concatenated query construction is a hard
  failure.
- **Startup validation**: every service declares its required configuration. It
  refuses to boot when a security-relevant value is missing or is a known
  placeholder.

### 12.1 Data subject rights as product features

These MUST be implemented as features, not as manual operations:

- **Rectification.** Every field of personal data a user supplied MUST be
  correctable by that user through an authenticated, server-validated endpoint.
  Where a field cannot be self-corrected, there MUST be a documented request path
  with a defined response window, and every operator-side correction MUST write an
  audit record with a reason.
- **Export completeness:** §5.7.
- **Erasure** MUST propagate to every store that holds the data: datastore,
  object storage, cache, analytics and any registered sub-processor.

### 12.2 Assurance cadence

- A vulnerability disclosure policy MUST be published, with a monitored contact
  and a stated response window.
- Dependency advisories MUST be triaged within the window declared in the Stack
  Profile.
- An independent security review or penetration test SHOULD be performed before
  first public release and at a declared cadence after that. Findings and their
  disposition are recorded.

---

## 13. Build, CI and release

### 13.1 Required gates

The CI platform and the tools are a `CHOICE`. Every pull request MUST run, and
MUST fail the build on:

1. Install from the committed lockfile in frozen mode
2. Codegen drift — regenerate every generated artifact and fail if the tree differs
3. Lint
4. Format check
5. Type check, where the track is statically typed
6. Unit tests
7. Integration tests against an ephemeral real datastore
8. Contract tests
9. Route-coverage tests — authorization and rate-limit declarations
10. Dependency scan
11. Secret scan, over the commits the run added, with full history nightly and on a config change (§12)
12. Layer-boundary check (§3.2)

Workflows MUST be path-filtered so a change to one surface does not rebuild
unrelated ones. Where a track's runners cost much more (macOS runners for iOS
builds), path filtering is mandatory, not an optimization.

CI cost SHOULD be kept down without dropping a gate. CI platforms bill per job,
rounded up to a whole unit of time:

- No job runs for much less than a minute when it could be a step in another job.
  A few-second check as its own job is billed as a full minute. This applies to
  runners billed per job-minute. On self-hosted runners a separate short job
  costs nothing and needs no deviation.
- A newer push to the same pull request cancels the superseded run. A run on the
  default branch is never cancelled, because a merged commit should never be left
  unverified.
- Draft pull requests skip CI until they are marked ready for review.
- Dependency installs are cached, and so are the task runner's results. Caching
  results is sound only because §2.2 requires every environment variable a task
  reads to be declared in the runner's configuration. Otherwise a cache hit can
  replay a result computed under different inputs.
- The slowest job sets CI wall time. A job or step that takes most of a run
  SHOULD get its own job, and a test step that can be split SHOULD run as
  parallel shards. Small steps stay together, because every job repeats setup.
  A project finds the dominant job from the slowest-job summary `ci_watch`
  prints when its runs complete (§13.6).
- A pull request SHOULD run only the expensive jobs (integration, browser) its
  change reaches. The project commits a map of areas to paths and jobs; a change
  under a shared path (the lockfile, root configuration, the CI itself), under a
  path in no area, or on the default branch runs everything. A
  documentation-only change runs none. A job the map leaves out is a planned skip
  and MUST NOT count as a failure. A job that cannot read the plan runs. A
  skipped area is only skipped, not tested, so the full suite SHOULD still run on
  the default branch on a schedule, and only when the default branch moved since
  the last successful scheduled run.
- A later push to a pull request MUST NOT rerun a job that passed on an earlier
  head of that pull request unless a commit since that head reaches the job's
  areas. Such a job is carried: it is skipped, counts as passed in the required
  check, and names the run that proved it. A release pull request runs everything
  on its first run only (DL-80). Every tracked file MUST belong to an area, the
  documentation paths or the explicit run-everything list; the pull request check
  fails and names any file that does not.
- Test shards SHOULD be balanced by measured seconds from a committed timings
  file, longest file first, rather than by file count. A file with no measurement
  weighs the median. The ts template ships this (`shard_balance.py`,
  `area_select.py`, a `plan` job, `nightly-full.yml`).

Which runners a workflow uses is a repository setting, not a value written into
each workflow, so a product can move between hosted and self-hosted runners
without editing its workflows.

A push run on the default branch MUST NOT repeat a suite that already passed.
If the pushed commit's tree is identical to the tree of a pull-request head
whose run of the same workflow passed, the default-branch run records that and
skips its jobs. Otherwise it runs in full. The comparison is by tree, except
that paths the workflow itself ignores (documentation, Markdown, apps tested by
their own workflows) may differ. A merge that differs from the tested head only
there skips too. A merge that changed anything else runs the suite. So does a
failure to decide.

**Build artifacts.** The CI platform MUST keep only the newest build artifact of
each name. A build artifact is any output a workflow uploads to the platform's
artifact store: an installer (an MSI, an APK), a bundle, a test or coverage
report. After every run of a workflow that uploads one, the older artifacts of
the same name are deleted. A scheduled sweep deletes any the per-run pruning
missed. So that pruning can tell kinds apart, an artifact's name MUST be stable
for its kind: `windows-installer`, never `windows-installer-1.4.2-run-812`. The
version and commit go inside the artifact. A build that must outlive the next
one (a release) is published as a release asset, not kept as an artifact.

A workflow that builds a shipped artifact (an installer, a bundle, a package, an
image) SHOULD be a workflow of its own. It runs only when a path that feeds it
changes, never for a documentation-only or record-only change, and it can
always be started by hand. The path filter is the cost control: a merge that
changed nothing the artifact is built from builds nothing.

These gates name no product except where a rule states a fact about GitHub.
A CI service other than GitHub Actions meets the same rule through its own adapter.

### 13.2 Promotion

**The three-tier promotion flow is not optional**, whichever host is chosen:
preview per ready pull request, staging on merge to the default branch, and
production on an explicit release action.

- Draft pull requests MUST NOT deploy a preview; agent branches are verified by
  the branch gate (§13.5), and only the one ready pull request (§13.6) gets one.

- Migrations run in the deploy pipeline **before** the new code is serving.
- Every deploy is traceable to a commit. Rollback is a documented, rehearsed
  procedure, not an improvisation.
- A deployment target that cannot provide an isolated per-PR preview MUST provide
  an equivalent pre-merge verification environment, and the substitution MUST be
  recorded in the Stack Profile.

**Stateful web clients constrain the deployment target.** A web client that holds
a persistent server-side session per connection requires sticky routing and
graceful connection draining on deploy. Where a product chooses that model, its
host MUST support both, and the release runbook MUST state what happens to
in-flight sessions during a deploy.

### 13.3 Mobile release

- Signing material MUST be stored reproducibly with a documented, **tested**
  recovery path. A lost Android upload key cannot be recovered.
- PR builds compile and run tests; they do not sign or distribute.
- Merges to the default branch produce an internal-track build automatically.
- Store submission is an explicit, triggered action, never automatic.
- Build numbers derive from CI run identifiers. Marketing versions are set
  deliberately. Both MUST be traceable to a commit.

### 13.4 Release coordination

The API MUST be deployed before clients that depend on new endpoints. Store
review controls mobile release timing, so the sequence is always
**additive API → web/admin → mobile submission**. A mobile binary MUST NOT depend
on an unreleased endpoint.

- Release assets (installers, packages, archives, SHA256SUMS entries) SHOULD carry
  the version in the file name, as DL-96 sets. CI build
  artifacts keep stable names (§13.1).

### 13.5 Branch gate

Every repository MUST ship a branch gate: one command that an agent or a person
runs on a branch before it is joined. The gate works against the merge base with
the branch it will join. It runs these steps:

1. Every guard test, whatever changed. A guard test scans the source or the
   specs as a whole (retired vocabulary, design rules, duplication ratchets,
   spec-note rules). If a guard is scoped by package, a change elsewhere can
   break it unseen.
2. The secret scan (§12) over the branch's new commits.
3. Type check of the changed packages and every package that depends on them.
4. Lint of the same set. It continues past a failing package, so one run
   reports every error.
5. Unit tests of the changed packages, then integration tests where the
   repository has them.
6. End-to-end tests, only when a user-facing app, or a package it renders,
   changed. The gate SHOULD run only the specs the change affects, through a
   committed map from specs to source paths. When there is no map, it runs the
   specs of the apps that depend on the changed package (from the workspace
   dependency graph). A change the map does not cover, or one to shared
   configuration or the API contract, runs them all. The ready pull request's CI
   always runs every spec.

The order is binding. The checks that take seconds or minutes and fail most
often (guards, type check, lint) come before the slow test steps, so a
time-limited branch gate always reaches them. Type check and lint are required steps
(the repository's gate configuration may name others). The gate MUST NOT skip
them because the time limit is used up, and the result's verifier MUST refuse a
result in which a required step is missing or was skipped for any reason other
than "nothing in its scope changed". A gate that spends its limit on tests before
lint lets a lint error reach pull-request CI, where one run costs a full suite.

A result is trusted only against the current head of the branch it joins. So the
gate fetches that branch before it computes the merge base. Only when the remote
cannot be reached does it use the local copy, and its result then says so.

Before the first step, the gate installs dependencies from the committed
lockfile in frozen mode. A lockfile that no longer matches the manifests then
fails the gate, not a later run. The gate stops at the first failed step
unless it is asked to go on. It has a time limit (30 minutes by default).
When the limit is reached, the running step is stopped with its child processes
and the result records a timeout. A gate that could not finish never passes.

A change to the task runner's configuration or the CI workflows widens the gate
to every package. A change to the lockfile widens it too, unless the lockfile
format lets the gate see which packages' dependencies changed (a per-package
lockfile, or a workspace lockfile with a section per package). In that case the
gate SHOULD treat those packages as changed. It widens only for a change it
cannot attribute to a package, such as one to the root package or to a transitive
resolution. A lockfile whose format the gate does not read widens as before.

The gate MUST write a machine-readable result: the head commit, the base commit,
each step with its outcome, and an overall pass. A result is trusted only when
its head is the branch's current head and its base is the current head of the
branch it joins. A claim in prose, such as a report saying "green", is not a
result. Results travel with the repository, never in pull-request comments.

A result gated against an older base SHOULD stay valid when that base is an
ancestor of the branch's current base and every commit in between touches only
inert paths. The repository declares the inert paths. The default is the
documentation directory, which already covers the project record when the
artifacts plugin is enabled. This way a branch is not gated again because a note
was merged. The ready pull request's CI still tests the real merge, which is why
this is safe. The check reports why it accepted the result, and a strict mode
keeps the exact-base rule.

The guard tests MUST also run as a pre-push hook, with the secret scan (§12). They take
seconds and catch the failures that otherwise reach pull-request CI. The hook
SHOULD also run type check and lint of the touched packages and their dependents.
The task runner's cache makes a repeat cheap, and a push that changes no package
(documentation only) skips them. For a branch pushed for the first time, the
hook compares with the branch it forks from (the nearest one), not with the
default branch, so it checks only what the push adds. Every scanner CI uses MUST
be installed by the repository's agent setup script, so the gate runs the
scanner CI runs.

### 13.6 Integration flow

- Each change is a branch named `<task-id>-<slug>` (the DELIVERYSPEC task-branch
  row), with a draft pull request into an integration branch. Drafts skip CI
  (§13.1); the branch gate is their check.
- Shared contracts (types, schemas, interfaces that several branches build on)
  are committed to the integration branch before parallel work starts.
- Branches join the integration branch through a merge script. It merges each
  branch in turn and stops at a conflict it cannot resolve. It then runs a light
  check on the joined head: the install from the lockfile, the type check and
  lint of every package any joined branch changed, and the fast guards of the
  pre-push hook. The join runs no test and no branch gate. It waits for no
  sandbox gate before the ready pull request and does not re-run a gate after a
  join fix. The ready pull request's first CI run is the one full run (§13.1); a later
  push runs only the jobs its changes reach and carries the rest. A project picks the
  steps in `gate.json` (`"join"` on a step, `join_guards`). The script can skip
  that check when the joined tree equals the tree of a joined branch head whose
  gate result is trusted for that head and the same base. It records the time of
  each step.
- When the last join is pushed, one ready pull request goes from the integration
  branch to the default branch. Its first CI run is the only full suite (§13.1),
  end-to-end tests included (§11.2). A fix push after a red run reruns the jobs
  that did not pass and the jobs its changes reach; every other job is carried. It merges when that run is green, never by a merge the host does by itself (DL-05; GitHub Actions adapter: `gh pr merge --auto`). The merger is set by DL-03.
- While that run is going, the train is frozen. A push to the branch the ready
  pull request comes from is refused until its CI has finished, passed or failed
  (so a fix goes forward), or the ready pull request is closed unmerged. When
  the host cannot be reached, the push is allowed with a warning. An explicit
  override allows the push and the running CI restarts. A branch that is late
  rides the next train.
- A branch that is not green when the ready pull request opens waits for the
  next one.
- Before the ready pull request opens, the merge script SHOULD warn when no online
  runner carries a label the workflows' jobs need (GitHub-hosted labels count as
  available). The CI watcher SHOULD warn about a job queued over ten minutes with
  no online runner for its labels. Both only warn: listing self-hosted runners
  needs administrator rights, and without them the check says it was skipped.
- CI is watched through the CI runs for the head commit, never through a
  pull request's check list, which can be read before the new run is listed.
- Branches MUST NOT edit a spec's version or change log (DOCSPEC R7.1). Each adds
  a change note naming the spec and the kind of change. The release folds the notes into
  the versions and change logs, so parallel branches do not conflict.
- When ready pull requests' CI runs on one shared Linux runner, the jobs that need
  no Linux (lint, types, boundary checks, and contract or unit tests that run on
  any OS) SHOULD run in parallel on another available runner. That runner can be
  a second self-hosted runner with its own label, or a hosted one. This way the
  jobs do not wait behind the Linux-only jobs (integration, end-to-end,
  packaging). Each workflow reads its runner labels from a setting (§13.1), so
  the split is a setting, not a rewrite.
- On shared or self-hosted runners, ready pull requests' CI SHOULD run one at a
  time. The next train waits for the run, not for a merge. A required runner label
  carried by one runner only is a single point of failure. Setup warns against it
  unless a fallback job exists.
- Once the ready pull request merges, the train is removed automatically. On the
  remote, this removes the integration branch, every branch joined into it and
  their gate-result refs. Locally, it removes their branches and the worktrees
  they were built in. A branch with an open pull request, a branch not merged,
  and a worktree holding uncommitted work are never removed. They are listed
  instead.
- Delivery log (SHOULD). Before the train is removed, the time each change
  finished, joined, started and ended CI and merged is collected from its
  branch. The deploy adds when it went live. A table of the time to live of
  each change, split into waiting, testing and queueing, is appended to the
  train's release notes. It is never committed to the default branch. A time
  that cannot be found is shown as unknown. A log that cannot be written
  (offline, no permission) never stops the cleanup or the deploy.

### 13.7 Packaged-program smoke test

A product that ships a packaged program (a single executable, an installer, an
app bundle or a container image) MUST have CI start the packaged form, not the
development server, and exercise every child process or worker it starts. CI
waits for a readiness signal (a log line or a health probe) from the program and
from each of those processes. CI MUST fail the build when one does not come up
within a stated time. The repository declares the list of signals, so adding a
worker means adding its signal. The process tree is stopped when the check ends,
whether it passed or not. This check exists for a program that starts but whose
worker never does. Such a program passes every unit test and breaks only when
packaged, where paths, bundled files and process launching differ from
development.

A product that ships no packaged program declares none, and the check has
nothing to start.

### 13.8 Guards for agent sessions

A session can forget or misjudge a rule it only reads. These guards refuse the
action instead. Each says why and what to do instead.

- **Suite times.** The repository declares its test suites in
  `scripts/delivery/suites.json`. Each entry has a name, the command of a full
  run, and how to run named cases only. `scripts/delivery/run_suite.py` runs a
  suite (all of it, or named cases) and records how long it took, per machine, in
  a git-ignored file. A suite is a **heavy suite** when its last full local run took over
  3 minutes, or when it has no local measurement yet. CI runs record their times
  the same way from the job's step times, kept apart from local ones.
- **Test guard.** A hook that runs before each shell command of an agent session
  MUST refuse (1) a full local run of a heavy suite, pointing to a run of named
  cases and to CI for the full run; and (2) a full local run of a suite whose
  last full run, local or in CI, passed on the same tree. A suite with no local
  measurement can be measured once with `run_suite.py --measure NAME`. The guard
  refuses `--measure` when a measurement under 30 days old exists. The guard
  recognises the suites by the commands declared in `suites.json`, whether they
  are typed directly or through `run_suite.py`.
- **Change notes at commit.** The pre-commit hook runs the change-note check
  (§13.6) on staged changes. A version or change-log edit off an integration branch
  is refused at commit time, not in CI. The check takes under 2 seconds and does
  nothing in a repository with no change-note settings.
- **Ready pull requests.** A hook before a pull request is opened or marked ready
  (GitHub Actions adapter: `gh pr create`, `gh pr ready`) MUST
  refuse a ready (non-draft) pull request whose head branch is not an integration
  branch (by default `*-integration`). Draft pull requests from task branches
  stay allowed.
- **Join without a gate config.** The merge script of §13.6 MUST work in a
  repository with no branch-gate configuration. It joins, says the gate is not
  configured, and records that no gate ran, instead of stopping.
- **Rules name their check.** Every rule line in a rule file shipped to projects
  ends with a tag: `<!-- check: <path> -->` naming the file (and, after `#`, the
  function or step) that enforces it, or `<!-- advice -->` when no machine can
  check it. A test fails on an untagged line and on a check path that does not
  exist. A new rule therefore ships with its check or says plainly that it is
  advice.

---

## 14. Performance budgets

| Surface | Budget |
|---|---|
| API p95, typical read endpoint | ≤ 200 ms server time |
| API p95, session validation | ≤ 10 ms |
| Web LCP (p75, mobile field data) | ≤ 2.5 s |
| Web INP (p75) | ≤ 200 ms |
| Web CLS (p75) | ≤ 0.1 |
| Mobile cold start to first meaningful content | ≤ 2 s on a mid-range device |
| Job queue age (p95) | ≤ 60 s for interactive-adjacent jobs |
| API response payload | ≤ 50 KB uncompressed, per response |
| Datastore round trips | ≤ 3 per hot-path request handler |
| Cold start (p95), where the runtime has one | ≤ 1 s to first byte |
| Web initial bundle | Declared per app, enforced in CI |

Budgets are **measured, not assumed**. Regressions fail the build where a gate
exists. Where no gate exists, they are triaged.

The web field-data budgets require **first-party collection**, because §10.3
rules out any analytics pipeline that cannot be consent-gated. Reporting field
vitals to the product's own ingestion endpoint is required work, not an optional
extra.

---

## 15. Configuration and secrets

- Every service declares its required configuration in **one schema** and
  validates it at startup. It fails loudly and immediately on anything missing,
  malformed or left at a placeholder value.
- **Three tiers** (preview/dev, staging, production) have separate credentials
  for every external service. A single credential shared across tiers is a defect.
- Secrets live in the platform's secret storage and are never committed. An
  example environment file documents every variable with a description and
  whether it is required. It **MUST contain no real values**.
- Local development values MAY live in a git-ignored environment file. They MUST
  NOT be production credentials.
- Mobile builds get a generated configuration file per scheme or flavour (API
  base URL, environment name, feature toggles). **Mobile binaries MUST NOT contain
  server secrets**. Anything in an app bundle is public.
- Every key is versioned. Rotation is zero-downtime and has a documented
  runbook.
- A dedicated secret manager MAY be adopted. It is not required.

---

## 16. Documentation

- **DOCSPEC** (`luismc-docs`, `references/docspec.md`) binds where each document
  lives and how it is kept true. This section does not restate it. Every product
  MUST follow DOCSPEC's layout (`docs/` split by reader question, one folder per
  feature with `spec.md`, `docs/docs.json`, a generated `docs/index.html`) and run
  its checks (`docs_check.py`).
- A replaced doc is deleted, not archived; git keeps its history. A product
  needs no `docs/archive/` folder. Agent work docs: DOCSPEC R10.1. Decisions:
  DOCSPEC R11.1. `AGENTS.md`: DOCSPEC R10.5.
- Every product MUST carry: its Stack Profile (§18), the DOCSPEC overview pages
  and an architecture overview, a local-setup guide (`docs/guides/`) that works
  from a clean machine, and operational runbooks (`docs/guides/runbooks/`).
- A product MUST NOT carry a copy of this specification (§2.1).
- Comments MUST explain *why*, including known residual limitations.

---

## 17. Non-goals

These are outside the default architecture, so a product does not drift into one
without a decision. Each is a **deviation that needs its own design**, not a
prohibition:

- **Microservices.** One API, one worker, one datastore per product until there is
  a measured reason otherwise.
- **Bidirectional realtime data channels** (§7.7).
- **Full offline-first local databases with bidirectional sync** (§9.8).
- **Sharing UI component code across web and native.**
- **More than one API contract format in a product** (§4.1).

Two items that were non-goals in 4.x are **no longer** non-goals, because 5.0.0
stopped grading technology:

- **Self-hosted infrastructure** is now a `CHOICE`. The obligations that made it
  costly (backups, PITR, restore drills, uptime checks that survive the host's
  own outage) are stated as requirements in §5.5 and §10.1. They apply to managed
  and self-hosted alike.
- **Cross-platform UI frameworks** are now a `CHOICE`. A product that adopts one
  still owes §1's thin-client doctrine, §4.1's generated client, §9.6's
  localization and §9.8's mobile behaviour rules in full.

---

## 18. The product Stack Profile

Every product MUST carry a Stack Profile at `docs/architecture/stack-profile.md`
(a cross-feature normative document, DOCSPEC R5.1) recording:

1. **`STACKSPEC` version** implemented.
2. **Track and selections** — every `CHOICE` this spec defers: language and
   runtime, web framework, API framework, datastore engine and host, data-access
   library and migration tool, cache, queue substrate, object storage, mail
   provider, error tracker, hosting platform, CI platform, package manager and
   task runner, lint/format/test tooling.
3. **Exact pinned versions** of every framework, runtime and toolchain named
   above.
4. **Minimum supported OS versions** for each client surface, with a review date.
5. **Environment inventory** — every tier, its URLs, its datastore, its secrets
   scope.
6. **Provisioning ledger** — for each external service, whether dev and
   production credentials exist, where they are stored, and who owns them. Values
   are never recorded here.
7. **Data-collection inventory** (§9.7), or a pointer to it.
8. **Data residency** — the processing region of every vendor in the register
   (§10.4), the jurisdictional boundary the product commits to, and the legal
   basis for any cross-border transfer.
9. **Resilience** — RPO, RTO, PITR retention, backup retention, and the date of
   the last successful restore drill (§5.5).
10. **Classification and retention** — a pointer to the machine-readable field
    classification and the per-table retention declarations (§5.7).
11. **Queue economics** — substrate, drain schedule, batch size, and the
    resulting steady-state load (§7.3).
12. **Certificate-pinning decision** per mobile platform, with rationale and, if
    pinning, the rotation procedure (§9.8).
13. **Assurance cadence** — dependency-advisory triage window and security review
    schedule (§12.2).
14. **Capability gaps** — every place a `CHOICE` could not supply a capability
    this spec requires, and the compensating control adopted (§0.4). Specifically:
    non-transactional enqueue (§7.2), absent datastore constraints (§5.2), absent
    PITR (§5.5), absent statement timeouts (§5.6), absent per-PR previews (§13.2).
15. **Deviations** — every `SHOULD` not followed and every `MUST` waived, each
    with a reason and a named approver.

A `CHOICE` recorded in item 2 is **never** a deviation. Item 15 is only for
graded clauses, which keeps the deviation register meaningful.

---

## 19. Conformance checklist

Every item is checkable regardless of stack.

**Repository and layering**
- [ ] Package manager and task runner versions pinned; CI installs frozen
- [ ] Uniform task vocabulary across workspaces; one root command builds everything
- [ ] Layer boundaries declared and enforced by a failing CI check
- [ ] `core` imports no framework, no I/O, no environment, no clock
- [ ] No web framework imported inside any shared module
- [ ] Client apps import no server module
- [ ] Every external SDK confined to exactly one adapter module
- [ ] No circular module dependencies
- [ ] No copy of this spec in the repository

**Contract**
- [ ] One committed contract document is the source of truth; its format has generators for every client language
- [ ] A client generated and committed for every client surface; CI fails on drift
- [ ] Request validation and response types generated from the contract
- [ ] Breaking-change check against the previous released contract
- [ ] Explicit `/vN` path versioning with declared sunset dates
- [ ] Client platform and version header recorded on every request
- [ ] Minimum-client-version refusal implemented and rendered by every client
- [ ] Single error envelope with stable codes; all lists paginated with a hard cap
- [ ] Idempotency keys accepted on every mutating endpoint
- [ ] Every endpoint declares a rate-limit bucket; undeclared endpoints fail the coverage test
- [ ] Cacheability declared per endpoint; default `no-store`; public data served from the edge
- [ ] Text responses over 1 KB compressed; payload budget enforced
- [ ] Conditional requests on large or concurrently-edited resources
- [ ] No internal detail in production errors, asserted by a test
- [ ] No handwritten HTTP calls to product endpoints in any client

**Data**
- [ ] Driver supports the transaction semantics §5.3 requires on write paths
- [ ] Connection strategy matches the execution model; acquisition timeout set
- [ ] Multi-record writes atomic; no read-modify-write without transaction or conditional
- [ ] No external I/O inside an open transaction
- [ ] All query predicates indexed; domain invariants enforced by the engine or a recorded chokepoint
- [ ] Migrations ordered, reversible-or-justified, lock-protected, applied by a runner, tested on non-empty data
- [ ] Destructive changes sequenced across deploys
- [ ] Migrations run under a separate, more privileged role
- [ ] Three tiers with separate datastores and credentials
- [ ] Integration tests run against an ephemeral real instance of the chosen engine
- [ ] Statement timeout or client-side deadline enforced
- [ ] ≤3 round trips per hot-path handler; no waterfalls; no N+1
- [ ] Aggregation and filtering pushed down; named fields selected
- [ ] PITR or a documented equivalent; backups encrypted; restore drill performed and dated
- [ ] RPO and RTO declared; restore runbook replays the erasure suppression list
- [ ] Every field classified; every table has declared retention, enforced by a job
- [ ] Encryption at rest on datastore, object storage and backups; `secret` fields encrypted at the application layer (a one-way hash meets this, §5.7)
- [ ] CI fails on an unmapped field or a table missing retention
- [ ] Every table with principal-owned PII is in the export or explicitly excluded
- [ ] Application role holds no update/delete on audit records

**Jobs and integrations**
- [ ] Enqueue atomic with the originating write, or an outbox with a relay
- [ ] Job contract independent of substrate and trigger
- [ ] Atomic claim; backoff with jitter; attempt cap; dead-letter that alerts; stuck-job recovery
- [ ] Every handler idempotent, typed, individually invocable, observable, alerting
- [ ] Where the queue is polled: claim-predicate index, bounded batches, empty-drain backoff, terminal rows pruned
- [ ] All §7.4 required jobs implemented
- [ ] Trigger endpoints authenticated with a constant-time secret comparison
- [ ] Fan-out concurrency bounded; listeners and timers cleaned up
- [ ] Mail feedback (bounce, complaint) authenticated and feeding a suppression list
- [ ] All mail enqueued, never inline; templates escape interpolated values
- [ ] Storage behind an adapter; signed-URL uploads; server-side content sniffing
- [ ] Large uploads, downloads and exports streamed, never buffered whole
- [ ] Object deletion invalidates CDN cache
- [ ] No party outside the sub-processor register holds device tokens; tokens pruned on rejection; no PII in payloads
- [ ] Every outbound call has a timeout, capped jittered backoff, circuit breaker and connection reuse
- [ ] Each dependency has a declared, tested degraded behaviour
- [ ] User-supplied URLs: allow-list, private-range checks after DNS and after redirect, no auto-redirect, size and time caps

**Caching**
- [ ] Nothing exists only in the cache; everything read back is schema-validated
- [ ] Failure policy declared per use; credential rate limits fail closed
- [ ] Keys namespaced by product and environment; user-derived entries enumerable for erasure
- [ ] Invalidation explicit on write; every entry has a TTL
- [ ] In-process caches bounded with an eviction policy
- [ ] Per-request memoization prevents duplicate queries within one request

**Clients**
- [ ] Design tokens generated per platform from one source; CI fails if stale
- [ ] No hardcoded colors, spacing, fonts or durations on any platform
- [ ] Authorization enforced by the API, not by client route guards
- [ ] No secret reachable from client code, enforced by a build-time check
- [ ] Server state through a dedicated layer where the client holds state
- [ ] Polling intervals declared, paused when hidden, backed off on failure
- [ ] Assets shared, subset, budgeted; no duplicated font sets
- [ ] Non-critical components code-split; modern build target; no legacy polyfills
- [ ] Unknown fields and unknown enum values tolerated by every client
- [ ] No hardcoded user-facing strings; shared localization key namespace
- [ ] Offline: marked-stale read cache, persistent bounded write queue, idempotency keys, server-resolved conflicts
- [ ] Credentials in hardware-backed platform storage, excluded from backups
- [ ] Deep links verified, allow-listed, single-use, with web fallback
- [ ] Sensitive screens masked in app switcher and excluded from screenshots
- [ ] Cleartext HTTP disabled on mobile; pinning decision recorded
- [ ] Accessibility baseline met across surfaces

**Observability**
- [ ] Error and crash reporting on every deployable and client surface
- [ ] `correlationId` generated client-side, propagated through API and jobs into every log and error
- [ ] Structured logs with a fixed field set
- [ ] Metrics and alerts with named owners for the required thresholds
- [ ] Uptime checks survive an outage of the infrastructure they watch
- [ ] Redaction utility applied at every logging boundary, including mobile breadcrumbs, with a test
- [ ] Declared event schema; no analytics pipeline that cannot be gated on server-side consent
- [ ] Every event classified strictly-necessary vs non-essential
- [ ] Non-essential events blocked before consent, enforced at ingestion; withdrawal immediate
- [ ] Analytics data covered by erasure, export and the collection inventory
- [ ] Sub-processor register complete, with region and DPA/BAA status per vendor
- [ ] Error tracker in the register, retention configured, covered by erasure and export
- [ ] New outbound data flows require a register entry in the same change

**Testing and CI**
- [ ] Contract tests across server and every client, failing on drift
- [ ] Unit tests for `core` and service logic
- [ ] Integration tests on an ephemeral real datastore
- [ ] Route-coverage tests for authorization and rate-limit declarations
- [ ] A suite finding zero tests fails rather than passes
- [ ] All twelve §13.1 gates present and failing the build
- [ ] Secret scan covers the added commits of each run, full history nightly and on a config change, and a range scan fails closed to full history (§12)
- [ ] Workflows path-filtered; expensive runners not used on unrelated changes
- [ ] CI cost kept down (SHOULD): no sub-minute job that could be a step, superseded PR runs cancelled but never default-branch runs, drafts skip CI, installs and task-runner results cached; a dominant job or step split into its own job or parallel shards
- [ ] Default-branch push runs skip a tree a pull-request run already passed
- [ ] Only the newest build artifact of each name is kept; artifact names stable per kind
- [ ] Artifact-building workflows run only when their inputs change, never for docs-only merges, and can be started by hand (SHOULD)
- [ ] A packaged program is started by CI in its packaged form and every worker it starts must report ready, or the build fails (§13.7)
- [ ] End-to-end tests of critical web journeys gate the ready pull request; flaky specs quarantined, never retried until green
- [ ] Branch gate: dependents type-checked and linted with every error reported, guard tests always run, secret scan, E2E only when a UI app changed
- [ ] Branch gate installs from the lockfile in frozen mode first, stops at the first failure, and has a time limit
- [ ] Gate results machine-readable and trusted only against the current head and base
- [ ] Guard tests and secret scan run as a pre-push hook; the agent setup script installs every scanner CI uses
- [ ] Integration through a merge script and one ready pull request; CI watched by commit
- [ ] A merged train's branches, gate-result refs and worktrees removed automatically
- [ ] A delivery log (time to live per change: waiting, testing, queueing) appended to the train's release notes, never committed (SHOULD)
- [ ] Three-tier promotion; migrations before serving; rollback documented and rehearsed
- [ ] Release order enforced: additive API → web/admin → mobile submission
- [ ] Mobile signing material stored reproducibly with a tested recovery procedure

**Configuration and compliance**
- [ ] One config schema per service, validated at startup, refusing placeholder secrets
- [ ] Separate credentials per tier; example env file complete and value-free
- [ ] Mobile config generated per scheme; no server secrets in any binary
- [ ] Security headers, explicit CORS allow-list, TLS enforcement
- [ ] All queries parameterized
- [ ] Data-collection inventory is the single source for privacy artifacts
- [ ] CI fails on undeclared collection or stale generated artifacts
- [ ] Performance budgets declared and measured; web field vitals collected first-party
- [ ] Self-service rectification of user-supplied PII; operator corrections audited
- [ ] Erasure propagates to every store and sub-processor
- [ ] Vulnerability disclosure policy published; triage window and review cadence declared
- [ ] Stack Profile complete: all `CHOICE`s recorded, all capability gaps recorded, all deviations approved

---

## 20. Governance

- Semantic versioning. **A new `MUST` is a major version only when it breaks a
  conforming product.**
- Promoting a `CHOICE` to a `SHOULD` or `MUST` is always a major version: a
  promotion always grades products that were conforming. Naming a vendor
  anywhere in this document is a defect, not an edit.
- Products record the `STACKSPEC` version they satisfy in their Stack Profile.
- A conflict between a product's needs and this spec is resolved by a recorded
  deviation with a named approver, not by silent divergence.
- Old versions are in §0.1 and git.
- This spec answers the question "what makes a product of ours correct?" When
  reality outgrows it, the spec changes. The codebase does not quietly drift
  ahead of it.
