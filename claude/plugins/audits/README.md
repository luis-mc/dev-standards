# luismc-audits

## What it does

It audits the current repository for security, performance or compliance problems.
Each skill reads the code, checks each finding and reports them ranked by severity.
It never changes code: a person triages the findings first.

## Install

```
/plugin marketplace add luis-mc/dev-standards
/plugin install luismc-audits@dev-standards
```

On Claude Code 2.1.275 or later, one step also works: `/plugin install luismc-audits --marketplace luis-mc/dev-standards`.

## Requirements

- Claude Code. Nothing else: the plugin has no hooks and no scripts.

## What it adds

- Skill `security-audit`: authentication, authorization, cryptography and data handling, mapped to NIST SP 800-53, FedRAMP, SOC 2, ISO 27001 and NIS2.
- Skill `performance-audit`: slow queries, N+1 patterns, memory leaks, blocking I/O and Core Web Vitals.
- Skill `compliance-audit`: how personal, health and financial data moves, mapped to GDPR, CCPA/CPRA, HIPAA and SOC 2.

## What it runs and sends

- Hooks: none.
- Files written: none. The report is the skill's reply in the session.
- Network calls: none of its own.

## Turn it off or remove it

- Turn off: `/plugin disable luismc-audits@dev-standards`.
- Remove: `/plugin uninstall luismc-audits@dev-standards`.
