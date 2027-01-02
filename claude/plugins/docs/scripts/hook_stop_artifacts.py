#!/usr/bin/env python3
"""End-of-turn hook (Stop).

ARTIFACTSPEC section 8.2. Lets the turn end only when the queue is empty and
`project_artifacts.py pending` lists nothing; otherwise blocks the stop with
{"decision": "block", "reason": ...} naming each item and the commands to run
(R8.3). It acts on Full Progress only, the one published artifact: a pending entry
for a feature artifact is ignored (R8.11). It also blocks when this session started background work (marked by
hook_post_tool_use, R8.8) and the registry has no task in Running, Waiting or
Needs you (R8.10); once such a task exists the marker is cleared. The check fires
once per marker: the block that gives the background reason sets "told" on the marker,
and the next stop drops a told marker without blocking again; a turn let through after
the block limit also removes it. A new background call writes a fresh marker. After 3
consecutive blocks in one session with no change in what is pending it lets the
turn end and prints a systemMessage instead (R8.4), so a session that cannot
publish never loops. It never commits or pushes (AR50): it only reads the record (INV-4).

It also checks the plan rows of a report written in the turn (owner decision D238): a report under docs/work/
named like plan, audit, report or findings (`*.md`, changed after the turn start that hook_user_prompt_submit.py stamped on
UserPromptSubmit, D246; without a stamp, changed in the last 2 hours; and not yet found clean) whose
numbered rows under a Plan, Proposed, Proposals or Findings heading have no task in the registry (the row key `<tag>#<id>` in a task's item or detail, see
plan_rows_check.py) blocks the stop and lists the `task-add` lines. It reads the registry only.

Per-session state: <repo>/.claude/artifacts-stop-state.json, shaped
{"turn:<session_id>": {"start": <epoch>}, session_id: {"blocks": n, "last": <hash of what was pending>,
"background": {"started": <time>, ...}}}.

Seam for tests: CLAUDE_ARTIFACTS_SCRIPT overrides the path of project_artifacts.py.
Disable: CLAUDE_ARTIFACTS_HOOKS=off. Standard library only.
"""
import contextlib
import hashlib
import io
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from hook_post_tool_use import (STATE_NAME, adopted_root, command_for, hook_root, hooks_off,  # noqa: E402
                                load_manifest, merged_status_of, migration_reasons_now, origin_record_file,
                                parse_json, read_input, read_state, record_rel_of, run, script_path, warn,
                                worktree_dir, write_state)

BLOCK_LIMIT = 3          # R8.4; the ceiling in section 12 is 5, it may only be lowered
PENDING_TIMEOUT = 90
ACTIVE_STATUSES = ('Running', 'Waiting', 'Needs you')   # R8.10
try:
    import artifact_hourly as H
except ImportError:      # a broken install: the hourly and overdue checks are skipped
    H = None
try:
    import plan_rows_check as PRC
except ImportError:      # a broken install: the plan-rows check is skipped
    PRC = None
PLAN_REPORT_RE = re.compile(r'(^|[-_ ])(plan|audit|report|findings)[^/]*[.]md$', re.I)
PLAN_WINDOW = 2 * 3600   # without a turn-start stamp a report counts as written in this turn when it changed in the last 2 hours
BACKGROUND_NOTE = 'work started in the background with no Running task'
MIGRATION_NOTE = 'the artifact record needs migrating (run render)'


def run_pending_in_process(root):
    """(rc, stdout, stderr) of `project_artifacts.main(['pending', '--json'])` run in this process, from root, as the
    child would run it (same function, same working folder); None when it cannot be done, so the caller starts the
    child process instead. Used only for the plugin's own script, never for the test seam."""
    old_cwd = os.getcwd()
    try:
        import project_artifacts as PA
        out, err = io.StringIO(), io.StringIO()
        os.chdir(root)
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                rc = PA.main(['pending', '--json'])
        finally:
            os.chdir(old_cwd)
        return (rc if isinstance(rc, int) else 0), out.getvalue(), err.getvalue()
    except (Exception, SystemExit):
        return None


