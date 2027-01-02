"""The queue of status events waiting for the session (ARTIFACTSPEC §8.1).

Shared by the hooks and project_artifacts.py. The queue lives at
<repo>/.claude/artifacts-queue.json, is gitignored, and is never part of the
record. Standard library only.
"""
import contextlib
import json
import os
import subprocess
import time
from datetime import datetime, timezone

QUEUE_NAME = os.path.join('.claude', 'artifacts-queue.json')
WORKTREE_ENV = 'LUISMC_ARTIFACTS_WORKTREE'                       # R4.24
LOCAL_NAME = os.path.join('.claude', 'artifacts-local.json')     # git-ignored, machine-specific
DEFAULT_WORKTREE = os.path.join('.claude', 'worktrees', 'artifacts-record')


class WorktreeSettingError(ValueError):
    """The record worktree setting is not an absolute, usable path."""


SETTINGS_NAME = os.path.join('.claude', 'artifacts.json')       # committed, per project
DEFAULT_RECORD_REL = 'docs/artifacts'       # when .claude/artifacts.json exists and names no record_dir
PROJECT_RECORD_REL = 'docs/project'         # the default with neither .claude/artifacts.json nor a docs.json record_dir (D182)
DOCS_SETTINGS_NAME = os.path.join('docs', 'docs.json')


class RecordDirError(ValueError):
    """The record_dir setting is not a relative folder under docs/."""


def check_record_rel(raw, source='record_dir'):
    """The normalized record folder (forward slashes) for a candidate value; RecordDirError when it is not
    a relative path strictly under docs/."""
    if not isinstance(raw, str) or not raw.strip() or '\0' in raw:
        raise RecordDirError('%s must be a relative folder under docs/' % source)
    text = raw.strip().replace('\\', '/')
    if text.startswith('/') or (len(text) > 1 and text[1] == ':'):
        raise RecordDirError('%s must be relative, got "%s"' % (source, raw))
    parts = [p for p in text.split('/') if p not in ('', '.')]
    if '..' in parts:
        raise RecordDirError('%s must not contain "..", got "%s"' % (source, raw))
    if len(parts) < 2 or parts[0] != 'docs':
        raise RecordDirError('%s must be a folder under docs/ (for example docs/work/artifacts), got "%s"' % (source, raw))
    return '/'.join(parts)


def _docs_json_rel(root):
    """record_dir of docs/docs.json, else docs/project. An unreadable file or a missing key gives the default,
    except that a record already in the old default folder (docs/artifacts has a manifest, docs/project has
    none) is still found there, so a project that never wrote .claude/artifacts.json keeps working."""
    try:
        with open(os.path.join(root, DOCS_SETTINGS_NAME), encoding='utf-8') as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        data = None
    if isinstance(data, dict) and 'record_dir' in data:
        return check_record_rel(data['record_dir'], 'docs/docs.json record_dir')
    has = lambda rel: os.path.isfile(os.path.join(root, *rel.split('/'), 'manifest.json'))  # noqa: E731
    if has(DEFAULT_RECORD_REL) and not has(PROJECT_RECORD_REL):
        return DEFAULT_RECORD_REL
    return PROJECT_RECORD_REL


def _docs_json_rel_safe(root):
    try:
        return _docs_json_rel(root)
    except RecordDirError:
        return PROJECT_RECORD_REL


def record_rel(root):
    """The record folder relative to the repository root: "record_dir" in <root>/.claude/artifacts.json,
    else docs/artifacts when that file exists. With no such file: "record_dir" in docs/docs.json, else
    docs/project (D182). Raises RecordDirError when the setting is set and unusable."""
    path = os.path.join(root, SETTINGS_NAME)
    if not os.path.isfile(path):
        return _docs_json_rel(root)
    try:
        with open(path, encoding='utf-8') as fh:
            data = json.load(fh)
    except (OSError, ValueError) as e:
        raise RecordDirError('%s cannot be read: %s' % (SETTINGS_NAME.replace(os.sep, '/'), e))
    if not isinstance(data, dict):
        raise RecordDirError('%s must hold a JSON object' % SETTINGS_NAME.replace(os.sep, '/'))
    if 'record_dir' not in data:
        return DEFAULT_RECORD_REL
    return check_record_rel(data['record_dir'], '.claude/artifacts.json record_dir')


def record_rel_safe(root):
    """record_rel for the hooks: an unusable setting falls back to the default, never raises."""
    try:
        return record_rel(root)
    except RecordDirError:
        return DEFAULT_RECORD_REL if os.path.isfile(os.path.join(root, SETTINGS_NAME)) else _docs_json_rel_safe(root)


def _same_path(a, b):
    return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))


def _inside(child, parent):
    c, p = os.path.normcase(os.path.realpath(child)), os.path.normcase(os.path.realpath(parent))
    return c == p or c.startswith(p.rstrip('\\/') + os.sep)


def default_worktree(root):
    return os.path.join(root, DEFAULT_WORKTREE)


