---
description: First run in a project. Sets up the Claude config and the delivery config in warn mode with a solo, team or full profile, then checks it. One-time setup. Use on /luismc-project-setup:start.
model: sonnet
effort: medium
disable-model-invocation: true
---

# Start

One command does the first run. You ask one question, run a script and show its output.

1. Ask the profile with AskUserQuestion: `solo` (recommended: one person, no pushing or merging by script), `team` (the watcher pushes trains and opens pull requests; merges stay by hand), `full` (team, the user-level pieces, and the watcher merges a green pull request).
2. Show the plan: `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/start.py --profile <p>`. It writes nothing.
3. On a yes: the same command with `--yes`. It applies the plan, writes `.delivery/config.json` in warn mode (only the keys that file already has are set), runs verify and the doctor.
4. Report the output. Tell the owner to run `/reload-plugins` and commit on a branch named `<task>-integration`. Enforcement only warns until the owner sets `enforcement.mode` to `block`.

Safe to run again: it adds what is missing and never changes an existing config. For the questions the full `claude-setup` asks (effort, conflicts, CI offers), run `/luismc-project-setup:claude-setup`.
