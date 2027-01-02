# Agent brief template

Copy this, fill the `<...>`, and send it as the agent's prompt. The hooks read the `delivery` block (DL-30, DL-36, DL-37). Its `docs:` line names the docs the task updates in the same branch (DOCSPEC R8.5, luismc-docs). The agent writes them. A task that changes no docs says `none, <reason>`, and the same reason goes in a `Docs: none, <reason>` commit line. Briefs and reports are temporary (R10.1): the join strips them, so keep anything worth keeping in a lasting doc. The markers below are what `brief_markers` in `.delivery/config.json` require. Replace the project's shared brief name (`BRIEF.md`) with the one it has.

Task IDs (D402): copy the task ID and branch from the project registry (`docs/project/registry.json`, or the `task-add` output). Never invent them or count them by hand.

````
This prompt is your BRIEF.md (<no-attribution line if the project sets no_attribution>). No push notifications. CRITICAL RUN RULE: never end your turn while waiting; push after every step; write your report first and keep it current.

```delivery
task: <task-id>
branch: <task-id>-<slug>
where: cloud
model: <model>
effort: medium
owns: <files or folders this agent alone changes>
docs: <the docs this task updates (paths under docs/), or "none, <reason>">
eta: setup <m> + work <m> + checks <m> = <total> min
```

STEP ZERO (mandatory, before any work): set up the toolchain with the project's setup script (`scripts/delivery/agent_setup.sh` when the project has it). Cut the branch from origin/main, push it, and open the draft PR. Push after every step. After 2 failed pushes, stop and report the exact error text. If a pre-push check fails because of the sandbox tools (not the code), say so in the report instead of retrying.

Docs before every push (DL452): the last step before every push is `docs_index.py build`, then `docs_check.py --strict` (both from the docs plugin's scripts). Commit the generated files they change. The pre-push guard `docs-index-fresh` blocks a push whose generated docs are stale.

<What to build, the files, the constraints.>

E2E: if this branch changes UI code, run the e2e specs of the screens you change (`scripts/delivery/branch_gate.py --e2e-only`, at most 2 workers on a PC) before CODE DONE, and never push an e2e fix you have not run; if it changes no UI, write "no UI change" in your report.

Your gate (pick the path your project uses):

A. Branch gate (default): run ONE affected gate at the end, one affected gate = `<the project's branch gate command>`; push only when it passes.

B. CI gate (a project with `scripts/delivery/agent_ci.py`): CI is the gate. Run only the tests of what you touch and the fast guards (`scripts/delivery/fast_guards.py`), never the full local gate, no mutation pass, no Docker. Push, then write a line `CODE DONE` in your report (`docs/work/reports/<task-id>.md`, DOCSPEC R10.1) and push it. While a project migrates, `agent_ci.py` still reads the old `docs/work/agents/reports/` and `docs/agents/reports/`. The branch CI run that `agent_ci.py` starts for that head is your gate. The orchestrator reads its result.

Held CI is not a failure. The delivery watcher holds branch runs while a release PR's CI runs: it cancels them and re-runs them when that CI ends. A cancelled or `held` branch run in that time is not a failure. Check `gh run view <id> --json conclusion` and the run list for a re-run. If none appeared, wait about 10 minutes and dispatch once more. If it is held or cancelled twice, write READY when every local test passed, and say in the report that CI was held. A docs check W1 on docs/work (your own report) is expected on a branch and is never a reason for NOT READY.

Tests your change touches: before READY, grep the names, routes, tables, config keys and words your change touches across the unit tests, the end-to-end specs and the lifecycle and upgrade checks. Update, delete or run each test that reaches them. A release-only lane is one that CI skips on task branches. Name each one your change reaches in the report, so the orchestrator can run it before the release.

Cloud agents (D322): run the docs scripts from `$DEV_STANDARDS_SCRIPTS` (set by the SessionStart hook; `python3 scripts/ds_scripts.py` in the plugin prints it), and never hand-write change notes (`docs_fold.py note`). Open a pull request only with `gh pr create` from Bash, as a draft; use no MCP PR tools. Never merge.

Report: what changed, what you ran, the branch head, last line `READY`, `NOT READY` or `NOT READY: <reason>`. Write READY when your branch's final tree is sound. History on a branch that will be squash-merged does not block READY: a large file committed and removed in a later commit is not a reason for NOT READY. Judge the final tree. Write that last line only when you stop, never while you still work. A line with "in progress", WIP or working keeps the row open.
````

Cloud create body (DL-93): set `"mcp_connections": []` and `"clear_mcp_connections": true`. Without them the routine attaches all of the account's connectors. List a connector in `mcp_connections` only when the brief needs it. The launch check refuses a create body with neither.

Cloud create sources (DL-139): a brief that works in a repository needs `session_context.sources` in the create body, for example `"session_context": {"sources": [{"type": "git_repository", "url": "<repository url>"}]}`. Without it the run has no checkout and cannot push, and the server does not warn. The launch check refuses such a create.

Routine notes for the orchestrator (DL-139):
- A routine update replaces the whole `job_config`. Resend `events` with `session_context` in every update, or the routine loses its brief and its repository.
- The session id of a run-once routine is in `trigger.last_run.session_id`.
- Routine runs are listed in claude.ai/code under Scheduled, not under Recents.
- State in every cloud brief (D476): the agent may commit and push its own task branch only, never `main` or another branch, and never force push.

Notes for the orchestrator on path B: Size the ETA from coding time plus the branch CI run, and state both parts in `eta:`. Join urgent work at code push with `join.py --ci-gate`. The ready PR's CI is the full suite by inputs.
