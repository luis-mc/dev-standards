#!/usr/bin/env python3
"""record_merge.py - a deterministic three-way merge of the project record (DL622).

Two branches that each add or change tasks change the same files: registry.json, manifest.json, the rendered
pages and a feature's history.json. Git cannot merge them: one JSON file holds every task, and every write stamps
times. This module merges them by meaning. It keeps the file format. It is used by `project_artifacts.py
record-merge`, which is both a command and a git merge driver (installed by `install-merge-driver`, never by
default).

The rules, in short:

- registry.json: the tasks are merged one by one by ID, and field by field. A field that only one side changed
  takes that side's value. A field that both sides changed differently takes the value of the side whose row was
  changed later (`changed`), ties by the larger text, so the answer does not depend on which side is which.
  A row one side added is added. Two different rows with the same ID (both branches took the next ID) keep the
  ID on the row that was changed first, and the other gets the next free ID of its prefix; its `rides` and
  `release_waits_on` follow. `updated` is the later of the two. Rows are stored in ID order.
- manifest.json: merged key by key the same way. Lists of entries (`feature_artifacts`, `retired_features`,
  `retired`, `deleted`) are merged by key; `project_prefixes` is a union; every `updated` is the later one.
- a feature's history.json: the entries of both sides, each once, in date order.
- a rendered page: the page of our side is kept. Run `render` after the merge; it draws the page again from
  the merged record.

The result is the same when the two sides are swapped. Nothing here reads git or the clock.
"""
from __future__ import annotations

import json
import re
from datetime import datetime

MISSING = object()
ID_RE = re.compile(r'^([A-Z]{2,5})(\d+)$')
ISO_RE = re.compile(r'^\d{4}-\d\d-\d\dT\d\d:\d\d(:\d\d)?([+-]\d\d:\d\d|Z)$')
REF_FIELDS = ('rides', 'release_waits_on', 'merge_into', 'into')
PUBLISH_FIELDS = ('url', 'published_sha256', 'published_at', 'published_fingerprint', 'deferred_until',
                  'pointer_published_at')
ENTRY_LISTS = {'feature_artifacts': ('key',), 'retired_features': ('key',), 'retired': ('key', 'url'),
               'deleted': ('key', 'url')}


class MergeError(Exception):
    pass


def canon(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False)


def dump_json(data):
    return json.dumps(data, indent=2, ensure_ascii=False) + '\n'


def parse_iso(text):
    if not isinstance(text, str) or not ISO_RE.match(text):
        return None
    try:
        return datetime.fromisoformat(text.replace('Z', '+00:00'))
    except ValueError:
        return None


def later(a, b):
    """The later of two ISO times; else the larger text. The same whichever comes first."""
    pa, pb = parse_iso(a), parse_iso(b)
    if pa is not None and pb is not None and pa != pb:
        return a if pa > pb else b
    return max(a, b, key=canon) if isinstance(a, str) and isinstance(b, str) else max(a, b, key=canon)


def task_key(t):
    m = ID_RE.match(str(t.get('id', '')))
    return (m.group(1), int(m.group(2))) if m else (str(t.get('id', '')), 0)


def row_age(task):
    """Sort key of a row by when it was changed, then by its text: which of two rows is the earlier."""
    p = parse_iso(task.get('changed'))
    return (p.timestamp() if p else 0.0, canon(task))


# ---------------------------------------------------------------------------------------------------------
# three-way merge of plain values
# ---------------------------------------------------------------------------------------------------------

def pick3(b, o, t, conflict):
    """Three-way: the side that changed wins; both changed differently: conflict(o, t)."""
    if o == t:
        return o
    if o == b:
        return t
    if t == b:
        return o
    return conflict(o, t)


def conflict_value(o, t):
    if isinstance(o, str) and isinstance(t, str) and parse_iso(o) and parse_iso(t):
        return later(o, t)
    return max((o, t), key=lambda v: canon(v) if v is not MISSING else '')


