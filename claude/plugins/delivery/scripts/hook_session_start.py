#!/usr/bin/env python3
"""SessionStart hook (DELIVERYSPEC section 5, D1).

Prints hookSpecificOutput.additionalContext with a short ledger summary (trains, agents
overdue, installs, Full Progress age), trains that gh reports merged but the ledger still
shows open (the catch-up; this hook only reports, delivery_ledger.py writes), the rule to
keep an hourly check-in, and the prompt to start delivery_watch.py when no watcher has a
fresh heartbeat. DL450: closes ledger agent rows whose task the registry shows Live or Dropped, and flags open
PRs and branches of such tasks (cached in .delivery/stale-cache.json for 60 min). Also delivers the plugin's rules/ files (clarifying-questions, Q-1..Q-5) every session. Apart from those two
writes it is read-only; a project without .delivery/ gets nothing.
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import hooklib as H  # noqa: E402


RULES_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'rules')
RULE_FILES = ('clarifying-questions.md', 'test-cost.md')
RULE_TAG_RE = re.compile(r'[ \t]*<!-- (?:check:[^>]*|advice) -->')


def rules_text():
    """The plugin's rule files (tags stripped: they are for maintainers and claude/plugins/delivery/tests/test_rule_tags.py)."""
    out = []
    for name in RULE_FILES:
        try:
            with open(os.path.join(RULES_DIR, name), encoding='utf-8') as f:
                out.append(RULE_TAG_RE.sub('', f.read()).strip())
        except OSError:
            H.warn('rules/%s cannot be read; the rule was not delivered' % name)
    return '\n\n'.join(out)


def merged_catchup(root, ledger):
    open_prs = {t['pr']: t for t in ledger['trains']
                if t.get('pr') is not None and not t.get('merged_at') and t.get('state') not in H.TERMINAL_TRAIN}
    if not open_prs:
        return []
    r = H.gh(root, ['pr', 'list', '--state', 'merged', '--limit', '30', '--json', 'number,mergedAt'])
    if not r or r[0] != 0:
        return []
    try:
        merged = json.loads(r[1])
    except ValueError:
        return []
    out = []
    for pr in merged if isinstance(merged, list) else []:
        t = open_prs.get(pr.get('number')) if isinstance(pr, dict) else None
        if t:
            out.append('%s (PR #%s) merged at %s but the ledger still shows %s: record it '
                       '(delivery_ledger.py train merged) and run cleanup.py --pr %s%s.'
                       % (H.release_name(t), pr['number'], pr.get('mergedAt'), t.get('state'), pr['number'],
                          ', then smoke-test' if H.C.smoke_required(H.load_config(root)) else ''))
    return out


def _lifecycle_off_line(cfg, root):
    """DS235d, LC-27: one line naming the lifecycle checks the project turned off; empty when none."""
    try:
        import importlib.util
        here = os.path.dirname(os.path.abspath(__file__))
        for base in (os.path.join(str(root), 'scripts', 'delivery'),
                     os.path.join(here, '..', 'templates', 'shared', 'scripts', 'delivery')):
            path = os.path.join(base, 'lifecycle_optout.py')
            if os.path.exists(path):
                spec = importlib.util.spec_from_file_location('lifecycle_optout', path)
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                return mod.hook_line(mod.load(os.path.join(str(root), '.delivery', 'config.json')))
    except Exception:  # noqa: BLE001
        pass
    return ''


def _affected_line(root):
    """DS269, DL-125: one line while the project has a lifecycle.json; empty otherwise."""
    try:
        import importlib.util
        here = os.path.dirname(os.path.abspath(__file__))
        for base in (os.path.join(str(root), 'scripts', 'delivery'),
                     os.path.join(here, '..', 'templates', 'shared', 'scripts', 'delivery')):
            path = os.path.join(base, 'affected_targets.py')
            if os.path.exists(path):
                spec = importlib.util.spec_from_file_location('affected_targets', path)
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                return mod.hook_line(str(root))
    except Exception:  # noqa: BLE001
        pass
    return ''


def _quarantine_line(root):
    """DS264: one line naming the quarantined tests (.delivery/quarantine.json); empty when none."""
    try:
        import importlib.util
        here = os.path.dirname(os.path.abspath(__file__))
        for base in (os.path.join(str(root), 'scripts', 'delivery'),
                     os.path.join(here, '..', 'templates', 'shared', 'scripts', 'delivery')):
            path = os.path.join(base, 'quarantine_check.py')
            if os.path.exists(path):
                spec = importlib.util.spec_from_file_location('quarantine_check', path)
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                return mod.hook_line(mod.load(os.path.join(str(root), '.delivery', 'quarantine.json')))
    except Exception:  # noqa: BLE001
        pass
    return ''


