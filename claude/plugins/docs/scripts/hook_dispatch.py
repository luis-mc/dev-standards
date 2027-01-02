"""One process per hook event (DL619). Runs the handlers of one event in this process and prints one JSON answer.

`python hook_dispatch.py stop` runs the docs Stop check and the record Stop check. `session-start` runs the docs rule
and the record session start. Each handler is the `main()` of its own script, which keeps its own tests. The handler
prints one JSON object or nothing; this module reads the hook input once, gives each handler the same text and joins
the answers: the first `decision` wins, `systemMessage` texts join with a newline, `additionalContext` texts join
with a blank line. A handler that fails is skipped (fail open). Nothing runs in a project that has not adopted the
plugin: the file-only test in hook_adopt comes before any other import.
"""
import contextlib
import io
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from hook_adopt import not_adopted  # noqa: E402

EVENTS = {
    'stop': ('hook_stop_docs', 'hook_stop_artifacts'),
    'session-start': ('hook_session_start_docs', 'hook_session_start_artifacts'),
}


class _Stdin:
    """A stdin that several handlers can read: text and binary."""

    def __init__(self, raw):
        self.buffer = io.BytesIO(raw)
        self._text = raw.decode('utf-8', 'replace')

    def read(self, *args):
        return self._text


def run_handler(module_name, raw):
    """(stdout text, exit code) of `module_name.main()` run with `raw` as stdin; ('', 0) when it fails."""
    out = io.StringIO()
    old_stdin = sys.stdin
    sys.stdin = _Stdin(raw)
    try:
        module = __import__(module_name)
        with contextlib.redirect_stdout(out):
            code = module.main()
    except (Exception, SystemExit) as exc:   # fail open: one broken handler must not stop the other
        print('luismc-docs: %s skipped (%s: %s)' % (module_name, type(exc).__name__, exc), file=sys.stderr)
        return '', 0
    finally:
        sys.stdin = old_stdin
    return out.getvalue(), code if isinstance(code, int) else 0


def parse(text):
    try:
        data = json.loads(text) if text.strip() else None
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


def combine(answers):
    """One answer from the handlers' answers (a list of dicts)."""
    out = {}
    messages, contexts = [], []
    for a in answers:
        if 'decision' in a and 'decision' not in out:
            out['decision'] = a['decision']
            out['reason'] = a.get('reason', '')
        elif 'decision' in a and a.get('reason'):
            out['reason'] = out.get('reason', '') + '\n\n' + a['reason']
        if a.get('systemMessage'):
            messages.append(a['systemMessage'])
        spec = a.get('hookSpecificOutput')
        if isinstance(spec, dict):
            if spec.get('additionalContext'):
                contexts.append(spec['additionalContext'])
            out.setdefault('hookSpecificOutput', {'hookEventName': spec.get('hookEventName')})
    if messages:
        out['systemMessage'] = '\n'.join(messages)
    if contexts:
        out['hookSpecificOutput']['additionalContext'] = '\n\n'.join(contexts)
    return out


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    names = EVENTS.get(argv[0]) if argv else None
    if not names:
        print('usage: hook_dispatch.py stop|session-start', file=sys.stderr)
        return 0
    try:
        raw = sys.stdin.buffer.read()
    except Exception:
        raw = b''
    try:
        data = json.loads(raw.decode('utf-8', 'replace')) if raw.strip() else {}
    except ValueError:
        data = {}
    if not isinstance(data, dict):
        data = {}
    if not_adopted(data):      # the whole event: no import, no git call, no file
        return 0
    answers, code = [], 0
    for name in names:
        text, rc = run_handler(name, raw)
        a = parse(text)
        if a:
            answers.append(a)
        code = code or rc
    out = combine(answers)
    if out:
        print(json.dumps(out))
    return code


if __name__ == '__main__':
    try:
        rc = main()
    except Exception as exc:   # fail open
        print('luismc-docs: hook dispatcher skipped (%s: %s)' % (type(exc).__name__, exc), file=sys.stderr)
        rc = 0
    sys.exit(rc)