def run_batch_in_process(root, path):
    """(rc, stdout) of `project_artifacts.main(['set-task-statuses', '--file', path, '--json'])` run in this process from
    root; None when it cannot be done (the caller starts a child process)."""
    old_cwd = os.getcwd()
    try:
        import project_artifacts as PA
        out, err = io.StringIO(), io.StringIO()
        os.chdir(root)
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                rc = PA.main(['set-task-statuses', '--file', path, '--json'])
        finally:
            os.chdir(old_cwd)
        return (rc if isinstance(rc, int) else 0), out.getvalue()
    except (Exception, SystemExit):
        return None


def auto_apply_events(root, manifest, script):
    """DL620: apply the queued events that have one meaning (a merged pull request, a failed CI watch) with one
    `set-task-statuses` call and drop them from the queue; '' when nothing was applied, else the one-line message.
    A failure of any kind leaves the events queued for the session. CLAUDE_ARTIFACTS_AUTO_EVENTS=off turns it off."""
    if os.environ.get('CLAUDE_ARTIFACTS_AUTO_EVENTS', 'on').strip().lower() in ('off', '0', 'false', 'no'):
        return ''
    import artifact_events as EV
    queue = merge_queue(root, [], manifest)
    if not queue:
        return ''
    tasks = registry_tasks(root, manifest)
    if tasks is None:
        return ''
    items, _left = EV.plan(queue, tasks)
    if not items:
        return ''
    own = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'project_artifacts.py')

    def run_batch(path):
        r = run_batch_in_process(root, path) if os.path.abspath(script) == own else None
        if r is None:
            child = run(command_for(script) + ['set-task-statuses', '--file', path, '--json'], root, PENDING_TIMEOUT)
            r = (child[0], child[1]) if child else (2, '')
        return r

    results = EV.apply_items(root, items, run_batch)
    return EV.settle(root, items, results)


def pending_items(root, script, extra=None):
    """(artifacts, queue, retired, deferred) from `pending --json`; None when it cannot be read. Retired pages never
    change pending's exit code, so they are read from its output at exit 0 as well (R8.13). DL619: when `extra` is a
    dict, `extra['settling']` gets the settling entries of the same read, so `pending` runs once per Stop."""
    own = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'project_artifacts.py')
    r = None
    if os.path.abspath(script) == own:       # F4: one interpreter start less than a child process
        r = run_pending_in_process(root)
    if r is None:
        r = run(command_for(script) + ['pending', '--json'], root, PENDING_TIMEOUT)
    if r is None:
        warn('pending could not run (%s)' % script)
        return None
    rc, out, err = r
    if rc not in (0, 1):
        warn('pending failed (exit %d)' % rc)
        return None
    try:
        data = json.loads(out)
        artifacts = [a for a in data.get('artifacts', []) if isinstance(a, dict)]
        queue = [e for e in data.get('queue', []) if isinstance(e, dict)]
        retired = [e for e in data.get('retired', []) if isinstance(e, dict) and e.get('url')]
        deferred = [e for e in data.get('deferred', []) if isinstance(e, dict)]
        if extra is not None:
            extra['settling'] = [e for e in data.get('settling', []) if isinstance(e, dict)]
    except (ValueError, AttributeError, TypeError):
        if rc == 0:
            return [], [], [], []
        warn('pending printed output that is not JSON (exit 1)')
        return None
    return artifacts, queue, retired, deferred


SETTLE_NOTE = 'Full Progress changes are settling; publish once after the last change'