def merge_dict(b, o, t, conflict, order_from=None, special=None, path=()):
    """Merge three dicts key by key. Keys keep the base order; a key new on a side follows, in sorted order."""
    out = {}
    keys = list(b)
    keys += sorted({k for k in list(o) + list(t) if k not in b})
    for k in keys:
        bv, ov, tv = b.get(k, MISSING), o.get(k, MISSING), t.get(k, MISSING)
        if special is not None:
            hit = special(path + (k,), bv, ov, tv)
            if hit is not NotImplemented:
                if hit is not MISSING:
                    out[k] = hit
                continue
        if isinstance(ov, dict) and isinstance(tv, dict) and isinstance(bv, (dict, type(MISSING))):
            out[k] = merge_dict(bv if isinstance(bv, dict) else {}, ov, tv, conflict, special=special, path=path + (k,))
            continue
        v = pick3(bv, ov, tv, conflict)
        if v is not MISSING:
            out[k] = v
    return out


# ---------------------------------------------------------------------------------------------------------
# registry.json
# ---------------------------------------------------------------------------------------------------------

def merge_row(b, o, t):
    """One task, field by field. A field both sides changed differently comes from the side changed later."""
    first_o = row_age(o) >= row_age(t)          # True: our row is the later one

    def conflict(ov, tv):
        return ov if first_o else tv
    keys = list(b) + sorted({k for k in list(o) + list(t) if k not in b})
    out = {}
    for k in keys:
        bv, ov, tv = b.get(k, MISSING), o.get(k, MISSING), t.get(k, MISSING)
        if k == 'changed' and ov is not MISSING and tv is not MISSING:
            v = later(ov, tv) if ov != tv else ov
        else:
            v = pick3(bv, ov, tv, conflict)
        if v is not MISSING:
            out[k] = v
    return out


def _remap(task, moves):
    if not moves:
        return task
    out = dict(task)
    for f in REF_FIELDS:
        v = out.get(f)
        if isinstance(v, str) and v in moves:
            out[f] = moves[v]
        elif isinstance(v, list):
            out[f] = [moves.get(x, x) if isinstance(x, str) else x for x in v]
    return out


def merge_registry(base, ours, theirs):
    """(merged registry, notes). Each argument is a parsed registry.json ({} for a missing base)."""
    for name, r in (('base', base), ('ours', ours), ('theirs', theirs)):
        if not isinstance(r, dict) or not isinstance(r.get('tasks', []), list):
            raise MergeError('%s registry is not a registry object' % name)
    notes = []
    tb = {t['id']: t for t in base.get('tasks', []) if isinstance(t, dict) and 'id' in t}
    to = {t['id']: t for t in ours.get('tasks', []) if isinstance(t, dict) and 'id' in t}
    tt = {t['id']: t for t in theirs.get('tasks', []) if isinstance(t, dict) and 'id' in t}
    merged, renumber = {}, []          # renumber: (side, old ID, row)
    for tid in sorted(set(tb) | set(to) | set(tt), key=lambda x: task_key({'id': x})):
        b, o, t = tb.get(tid), to.get(tid), tt.get(tid)
        if o is not None and t is not None:
            if b is None and o != t:
                # both branches took this ID for a different row: the earlier row keeps it
                early, late = (o, t) if row_age(o) <= row_age(t) else (t, o)
                side = 'theirs' if late is t else 'ours'
                merged[tid] = early
                renumber.append((side, tid, late))
            else:
                merged[tid] = merge_row(b or {}, o, t) if o != t else o
        elif o is not None or t is not None:
            row = o if o is not None else t
            gone_from = 'theirs' if o is not None else 'ours'
            if b is None:
                merged[tid] = row                              # added by one side
            elif row == b:
                pass                                           # the other side removed it, this one left it
            else:
                merged[tid] = row                              # removed by one side, changed by the other: keep
                notes.append('%s was removed on the %s side and changed on the other; kept' % (tid, gone_from))
    if renumber:
        used = {}
        for tid in list(merged) + [tid for _s, tid, _r in renumber]:
            m = ID_RE.match(tid)
            if m:
                used[m.group(1)] = max(used.get(m.group(1), 0), int(m.group(2)))
        moves = {'ours': {}, 'theirs': {}}
        moved_rows = []
        for side, tid, row in sorted(renumber, key=lambda x: (task_key({'id': x[1]}), x[0])):
            m = ID_RE.match(tid)
            pfx = m.group(1)
            used[pfx] += 1
            new = '%s%d' % (pfx, used[pfx])
            moves[side][tid] = new
            notes.append('%s was taken by two different rows; the row of the %s side is now %s' % (tid, side, new))
            moved_rows.append((side, new, dict(row, id=new)))
        only = {'ours': {t for t in to if t not in tb and t not in tt}, 'theirs': {t for t in tt if t not in tb and t not in to}}
        for side, new, row in moved_rows:
            merged[new] = _remap(row, moves[side])
        for side in ('ours', 'theirs'):                      # rows only this side added point at its moved rows
            for tid in only[side]:
                if tid in merged:
                    merged[tid] = _remap(merged[tid], moves[side])
    rows = sorted(merged.values(), key=task_key)
    out = {}
    for k in list(base) + sorted({k for k in list(ours) + list(theirs) if k not in base}):
        if k == 'tasks':
            out['tasks'] = rows
            continue
        v = pick3(base.get(k, MISSING), ours.get(k, MISSING), theirs.get(k, MISSING), conflict_value)
        if v is not MISSING:
            out[k] = v
    if 'tasks' not in out:
        out['tasks'] = rows
    if isinstance(ours.get('updated'), str) and isinstance(theirs.get('updated'), str):
        out['updated'] = later(ours['updated'], theirs['updated'])
    return out, notes


