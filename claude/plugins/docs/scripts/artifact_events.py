"""Queued events that code applies to the record (DL620).

The queue (artifact_queue.py) holds status events the hooks saw. Most need the session's judgement. Two have one
meaning, so the end-of-turn hook applies them with no model turn:

- a merged pull request: the task goes to the status the merge suggests (`Live`, or `Built` when the project
  releases later or the task rides a release that is not out). The event already holds that status.
- a failed CI watch: the task goes to `Failed`, when it is open (Running, Waiting, To do or Needs you).

Everything else stays queued for the session: a closed pull request (it may be a restart), a passed CI watch, a
created or ready pull request, a deploy. A task that is unknown, at or past the status, or has two different events
is left alone. A write the record refuses stays queued. The write is one `set-task-statuses` call.
Standard library only.
"""
import json
import os
import tempfile

MERGE_EVENTS = ('gh pr merge', 'pull request merged')
FAILED_EVENTS = ('gh run watch failed', 'ci_watch failed')
OPEN_FOR_FAILED = ('Running', 'Waiting', 'To do', 'Needs you')
MERGE_STATUSES = ('Live', 'Built')


def auto_status(event, task):
    """The status code gives this event for this task, or None when the session must judge it."""
    if event.get('event') in MERGE_EVENTS and event.get('suggested_status') in MERGE_STATUSES:
        return event['suggested_status']
    if event.get('event') in FAILED_EVENTS and event.get('suggested_status') == 'Failed' \
            and task.get('status') in OPEN_FOR_FAILED:
        return 'Failed'
    return None


def plan(queue, tasks):
    """([{'id', 'status', 'event'}], [events left for the session]) for the queue and the registry's tasks
    (a list of dicts). A task is taken only when it exists and every one of its events gives the same status."""
    by_id = {t.get('id'): t for t in tasks if isinstance(t, dict)}
    events = [e for e in queue if isinstance(e, dict)]
    per = {}
    for e in events:
        per.setdefault(e.get('id'), []).append(e)
    items, taken = [], set()
    for tid, evs in per.items():
        if tid not in by_id:
            continue
        found = [auto_status(e, by_id[tid]) for e in evs]
        if None in found or len(set(found)) != 1:
            continue      # one event the code cannot read, or a merge and a failure together: the session decides
        items.append({'id': tid, 'status': found[0], 'event': evs[0].get('event')})
        taken.add(tid)
    return items, [e for e in events if e.get('id') not in taken]


def apply_items(root, items, run_batch):
    """Write `items` with one batch call. `run_batch(path)` runs `set-task-statuses --file <path> --json` from `root`
    and returns (exit code, stdout). Returns the results list ([{'id', 'result', ...}]); [] when the call gave
    nothing readable."""
    if not items:
        return []
    fd, path = tempfile.mkstemp(prefix='artifact-events-', suffix='.json')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump([{'id': i['id'], 'status': i['status']} for i in items], f)
        rc, out = run_batch(path)
    finally:
        try:
            os.remove(path)
        except OSError:
            pass
    if rc not in (0, 1):
        return []
    try:
        data = json.loads(out)
        return [r for r in data.get('tasks', []) if isinstance(r, dict)]
    except (ValueError, AttributeError):
        return []


def settle(root, items, results):
    """Drop the queued events of the tasks the record now has at the status (written, or already there). Returns
    the one-line message, or ''."""
    from artifact_queue import remove_events
    by_id = {r.get('id'): r for r in results}
    done = []
    for item in items:
        r = by_id.get(item['id'])
        if r and r.get('result') in ('set', 'skipped'):
            remove_events(root, item['id'], accepted_status=item['status'])
            if r['result'] == 'set':
                done.append('%s -> %s (%s)' % (item['id'], item['status'], item['event']))
    if not done:
        return ''
    return 'luismc-docs: applied %d status change%s from events: %s.' % (len(done), '' if len(done) == 1 else 's',
                                                                       '; '.join(done))