def settling_items(root, script):
    """R9.13 (AR72): the Full Progress entries `pending --json` held back because the record changed, or Full
    Progress was published, inside the settle window. [] when none or unreadable. Runs pending a second time
    only when the first read found nothing to ask for. DL619: the Stop hook no longer calls it; it takes the
    settling entries from its one read (pending_items `extra`)."""
    r = run(command_for(script) + ['pending', '--json'], root, PENDING_TIMEOUT)
    if r is None:
        return []
    try:
        return [e for e in json.loads(r[1]).get('settling', []) if isinstance(e, dict)]
    except (ValueError, AttributeError, TypeError):
        return []


def only_full_progress(artifacts):
    """R8.11: Full Progress is the only artifact that is published; any other entry is ignored."""
    return [a for a in artifacts if a.get('kind') == 'full-progress' or a.get('key') == 'full-progress']


MERGE_EVENTS = ('gh pr merge', 'pull request merged')


def merge_queue(root, queue, manifest=None):
    """The queue pending reported plus the queue file, without duplicates. DL445: a merge event says the
    manifest's merged_status (Built when the project installs or deploys later), never Live on its own."""
    from artifact_queue import read_queue
    status = merged_status_of(manifest) if isinstance(manifest, dict) else None
    merged, seen = [], set()
    for e in list(queue) + list(read_queue(root)):
        if not isinstance(e, dict):
            continue
        if (status and e.get('event') in MERGE_EVENTS and e.get('suggested_status') in ('Live', 'Built')
                and not e.get('release_pending')):
            e = dict(e, suggested_status=status)
        k = (e.get('id'), e.get('suggested_status'), e.get('event'))
        if k not in seen:
            seen.add(k)
            merged.append(e)
    return merged


def registry_tasks(root, manifest):
    """The task list from the freshest registry: the working tree, else origin/<branch>. None when none can be read."""
    branch = manifest.get('default_branch') if isinstance(manifest.get('default_branch'), str) else 'main'
    rel = os.path.join(*record_rel_of(root).split('/'), 'registry.json')
    sources = [os.path.join(worktree_dir(root), rel), 'origin',
               os.path.join(root, rel)]
    for source in sources:
        if source == 'origin':
            text = origin_record_file(root, branch, 'registry.json')
        else:
            try:
                with open(source, encoding='utf-8') as f:
                    text = f.read()
            except OSError:
                continue
        registry = parse_json(text, 'registry.json') if text is not None else None
        if registry is not None and isinstance(registry.get('tasks'), list):
            return [t for t in registry['tasks'] if isinstance(t, dict)]
    return None


def has_active_task(root, manifest):
    """True when a task is Running, Waiting or Needs you. An unreadable registry counts as yes
    (fail open)."""
    tasks = registry_tasks(root, manifest)
    if tasks is None:
        warn('registry.json unreadable; background-work check skipped')
        return True
    return any(t.get('status') in ACTIVE_STATUSES for t in tasks)


def freshness(root, manifest, artifacts):
    """R8.18, R8.19, R9.8 to R9.10: (stale, overdue). `stale` is a list of reasons to publish Full Progress although
    pending does not list it (published over 60 minutes ago, or a release task changed since); `overdue` is
    [(task, expected)] for open rows whose Expected time has passed. Both [] when Full Progress was never
    published or the registry cannot be read (fail open)."""
    if H is None:
        return [], []
    tasks = registry_tasks(root, manifest) or []
    stale = []
    if not artifacts:       # pending already lists it: the publish below covers these too
        mins = H.hourly_due(manifest, tasks=tasks)
        if mins is not None:
            stale.append('Full Progress was last published %d minutes ago (daily fail-safe, limit %d)'
                         % (mins, H.STALE_MINUTES))
        for t in H.release_changes(tasks, manifest):
            stale.append('release task %s changed to %s after the last publish' % (t.get('id'), t.get('status')))
    return stale, H.overdue_tasks(tasks, manifest)


def turn_start(state, sid):
    """The epoch time hook_user_prompt_submit.py stamped for this session's turn; None when there is no usable stamp."""
    entry = state.get('turn:' + sid)
    start = entry.get('start') if isinstance(entry, dict) else None
    return float(start) if isinstance(start, (int, float)) and not isinstance(start, bool) else None