# ---------------------------------------------------------------------------------------------------------
# manifest.json
# ---------------------------------------------------------------------------------------------------------

def _entry_key(entry, fields):
    return tuple(str(entry.get(f)) for f in fields) if isinstance(entry, dict) else (canon(entry),)


def _merge_entries(b, o, t, fields):
    """Lists of entries identified by key: merged entry by entry. Base order, then new entries in key order."""
    if not all(isinstance(x, list) for x in (b, o, t)):
        return pick3(b, o, t, conflict_value)
    db = {_entry_key(e, fields): e for e in b}
    do = {_entry_key(e, fields): e for e in o}
    dt = {_entry_key(e, fields): e for e in t}
    out = []
    for k in [_entry_key(e, fields) for e in b] + sorted(set(do) | set(dt) - set(db)):
        if k in [_entry_key(x, fields) for x in out]:
            continue
        be, oe, te = db.get(k), do.get(k), dt.get(k)
        if oe is not None and te is not None:
            both = oe if oe == te else (merge_dict(be or {}, oe, te, conflict_value, special=_manifest_special)
                                        if isinstance(oe, dict) and isinstance(te, dict) else max(oe, te, key=canon))
            out.append(both)
        elif oe is not None or te is not None:
            row = oe if oe is not None else te
            if be is None or row != be:
                out.append(row)
    return out


def _manifest_special(path, b, o, t):
    """Keys of the manifest that need more than 'the side that changed wins'. NotImplemented: no special rule."""
    key = path[-1]
    if len(path) == 1 and key in ENTRY_LISTS:
        v = _merge_entries(b if b is not MISSING else [], o if o is not MISSING else [], t if t is not MISSING else [],
                           ENTRY_LISTS[key])
        return v if (v or any(x is not MISSING for x in (b, o, t))) else MISSING
    if len(path) == 1 and key == 'project_prefixes' and all(isinstance(x, list) for x in (o, t)):
        return sorted({*(b if isinstance(b, list) else []), *o, *t})
    if key == 'updated' and isinstance(o, str) and isinstance(t, str):
        return later(o, t)
    if path == ('full_progress_artifact',) and isinstance(o, dict) and isinstance(t, dict):
        # where and when the page was published belong together: they come from the side that published last
        bd = b if isinstance(b, dict) else {}
        out = merge_dict(bd, o, t, conflict_value, special=_manifest_special, path=path)
        if any(o.get(f) != t.get(f) and o.get(f) != bd.get(f) and t.get(f) != bd.get(f) for f in PUBLISH_FIELDS):
            pick = o if (later(o.get('published_at', ''), t.get('published_at', '')) == o.get('published_at', '')) else t
            for f in PUBLISH_FIELDS:
                if f in pick:
                    out[f] = pick[f]
                else:
                    out.pop(f, None)
        return out
    return NotImplemented