STALE_CACHE_MIN = 60
STALE_BUDGET_S = 4.0


def stale_flag_line(root, at):
    """DL450 (D406): '- Stale: ...' text (without the dash) when open PRs or branches belong to Live or Dropped tasks;
    empty otherwise. Uses .delivery/stale-cache.json when younger than 60 min; else counts with gh in under 5 s and
    writes the cache. Never raises."""
    try:
        import delivery_doctor as D
        cache = H.read_json(os.path.join(root, D.STALE_CACHE))
        age = H.minutes_since(cache.get('at'), at) if isinstance(cache, dict) else None
        if age is not None and 0 <= age < STALE_CACHE_MIN:
            counts = cache
        else:
            counts = D.stale_counts(root, budget=STALE_BUDGET_S)
            D.write_stale_cache(root, counts)
        line = D.stale_line(counts)
        return ('Stale: %s; run cleanup.py --sweep' % line) if line else ''
    except Exception:  # noqa: BLE001
        return ''


def summary(root, cfg, ledger, at):
    lines = []
    by_state = {}
    for t in ledger['trains']:
        if t.get('state') not in H.TERMINAL_TRAIN and t.get('state') != 'closed':   # DL467: a closed train is no news
            by_state.setdefault(t.get('state') or '?', []).append(H.release_name(t))
    if by_state:
        lines.append('Trains: ' + '; '.join('%s: %s' % (s, ', '.join(n)) for s, n in sorted(by_state.items())))
    closed = []
    try:
        import delivery_ledger as L  # noqa: E402
        record = L._registry_statuses(root)     # DL450 (D405): rows of Live or Dropped tasks are done
        closed = [{'task': str(a.get('task')), 'id': a.get('id') or '-', 'done_by': a.get('done_by')}
                  for a in L.close_by_record(ledger, record)]
        if closed and os.path.exists(os.path.join(root, '.delivery', 'ledger.json')):
            L.close_by_record_on_disk(root)
    except Exception:  # noqa: BLE001
        pass
    running = H.running_agents(ledger)
    overdue = []
    for a in running:
        due = H.parse_ts((a.get('eta') or {}).get('due'))
        age = H.minutes_since(a.get('last_checked') or a.get('started'), at)
        if (due is not None and due <= at) or (age is not None and age > cfg['check_min']):
            overdue.append(str(a.get('task') or a.get('id')))
    if running:
        lines.append('Agents: %d running (%d cloud, %d local)%s'
                     % (len(running), len(H.running_agents(ledger, 'cloud')), len(H.running_agents(ledger, 'local')),
                        '; needing a check: ' + ', '.join(overdue) if overdue else ''))
    installing = [i.get('product') for i in ledger['installs'] if i.get('state') == 'installing']
    try:
        import delivery_ledger as L  # noqa: E402
        stale = L.stale_agents(root, led=ledger)
    except Exception:  # noqa: BLE001
        stale = []
    for r in stale:
        lines.append('Needing a check (finished in the project record): agent task %s, id %s is still open; the record shows %s as %s. '
                     'Fix: delivery_ledger.py agent-done %s --by session --result ready'
                     % (r['task'], r['id'], r['task'], r['status'].capitalize(), r['id']))
    if closed:
        lines.append('Closed by the project record (Live or Dropped): ' + ', '.join(
            'agent task %s, id %s (%s)' % (r['task'], r['id'], r['done_by']) for r in closed))
    flag = stale_flag_line(root, at)
    if flag:
        lines.append(flag)
    if installing:      # DL475: a line that says nothing is dropped
        lines.append('Installs: ' + ', '.join('%s installing' % p for p in installing))
    fp = [p for p in ledger['publishes'] if p.get('artifact') == 'full-progress']
    age = H.minutes_since(fp[0].get('last_at'), at) if fp else None
    if age is not None and age > 60:
        lines.append('Full Progress: published %d min ago' % age)
    off = _lifecycle_off_line(cfg, root)
    if off:
        lines.append(off)
    affected = _affected_line(root)
    if affected:
        lines.append(affected)
    quarantined = _quarantine_line(root)
    if quarantined:
        lines.append(quarantined)
    return lines


