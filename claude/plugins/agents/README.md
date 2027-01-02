# luismc-agents

## At a glance

- **What you get:** Get a second opinion on a hard design call, or a risk ranking of audit findings, from a read-only architect agent.
- **Install:** `/plugin marketplace add luis-mc/dev-standards`, then `/plugin install luismc-agents@dev-standards`.
- **First command:** Ask Claude: "Use the architect agent to review this design."
- **Turn off:** `/plugin disable luismc-agents@dev-standards`.

## What it does

It adds one custom agent, `architect`, for hard design calls.
It also reviews the findings of a security, performance or compliance audit and ranks them by real risk.
The agent reads code and gives a recommendation. It cannot edit files or run commands.

## Install

```
/plugin marketplace add luis-mc/dev-standards
/plugin install luismc-agents@dev-standards
```

On Claude Code 2.1.275 or later, one step also works: `/plugin install luismc-agents --marketplace luis-mc/dev-standards`.

## Requirements

- Claude Code. Nothing else: the plugin has no hooks and no scripts.

## What it adds

- Agent `architect`: a second opinion on a tradeoff or a risky approach, and a review of audit findings. It runs on Opus at medium effort. Edit, Write, NotebookEdit and Bash are not allowed to it.

## What it runs and sends

- Hooks: none.
- Files written: none.
- Network calls: none of its own. The agent runs inside your Claude Code session like any other agent.

## Turn it off or remove it

- Turn off: `/plugin disable luismc-agents@dev-standards`.
- Remove: `/plugin uninstall luismc-agents@dev-standards`.
