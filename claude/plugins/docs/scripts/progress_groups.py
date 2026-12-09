"""One task grouping for both Full Progress pages (R5.52). Standard library only, no model.

`group_by_release(tasks, order_by=None)` returns `(groups, rest)`. `groups` is a list of `(release row, riders)`
for each open release, whatever its status among the open ones (Running, Waiting, To do, Needs you, On hold).
A rider is a task that rides that release; it is listed under it whatever its own status. `rest` is every task
not placed in a group. The HTML page (render_artifacts.py) and the Markdown page (progress_md.py) both call it.
"""
import re

OPEN_STATUSES = ('Running', 'Waiting', 'To do', 'Needs you', 'On hold')  # R6.6
RIDER_ORDER = ('Running', 'Waiting', 'To do', 'Needs you', 'Failed', 'On hold', 'Built', 'Live', 'Dropped')  # R5.46
TASK_ID_RE = re.compile(r'^([A-Z]{2,5})(\d+)$')


def release_number(task):
    n = task.get('release') if isinstance(task, dict) else None
    return n if isinstance(n, int) and not isinstance(n, bool) and n > 0 else None


def is_release(task) -> bool:
    return isinstance(task, dict) and (task.get('release') is True or release_number(task) is not None)


def id_key(task):
    match = TASK_ID_RE.match(str(task.get('id', '')))
    return (match.group(1), int(match.group(2))) if match else (str(task.get('id', '')), 0)


def group_by_release(tasks, order_by=None):
    opens = [t for t in tasks if is_release(t) and t.get('status') in OPEN_STATUSES]
    opens.sort(key=order_by or (lambda t: (release_number(t) or 0, id_key(t))))
    open_ids = {t['id'] for t in opens}
    groups, placed = [], set()
    for rel in opens:
        mine = [t for t in tasks if t.get('rides') == rel['id'] and t['id'] != rel['id']]
        riders = [t for t in mine if not is_release(t)] + [t for t in mine if is_release(t) and t['id'] not in open_ids]
        riders.sort(key=lambda t: (RIDER_ORDER.index(t['status']) if t.get('status') in RIDER_ORDER else len(RIDER_ORDER),
                                   id_key(t)))
        groups.append((rel, riders))
        placed.add(rel['id'])
        placed.update(t['id'] for t in riders)
    return groups, [t for t in tasks if t['id'] not in placed]