CMDLINE_TIMEOUT_S = 5


def _cmdline(pid):
    """DL542: the process's command line, or None when it cannot be read. /proc on Linux; on Windows
    PowerShell Get-CimInstance Win32_Process, then wmic; elsewhere ps. Each lookup has a short timeout."""
    try:
        with open('/proc/%d/cmdline' % pid, 'rb') as f:
            return f.read().replace(b'\0', b' ').decode('utf-8', 'replace')
    except OSError:
        pass
    import subprocess
    if os.name == 'nt':
        cmds = [['powershell', '-NoProfile', '-NonInteractive', '-Command',
                 '(Get-CimInstance Win32_Process -Filter "ProcessId=%d").CommandLine' % pid],
                ['wmic', 'process', 'where', 'ProcessId=%d' % pid, 'get', 'CommandLine', '/value']]
        kw = {'creationflags': 0x08000000}      # CREATE_NO_WINDOW
    else:
        cmds, kw = [['ps', '-ww', '-o', 'command=', '-p', str(pid)]], {}
    for cmd in cmds:
        try:
            out = subprocess.run(cmd, capture_output=True, text=True, timeout=CMDLINE_TIMEOUT_S, **kw)
        except (OSError, subprocess.SubprocessError):
            continue
        text = (out.stdout or '').strip()
        if out.returncode == 0 and text:
            return text
    return None


def _cmdline_ok(pid):
    """True when the pid's command line names delivery_watch, False when it names something else (pid reuse),
    None when it cannot be read (DL542: then the pid is never signalled)."""
    text = _cmdline(pid)
    if text is None:
        return None
    return 'delivery_watch' in text


STOP_FAILED = {}     # DL118: pid -> reason, for a live watcher pid that stop_pid could not stop
STOP_REFUSED = {}    # DL542: pid -> one line, for a live pid whose command line is not a readable delivery_watch
STOP_DEAD = set()    # DL542: pids found dead by stop_pid


def stop_pid(pid):
    """Stop one process by its recorded pid. Never by name. True when it was signalled. False when the pid is
    refused or already dead. A live pid that cannot be stopped (access denied) is False and its reason is kept in
    STOP_FAILED[pid] (DL118). DL542: a live pid is signalled only when its command line can be read and names
    delivery_watch; otherwise it is refused and the line is kept in STOP_REFUSED[pid]. A dead pid is in STOP_DEAD."""
    import signal
    STOP_FAILED.pop(pid, None)
    STOP_REFUSED.pop(pid, None)
    STOP_DEAD.discard(pid)
    if not isinstance(pid, int) or pid <= 1 or pid == os.getpid():
        return False
    if not H.pid_alive(pid):          # DL118: OpenProcess + GetExitCodeProcess on Windows
        STOP_DEAD.add(pid)
        return False
    ok = _cmdline_ok(pid)
    if ok is None:
        STOP_REFUSED[pid] = ('delivery_watch pid %s not stopped: its command line could not be read, so it may be '
                             'another process (DL542).' % pid)
        return False
    if not ok:
        STOP_REFUSED[pid] = ('delivery_watch pid %s not stopped: that pid now runs another process (DL542).' % pid)
        return False
    try:
        os.kill(pid, signal.SIGTERM)
    except ProcessLookupError:
        STOP_DEAD.add(pid)
        return False
    except (OSError, ValueError) as exc:
        STOP_FAILED[pid] = str(exc) or type(exc).__name__
        return False
    return True


def _ended(w):
    return bool(isinstance(w, dict) and w.get('ended'))


def mark_ended(root, rows, at=None):
    """DL542: mark watcher rows whose pid was stopped or found dead as ended, so no later session start signals
    that pid again (it may be reused by another process). A row is matched by pid and start time, so a newer
    watcher that reuses the pid keeps its row. The only ledger write of session start. Fail open."""
    if not rows:
        return False
    import delivery_ledger as L
    stamp = L.iso(at or L.utcnow())
    keys = {(w.get('pid'), w.get('started')) for w in rows}
    for w in rows:
        w['ended'] = stamp

    def fn(led):
        for w in led.get('watchers') or []:
            if isinstance(w, dict) and (w.get('pid'), w.get('started')) in keys and not w.get('ended'):
                w['ended'] = stamp
    try:
        L.update(root, fn, wait=3)
        return True
    except Exception as exc:   # noqa: BLE001 - fail open
        H.warn('could not mark watcher rows ended (%s: %s)' % (type(exc).__name__, exc))
        return False


