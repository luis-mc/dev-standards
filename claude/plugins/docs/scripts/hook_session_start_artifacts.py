#!/usr/bin/env python3
"""Session-start hook (SessionStart).

ARTIFACTSPEC section 8.3. Delivers the plugin's rule file as
`hookSpecificOutput.additionalContext` in any repository that has a record
manifest, every session, whether or not `gh` works (R8.9), followed by what the
session must do about the record: the old rule copy, a migration, old claude.ai
pages to delete (R8.13 to R8.15). Notes the delivery in the stop state so the
after-command hook does not repeat it (R8.12). Before that it runs
`project_artifacts.py migrate` (AR50): it copies the old record worktree into docs/artifacts/ when that
copy is newer and prints a one-line note, which goes to the session context; otherwise it prints nothing.
The hook runs no git write and no gh write: no fetch, reset or worktree handling. Then catches up on
changes made outside a session: lists pull requests with `gh pr list` (read-only), and queues
`merged_status` for every task in Running, Waiting or To do whose branch `<ID>-*`
was merged, and `On hold` for one whose only pull requests were closed unmerged
(R8.5). When `gh` is missing or not signed in it queues nothing and prints one
systemMessage saying the catch-up was skipped (R8.6, fail open). It lists the
queued events in a systemMessage (R8.7). It only writes the queue (INV-4).

Seam for tests: CLAUDE_ARTIFACTS_GH overrides the gh executable (a .py path is
run with this interpreter).
Disable: CLAUDE_ARTIFACTS_HOOKS=off. Standard library only.
"""
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import forge  # noqa: E402

from hook_post_tool_use import (RULE_HEADING, RULE_PATH, TASK_ID_RE, adopted_root, command_for, context_text, record_rel_of,  # noqa: E402,F401
                                hook_root, hooks_off, load_manifest, mark_delivered,
                                merged_status_of, origin_record_file, parse_json, read_input,
                                rule_text, run, script_path, warn)

OPEN_STATUSES = ('Running', 'Waiting', 'To do')
GH_TIMEOUT = 30
MIGRATE_TIMEOUT = 60


def gh_command():
    return command_for(os.environ.get('CLAUDE_ARTIFACTS_GH') or 'gh')


def load_registry(root, branch):
    """The registry from the working tree (the record's home), else read-only from origin/<branch>."""
    path = os.path.join(root, *record_rel_of(root).split('/'), 'registry.json')
    try:
        with open(path, encoding='utf-8') as f:
            text = f.read()
    except OSError:
        text = origin_record_file(root, branch, 'registry.json')
    if text is None:
        return None
    return parse_json(text, 'registry.json')


GH_CACHE_NAME = os.path.join('.claude', 'artifacts-gh-cache.json')
GH_CACHE_SECONDS = 600      # DL619: a resume, clear or compact within 10 minutes reuses the last list
GH_CACHE_ENV = 'CLAUDE_ARTIFACTS_GH_CACHE_SECONDS'


def gh_cache_seconds():
    """Seconds a cached pull request list stays valid. The test seam (CLAUDE_ARTIFACTS_GH) is never cached unless
    CLAUDE_ARTIFACTS_GH_CACHE_SECONDS says so; 0 turns the cache off."""
    raw = os.environ.get(GH_CACHE_ENV)
    if raw is None:
        return 0 if os.environ.get('CLAUDE_ARTIFACTS_GH') else GH_CACHE_SECONDS
    try:
        return max(0, int(raw))
    except ValueError:
        return 0


def read_gh_cache(root):
    seconds = gh_cache_seconds()
    if seconds <= 0:
        return None
    try:
        with open(os.path.join(root, GH_CACHE_NAME), encoding='utf-8') as f:
            data = json.load(f)
        age = time.time() - float(data['at'])
        if 0 <= age <= seconds and data.get('prog') == gh_command() and isinstance(data.get('prs'), list):
            return data['prs']
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return None


def write_gh_cache(root, prs):
    if gh_cache_seconds() <= 0:
        return
    path = os.path.join(root, GH_CACHE_NAME)
    tmp = '%s.%d.tmp' % (path, os.getpid())
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump({'at': time.time(), 'prog': gh_command(), 'prs': prs}, f)
        os.replace(tmp, path)
    except OSError:
        try:
            os.remove(tmp)
        except OSError:
            pass


