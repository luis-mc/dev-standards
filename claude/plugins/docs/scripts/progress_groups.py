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


# One counter list for both Full Progress pages (DS354). The HTML header badges and the Markdown counter row both
# call `counters`: same names, same order, same numbers. Each item is (key, label, count).
COUNTER_KEYS = (('needs-you', 'Needs you'), ('running', 'Running'), ('built', 'Built'), ('waiting', 'Waiting'),
                ('on-hold', 'On hold'), ('to-do', 'To do'), ('live-24h', 'Live in 24 h'))
LIVE_HOURS = 24
ALWAYS_SHOWN = ('needs-you',)       # the others are left out when zero


def _moment(value):
    import datetime as dt
    try:
        text = str(value).strip()
        d = dt.datetime.fromisoformat(text[:-1] + '+00:00' if text.endswith('Z') else text)
    except (ValueError, TypeError):
        return None
    return d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)


def waits_on_owner(task) -> bool:
    return task.get('status') in ('Waiting', 'On hold') and task.get('waits_on') == 'owner'


def counters(tasks, now, open_decisions=0, shown_only=True):
    """[(key, label, n)] in COUNTER_KEYS order. Needs you holds Needs you, Failed, a Waiting or On hold task that
    waits on the owner (R5.34a) and the open decisions. Live in 24 h counts Live tasks changed in the last 24 hours."""
    import datetime as dt
    tasks = [t for t in tasks if isinstance(t, dict)]
    n = {k: 0 for k, _ in COUNTER_KEYS}
    cutoff = now - dt.timedelta(hours=LIVE_HOURS)
    for t in tasks:
        s = t.get('status')
        if s in ('Needs you', 'Failed') or waits_on_owner(t):
            n['needs-you'] += 1
        elif s == 'Running':
            n['running'] += 1
        elif s == 'Built':
            n['built'] += 1
        elif s == 'Waiting':
            n['waiting'] += 1
        elif s == 'On hold':
            n['on-hold'] += 1
        elif s == 'To do':
            n['to-do'] += 1
        elif s == 'Live':
            m = _moment(t.get('changed'))
            if m is not None and m >= cutoff:
                n['live-24h'] += 1
    n['needs-you'] += open_decisions
    return [(k, label, n[k]) for k, label in COUNTER_KEYS if not shown_only or n[k] or k in ALWAYS_SHOWN]


def last_change(reg, fallback=None):
    """The one 'last update' of both pages: the time the record last changed (registry `updated`)."""
    return _moment(reg.get('updated')) or fallback