def record_worktree(root):
    """Where the retired record worktree was (R4.24); used only to migrate its record once (AR50).
    The record now lives in docs/artifacts/ of the working tree and the plugin never commits it.


    The environment variable LUISMC_ARTIFACTS_WORKTREE first, else "record_worktree" in
    <root>/.claude/artifacts-local.json, else <root>/.claude/worktrees/artifacts-record.
    A set value must be an absolute path outside the repository's .git and not holding the
    repository; anything else raises WorktreeSettingError.
    """
    raw, source = os.environ.get(WORKTREE_ENV), WORKTREE_ENV
    if not raw:
        raw, source = None, None
        path = os.path.join(root, LOCAL_NAME)
        if os.path.isfile(path):
            try:
                with open(path, encoding='utf-8') as fh:
                    data = json.load(fh)
            except (OSError, ValueError) as e:
                raise WorktreeSettingError('%s cannot be read: %s' % (LOCAL_NAME, e))
            if not isinstance(data, dict):
                raise WorktreeSettingError('%s must hold a JSON object' % LOCAL_NAME)
            if 'record_worktree' in data:
                raw, source = data['record_worktree'], LOCAL_NAME + ' record_worktree'
    if raw is None:
        return default_worktree(root)
    if not isinstance(raw, str) or not raw.strip() or '\0' in raw:
        raise WorktreeSettingError('%s must be a path' % source)
    raw = raw.strip()
    if not os.path.isabs(raw) or (os.name == 'nt' and not os.path.splitdrive(raw)[0]):
        raise WorktreeSettingError('%s must be an absolute path, got "%s"' % (source, raw))
    path = os.path.normpath(raw)
    if _inside(root, path):
        raise WorktreeSettingError('%s "%s" is or contains the repository' % (source, raw))
    if _inside(path, os.path.join(root, '.git')):
        raise WorktreeSettingError('%s "%s" is inside .git' % (source, raw))
    return path


_ROOTS = {}      # DL621: start folder -> top of its checkout; one git call per folder and command


def repo_root(start=None):
    """Top of the git checkout containing `start` (default: cwd), or None."""
    ck = start or os.getcwd()
    if ck not in _ROOTS:
        _ROOTS[ck] = _repo_root(ck)
    return _ROOTS[ck]


def _repo_root(start=None):
    try:
        out = subprocess.run(['git', 'rev-parse', '--show-toplevel'], cwd=start or os.getcwd(),
                             capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if out.returncode != 0:
        return None
    return out.stdout.strip() or None


def queue_path(root):
    return os.path.join(root, QUEUE_NAME)


def read_queue(root):
    """List of events; [] when the file is missing or unreadable."""
    try:
        with open(queue_path(root), encoding='utf-8') as f:
            data = json.load(f)
    except (OSError, ValueError):
        return []
    return data.get('events', []) if isinstance(data, dict) else []


def read_dismissed(root):
    """DL568: [[task id, pull request number], ...] the session cleared without taking the suggested status."""
    try:
        with open(queue_path(root), encoding='utf-8') as f:
            data = json.load(f)
    except (OSError, ValueError):
        return []
    raw = data.get('dismissed', []) if isinstance(data, dict) else []
    return [[p[0], p[1]] for p in raw if isinstance(p, (list, tuple)) and len(p) == 2]


def _write(root, events, dismissed=None):
    if dismissed is None:
        dismissed = read_dismissed(root)
    p = queue_path(root)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = '%s.%d.tmp' % (p, os.getpid())
    with open(tmp, 'w', encoding='utf-8', newline='\n') as f:
        json.dump({'events': events, 'dismissed': dismissed}, f, indent=1)
        f.write('\n')
    os.replace(tmp, p)


@contextlib.contextmanager
def _locked(root, wait=5.0):
    """Serialize read, change and write of the queue (F21): a lock file made with O_EXCL. A lock older than
    `wait` seconds is taken over; the work never fails because of the lock."""
    path = queue_path(root) + '.lock'
    os.makedirs(os.path.dirname(path), exist_ok=True)
    deadline = time.time() + wait
    held = False
    while True:
        try:
            os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            held = True
            break
        except FileExistsError:
            if time.time() > deadline:
                try:
                    os.remove(path)
                except OSError:
                    pass
                deadline = time.time() + wait
            time.sleep(0.01)
        except OSError:
            break
    try:
        yield
    finally:
        if held:
            try:
                os.remove(path)
            except OSError:
                pass


def append_event(root, task_id, suggested_status, event, command='', prs=None, release_pending=False):
    """Queue one event; an identical (id, status, event) entry is not added twice. `prs` (DL568) are the
    pull request numbers a merge event is about; `release_pending` marks a merge whose release is not out."""
    with _locked(root):
        events = read_queue(root)
        if any(e.get('id') == task_id and e.get('suggested_status') == suggested_status
               and e.get('event') == event for e in events):
            return events
        events.append({'id': task_id, 'suggested_status': suggested_status, 'event': event,
                       'command': command[:200],
                       **({'prs': sorted(prs)} if prs else {}),
                       **({'release_pending': True} if release_pending else {}),
                       'time': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')})
        _write(root, events)
        return events


def remove_events(root, task_id=None, accepted_status=None):
    """Remove the events of one task, or all events when task_id is None. DL568: the (task id, pull request
    number) pairs of a removed event that carries `prs` are remembered as dismissed, unless the event's
    suggested status is `accepted_status` (the status the session just set)."""
    with _locked(root):
        dismissed = read_dismissed(root)
        keep = []
        for e in read_queue(root):
            if task_id is None or e.get('id') == task_id:
                if accepted_status is None or e.get('suggested_status') != accepted_status:
                    for n in e.get('prs') or []:
                        if [e.get('id'), n] not in dismissed:
                            dismissed.append([e.get('id'), n])
            else:
                keep.append(e)
        _write(root, keep, dismissed)
        return keep