def list_pull_requests(root, adapter=None):
    """(prs, None) or (None, reason it was skipped). `adapter` has forge.prs_all (tests pass a fake). DL619: the
    real call is cached for GH_CACHE_SECONDS in .claude/artifacts-gh-cache.json; a failure is never cached."""
    if adapter is None:
        cached = read_gh_cache(root)
        if cached is not None:
            return cached, None
    adapter = adapter or forge
    try:
        prs = adapter.prs_all(200, cwd=root, timeout=GH_TIMEOUT, prog=gh_command())
    except forge.ForgeError as ex:
        if ex.returncode:
            return None, 'gh is not signed in or failed (exit %d)' % ex.returncode
        return None, 'gh printed output that is not JSON'
    except (OSError, subprocess.SubprocessError):
        return None, 'gh is not installed or did not answer'
    listed = [{'number': p.get('number'), 'headRefName': p.get('head_ref'), 'state': p.get('state'), 'mergedAt': p.get('merged_at')}
              for p in prs]
    if adapter is forge:
        write_gh_cache(root, listed)
    return listed, None


def outcomes_by_task(prs):
    """{task id: set of 'merged' | 'closed' | 'open'} over the pull requests' branches."""
    result = {}
    for pr in prs:
        m = TASK_ID_RE.match(str(pr.get('headRefName') or ''))
        if not m:
            continue
        state = str(pr.get('state') or '').upper()
        if state == 'MERGED' or pr.get('mergedAt'):
            kind = 'merged'
        elif state == 'CLOSED':
            kind = 'closed'
        else:
            kind = 'open'
        result.setdefault(m.group(1), set()).add(kind)
    return result


def merged_prs_by_task(prs):
    """DL568: {task id: sorted numbers of its merged pull requests}."""
    result = {}
    for pr in prs:
        m = TASK_ID_RE.match(str(pr.get('headRefName') or ''))
        if m and (str(pr.get('state') or '').upper() == 'MERGED' or pr.get('mergedAt')) \
                and isinstance(pr.get('number'), int):
            result.setdefault(m.group(1), set()).add(pr['number'])
    return {k: sorted(v) for k, v in result.items()}


def release_not_out(task, by_id):
    """DL568: True for a release task (it has a release number) or a task riding one, when that release is
    not Live."""
    def is_release(t):     # as project_artifacts.is_release (R5.40, R5.45)
        n = t.get('release') if isinstance(t, dict) else None
        return isinstance(t, dict) and (n is True or (isinstance(n, int) and not isinstance(n, bool) and n > 0))
    if is_release(task):
        target = task
    else:
        rides = task.get('rides')
        target = by_id.get(rides) if isinstance(rides, str) else None
        if not is_release(target):
            return False
    return target.get('status') != 'Live'


def rule_context(root, manifest):
    """The rule file's text, then what this session must do about the record, for additionalContext;
    '' when the plugin has no rule (R8.9, R8.12 to R8.15)."""
    return context_text(root, manifest)