def plan_report_files(root, since=None):
    """(relative path, absolute path, mtime) of the report-like Markdown files under docs/work/ changed since
    `since` (the turn start); with no stamp, only those changed in the last PLAN_WINDOW seconds."""
    found = []
    base = os.path.join(root, 'docs', 'work')
    now = time.time()
    for folder, _dirs, names in os.walk(base):
        for n in names:
            if not PLAN_REPORT_RE.search(n) or n.upper() == 'BRIEF.MD':
                continue
            full = os.path.join(folder, n)
            try:
                mtime = os.path.getmtime(full)
            except OSError:
                continue
            if (mtime >= since) if since is not None else (now - mtime <= PLAN_WINDOW):
                found.append((os.path.relpath(full, root).replace(os.sep, '/'), full, mtime))
    return sorted(found)


def plan_untasked(root, manifest, sid):
    """Rows of the reports written in this turn that no task carries: a list of row dicts (with a 'report' key).
    Reports found clean are remembered per session and file mtime, so they are not read again. [] when
    nothing is wrong or anything cannot be read (fail open)."""
    if PRC is None:
        return []
    state_path = os.path.join(root, STATE_NAME)
    state = read_state(state_path)
    files = plan_report_files(root, turn_start(state, sid))
    if not files:
        return []
    seen = state.get('plan:' + sid) if isinstance(state.get('plan:' + sid), dict) else {}
    todo = [f for f in files if seen.get(f[0]) != f[2]]
    if not todo:
        return []
    tasks = registry_tasks(root, manifest)
    if tasks is None:
        return []
    missing = []
    changed = False
    for rel, full, mtime in todo:
        try:
            with open(full, encoding='utf-8') as f:
                rows = PRC.find_rows(f.read(), PRC.tag_for(PRC.Path(rel)))
        except OSError:
            continue
        bad = PRC.untasked(rows, tasks)
        if bad:
            missing.extend(dict(r, report=rel) for r in bad)
        else:
            seen[rel] = mtime
            changed = True
    if changed:
        state.pop('plan:' + sid, None)
        state['plan:' + sid] = seen
        write_state(state_path, state)
    return missing


def build_plan_reason(script, rows):
    py = 'python "%s"' % script
    out = ['Numbered rows under a Plan, Proposed, Proposals or Findings heading of a report written this turn have no task. Task each one now, in this turn, with its '
           'key in the task detail (the key is <tag>#<id>), or move the row under a "Not proposed" heading with a reason:']
    for r in rows:
        out.append('- %s (%s): %s. Run: %s %s' % (r['key'], r['report'], r['text'][:100], py, PRC.task_add_line(r)))
    return chr(10).join(out)


def fingerprint(artifacts, queue, background=False, migration=False, stale=(), overdue=(), plan=()):
    """Stable hash of what is pending (keys and queued changes, not wording)."""
    parts = sorted([['artifact', str(a.get('key'))] for a in artifacts]
                   + [['event', str(e.get('id')), str(e.get('suggested_status'))] for e in queue]
                   + ([['background']] if background else [])
                   + ([['migration']] if migration else [])
                   + [['stale', 'hourly' if r.startswith('Full Progress') else r.split()[2]] for r in stale]
                   + [['overdue', str(t.get('id')), str(t.get('expected'))] for t, _w in overdue]
                   + [['plan', str(r.get('key'))] for r in plan])
    return hashlib.sha256(json.dumps(parts).encode('utf-8')).hexdigest()[:16]


