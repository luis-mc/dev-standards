# Security policy

## Report a vulnerability

Report it privately through GitHub: open the repository's **Security** tab and choose **Report a vulnerability**.
Do not open a public issue for a vulnerability.

Say which plugin and file it is in, how to reproduce it, and what an attacker gains.

## In scope

- The hooks of each plugin under `claude/plugins/*/hooks/` and the scripts they run.
- The scripts under `claude/plugins/*/scripts/` and the templates a plugin writes into a project.
- The marketplace file `.claude-plugin/marketplace.json` and each `plugin.json`.

## Out of scope

- Claude Code itself, gh, git and GitHub. Report those to their owners.
- A project's own config files that the plugins run as code, such as `.delivery/config.json` or `docs/docs.json`. Each plugin README says to trust them only after review.
