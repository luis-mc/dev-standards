#!/usr/bin/env python3
"""Wake hook (DL-142): starts the session's wait for news, from code, with no model call and no Stop block.

Registered on SessionStart and Stop with "async": true and "asyncRewake": true (hooks/hooks.json). It runs in the
background. It exits 0 at once when the project did not opt in, when the pane module wakes this session, or when
another wait of this session is live (its heartbeat is under 90 s old). Otherwise it waits like
`delivery_wake.py --wake`; on news it writes the events to stderr and exits 2, and Claude Code wakes the session
with them as a system reminder. The next turn end starts the next wait. Fail open. `DELIVERY_NO_WAKE=1` switches it off.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import hooklib as H  # noqa: E402


def main():
    if H.hooks_off() or os.environ.get('DELIVERY_NO_WAKE') == '1':
        return 0
    data = H.read_input()
    root = H.find_root(data)
    if not root:
        return 0
    cfg = H.load_config(root)
    import delivery_wake as W
    every = int((cfg.get('wake') or {}).get('every_s') or W.DEFAULT_EVERY_S)
    if not W.writer_live(root, every):       # no writer, no events: the SessionStart hook starts it
        return 0
    sid = str(data.get('session_id') or 'default')
    poll = float(os.environ.get('DELIVERY_WAKE_POLL') or W.WAKE_POLL_S)
    return W.wake_rewake(root, sid, poll=poll)


if __name__ == '__main__':
    try:
        code = main()
    except Exception as exc:   # fail open
        H.warn('wake hook skipped (%s: %s)' % (type(exc).__name__, exc))
        code = 0
    sys.exit(0 if code is None else code)
