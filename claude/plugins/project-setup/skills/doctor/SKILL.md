---
description: Check every installed luismc plugin in this project, one line each, and flag version drift. Use on /luismc-project-setup:doctor or when plugins seem out of step.
model: haiku
effort: medium
---

# Doctor

Run `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/doctor.py` and show its output unchanged. It runs each installed plugin's own doctor (`ok`, `FAIL`, `n/a`, one line each) and prints a `DRIFT` line for each plugin installed at two versions, behind the marketplace, or different from the project stamp, with the update command. Offer to run the update commands only when the owner asks. It changes nothing.
