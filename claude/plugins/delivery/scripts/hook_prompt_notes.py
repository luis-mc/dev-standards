#!/usr/bin/env python3
"""UserPromptSubmit hook (DL475): says the wording notes the last Stop hook saved, as one short line for the owner.

hook_stop.py no longer blocks a turn for DL-31, DL-64 or DL-124. It saves one line in .delivery/hook-state.json
under "notes". This hook prints it once as a systemMessage (shown to the owner, not sent to the model) and clears it.
Costs no model turn. A project without .delivery/ is untouched. Disable: CLAUDE_DELIVERY_HOOKS=off.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import hooklib as H  # noqa: E402


def main():
    if H.hooks_off():
        return 0
    data = H.read_input()
    root = H.find_root(data)
    if not root:
        return 0
    state = H.read_state(root)
    line = state.pop('notes', None)
    if not isinstance(line, str) or not line:
        return 0
    H.write_state(root, state)
    print(json.dumps({'systemMessage': 'luismc-delivery notes: ' + line}))
    return 0


if __name__ == '__main__':
    try:
        code = main()
    except Exception as exc:   # fail open
        H.warn('prompt notes skipped (%s: %s)' % (type(exc).__name__, exc))
        code = 0
    sys.exit(code or 0)