def stop_hint(pid):
    if os.name == 'nt':
        return 'from an Administrator shell on Windows: Stop-Process -Id %s' % pid
    return 'kill %s (with sudo if needed)' % pid


def spawn_watcher(root):
    """Start the installed plugin's watcher, detached. DELIVERY_NO_SPAWN=1 starts nothing (tests)."""
    import subprocess
    if os.environ.get('DELIVERY_NO_SPAWN') == '1':
        return False
    script = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'delivery_watch.py')
    kw = {'stdin': subprocess.DEVNULL, 'stdout': subprocess.DEVNULL, 'stderr': subprocess.DEVNULL}
    if os.name == 'nt':
        # DL109: CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP. A hidden console, not DETACHED_PROCESS: the watcher's
        # gh and git children share it, so none of them opens a window.
        kw['creationflags'] = 0x08000000 | 0x00000200
    else:
        kw['start_new_session'] = True
    try:
        subprocess.Popen([sys.executable, script, '--root', str(root)], **kw)
        return True
    except OSError:
        return False


def spawn_writer(root, cfg):
    """DL477: start the one pane writer (delivery_wake.py --writer) when no live lock holds this repo."""
    import subprocess
    if os.environ.get('DELIVERY_NO_SPAWN') == '1':
        return False
    try:
        import delivery_wake as W
        if W.writer_live(root, int((cfg.get('wake') or {}).get('every_s') or W.DEFAULT_EVERY_S)):
            return False
        kw = {'stdin': subprocess.DEVNULL, 'stdout': subprocess.DEVNULL, 'stderr': subprocess.DEVNULL}
        if os.name == 'nt':
            kw['creationflags'] = 0x08000000 | 0x00000200
        else:
            kw['start_new_session'] = True
        subprocess.Popen([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'delivery_wake.py'),
                          '--root', str(root), '--writer'], **kw)
        return True
    except Exception:   # noqa: BLE001 - fail open
        return False


def restart_dead_watcher(root, ledger, at, watcher_min):
    """DP6 (D1): a watcher is dead when no delivery_watch row has a heartbeat newer than watcher_min minutes
    (default 20). A stale row whose pid still runs is a hung watcher: it is stopped by pid, never by name. Then
    the installed watcher is started. Returns (message or None, started)."""
    rows = [w for w in ledger['watchers'] if w.get('kind') == 'delivery_watch' and not _ended(w)]
    if any((H.minutes_since(w.get('heartbeat_at'), at) or 1e9) < watcher_min for w in rows):
        return None, False
    gone = []
    for w in rows:
        if stop_pid(w.get('pid')) or w.get('pid') in STOP_DEAD:
            gone.append(w)
    mark_ended(root, gone, at)
    if spawn_watcher(root):
        return 'no delivery_watch heartbeat for %d min: started the installed delivery_watch' % watcher_min, True
    return None, False


class Rearmed(list):
    """The stopped pids. `.failed` holds the pids that are alive but could not be stopped, `.warnings` the
    texts for the session (DL118)."""
    def __init__(self, *a):
        super().__init__(*a)
        self.failed = []
        self.warnings = []


def rearm_old_watchers(root, ledger, installed, at=None, watcher_min=None):
    """DL98: a watcher started from an older plugin version is stopped (by its recorded pid) and the newest is
    started. A watcher with no version stamp is older. Same version: left alone. Returns (messages, stopped pids).
    DL118: a live old watcher that cannot be stopped is listed in stopped.failed with a warning in
    stopped.warnings; the installed watcher is still started. The warning repeats while its heartbeat is fresh
    (newer than watcher_min minutes; every such row when watcher_min is None)."""
    import delivery_ledger as L
    msgs, stopped = [], Rearmed()
    want = L.version_key(installed)
    if not want:
        return msgs, stopped
    at = at or L.utcnow()      # DL542: watcher_min without at used to crash in minutes_since
    gone = []
    for w in ledger['watchers']:
        if w.get('kind') != 'delivery_watch' or _ended(w):
            continue
        have = L.version_key(w.get('version'))
        if have >= want:
            continue
        pid = w.get('pid')
        if stop_pid(pid):
            gone.append(w)
            stopped.append(pid)
            msgs.append('stopped delivery_watch pid %s (plugin %s, installed %s)'
                        % (pid, w.get('version') or 'unstamped', installed))
        elif pid in STOP_FAILED:
            age = H.minutes_since(w.get('heartbeat_at'), at) if watcher_min is not None else 0
            if age is not None and age < (watcher_min if watcher_min is not None else 1):
                stopped.failed.append(pid)
                stopped.warnings.append(
                    'delivery_watch pid %s (plugin %s) could not be stopped: %s. Stop it yourself, %s.'
                    % (pid, w.get('version') or 'unstamped', STOP_FAILED[pid], stop_hint(pid)))
        elif pid in STOP_DEAD:
            gone.append(w)
        elif pid in STOP_REFUSED:
            stopped.warnings.append(STOP_REFUSED[pid])
    mark_ended(root, gone, at)
    if stopped or stopped.failed:
        msgs.append('started the installed delivery_watch' if spawn_watcher(root)
                    else 'could not start delivery_watch: start it in the background')
    return msgs, stopped