def merge_manifest(base, ours, theirs):
    for name, r in (('base', base), ('ours', ours), ('theirs', theirs)):
        if not isinstance(r, dict):
            raise MergeError('%s manifest is not an object' % name)
    return merge_dict(base, ours, theirs, conflict_value, special=_manifest_special), []


# ---------------------------------------------------------------------------------------------------------
# content/<key>/history.json
# ---------------------------------------------------------------------------------------------------------

MONTHS = ('Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec')
STAMP_RE = re.compile(r'^(\d{1,2}) ([A-Z][a-z]{2}) (\d\d):(\d\d)$')


def _when(entry):
    """(month, day, hour, minute) of a history entry's `DD Mon HH:MM`, else zeros; the year is not written."""
    m = STAMP_RE.match(str(entry.get('date', ''))) if isinstance(entry, dict) else None
    if not m or m.group(2) not in MONTHS:
        return (0, 0, 0, 0)
    return (MONTHS.index(m.group(2)) + 1, int(m.group(1)), int(m.group(3)), int(m.group(4)))


def merge_history(base, ours, theirs):
    """The history is newest first. Entries both sides kept stay in their order; an entry either side added goes in
    front of them, newest first (ties by text). An entry a side deleted stays deleted."""
    for name, r in (('base', base), ('ours', ours), ('theirs', theirs)):
        if not isinstance(r, list):
            raise MergeError('%s history is not a list' % name)
    in_o, in_t, in_b = {canon(e) for e in ours}, {canon(e) for e in theirs}, {canon(e) for e in base}
    kept = [e for e in base if canon(e) in in_o and canon(e) in in_t]
    new, seen = [], set()
    for e in list(ours) + list(theirs):
        k = canon(e)
        if k not in in_b and k not in seen:
            seen.add(k)
            new.append(e)
    new.sort(key=lambda e: (_when(e), canon(e)), reverse=True)
    return new + kept, []


# ---------------------------------------------------------------------------------------------------------
# files
# ---------------------------------------------------------------------------------------------------------

def kind_of(name):
    """What a record file is, from its path: registry, manifest, history, page (a rendered page) or None."""
    base = str(name).replace('\\', '/').rsplit('/', 1)[-1]
    if base == 'registry.json':
        return 'registry'
    if base == 'manifest.json':
        return 'manifest'
    if base == 'history.json':
        return 'history'
    if base.endswith('.html') and (base.startswith('full-progress-') or base.startswith('feature-')):
        return 'page'
    return None


def _load(text, default):
    if text is None or not text.strip():
        return default
    try:
        return json.loads(text)
    except ValueError as exc:
        raise MergeError('not valid JSON: %s' % exc)


def merge_texts(name, base, ours, theirs):
    """(merged text, notes) for one record file, from the text of its three versions (None: no such version).
    A rendered page keeps our text; the page is drawn again by `render`."""
    kind = kind_of(name)
    if kind == 'page':
        return (ours if ours is not None else theirs if theirs is not None else ''), ['%s: render again to bring the page up to date' % name]
    if kind is None:
        raise MergeError('%s is not a record file this merge knows' % name)
    if ours is None or theirs is None:
        only = ours if ours is not None else theirs
        if only is None:
            raise MergeError('%s is missing on both sides' % name)
        return only, []
    if kind == 'registry':
        data, notes = merge_registry(_load(base, {}), _load(ours, {}), _load(theirs, {}))
    elif kind == 'manifest':
        data, notes = merge_manifest(_load(base, {}), _load(ours, {}), _load(theirs, {}))
    else:
        data, notes = merge_history(_load(base, []), _load(ours, []), _load(theirs, []))
    return dump_json(data), notes