def catch_up(root, manifest):
    """The pull request catch-up (R8.5 to R8.7); returns the systemMessage lines."""
    from artifact_queue import append_event, read_dismissed, read_queue
    branch = manifest.get('default_branch') if isinstance(manifest.get('default_branch'), str) else 'main'
    merged_status = merged_status_of(manifest)
    messages = []

    registry = load_registry(root, branch)
    tasks = registry.get('tasks') if isinstance(registry, dict) else None
    if not isinstance(tasks, list):
        warn('registry.json unreadable; catch-up skipped')
    else:
        open_tasks = [t for t in tasks if isinstance(t, dict) and t.get('status') in OPEN_STATUSES]
        # No task in Running, Waiting or To do: a merge or a close changes nothing, so gh is not called.
        prs, skipped = list_pull_requests(root) if open_tasks else ([], None)
        if skipped:
            warn('gh pr list skipped: ' + skipped)
            messages.append('luismc-docs: the pull request catch-up was skipped (%s). '
                            'Statuses change only through commands this session runs.' % skipped)
        else:
            outcomes = outcomes_by_task(prs)
            merged_prs = merged_prs_by_task(prs)
            dismissed = set(tuple(p) for p in read_dismissed(root))
            by_id = {t.get('id'): t for t in tasks if isinstance(t, dict)}
            for task in open_tasks:
                kinds = outcomes.get(task.get('id'), set())
                if 'merged' in kinds and 'open' in kinds:
                    continue      # F24: a newer pull request is still open, so the task is not finished
                if 'merged' in kinds:
                    numbers = merged_prs.get(task['id'], [])
                    if numbers and all((task['id'], n) in dismissed for n in numbers):
                        continue      # DL568: the session already cleared these merges
                    if merged_status == 'Live' and release_not_out(task, by_id):
                        append_event(root, task['id'], 'Built', 'pull request merged (the release is not out yet)',
                                     prs=numbers, release_pending=True)
                    else:
                        append_event(root, task['id'], merged_status, 'pull request merged', prs=numbers)
                elif kinds == {'closed'}:
                    append_event(root, task['id'], 'On hold', 'pull request closed unmerged')

    events = read_queue(root)
    if events:
        listed = '; '.join('%s -> %s (%s)' % (e.get('id'), e.get('suggested_status'), e.get('event'))
                           for e in events)
        messages.append('luismc-docs: queued status changes waiting for this session: %s. '
                        'Apply or drop each before the turn ends.' % listed)
    return messages


def old_worktree_present(root):
    """DL619: True when the retired record worktree may exist, judged by files only (the folder, the settings
    file or the environment variable)."""
    from artifact_queue import LOCAL_NAME, WORKTREE_ENV, default_worktree
    return bool(os.environ.get(WORKTREE_ENV)) or os.path.isdir(default_worktree(root)) \
        or os.path.isfile(os.path.join(root, LOCAL_NAME))


def migrate_note(root):
    """Run `migrate` (AR50): the one-line note it prints when it copied the old record worktree, else ''.
    DL619: no child process unless the old worktree may exist."""
    if not old_worktree_present(root):
        return ''
    r = run(command_for(script_path()) + ['migrate'], root, MIGRATE_TIMEOUT)
    if r is None:
        warn('migrate could not run')
        return ''
    if r[0] != 0:
        warn('migrate failed (exit %d)' % r[0])
        return ''
    return r[1].strip()


def main():
    if hooks_off():
        return 0
    data = read_input()
    root = adopted_root(data)       # DL619: a file-only test before any git call or child process
    if not root:
        return 0
    try:
        note = migrate_note(root)
    except Exception as exc:   # the rest still runs
        warn('migrate skipped (%s: %s)' % (type(exc).__name__, exc))
        note = ''
    manifest = load_manifest(root)
    if manifest is None:
        if note:
            print(json.dumps({'systemMessage': note}))
        return 0
    try:
        messages = catch_up(root, manifest)
    except Exception as exc:   # the rule below is still delivered
        warn('catch-up skipped (%s: %s)' % (type(exc).__name__, exc))
        messages = []
    out = {}
    if note:
        messages.insert(0, note)
    if messages:
        out['systemMessage'] = '\n'.join(messages)
    try:
        context = rule_context(root, manifest)
    except Exception as exc:
        warn('rule not delivered (%s: %s)' % (type(exc).__name__, exc))
        context = ''
    if note:
        context = (context + '\n\n' if context else '') + note
    if context:
        try:
            mark_delivered(root, str(data.get('session_id') or 'default'), rule_text())
        except Exception as exc:
            warn('delivery not recorded (%s: %s)' % (type(exc).__name__, exc))
        out['hookSpecificOutput'] = {'hookEventName': 'SessionStart', 'additionalContext': context}
    if out:
        print(json.dumps(out))
    return 0


if __name__ == '__main__':
    try:
        code = main()
    except Exception as exc:   # fail open
        warn('session-start hook skipped (%s: %s)' % (type(exc).__name__, exc))
        code = 0
    sys.exit(0 if code is None else code)