def main():
    if H.hooks_off():
        return 0
    data = H.read_input()
    root = H.find_root(data)
    if not root:
        return 0
    cfg = H.load_config(root)
    ledger = H.load_ledger(root)
    at = H.now()
    parts = []
    parts += ['- ' + l for l in summary(root, cfg, ledger, at)[:4]]     # DL475: at most 4 lines
    if parts:
        parts.insert(0, 'luismc-delivery: ledger summary')
    catch = merged_catchup(root, ledger)
    if catch:
        parts.append('Catch-up (merged on GitHub, open in the ledger):')
        parts += ['- ' + c for c in catch]
    wake = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'delivery_wake.py')
    sid = str(data.get('session_id') or 'default')
    parts.append('Watch with no model: the plugin starts the wake itself (a background hook, restarted at each turn end), '
                 'and news reaches you as a system reminder. Status: `--status`. No cron, loop or check-in turns. Publish '
                 'Full Progress only when an event or the Stop hook says it changed. Only if a client never wakes you on '
                 'news: run `python3 "%s" --wake --session %s` with run_in_background (fallback).' % (wake, sid))
    spawn_writer(root, cfg)
    try:
        H.C.load_tz(cfg.get('tz') or 'UTC')
    except ValueError as exc:
        parts.append('WARNING: ' + str(exc) + ' Run delivery_doctor.py.')
    try:
        import delivery_ledger as _L
        rearm, gone = rearm_old_watchers(root, ledger, _L.plugin_version(), at, cfg['watcher_min'])
    except Exception as exc:     # fail open
        H.warn('watcher re-arm skipped (%s: %s)' % (type(exc).__name__, exc))
        rearm, gone = [], []
    if rearm:
        parts.append('Watcher re-armed (DL98): ' + '; '.join(rearm) + '.')
    parts += list(getattr(gone, 'warnings', []))
    fresh = any((H.minutes_since(w.get('heartbeat_at'), at) or 1e9) < cfg['watcher_min'] for w in ledger['watchers']
                if w.get('pid') not in gone and not _ended(w)) or bool(gone and rearm and rearm[-1].startswith('started'))
    if not fresh:
        try:
            dead_msg, fresh = restart_dead_watcher(root, ledger, at, cfg['watcher_min'])
        except Exception as exc:     # fail open
            H.warn('watcher restart skipped (%s: %s)' % (type(exc).__name__, exc))
            dead_msg, fresh = None, False
        if dead_msg:
            parts.append('Watcher restarted (DP6): ' + dead_msg + '.')
        parts += [line for line in STOP_REFUSED.values() if line not in parts]    # DL542
    if not fresh:
        parts.append('No watcher heartbeat in the last %d min: start delivery_watch.py in the background '
                     '(run_in_background) before launching work.' % cfg['watcher_min'])
    rules = rules_text()
    if rules:
        parts.append('luismc-delivery: rules for work in this project (DELIVERYSPEC D8)\n\n' + rules)
    out = {'hookSpecificOutput': {'hookEventName': 'SessionStart', 'additionalContext': H.full_paths('\n'.join(parts))}}
    print(json.dumps(out))
    return 0


if __name__ == '__main__':
    try:
        code = main()
    except Exception as exc:   # fail open
        H.warn('session-start hook skipped (%s: %s)' % (type(exc).__name__, exc))
        code = 0
    sys.exit(0 if code is None else code)