def describe(artifacts, queue, background=False, migration=False, stale=(), overdue=(), plan=()):
    """One line per pending item, for the systemMessage."""
    lines = ['%s (%s)' % (a.get('title') or a.get('key'), a.get('file', '')) for a in artifacts]
    lines += ['%s -> %s' % (e.get('id'), e.get('suggested_status')) for e in queue]
    if background:
        lines.append(BACKGROUND_NOTE)
    if migration:
        lines.append(MIGRATION_NOTE)
    lines += list(stale)
    lines += [H.overdue_text(t) for t, _w in overdue]
    lines += ['plan row %s has no task' % r.get('key') for r in plan]
    return '; '.join(lines)


def build_migration_reason(script, reasons):
    return ('The artifact record is in an older format (%s). Migrate it in this turn: run '
            'python "%s" render, then run pending --json.' % ('; '.join(reasons), script))


def retired_message(retired):
    return ('luismc-docs: old claude.ai pages of feature artifacts are still up (%s). They are deleted only '
            'with the owner\'s confirmation: ask the owner, delete each confirmed page with the Artifact tool '
            '(action: delete), then run mark-deleted.'
            % '; '.join('%s %s' % (e.get('key'), e.get('url')) for e in retired))


def tell_once(root, sid, field, digest, message):
    """A systemMessage told once per session and per `digest` (kept in the stop state). '' when already told."""
    path = os.path.join(root, STATE_NAME)
    state = read_state(path)
    entry = state.get('rule:' + sid) if isinstance(state.get('rule:' + sid), dict) else {}
    if entry.get(field) == digest:
        return ''
    entry[field] = digest
    state.pop('rule:' + sid, None)
    state['rule:' + sid] = entry
    write_state(path, state)
    return message


def tell_retired_once(root, sid, retired):
    """R8.13: the systemMessage listing retired pages, once per session and per list. '' when already told."""
    if not retired:
        return ''
    digest = hashlib.sha256(json.dumps(sorted(e['url'] for e in retired)).encode('utf-8')).hexdigest()[:16]
    return tell_once(root, sid, 'told', digest, retired_message(retired))


def deferred_message(deferred):
    return ("luismc-docs: the Full Progress publish is deferred (claude.ai's daily limit): %s. Not asking for it "
            "before then; the end of the turn does not block on it."
            % '; '.join(str(e.get('reason') or 'deferred') for e in deferred)
            + ''.join('\nFull Progress is deferred until %s; local copy: %s'
                      % (str(e.get('reason') or '').replace('deferred until ', ''), e['local_path'])
                      for e in deferred if e.get('local_path')))


def tell_deferred_once(root, sid, deferred):
    """R9.7: one line saying the publish is deferred and until when, once per session and per deferral."""
    if not deferred:
        return ''
    digest = hashlib.sha256(json.dumps(sorted(str(e.get('until')) for e in deferred)).encode('utf-8')).hexdigest()[:16]
    return tell_once(root, sid, 'deferred', digest, deferred_message(deferred))


def build_reason(root, script, artifacts, queue):
    py = 'python "%s"' % script
    record = os.path.join(worktree_dir(root), *record_rel_of(root).split('/'))
    out = ['Project artifacts are not up to date. Finish this in the same turn:']
    for e in queue:
        i = e.get('id')
        out.append('- Queued status change %s -> %s (%s). If it is true, run: %s set-task-status %s "%s". '
                   'If not, drop it: %s queue clear --id %s'
                   % (i, e.get('suggested_status'), e.get('event', ''), py, i,
                      e.get('suggested_status'), py, i))
    if len(queue) > 1:      # DL620: one call for all of them, of any status, instead of one call each
        out.append('- To apply several of these at once, run: %s set-task-statuses --file - with a JSON list on standard input, '
                   'for example [{"id": "%s", "status": "%s"}, ...]. It sets each task and drops its queued events. '
                   'Drop the rest with queue clear.' % (py, queue[0].get('id'), queue[0].get('suggested_status')))
    for a in artifacts:
        key = a.get('key')
        target = ('update the existing artifact at %s' % a['url']) if a.get('url') else \
            'create it (first publish; after the Artifact tool is called, list the owner\'s artifacts first if the title may exist)'
        # `path` is the publish copy (links to the feature files as file:/// URLs); the committed file is the fallback
        source = a.get('path') or os.path.join(record, str(a.get('file', '')))
        out.append('- Publish "%s" once, now, at the end of the turn (%s; %s): publish the file %s with the Artifact '
                   'tool, unedited (%s), then run: %s mark-published %s --url <the artifact URL>. Order: 1) %s pending '
                   '--json --refresh; 2) publish the path it prints; 3) mark-published. Feature artifacts '
                   'are files in the repository and are never published.'
                   % (a.get('title') or key, a.get('file', ''), a.get('reason', 'pending'),
                      source, target, py, key, py))
    out.append('Then run %s pending --json to confirm nothing is left.' % py)
    return '\n'.join(out)


