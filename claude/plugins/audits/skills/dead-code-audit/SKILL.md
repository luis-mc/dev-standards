---
description: Dead and unconnected code audit of the current repo: code no shipped entry point reaches, code only tests call, and suppressions that hide both. Ranked findings, no auto-fix. Use for dead code, unused code or on /luismc-audits:dead-code-audit.
model: opus
effort: medium
---

# Dead and Unconnected Code Audit

Find code that ships but nothing in production uses. The script collects and ranks. You judge its short output. You change nothing and delete nothing: a person triages first.

## Step 1: run the script, then judge only its output

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/dead_code_audit.py" --root .
```

Add `--no-build` on a repository you do not trust: it skips the tools that run project code (cargo, knip, deadcode). The script starts from the shipped entry points (binaries, exported APIs of published packages, routes, hook and CLI manifests, CI calls), never from tests. It runs an installed, pinned tool per stack (vulture, knip, deadcode, cargo) and installs none. It prints the tools, what it did not check, and the findings with severity P0 to P3, file and line. Do not search for dead code by hand.

## Step 2: judge each finding

Open the cited file and line. Keep the script's severity and order. Report a finding you reject in one line with the reason.

- **dead-symbol**: no entry point and no test reaches the name.
- **tested-only**: only tests reach it. State it as "tested, no production caller". The tests pass, so do not call it safe to delete: the fix may be a missing production call.
- **unconnected-file**: no symbol of the file is reached and nothing names the file.
- **blanket-allow**, **hidden-by-pub**: a wide suppression or public visibility hides unused code from the compiler. Name the scope it hides.

## Rules

- **No finding is certain.** `suspected` means dynamic use (reflection, a name in a string, plugin discovery, serialization, a framework convention) may explain it. Say which sign the script shows. Never write "safe to delete" or "definitely dead". `likely` means only that the script found no sign of dynamic use.
- Everything under "not checked" is not clean. Repeat it in one line. A tool that did not run is not a pass.
- Rules work on names: a name used anywhere counts as used. So the list misses dead code, it does not invent it. Do not add findings from reading code.
- Known findings are in `.audit/dead-code-baseline.json` and are not shown again. Add one only when the user agrees: `dead_code_audit.py baseline --id ID --status confirmed|dismissed --reason TEXT --yes`.

## Output

No greetings. Tool and not-checked lines first, then findings from P0 down: `[ID] severity, class, file:line, symbol, confidence, one sentence of why it matters or why you rejected it`. With no finding, write `[OK] No dead or unconnected code found by the rules and the tools that ran`, then the not-checked lines.
