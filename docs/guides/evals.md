---
title: Evals for the skills
type: how-to
---
# Evals for the skills

Use this guide to run or extend the eval suite in `evals/`. The suite uses the `claude plugin eval` case format (Claude Code 2.1.269 or later).

## What is in it

- One folder per skill or agent, one folder per case: `evals/<skill>/<case>/case.yaml`. A case names its plugin in `plugins:`, holds the prompt in `execution.prompt` and lists its graders.
- **Script-graded only.** A grader is `regex`, `tool_used`, `tool_order` or `file_exists`. A grader that calls a model (`llm`, `baseline`) is refused by `tools/eval_check.py`. A case file is YAML, not Markdown, so the delivery hook that limits Markdown files does not apply.
- A case that needs files has a `fixture.sh` (`context.scaffold_script`). It builds a tiny repository with one planted problem.
- The first set: `security-audit`, `dead-code-audit`, `spec-check` (script first, then a judgment) and the `architect` agent (goes to it for a hard call, not for a routine one).

## Check it without a model

```bash
python tools/eval_check.py
```

This calls no model. It checks the case files and the scaffold scripts. For each case in `evals/proof.json` it also builds the fixture, runs the skill's own script and matches the regex graders against the real output. A grader that cannot pass on that output fails the check. It also fails when a workflow runs `plugin eval`. The `profiles` job of spec-lint runs it.

## Run it (by hand)

A run calls a model on your account and counts against your plan. No schedule and no workflow runs it. Run it from the repository root, so the plugins sit inside the containment root:

```bash
claude plugin eval . --eval-dir evals --scaffold --allow-tools "Bash(python3 *)" --trust-plugin \
  --runs 3 --threshold 0.8 --no-publish --max-cost-usd 5
```

- `--scaffold` runs each `fixture.sh` as you. Use it only on files you wrote.
- `Bash` runs under the OS sandbox. Native Windows has none: use WSL2, or on Linux install `bubblewrap` and `socat`.
- Add `--case '<glob>'` for one case, and `--ablation none` to skip the no-plugin baseline and halve the cost.
- A `tool_used: Skill` grader shows whether the skill fired. Under the baseline it is an indicator and not part of the score.
- Results go to `evals/results/`, which git ignores.

## Add a case

1. Copy a folder under `evals/`. Keep the prompt the way a user would type it. Do not name the skill.
2. Give each case one grader on the result (a regex on the final message) and one on the steps (a `tool_used` grader).
3. Add the case to `evals/proof.json` with the command the skill runs. List the regex graders that the script output must satisfy.
4. Run `python tools/eval_check.py`, then `python tools/test_eval_check.py`.
