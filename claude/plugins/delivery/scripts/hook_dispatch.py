#!/usr/bin/env python3
"""One dispatcher per hook event (DL-145): `hook_dispatch.py <event>` runs the parts of an event in one process.

Before, one event started up to three python processes (each with its own start and imports). Now hooks.json starts one:

    pre_tool    hook_pre_tool (every matched tool), hook_design_edit (Edit, MultiEdit, Write)
    post_tool   hook_post_tool (the recorder), hook_test_cost (Edit, MultiEdit, Write; not on a failure)
    prompt      hook_post_tool (stamps the prompt), hook_prompt_notes, hook_design_edit (clears its count)
    stop        hook_stop, hook_design_edit (clears its count)
    start       hook_session_start, hook_cloud_setup

Each part keeps its own `main()` and its own fail-open rule: a part that raises is skipped, the others still run. The
input is read once and given to each part as its stdin. Each part prints its JSON answer; the dispatcher merges them the
way Claude Code merges parallel hooks: a deny wins over an allow, a block reason and every systemMessage and
additionalContext are joined, the last updatedInput stands. Standard library only.
"""
import contextlib
import importlib
import io
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

EDIT_TOOLS = ('Edit', 'MultiEdit', 'Write')
RECORDER_TOOLS = ('Bash', 'PowerShell', 'Agent', 'Task', 'RemoteTrigger', 'Artifact', 'AskUserQuestion')
PARTS = {
    'pre_tool': [('hook_pre_tool', None), ('hook_design_edit', EDIT_TOOLS)],
    'post_tool': [('hook_post_tool', RECORDER_TOOLS), ('hook_test_cost', EDIT_TOOLS)],
    'prompt': [('hook_post_tool', None), ('hook_prompt_notes', None), ('hook_design_edit', None)],
    'stop': [('hook_stop', None), ('hook_design_edit', None)],
    'start': [('hook_session_start', None), ('hook_cloud_setup', None)],
}


def merge(outs):
    """One JSON answer from the answers of the parts (each a dict); {} when none."""
    res, hso, messages, reasons = {}, {}, [], []
    for o in outs:
        if not isinstance(o, dict):
            continue
        for k, v in o.items():
            if k == 'systemMessage':
                messages.append(str(v))
            elif k == 'reason':
                reasons.append(str(v))
            elif k == 'hookSpecificOutput' and isinstance(v, dict):
                for hk, hv in v.items():
                    if hk == 'additionalContext':
                        hso[hk] = (hso[hk] + '\n' + str(hv)) if hk in hso else str(hv)
                    elif hk == 'permissionDecision':
                        if hso.get(hk) != 'deny':
                            hso[hk] = hv
                    elif hk == 'permissionDecisionReason':
                        hso[hk] = (hso[hk] + ' ' + str(hv)) if hk in hso else str(hv)
                    else:
                        hso[hk] = hv
            else:
                res[k] = v
    if hso:
        res['hookSpecificOutput'] = hso
    if messages:
        res['systemMessage'] = ' '.join(messages)
    if reasons:
        res['reason'] = '\n'.join(reasons)
    return res


def run_part(name, raw):
    """([answer dicts], stderr text) of one part, run with `raw` as its stdin. Never raises."""
    out, err = io.StringIO(), io.StringIO()
    old_in = sys.stdin
    sys.stdin = io.TextIOWrapper(io.BytesIO(raw), encoding='utf-8')
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                mod = importlib.import_module(name)
                mod.main()
            except SystemExit:
                pass
            except Exception as exc:  # noqa: BLE001 - fail open, per part
                print('luismc-delivery: %s skipped (%s: %s)' % (name, type(exc).__name__, exc), file=sys.stderr)
    finally:
        sys.stdin = old_in
    answers = []
    for line in out.getvalue().splitlines():
        try:
            answers.append(json.loads(line))
        except ValueError:
            pass
    return answers, err.getvalue()


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    event = argv[0] if argv else ''
    if event not in PARTS:
        print('luismc-delivery: unknown hook event %r' % event, file=sys.stderr)
        return 0
    if os.environ.get('CLAUDE_DELIVERY_HOOKS', 'on').strip().lower() in ('off', '0', 'false', 'no'):
        return 0
    raw = sys.stdin.buffer.read()
    try:
        data = json.loads(raw.decode('utf-8', 'replace') or '{}')
    except ValueError:
        data = {}
    tool = data.get('tool_name') if isinstance(data, dict) else None
    if event == 'post_tool' and isinstance(data, dict) and data.get('hook_event_name') == 'PostToolUseFailure':
        parts = [p for p in PARTS[event] if p[0] != 'hook_test_cost']
    else:
        parts = PARTS[event]
    answers, errs = [], []
    for name, tools in parts:
        if tools is not None and tool not in tools:
            continue
        got, err = run_part(name, raw)
        answers.extend(got)
        if err:
            errs.append(err)
    for e in errs:
        sys.stderr.write(e)
    merged = merge(answers)
    if merged:
        print(json.dumps(merged))
    return 0


if __name__ == '__main__':
    try:
        code = main()
    except Exception as exc:  # noqa: BLE001 - fail open
        print('luismc-delivery: dispatcher skipped (%s: %s)' % (type(exc).__name__, exc), file=sys.stderr)
        code = 0
    sys.exit(code or 0)
