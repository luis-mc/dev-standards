# luismc-project-setup

## At a glance

- **What you get:** A Claude Code config for the project (model split, rules, status line, plugins on), a stack and a repository to STACKSPEC, and one doctor for the suite.
- **Install:** `/plugin marketplace add luis-mc/dev-standards`, then `/plugin install luismc-project-setup@dev-standards`.
- **First command:** `/luismc-project-setup:start` (warn mode first; add `--profile team` or `full` to go further)
- **Turn off:** `/plugin disable luismc-project-setup@dev-standards`.

## What it does

It sets a project up, one concern per skill.
`tech-stack-setup` helps pick a stack and generates a repository to STACKSPEC; `auth-setup` adds authentication to AUTHSPEC.
`claude-setup` applies an opinionated Claude Code configuration to the project and/or `~/.claude/`.

## Install

```
/plugin marketplace add luis-mc/dev-standards
/plugin install luismc-project-setup@dev-standards
```

On Claude Code 2.1.275 or later, one step also works: `/plugin install luismc-project-setup --marketplace luis-mc/dev-standards`.

## Requirements

- Python 3.11 or newer, on `PATH` as `python3` or `python`. The hook and the scripts use the standard library only.
- git: `tech-stack-setup` and its scripts (`preflight.py`, `ci_pin.py`) read the repository.
- gh, signed in: `tech-stack-setup` and `claude-setup` read the repository and its CI runs, and set repository settings and variables after you say yes.
- Git Bash on Windows: the hook command runs through bash.

## What it adds

- Skill `tech-stack-setup`: a guided wizard that picks a coherent stack (TypeScript, Go, Rust or .NET) and generates a repository to STACKSPEC, or audits an existing one against it.
- Skill `auth-setup`: builds the authentication and authorization stack to AUTHSPEC, or audits an existing one. It runs only after `tech-stack-setup`.
- Skill `claude-setup`: asks, then calls `claude_setup.py`, which applies opinionated defaults. They include a model split (the main session on Sonnet, Opus by `/model` for planning only, subagents on Sonnet), the Caveman output style, a status line, rule files and key bindings for the transcript-folds chords. It also turns on the six plugins of this marketplace in the project. It asks before it writes, never overwrites a `CLAUDE.md`, and shows a changed model key as a conflict. Full list: [setup-skills guide](../../../docs/guides/setup-skills.md).
- Skill `start`: the first-run command. Profiles `solo`, `team`, `full`; warn mode first. It runs `scripts/start.py`.
- Skill `doctor`: runs every installed plugin's doctor, one line each, and flags version drift (`scripts/doctor.py`).
- Scripts `claude_setup.py` (plan, apply, verify) and `scaffold.py` (copy the tooling of a track and update it later without losing edits).
- Hook (SessionStart): `plugin_update_offer.py` offers to apply the new project config when a file `claude-setup` writes would change (it lists the changed hook files), and offers a hardened settings preset (sandbox, network allow list, secret-file deny rules). It asks first and never applies the preset on its own.
- References: `references/stackspec.md` and `references/authspec.md`, the two specs the skills build against.

## What it runs and sends

- SessionStart: `scripts/plugin_update_offer.py hook` prints the offer as session context. It does nothing in a directory whose `.claude/settings.json` turns on no `luismc-` plugin. It writes nothing.
- Files written by the hook script: `.claude/plugin-versions.json`, only when you answer the offer (`apply` or `decline`). `harden apply --yes` also merges the preset into `.claude/settings.json`, only after you said yes.
- Files written by the skills: the files of the plan you confirm. `claude-setup` writes under `.claude/` and, for a user-level setup, under `~/.claude/` (settings, status line, output style, rules, `keybindings.json`). `tech-stack-setup` and `auth-setup` write the generated repository.
- Network calls: the hook makes none. The skills call `gh` (to github.com and api.github.com) to read the repository and its CI runs, and to change repository settings or variables after you say yes. `claude-setup` may run `claude plugin install` for a missing plugin after you confirm.
- The plugin never commits or pushes.

## Turn it off or remove it

- Turn off: `/plugin disable luismc-project-setup@dev-standards`.
- Remove: `/plugin uninstall luismc-project-setup@dev-standards`.
- Files `claude-setup` wrote stay in place. Remove them by hand if you no longer want them.
