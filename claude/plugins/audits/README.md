# luismc-audits

## What it does

It audits the current repository for security, performance, compliance, CI speed or dead code problems.
Each skill reads the code, checks each finding and reports them ranked by severity.
It never changes application code: a person triages the findings first.

## Install

```
/plugin marketplace add luis-mc/dev-standards
/plugin install luismc-audits@dev-standards
```

On Claude Code 2.1.275 or later, one step also works: `/plugin install luismc-audits --marketplace luis-mc/dev-standards`.

## Requirements

- Claude Code. The plugin has no hooks.
- `security-audit`, `ci-optimization-audit` and `dead-code-audit` run a script: Python 3.11 or later, standard library only.
- `security-audit` uses these scanners when they are installed and the project uses them. None is needed, and the plugin installs none: gitleaks, `cargo audit` or `cargo deny`, govulncheck, pnpm or npm (`audit`), the `dotnet` SDK (`list package --vulnerable`), Opengrep or Semgrep CE. A scanner that is missing or fails is listed as not run. It is never counted as clean.
- `dead-code-audit` runs `scripts/dead_code_audit.py` (Python 3.11 or later, standard library only). It uses these tools when they are installed and their version is pinned: vulture 2.x (Python), `deadcode` from golang.org/x/tools (Go), knip 5.x or 6.x (TypeScript), cargo 1.80 or later (Rust, `cargo check` with `--force-warn dead_code`). None is needed and the plugin installs none. A tool that is missing, of another version or failing is listed as not run. Without it the script uses its rules and prints what it did not check. There is no .NET tool: its rules are the only check.
- `ci-optimization-audit` runs `scripts/ci_audit.py` (Python 3.11 or later, standard library only). It reads run history with the `gh` CLI when it is installed and logged in; without it the script works from the workflow files only.

## What it adds

- Skill `security-audit`: authentication, authorization, cryptography and data handling, mapped to NIST SP 800-53, FedRAMP, SOC 2, ISO 27001 and NIS2. It is a mix. `scripts/security_audit.py` runs the installed scanners and its own rules (`rules/security.json`) and prints a compact list with stable finding IDs. The model judges only that list, then does one capped pass on what rules cannot express (authorization, tenant isolation, business logic) in files the script picks, the same each run. A confirmed discovery can become a rule, and reviewed findings can go in a baseline, so later runs show only what is new or changed.
- Skill `performance-audit`: slow queries, N+1 patterns, memory leaks, blocking I/O and Core Web Vitals.
- Skill `ci-optimization-audit`: the same work run twice, caches that do not help, slow and idle tests, fixed sleeps, e2e page loads and browser use. It runs `scripts/ci_audit.py` first and judges only its output. The script checks each job: a build nothing later uses, a workspace-wide build in a test job, a Rust or Go compile with no build cache, cache copies with no shared key. It lists the steps over 60 s per job, and marks a run with every job skipped so it is not counted as a duplicate. It reports a test file of a unit test project that needs a browser (decided from the runner configs, not the file name); the fix is to test without a browser or move it to e2e, never to install a browser in the unit job. A finding it cannot decide by rule is tagged `[judgment]`. The script gives each finding a severity P0 to P3 and ranks by severity, then seconds. The skill names the coverage risk of each finding.
- Skill `dead-code-audit`: code that ships but no shipped entry point uses. `scripts/dead_code_audit.py` starts from binaries, exported APIs of published packages, app routes, CLI and hook manifests and CI workflow calls, never from tests. It follows names through Go, Rust, .NET, TypeScript and Python and prints four classes: `dead-symbol`, `tested-only` (tests call it, production does not), `unconnected-file`, and suppressions that hide dead code (`blanket-allow`, `hidden-by-pub`), such as a Rust `pub mod` tree under a crate-wide `allow(dead_code)`, a Go `lint:file-ignore U1000`, a .NET `NoWarn` of IDE0051, a TypeScript `eslint-disable no-unused-vars` or a Python `ruff: noqa`. Each finding has a severity P0 to P3, a file and a line. No finding is certain: reflection, a name in a string, plugin discovery, serialization and framework conventions make it `suspected`, with the reason. Files in `templates/` and `assets/` folders count as shipped: what they call is live, and they are not judged. Known findings go in `.audit/dead-code-baseline.json` and are not shown again. The skill runs the script first, judges only its short output, and deletes nothing.
- Skill `compliance-audit`: how personal, health and financial data moves, mapped to GDPR, CCPA/CPRA, HIPAA and SOC 2.

## What it runs and sends

- Hooks: none.
- Files written, in the audited project: `.audit/security-baseline.json`, `.audit/security-rules.json` and `.audit/dead-code-baseline.json`. The security and dead-code skills write them only when the user agrees (`--yes`), and change no other project file. Rules for Semgrep may be kept in `.audit/semgrep/` (you write them). The audit files are small, sorted JSON: commit them.
- Files written, in the temp folder: `ci_audit.py` writes `ci-audit-<owner>-<name>.json` (`--json FILE` or `--json -` changes it). `security_audit.py` and `dead_code_audit.py` write `security-audit-<folder>.json` and `dead-code-audit-<folder>.json`, the full last result, which their `baseline` commands read. `cargo check` writes its build output to a folder in the temp folder, never to the project. The report is the skill's reply in the session.
- Network calls: none of the scripts' own. `ci_audit.py` runs read-only `gh api` calls to GitHub, a few at a time, at most 30 (`--no-gh` runs none). `dead_code_audit.py` opens no connection: `cargo check` runs with `--offline`, `deadcode` with `GOPROXY=off`, and no tool is installed. `cargo`, `knip` and `deadcode` load and compile the project, which runs its build scripts or config code: `--no-build` skips them, and the skill suggests it for a repository you do not trust. `security_audit.py` runs local programs. Some of them fetch advisory data, and the report names each one that ran: `cargo audit` and `cargo deny` download the RustSec database from GitHub, govulncheck fetches from vuln.go.dev, `npm audit` and `pnpm audit` send package names and versions to the registry, and `dotnet list package --vulnerable` asks the NuGet feed. None sends source code. Gitleaks and Semgrep or Opengrep run locally. Semgrep runs with metrics off and only on rules in `.audit/semgrep/`, never on registry rules. `--offline` skips every scanner that uses a network.
- Secrets: values are cut out of every snippet the security script prints or saves, as `<redacted:LENGTH>`.
- `ci_audit.py --reports DIR` reads JUnit XML and Playwright or Vitest JSON from a folder and lists the slowest tests.

## Turn it off or remove it

- Turn off: `/plugin disable luismc-audits@dev-standards`.
- Remove: `/plugin uninstall luismc-audits@dev-standards`.
