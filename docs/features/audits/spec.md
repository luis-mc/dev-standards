---
id: audits
title: Audit skills (luismc-audits)
apps: [luismc-audits]
topics: [audits, models]
status: live
version: 0.5.0
owner: agents
type: reference
code:
  - claude/plugins/audits/**
  - claude/plugins/project-setup/tests/test_model_profiles.py
last_verified: 2027-01-02
---
# Audit skills (luismc-audits)

## 1. In one paragraph

`luismc-audits` has five skills that review a repository and write a severity-ranked report: `security-audit`, `performance-audit`, `compliance-audit`, `ci-optimization-audit` and `dead-code-audit`. They find and report. They never change application code. A person triages the findings before any fix.

## 2. Why

A review before a release, or of an inherited codebase, needs the same checklist each time. It needs findings a person can rank. Fixing in the same pass hides what was wrong and skips triage.

Goals:

- A fixed checklist per audit, mapped to named frameworks.
- Every finding backed by a real path, a measurement or a calculation.
- Output a person (or the [architect agent](../agents/spec.md)) can rank.

Non-goals: fixing findings, and legal advice. The compliance audit states that it is an engineering review.

## 3. How it works

```mermaid
flowchart LR
  u[User runs an audit skill] --> p[Process: read code, trace, verify]
  p --> k[Checklist sections]
  k --> o[Severity-ranked report]
  o --> t[Human triage]
  t -.->|optional| a[architect agent]
  t --> x[Separate fix task]
```

1. The user runs `/luismc-audits:security-audit`, `/luismc-audits:performance-audit`, `/luismc-audits:compliance-audit` `/luismc-audits:ci-optimization-audit` or `/luismc-audits:dead-code-audit`.
2. The skill follows its Process section. It reads the code, verifies each candidate and drops what it cannot show. The security, performance, compliance, CI and dead-code skills run their script first and judge only its output.
3. It walks its checklist.
4. It writes the report in its Output Formatting shape. It ranks the findings by its severity rubric.
5. A person triages. Fixing is a separate task.

| Skill | Checklist covers | Frameworks named |
|---|---|---|
| security-audit | scanner results and fixed rules (script), then authorization, tenant isolation, business logic, sessions, logging (model pass), stack items only when the stack is detected | NIST SP 800-53, FedRAMP High, DoD IL6, SOC 2, ISO 27001/27040, NIS2 |
| performance-audit | round trips in loops, unbounded queries, pools, timeouts, retries, foreign-key indexes, held transactions, polling, blocking IO, caches, assets and scripts (script), then indexes on filter columns, cross-function round trips, budgets, memory and rendering (model pass) | Core Web Vitals, execution plans |
| compliance-audit | evidence per control: data inventory, erasure, export, consent, audit trail, retention, encryption, access control, processors, incident handling, and accessibility patterns (script), then server-side enforcement (model pass). Evidence, never a verdict | GDPR, CCPA/CPRA, HIPAA, SOC 2, NIST, FedRAMP, NIS2, WCAG 2.2, Section 508 |
| dead-code-audit | names no shipped entry point reaches, names only tests reach, files nothing connects, suppressions that hide them (script), then the model's check of each finding | tool documentation (vulture, knip, deadcode, rustc lints, Roslyn IDE0051 and IDE0052) |
| ci-optimization-audit | time per job, duplicate runs and tests, caches, idle tests, e2e page loads and browser use | GitHub Actions run data, tool documentation |

## 5. Functional requirements

**R5.1** — The plugin ships exactly five skills: `security-audit`, `performance-audit`, `compliance-audit`, `ci-optimization-audit`, `dead-code-audit`.

**R5.2** — Each skill states in its text that it reports and does not remediate.

**R5.3** — Each skill has a process, a severity rubric, a checklist or framework mapping, and a report format. The security, performance and compliance audits' process is the five steps of R5.14.

**R5.4** — Each skill runs on `opus` at `medium` effort. Its front matter matches its model-profile row: see [models](../models/spec.md) R5.1.

**R5.5** — The performance audit states no gain without a measurement, or a calculation with its inputs. A finding with neither is marked `unmeasured` and names what to measure (R5.38).

**R5.6** — The compliance audit requires proof that enforcement happens on the server, not only in the interface.

**R5.7** — The CI audit gives each finding a saving in seconds, marked measured (with a run id) or estimate, and a coverage risk. It never proposes a saving that drops a guard, security, data-safety, installer, release or regression test. It changes nothing.

**R5.8** — `scripts/ci_audit.py` does the collecting for a CI audit: run times from `gh api` and rule checks on files. It is read-only, uses the standard library and `gh` only, caps its API calls, says what it could not collect, and works with no gh access. The skill reads its short output and judges.

**R5.9** — The script gives each finding a severity P0 to P3. A measured finding gets it from its share of the workflow's critical path: over 25% is P0, 10% to 25% P1, 3% to 10% P2, under 3% P3, and off the critical path P3. An unmeasured finding gets a fixed severity for its rule. A double compile is never above P2. Findings are ranked by severity, then seconds, so a measured 1 s item never tops a serious unmeasured one.

**R5.10** — The script reads test code with comments and string literals blanked. It skips fixture folders and lists findings under template or example folders apart, not ranked. An OS-matrix finding is silenced only by a platform branch in product source, not in tests, tooling, strings or comments.

**R5.11** — The script reports fixed sleeps in tests (`waitForTimeout`, `setTimeout` waits, `time.sleep`, `thread::sleep`, `Task.Delay`) as a rule of its own, with the declared seconds summed per file and in total. A sleep marked `test-cost: allow` is left out.

**R5.12** — `--reports DIR` reads JUnit XML and Playwright or Vitest JSON and lists the slowest tests with seconds. The `gh` calls run in parallel with a bound, and the output order does not depend on which call ends first. The default JSON path holds the repository name.

**R5.13** — The CI audit skill runs the script first and judges only its output. It reads files only for the findings the script lists and for check 8. It reports measured times only. It has a short list of changes it does not propose.

**R5.14** — The security audit is a mix of five steps. Collect: `scripts/security_audit.py` runs scanners and its own rules and prints one compact result. Judge: the model reads only the listed findings. Discover: one model pass, capped in files and scope, on what rules cannot express. Ratchet: a confirmed discovery becomes a rule in the audited project. Baseline: reviewed findings are recorded there. The script uses the standard library only and opens no connection itself. The performance and compliance audits use the same five steps.

**R5.15** — Each finding has a stable ID made of its rule, its file and a hash of its snippet, with no line number, so moved code keeps its ID. Findings are in a fixed order (severity, rule, file, ID), the text output is bounded (default 40 findings, 16,000 characters, with a count of what was cut), and each finding carries its snippet. The same input gives the same output. Secret values are cut out of every snippet as `<redacted:LENGTH>` before it is hashed, printed or saved.

**R5.16** — The scanners are gitleaks, `cargo audit` or `cargo deny`, govulncheck, `pnpm audit` or `npm audit`, `dotnet list package --vulnerable`, and Opengrep or Semgrep CE. A scanner that is not installed, does not apply, is turned off or fails is listed as such. It is never counted as clean, and the report says so. The script installs nothing, does not use Semgrep registry rules (Semgrep runs only on `.audit/semgrep/`, with metrics off) and does not use Trivy. The report names each scanner that contacts a network and what it sends. No scanner sends source code. `--offline` skips those that use a network.

**R5.17** — The script holds built-in rules in `rules/security.json` for what is cheap and precise. Each rule has a severity, a message, a framework mapping and a sample that must match and one that must not (`tests/fixtures/security_rule_samples.json`). Non-secret rules skip comment lines and test files, and the count skipped is shown. Fixture and dependency folders are not scanned.

**R5.18** — `--discover` lists at most 20 files (150,000 bytes) for the model pass. The script picks them by path and content markers for routes, auth and data access, in a fixed order, so the scope is the same each run. The model does not widen it. A stack item applies only when the script's `stack:` line names it.

**R5.19** — Ratchet: `add-rule` writes one rule to `.audit/security-rules.json` in the audited project. It refuses an id that is not `proj-NAME`, a rule that does not compile, a rule that misses the sample line or finds nothing in the named file, and a rule with more than 25 hits. A bad project rule found later is listed and skipped, and the run goes on.

**R5.20** — Baseline: `.audit/security-baseline.json` holds reviewed findings by ID with a status (`confirmed` or `dismissed`), a reason, and the rule, file and severity at review time. An entry with no reason hides nothing. Later runs report only new or changed findings. A finding is changed when its severity moved, or when it has the rule and file of an entry whose ID no longer matches. Entries no longer found are counted as stale.

**R5.21** — The security skill changes no application code. It writes only the two files of R5.19 and R5.20, and only after the user agrees: the script writes nothing without `--yes`, and writes sorted JSON inside `.audit/` only.

**R5.22** — The parts all collectors share are in `scripts/audit_common.py`: file walk, finding format and IDs, redaction, bounded output, scanner runner, baseline, rules loader, scope picker, the text report, the `scan`, `baseline` and `add-rule` command line, and stack detection. It has no security, performance or compliance rules. The performance and compliance scripts use it (R5.37, R5.40, R5.42).

**R5.23** — The script checks builds per job, not per workflow. It flags a build step that no later step of the job runs, ships or saves (P1; a lint, typecheck or audit job without a cache is decided by rule, any other job is tagged judgment). It flags a workspace-wide build in a test job (P2), and says which programs the tests need is not decided by rule unless the test setup builds them itself. It flags each job that compiles Rust or Go and restores no build cache (P1), and jobs that build the same thing with cache keys that differ or lack a `shared-key` (P2, judgment). A job that calls a reusable workflow is listed as not read. No such finding states a saving unless a measured step time is joined to it.

**R5.24** — With run data, the script lists per job the steps whose median is over 60 s, and for each the other jobs that run a step of the same name. Matrix children and a reusable workflow called from another file count as one job. The list carries no verdict: the model asks whether each step is needed, cached or duplicated.

**R5.25** — A run whose every job was skipped (a label gate) is reported as a P3 finding of its own and is not counted as a duplicate run. The script fetches the jobs of duplicate candidates for this, at most 8 extra calls, and lists the runs it could not check. A finding that the rules cannot decide carries `decision: judgment` in the JSON and the tag `[judgment]` in the text.

**R5.26** — The skill says to measure seconds per test module before proposing to move tests to another runner OS, and to report all-skipped runs as harmless, not as duplicates.

**R5.27** — A unit test must not need a browser. The script reports a test file in a unit test project that imports `@playwright/test`, `playwright` or `puppeteer`, or calls `chromium`, `firefox` or `webkit` `.launch` (P1, rule `browser-in-unit-test`). Unit or e2e comes from the runner configs (test directories, include and exclude globs, projects), not from the file name. A file that a unit and a browser runner both pick is a judgment finding, and a file no config covers is listed apart. The fix is to assert on the rules or the markup without a browser, or to move the test to e2e. The fix is never to install a browser in the unit job: the test can pass on a persistent runner by a leftover browser cache and fail on a fresh one. The skill adds this as check 14.

**R5.28** — `dead-code-audit` follows the same design as the security audit. `scripts/dead_code_audit.py` collects and ranks with no model. The skill runs it first and judges only its short output. Each finding has a severity P0 to P3, a file, a line and a stable ID. It reuses `scripts/audit_common.py` (file walk, finding format, scanner runner, baseline, bounded output). It changes and deletes no code. Every audit script prints UTF-8 with undecodable characters replaced (set once in `audit_common.py`), so a piped cp1252 stdout on Windows never crashes on non-Latin text in a finding.

**R5.29** — Reachability starts from shipped entry points: binaries (Go `main`, Rust `main.rs` and `src/bin`, .NET `Exe` and web projects), exported APIs of published packages (a Rust lib crate without `publish = false`, an npm package that is not private, a .NET package, a Go module with no `package main`, a Python `__all__`), app routes and framework files, CLI and hook manifests (`pyproject` scripts, `package.json` scripts and `main`, `hooks.json`, `SKILL.md`), and script paths named in CI workflows, Makefiles and shell scripts. Tests are never an entry point, with one Rust exception: a function that carries a test attribute (`#[test]`, `#[tokio::test]` and the like) and the methods of a zbus `#[interface]` impl are entry points. Files in `templates/` and `assets/` folders count as shipped: what they call is live and they are not judged.

**R5.30** — Three finding classes: `dead-symbol` (no entry point and no test reaches the name), `tested-only` (only tests reach it: tested, no production caller, its own class), and `unconnected-file` (no symbol of the file is reached and nothing names the file). A symbol inside a dead class is not listed apart.

**R5.31** — Two more rules flag what hides dead code. `blanket-allow`: a Rust crate-wide `#![allow(dead_code)]` or `unused` and the same in Cargo settings; a Go `lint:file-ignore U1000` or `nolint:unused`; a .NET `#pragma warning disable` of IDE0051, IDE0052, CS0169 and like codes, or the same in `NoWarn`, `.editorconfig` or an assembly `SuppressMessage`; a TypeScript file-wide `eslint-disable no-unused-vars` or `@ts-nocheck`, `noUnusedLocals: false` and a wide knip `ignore`; a Python `# ruff: noqa` or `flake8: noqa`, and F401 or F841 in an `ignore` list. Project-wide is P2 and file-wide is P3. `hidden-by-pub` (P2): an unpublished Rust lib crate with `pub mod`, where rustc cannot warn about an unused `pub` item. With a crate-wide allow in the same crate, `blanket-allow` is P1.

**R5.32** — Stacks: Go, Rust, .NET, TypeScript, Python. The script uses an installed tool only at a pinned version: vulture 2.x, `deadcode` (Go), knip 5.x or 6.x, cargo 1.80 or later (`cargo check` with `--force-warn dead_code`, which shows what a crate-wide allow hides). It never installs a tool and opens no connection (`--offline`, `GOPROXY=off`). Tools that run project code (cargo, knip, deadcode) are skipped by `--no-build`. A tool result whose file lies outside the repository (a third-party crate from the cargo registry, an absolute path elsewhere) is dropped, so only our own files are counted. A tool that is missing, unpinned or failing is listed as not run, never as clean. Without a tool the rules run alone, and the output says what was not checked. .NET has no tool adapter.

**R5.33** — No finding is certain. Rules work on names, so a name used anywhere counts as used: the list misses dead code and does not invent it. A finding is `suspected` (P3) when dynamic use may explain it: a name in a string, an attribute or decorator, reflection or a dynamic call in the file, plugin discovery in the folder, a public name of an installable package or a Go package outside `internal/`, or a tool that does not list it. Otherwise it is `likely` (P2). The output says so and gives the reason. Names a framework calls by convention (`String`, `Dispose`, `main`) are entry points. Methods of a class with a base class count as used when the class is.

**R5.34** — `.audit/dead-code-baseline.json` holds reviewed findings by ID (status `confirmed` or `dismissed`, a reason). IDs hold no line number, so moved code keeps its ID. A renamed symbol shows as `changed`. The `baseline` command writes only with `--yes`, and only into `.audit/`.

**R5.35** — The text output is bounded and the same on each run. Findings print by severity. Four or more `suspected` findings of one rule in one file print as one line. The JSON keeps each one.

**R5.36** — The audit scripts stay sound on a large repository. Reachability uses a work list, so a call chain thousands deep cannot hit the recursion limit. The file walk reads at most 5000 files (`--max-files N` changes it) and skips `.delivery` folders, which hold generated install copies. When the cap is hit, the dead-code report opens with a loud line, every finding is `suspected` with the reason "file cap hit" (a name used only in a skipped file looks dead), and the security and CI reports open with a partial-scan line. A tool is found on PATH first, then in `CARGO_HOME/bin` and `~/.cargo/bin` (cargo), or in `GOBIN`, each `GOPATH` `bin` and `~/go/bin` (Go tools). It is then run by its full path.

**R5.37** — `performance-audit` follows R5.14. `scripts/performance_audit.py` collects and ranks with no model: its own rules in `rules/performance.json` (a sample that must match and one that must not, in `tests/fixtures/performance_rule_samples.json`), block checks, and ruff when installed (PERF and ASYNC rules, `--isolated`). The skill runs it first and judges only its output. Findings use the IDs, order and bounds of R5.15. The report says what was not checked. It reuses `audit_common.py`, and changes no code.

**R5.38** — The performance script measures nothing. Its output says so at the top, and no rule or message states a saving, a percentage or a time. Each rule names what to measure (EXPLAIN, a profile, a bundle analyzer). The skill marks a finding `measured` only when it quotes the command and its output, `calculated` with its inputs, else `unmeasured`.

**R5.39** — The performance script checks: a query or HTTP call inside a loop or comprehension (`n-plus-one`, `http-in-loop`; a fixed short list, a `while` loop, a test file and a one-off folder are not judged); three or more independent awaited calls in a row (`sequential-awaits`, a call that uses an earlier result is not counted); a query with no limit (SQL, Prisma, Mongoose, Django, SQLAlchemy, gorm, EF); a network call inside a transaction; a loop that queries then sleeps (`db-polling`); a retry with no cap or no backoff; a client or pool with no timeout or a default size (pg, mysql, SQLAlchemy, Hikari, Go `sql.Open`, `requests`, `urlopen`, Go `http`, axios, `HttpClient`); a foreign key with no index (Prisma, SQL, Drizzle, SQLAlchemy); blocking file calls in request code; a module-level cache with no eviction; timers and listeners never removed; `SELECT *`; row locks; `Promise.all` over a list; eager imports of large libraries, runtime CSS-in-JS, polyfills, blocking scripts, images with no size, remote CSS imports; committed images and fonts over a size. Two project signals (`no-compression-signal`, `no-cache-signal`) say only that none was found in the files read.

**R5.40** — `compliance-audit` follows R5.14. `scripts/compliance_audit.py` collects evidence per control from `rules/compliance.json`: rules (risk patterns), controls (signals) and implications. It runs checkov when installed and the project has Terraform or a Dockerfile (`--skip-download`; the report names that it may contact its vendor). The skill runs it first and judges only its output. Output bounds follow R5.15.

**R5.41** — A signal shows a pattern in code. No signal shows only that none was found in the files read. The script and the skill never say that a project complies with, or breaks, a framework. The output opens with that statement and ends with what was not checked. An implication (a signal with no counterpart, such as soft delete and no erase code, or personal-data fields and no retention setting) is a finding worded as the absence of a signal, severity P3 or P2, never higher. A finding of the skill is `evidence` or `evidence of absence`. With no finding the skill says `[NO FINDINGS]` and that this is not a statement of compliance.

**R5.42** — The compliance controls are: frameworks named in the text files, data inventory (field names in schemas and models), erasure, access and export, consent and tracking, audit trail, retention, encryption, access control and sessions, processors and regions, incident handling. Risk rules: a secret, personal data or health data written by a log call (only a direct argument is read), TLS off for a database, encryption off or public access in Terraform, a weak cipher, a long session lifetime, a plain `http://` address, and accessibility patterns (missing alt, no keyboard reach, positive tabindex, focus outline removed, zoom disabled, no page language, no input label, low contrast between hex colours in one CSS rule, computed by the WCAG formula). A comment and a test file are not evidence.

**R5.43** — `audit_common.py` changes are additive. A rule may name text that must be absent from its call or from its file (`absent`, `span`, `end`, `absent_file`), or a line above that skips it (`skip_before`). Security rules use none of these and its output is unchanged. `walk_files` can list images and fonts for a size check. The security script uses the shared report, add-rule command and stack detection.

## 7. Design

Each skill is one `SKILL.md`. The dead code audit has `scripts/dead_code_audit.py` and reuses `audit_common.py`; the `baseline` command now lives there for both scripts. Practice it follows: knip replaces the deprecated ts-prune; Go `deadcode` works from `main`; vulture scores each result by confidence, and its 60% tier holds most dynamic-code false positives; rustc does not warn about an unused `pub` item of a library crate, and `--force-warn` overrides an `allow`; Roslyn IDE0051 and IDE0052 only flag private members and need a build. The CI audit has `scripts/ci_audit.py` and the security audit has `scripts/security_audit.py` with `scripts/audit_common.py` and `rules/security.json`. The performance audit has `scripts/performance_audit.py` and `rules/performance.json`; the compliance audit has `scripts/compliance_audit.py` and `rules/compliance.json`. Practice they follow: a query plan, not a guess, shows a cost (EXPLAIN); Postgres does not index a foreign key by itself; pg, `requests`, Go's default HTTP client and `sql.Open` have no timeout or connection bound by default; a control is shown by evidence, and evidence of absence is not proof (the compliance tools that grade a project, checkov among them, say which check failed, not that a law is met). The skill runs its script first. The plugin has no hooks. The front matter holds `description`, `model` and `effort`. The model-profile table in `claude/plugins/project-setup/skills/claude-setup/assets/model-profiles.json` is the single source for `model` and `effort` (see [models](../models/spec.md)).

## 8. Failure modes

- An audit that is not run or is cut short fails open. An audit gives advice. It is not a gate.
- When the performance audit cannot run a plan or trace, it marks the finding `unmeasured` and says what to measure. The compliance audit reports evidence and the lack of it, and leaves the verdict to a person.
- A scanner that is missing or fails is listed as not run, never as clean. A file cap that is hit is said at the top.
- When the performance audit cannot run a plan or trace, it separates proven regressions from theoretical bottlenecks. The security audit verifies each finding before it reports it.

## 9. How it is proven

| Requirement | Test |
|---|---|
| R5.4 | `claude/plugins/project-setup/tests/test_model_profiles.py` (checks P1 and P2) |
| R5.8, R5.9, R5.10, R5.11, R5.12, R5.23, R5.24, R5.25, R5.27 | `claude/plugins/audits/tests/test_ci_audit.py` |
| R5.15 to R5.20 | `claude/plugins/audits/tests/test_security_audit.py`, on a fixture project with every scanner faked and no network |
| R5.36 | `claude/plugins/audits/tests/test_dead_code_audit.py` (`LargeRepoTests`), `claude/plugins/audits/tests/test_security_audit.py` (`FileCapTests`) and `claude/plugins/audits/tests/test_ci_audit.py` (`FileCap`) |
| R5.37 to R5.39 | `claude/plugins/audits/tests/test_performance_audit.py`, on a fixture project with planted bugs and false-positive traps, ruff faked, no network |
| R5.40 to R5.42 | `claude/plugins/audits/tests/test_compliance_audit.py`, on a fixture project with planted risks and traps, checkov faked, no network |
| R5.22, R5.43 | `claude/plugins/audits/tests/test_security_audit.py` (output unchanged) and the two tests above; `claude/plugins/audits/tests/test_skills_run_scripts.py` (each skill runs its script) |
| R5.28 to R5.35 | `claude/plugins/audits/tests/test_dead_code_audit.py`, on a fixture project with planted dead code, live code and false-positive traps in five stacks, with every tool faked and no network |
| R5.14, R5.21 | the same tests for the script side (nothing written without `--yes`, only files in the audit folder); the skill text is not covered, see section 11 |
| R5.1, R5.2, R5.3, R5.5, R5.6, R5.7, R5.13, R5.26 | not covered by a test yet; see section 11 |

## 10. Old checks, and where each went

`script` means the script finds it by rule. `model` means the skill's discovery pass or judgment step checks it. `dropped` says why.

**Performance**

| Old item | Now |
|---|---|
| Architectural and runtime mapping | model (the `stack:` line and the files in scope); script lists the stack |
| Empirical evidence first, proven or theoretical | skill rule `measured`, `calculated`, `unmeasured` (R5.38) |
| Token-optimized diagnostics | dropped: the script bounds its output, and cache advice is not a check |
| N+1 queries | script (same function); model for a helper called in a loop |
| Missing indexes | script for foreign keys; model for where, order-by and join columns |
| Unbounded lists | script (`unbounded-sql`, ORM rules); model for endpoints and wrappers |
| Over-fetching rows | script for `SELECT *`; model for wide object graphs |
| Transaction lifespan | script for a network call inside a transaction; model for slow loops inside one |
| Sequential query waterfalls | script (three or more independent awaits) |
| Per-request round-trip budget | model |
| Pool exhaustion, connection storms | script for default or unset size; model for serverless topology |
| Missing query and statement timeouts | script (client, pool, HTTP and Go clients) |
| Retry storms | script (cap, bare decorator, no stop, loops with no cap or no backoff) |
| Database as queue, polling | script (`db-polling`) |
| Lock contention, hot rows | script for `FOR UPDATE` and serializable; model for hot rows |
| Computation in the wrong tier | script for a count or sum of fetched rows; model |
| Cache-Control and SWR | script for a static mount with no lifetime and for no cache signal; model per route |
| Request cascades and dedupe | model |
| Cache invalidation | model |
| SSR to ISR or SSG | model |
| Sequential cache commands | script (`sequential-awaits` counts redis calls); model |
| TTFB and latency budgets | model (the project's budgets, else STACKSPEC §14) |
| Payload under 50 KB | model; script checks committed images and fonts only |
| Network chattiness in client loops | script (`http-in-loop`); model |
| Compression | script (no compression signal); model for headers |
| Idempotency and conditional requests | model |
| Connection reuse for HTTP clients | script for a new `HttpClient` per use; model for the rest |
| Blocking file and socket calls | script in request code |
| Logging and serialization overhead | script for JSON deep copies; model |
| Circuit breaking, fail-fast | script for missing timeouts; model for breakers and bulkheads |
| Thread starvation | script for blocking calls; model |
| Streaming and deferred hydration | model |
| Algorithmic complexity | model |
| Unbounded concurrency | script (`Promise.all` over a list) |
| Unevicted global collections | script |
| Buffered storage exhaustion | model |
| Listener and timer leaks | script (interval and listener never removed); model |
| Hydration blocking, dynamic imports | script for eager imports of large libraries; model |
| CSS and style bloat | script (runtime CSS-in-JS, remote `@import`) |
| Polyfill tax | script (polyfill packages); model for build targets |
| Third-party script sandboxing | script (no async or defer); model for workers |
| Visual asset optimisation | script (heavy files, image with no size) |
| Output line `[PERF OK] Systems running at optimal efficiency.` | dropped: it claims more than the evidence. Now `[PERF OK] No verified findings. Nothing was measured.` |

**Compliance**

| Old item | Now |
|---|---|
| Regulatory scoping and data taxonomy | script (frameworks named, field names, regions, processors); model |
| Server-side enforcement validation | model (R5.6) |
| Token-optimized evaluation | dropped, as above |
| Erasure, soft-delete avoidance | script (soft-delete and erase signals, implication); model for every store, grace period and tombstones (AUTHSPEC §15.4, R15.13) |
| Portability and right to access | script (export signal); model for completeness |
| Rectification | script (profile update signal); model for admin-only paths |
| Server-side consent | model; script lists consent records |
| Tracking and cookie gating | script (tracker SDKs, implication); model |
| Re-consent triggers | script (policy or terms version fields, in the consent signal); model |
| Admin non-repudiation | script (audit log signal, implications); model for which events |
| Tamper-resistant logs | script (append-only signal); model |
| PII in logging | script (`log-secret`, `log-pii`, `log-phi`); model for logger scrubbing |
| Absolute and idle session timeouts | script (session signals, long lifetime, implication); model for privileged screens |
| RBAC integrity | script (role and tenant signals); model |
| Data residency | script lists regions; model |
| Over-collection | model; script lists personal-data field names |
| Retention schedules | script (retention signal, implication); model for a running job |
| Vendor and third-party data flow | script lists processor SDKs; model compares them to the notice |
| Keyboard navigation, focus | script for click-only elements, positive tabindex, removed outline; model for flows |
| Semantic ARIA | script for alt, input labels, page language, zoom; model for structure |
| Contrast | script for hex pairs in one CSS rule; model for the rest |
| Encryption (from the security-adjacent checks) | script (TLS off, weak cipher, Terraform settings) |
| Output line `[COMPLIANCE OK] Systems conform entirely to defined regulatory standards.` | dropped: no evidence can show it (R5.41). Now `[NO FINDINGS]` |

## 11. Not built yet

NOT YET IMPLEMENTED for `dead-code-audit`: a .NET tool adapter (Roslyn analyzers need a build), a check of fields, properties, enum members, TypeScript class members and dead branches, and a ratchet of project rules. The tool parsers are tested on faked output in the tools' documented formats. Vulture, deadcode, knip and cargo output was also checked by hand against the installed tools once.


NOT YET IMPLEMENTED: a test that reads each `SKILL.md` for R5.2, R5.3, R5.5 and R5.6. The security scanner adapters are tested on faked output in the documented formats, not on real scanner output, because no scanner runs in CI. The seam is `claude/plugins/project-setup/tests/test_model_profiles.py`, which already walks every skill file.

NOT YET IMPLEMENTED for `performance-audit` and `compliance-audit`: a check of where, order-by and join columns against indexes; a round trip in a helper that a loop calls; ORM lazy loading; bundle size from a build; a tool adapter for squawk, golangci-lint or Lighthouse (they need a build, a browser or a format not yet checked); accessibility beyond the listed patterns; inherited and CSS-variable colours. The ruff and checkov parsers are tested on faked output in the documented formats, because neither runs in CI. The ruff parser was also run once by hand on real ruff 0.16.9 output; checkov was not available.

## 12. Code map

Source: claude/plugins/audits/skills/security-audit/SKILL.md
Source: claude/plugins/audits/skills/performance-audit/SKILL.md
Source: claude/plugins/audits/skills/compliance-audit/SKILL.md
Source: claude/plugins/audits/skills/ci-optimization-audit/SKILL.md
Source: claude/plugins/audits/scripts/ci_audit.py
Source: claude/plugins/audits/scripts/security_audit.py
Source: claude/plugins/audits/scripts/audit_common.py
Source: claude/plugins/audits/scripts/dead_code_audit.py
Source: claude/plugins/audits/scripts/performance_audit.py
Source: claude/plugins/audits/scripts/compliance_audit.py
Source: claude/plugins/audits/rules/performance.json
Source: claude/plugins/audits/rules/compliance.json
Source: claude/plugins/audits/tests/test_performance_audit.py
Source: claude/plugins/audits/tests/test_compliance_audit.py
Source: claude/plugins/audits/tests/test_skills_run_scripts.py
Source: claude/plugins/audits/skills/dead-code-audit/SKILL.md
Source: claude/plugins/audits/tests/test_dead_code_audit.py
Source: claude/plugins/audits/rules/security.json
Source: claude/plugins/audits/tests/test_security_audit.py
Source: claude/plugins/audits/tests/test_ci_audit.py
Source: claude/plugins/audits/.claude-plugin/plugin.json
Source: claude/plugins/project-setup/tests/test_model_profiles.py

## Versions

Written by the release fold. Do not edit by hand.

| Version | Date | Release | What changed | Tasks |
|---|---|---|---|---|
| 0.5.0 | 2027-01-02 | RELEASE-272 | R5.36: the dead-code audit no longer fails on a long call chain (it uses a work list, not recursion). When the file cap is hit, every dead-code finding is suspected and the report says so at the top; the dead-code, security and CI audits take --max-files and report the cap honestly. cargo is also looked up in CARGO_HOME/bin and ~/.cargo/bin, and Go tools in GOBIN, GOPATH/bin and ~/go/bin. Folders named .delivery are not scanned.<br>R5.37 to R5.43: the performance and compliance audits follow the security design. scripts/performance_audit.py and scripts/compliance_audit.py collect with no model, print a bounded list with stable IDs and what was not checked, and the skills judge only that output. Performance states no gain without a measurement and checks round trips in loops, unbounded queries, pools, timeouts, retries, foreign-key indexes, held transactions, polling, caches and page weight. Compliance collects evidence per control and never says a project complies. Shared parts in audit_common.py are additive. Section 10 lists where each old check went.<br>R5.29 and R5.32: the dead-code audit drops tool results whose file is outside the repository (cargo also lists third-party registry crates). A Rust function with a test attribute and the methods of a zbus `#[interface]` impl are entry points.<br>R5.28: every audit script prints UTF-8 with errors replaced. The setting lives once in audit_common.py, so a piped cp1252 stdout on Windows no longer crashes on non-Latin text in a finding. | DL604, DL608, DL610, DL612 |
| 0.4.0 | 2027-01-02 | RELEASE-270 | R5.1 and R5.28 to R5.35: the plugin ships a fifth skill, dead-code-audit. scripts/dead_code_audit.py starts from shipped entry points, never tests, and reports dead symbols, tested-only code, unconnected files and suppressions that hide them (a Rust pub mod tree under a crate-wide allow). Go, Rust, .NET, TypeScript and Python; pinned installed tools only; dynamic use makes a finding suspected, never certain; a baseline hides known findings. | DL597 |
| 0.3.0 | 2027-01-02 | RELEASE-269 | R5.14 to R5.22: the security audit is a mix. A script collects scanner results and own rules with stable IDs, the model judges only those, one capped discovery pass finds what rules cannot, a confirmed discovery becomes a project rule, and a baseline file hides reviewed findings. Shared helpers are in audit_common.py.<br>R5.23 to R5.26: the CI audit script checks builds per job (a build nothing uses, a workspace-wide build in a test job, a compile with no build cache, cache copies with no shared key), lists steps over 60 s per job, and does not count runs with every job skipped as duplicates.<br>R5.27: the CI audit script reports a test file of a unit test project that needs a browser (P1). Unit or e2e is decided from the runner configs. The fix is to test without a browser or move the test to e2e, never to install a browser in the unit job. | DL593, DL595, DL598 |
| 0.2.0 | 2027-01-02 | RELEASE-267 | R5.1 and R5.7: the plugin ships a fourth skill, ci-optimization-audit, with a measuring step and 12 ranked checks.<br>R5.8: scripts/ci_audit.py collects run times (gh api) and rule checks (files) for a CI audit, read-only, capped, and says what it could not collect.<br>R5.9 to R5.13: severity P0 to P3 set by the script, false-positive rules (strings, comments, fixtures, templates), fixed sleeps, --reports and parallel gh, and a skill that runs the script first. | DL581, DL588, DL589 |
| 0.1.5 | 2026-11-29 | RELEASE-217 | R5.4 cites models R5.1 for the front-matter match instead of restating it. No rule changes. | DS339 |
| 0.1.4 | 2026-11-29 | RELEASE-215 | Shorter skill descriptions, use case first (D350). | DS331 |
| 0.1.3 | 2026-11-29 | RELEASE-213 | The two audit skills name AUTHSPEC without a version number and cite sections that exist. | DS314 |
| 0.1.2 | 2026-11-27 | RELEASE-211 | Test paths only: the tests that lived in tools/ now sit in their plugin's tests/ folder (DS307). No requirement changes. | DS307 |
| 0.1.1 | 2026-11-01 | RELEASE-22 | Wording pass; requirements and IDs unchanged. | DS142 |