def build_stale_reason(script, stale):
    py = 'python "%s"' % script
    return ('Full Progress must be published again: %s. Finish this in the same turn: run %s pending --json --refresh, '
            'publish the file it names with the Artifact tool, unedited, then run %s mark-published full-progress '
            '--url <the artifact URL>. Make every status change first, then run pending, then publish, so the copy is never older '
            'than the record.' % ('; '.join(stale), py, py))


def split_overdue_once(state_path, manifest, overdue):
    """DP7 (D2): (rows to block on, message). A row past its Expected is told once, in a message and no block.
    A Running or Waiting row more than H.OVERDUE_WAKE_MINUTES past due blocks once (DL565).
    Each row is told once per Expected value; a row no longer overdue is forgotten. Fails open."""
    if H is None:
        return [], ''
    try:
        state = read_state(state_path)
        entry = state.get('overdue') if isinstance(state.get('overdue'), dict) else {}
        warn_rows, move_rows = H.overdue_split([t for t, _w in overdue], manifest, wake_after=H.OVERDUE_WAKE_MINUTES)
        live = {H.overdue_key(t) for t, _w in warn_rows + move_rows}
        warned = {k for k in entry.get('warned') or [] if k in live}
        moved = {k for k in entry.get('moved') or [] if k in live}
        new_warn = [(t, w) for t, w in warn_rows if H.overdue_key(t) not in warned]
        new_move = [(t, w) for t, w in move_rows if H.overdue_key(t) not in moved]
        warned |= {H.overdue_key(t) for t, _w in new_warn}
        moved |= {H.overdue_key(t) for t, _w in new_move}
        fresh = {'warned': sorted(warned), 'moved': sorted(moved)}
        if fresh != {'warned': sorted(entry.get('warned') or []), 'moved': sorted(entry.get('moved') or [])}:
            state.pop('overdue', None)         # keeps the key last, clear of the session pruning
            state['overdue'] = fresh
            write_state(state_path, state)
        text = ''
        if new_warn:
            text = 'luismc-docs: past Expected, told once: %s. Set the real status or a new Expected; a Running or '                    'Waiting row is told to the session %d minutes after it is due.' % (
                       '; '.join(H.overdue_text(t) for t, _w in new_warn), H.OVERDUE_WAKE_MINUTES)
        return new_move, text
    except Exception as exc:
        warn('overdue check skipped (%s: %s)' % (type(exc).__name__, exc))
        return [], ''


def build_overdue_reason(script, overdue):
    py = 'python "%s"' % script
    rows = '; '.join(H.overdue_text(t) for t, _w in overdue)
    return ('Open rows are more than %d minutes past their Expected time: %s. Late is not Needs you. Check the work, then set '
            'the real status or a new Expected (%s set-task-status <ID> <status> --expected "DD Mon ~HH:MM" --basis ...). '
            'Use "Needs you" only when the owner must act, with --reason "<what the owner must do>". Then publish Full Progress '
            'if pending lists it.' % (H.OVERDUE_WAKE_MINUTES, rows, py))


