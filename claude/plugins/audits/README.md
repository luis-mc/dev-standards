# luismc-audits

## What it does

It audits the current repository for security, performance, compliance or CI speed problems.
Each skill reads the code, checks each finding and reports them ranked by severity.
It never changes code: a person triages the findings first.

## Install

```
/plugin marketplace add luis-mc/dev-standards
/plugin install luismc-audits@dev-standards
```

On Claude Code 2.1.275 or later, one step also works: `/plugin install luismc-audits --marketplace luis-mc/dev-standards`.

## Requirements

- Claude Code. Nothing else: the plugin has no hooks.
- `ci-optimization-audit` runs `scripts/ci_audit.py` (Python 3.11 or later, standard library only). It reads run history with the `gh` CLI when it is installed and logged in; without it the script works from the workflow files only.

## What it adds

- Skill `security-audit`: authentication, authorization, cryptography and data handling, mapped to NIST SP 800-53, FedRAMP, SOC 2, ISO 27001 and NIS2.
- Skill `performance-audit`: slow queries, N+1 patterns, memory leaks, blocking I/O and Core Web Vitals.
- Skill `ci-optimization-audit`: the same work run twice, caches that do not help, slow and idle tests, fixed sleeps, e2e page loads and browser use. It runs `scripts/ci_audit.py` first and judges only its output. The script checks each job: a build nothing later uses, a workspace-wide build in a test job, a Rust or Go compile with no build cache, cache copies with no shared key. It lists the steps over 60 s per job, and marks a run with every job skipped so it is not counted as a duplicate. A finding it cannot decide by rule is tagged `[judgment]`. The script gives each finding a severity P0 to P3 and ranks by severity, then seconds. The skill names the coverage risk of each finding.
- Skill `compliance-audit`: how personal, health and financial data moves, mapped to GDPR, CCPA/CPRA, HIPAA and SOC 2.

## What it runs and sends

- Hooks: none.
- Files written: none by the skills. `ci_audit.py` writes one JSON to the temp folder, `ci-audit-<owner>-<name>.json` by default (`--json FILE` or `--json -` changes it). The report is the skill's reply in the session.
- Network calls: none of its own. `ci_audit.py` runs read-only `gh api` calls to GitHub, a few at a time, at most 30 (`--no-gh` runs none).
- `ci_audit.py --reports DIR` reads JUnit XML and Playwright or Vitest JSON from a folder and lists the slowest tests.

## Turn it off or remove it

- Turn off: `/plugin disable luismc-audits@dev-standards`.
- Remove: `/plugin uninstall luismc-audits@dev-standards`.