def build_background_reason(script):
    py = 'python "%s"' % script
    return ('Work was started in the background this turn but no task is Running. Record it with task-add '
            '(%s task-add --owner <key|project> --item ... --detail ... --expected ... --status Running) or '
            'set the task that covers it Running (%s set-task-status <ID> Running), then publish Full '
            'Progress if pending lists it. If the work is already finished, there is nothing to record: set its task '
            'Built only when it is finished, and release work still to come is its own task.' % (py, py))


def publisher_alive(root, now=None):
    """DL463: True while the Full Progress publisher module (hooks/full-progress-publisher.ts) is running and well.

    It touches .claude/artifacts-publish/auto-publish.alive every 30 s. It counts as alive when that file is under
    5 minutes old and the last line of auto-publish.log is not a failure. Then the model need not publish."""
    try:
        base = os.path.join(root, '.claude', 'artifacts-publish')
        age = (now if now is not None else time.time()) - os.path.getmtime(os.path.join(base, 'auto-publish.alive'))
        if age > 300:
            return False
        try:
            with open(os.path.join(base, 'auto-publish.log'), encoding='utf-8', errors='replace') as f:
                lines = [x for x in f.read().splitlines() if x.strip()]
        except OSError:
            lines = []
        return not (lines and re.search(r'failed|refused|no slug', lines[-1]))
    except OSError:
        return False


def progress_branch_on(manifest):
    """DL476 (R5.45): True when the manifest sets progress_branch.enabled to true."""
    cfg = manifest.get('progress_branch') if isinstance(manifest, dict) else None
    return isinstance(cfg, dict) and cfg.get('enabled') is True


def main():
    if hooks_off():
        return 0
    os.environ['CLAUDE_ARTIFACTS_TURN_END'] = '1'   # R9.13: the turn is ending; only the previous publish holds it
    data = read_input()
    root = adopted_root(data)       # DL619: a file-only test before any git call
    if not root:
        return 0
    manifest = load_manifest(root)
    if manifest is None:
        return 0
    script = script_path()
    try:
        applied = auto_apply_events(root, manifest, script)      # DL620: before pending, so pending sees the new record
    except Exception as exc:
        warn('events not applied by code (%s: %s)' % (type(exc).__name__, exc))
        applied = ''
    once = {}       # DL619: the settling entries of the one `pending` read
    found = pending_items(root, script, once)
    # pending unreadable: fail open on artifacts, but the queue file is still a fact
    artifacts, queue, retired, deferred = found if found is not None else ([], [], [], [])
    try:
        reasons = migration_reasons_now(root, manifest)       # R8.14: read-only, the hook never migrates
    except Exception as exc:
        warn('migration check skipped (%s: %s)' % (type(exc).__name__, exc))
        reasons = []
    migration = bool(reasons)
    artifacts = only_full_progress(artifacts)
    queue = merge_queue(root, queue, manifest)
    quiet_publish = publisher_alive(root)      # DL463: the publisher module publishes Full Progress, not the model
    progress_on = progress_branch_on(manifest)      # DL476 R5.45: Full Progress goes to the progress branch, not claude.ai
    if quiet_publish or progress_on:
        artifacts = []
    try:
        stale, overdue = freshness(root, manifest, artifacts)
        if quiet_publish or progress_on:
            stale = []
    except Exception as exc:
        warn('hourly and overdue checks skipped (%s: %s)' % (type(exc).__name__, exc))
        stale, overdue = [], []
    state_path = os.path.join(root, STATE_NAME)
    sid = str(data.get('session_id') or 'default')
    overdue, overdue_told = split_overdue_once(state_path, manifest, overdue)      # DP7: warn once; DL-63 blocks once for a row well past due
    try:
        plan = plan_untasked(root, manifest, sid)
    except Exception as exc:
        warn('plan-rows check skipped (%s: %s)' % (type(exc).__name__, exc))
        plan = []
    state = read_state(state_path)
    entry = state.get(sid) if isinstance(state.get(sid), dict) else {}
    marker = entry.get('background') if isinstance(entry.get('background'), dict) else None
    background = False
    if marker is not None:
        if has_active_task(root, manifest):
            marker = None     # a task is Running, Waiting or Needs you: the check is satisfied (R8.10)
            entry.pop('background', None)
            if not entry:
                state.pop(sid, None)
            else:
                state[sid] = entry
            write_state(state_path, state)
        elif marker.get('told'):
            # R8.10: the check fires once per marker. It was told at an earlier stop, so drop it now.
            marker = None
            entry.pop('background', None)
            if not entry:
                state.pop(sid, None)
            else:
                state[sid] = entry
            write_state(state_path, state)
        else:
            background = True
    try:
        told = tell_retired_once(root, sid, retired)      # R8.13: a message, never a block
    except Exception as exc:
        warn('retired pages not listed (%s: %s)' % (type(exc).__name__, exc))
        told = ''
    try:
        told_deferred = tell_deferred_once(root, sid, only_full_progress(deferred))      # R9.7: a message, never a block
    except Exception as exc:
        warn('deferred publish not listed (%s: %s)' % (type(exc).__name__, exc))
        told_deferred = ''
    told = '\n'.join(part for part in (applied, told, told_deferred, overdue_told) if part)
    if not artifacts and not queue and not background and not migration and not stale and not overdue and not plan:
        state = read_state(state_path)
        if sid in state:
            del state[sid]
            write_state(state_path, state)
        try:
            settling = once.get('settling', []) if found is not None else []
        except Exception as exc:
            warn('settle check skipped (%s: %s)' % (type(exc).__name__, exc))
            settling = []
        if settling:
            told = '\n'.join(part for part in (told, 'luismc-docs: %s (waiting %d s).' % (
                SETTLE_NOTE, max(int(e.get('wait_sec') or 0) for e in settling))) if part)
        if told:
            print(json.dumps({'systemMessage': told}))
        return 0
    state = read_state(state_path)
    digest = fingerprint(artifacts, queue, background, migration, stale, overdue, plan)
    blocks = entry.get('blocks', 0) if entry.get('last') == digest else 0
    if not isinstance(blocks, int):
        blocks = 0
    if blocks >= BLOCK_LIMIT:
        if 'background' in entry:      # R8.10: a turn let through removes the marker
            entry.pop('background', None)
            state[sid] = entry
            write_state(state_path, state)
        print(json.dumps({'systemMessage': '\n'.join(filter(None, [(
            'luismc-docs: letting the turn end after %d blocks with no change. Still unpublished, '
            'unapplied, unrecorded or unmigrated: %s. Run `pending` in the next session.'
            % (BLOCK_LIMIT, describe(artifacts, queue, background, migration, stale, overdue, plan))), told]))}))
        return 0
    state.pop(sid, None)   # keeps the most recently used session last
    new = {'blocks': blocks + 1, 'last': digest}
    if background:
        new['background'] = dict(marker, told=True)   # R8.10: told once
    state[sid] = new
    write_state(state_path, state)
    parts = []
    if artifacts or queue:
        parts.append(build_reason(root, script, artifacts, queue))
    if migration:
        parts.insert(0, build_migration_reason(script, reasons))
    if stale:
        parts.append(build_stale_reason(script, stale))
    if overdue:
        parts.append(build_overdue_reason(script, overdue))
    if background:
        parts.append(build_background_reason(script))
    if plan:
        parts.append(build_plan_reason(script, plan))
    out = {'decision': 'block', 'reason': '\n\n'.join(parts)}
    if told:
        out['systemMessage'] = told
    print(json.dumps(out))
    return 0


if __name__ == '__main__':
    try:
        code = main()
    except Exception as exc:   # fail open: a broken hook must not trap the session
        warn('end-of-turn hook skipped (%s: %s)' % (type(exc).__name__, exc))
        code = 0
    sys.exit(0 if code is None else code)
