#!/usr/bin/env python3
"""PreToolUse hook (DELIVERYSPEC section 5: D4, D8 Q-3 and Q-4; section 1 ids).

Denies a Bash, Agent, RemoteTrigger, AskUserQuestion or Write call that breaks a delivery
rule, with a one-line reason that names the DL id and the fix, as
{"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", ...}}.
Reads the ledger and .delivery/config.json read-only. A project without .delivery/ is
untouched; an error in the hook allows the call (fail open).

Checks: DL-139 (cloud create has sources), DL-97 (no cancel of a red release run), DL-94 (workflow tool downloads), DL-11 (no branch gate on a join), DL-05 06 07 20 23 36 37 38 41 42 53 55 73 74 75, D4 (PC-bound), Q-3, Q-4.
"""
import collections.abc
import fnmatch
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import delivery_config as C  # noqa: E402
import hooklib as H  # noqa: E402
import forge  # noqa: E402  the one place that starts the forge program (DS349)
import adapter_commands as AC  # noqa: E402  the host command words (DL521)

ATTRIBUTION_RE = re.compile(r'co-authored-by|generated with \[?claude|claude code|noreply@anthropic\.com|'
                            r'\U0001F916 generated|written by claude|\bclaude-session\b', re.I)
LOCKFILE_OK = ('--frozen-lockfile', '--immutable', 'ci')
GATE_NAMES = ('check:branch', 'branch_gate.py')
BRIEF_GATE_RE = re.compile(r'check:branch|branch_gate\.py|--full\b|--keep-going\b|--time-limit\b', re.I)
JOIN_LINE_RE = re.compile(r'^\s*join\b|\bjoin\.py\b|\bjoin\s+RELEASE-', re.M | re.I)
PC_BOUND_RE = re.compile(r'^\s*PC-bound:\s*\S', re.M | re.I)
PC_BOUND_LINE_RE = re.compile(r'^\s*PC-bound:[ \t]*(\S.*)$', re.M | re.I)
# DL-127: words that name a step only this PC can do. A reason with none of them is a warning.
PC_STEP_RE = re.compile(r'build|compil|test|install|runner|browser|hardware|device|gpu|usb|driver|display|screen|'
                        r'windows|macos|\bmsi\b|\bvm\b|docker|e2e|playwright|\bsigning\b|bluetooth|camera|printer', re.I)
CMDS = None  # the command table of config ci.service, read once per run (DL521)


def cmds():
    global CMDS
    if CMDS is None:
        CMDS = AC.load()
    return CMDS


def is_cmd(seg, key):
    return AC.starts_with(H.strip_prefix(seg), cmds(), key)


DL40_STATE_REL = os.path.join('.delivery', 'state', 'dl40-denied.json')


class LazyLedger(collections.abc.Mapping):
    """DL-145: the ledger, read on first use. An Edit, a Write and most shell calls never touch it."""

    def __init__(self, root):
        self.root = root
        self._d = None

    def _load(self):
        if self._d is None:
            self._d = H.load_ledger(self.root)
        return self._d

    def __getitem__(self, k):
        return self._load()[k]

    def __iter__(self):
        return iter(self._load())

    def __len__(self):
        return len(self._load())


class Deny(Exception):
    def __init__(self, reason='', findings=None):
        Exception.__init__(self, reason)
        self.findings = findings or []


def deny(reason):
    raise Deny(reason)


def flag(tokens, *names):
    return any(t in names or any(t.startswith(n + '=') for n in names if n.startswith('--')) for t in tokens)


# --- Bash --------------------------------------------------------------------------------

def newest_per_workflow(runs):
    """Only the newest run of each workflow name counts (an older skipped or failed run is superseded)."""
    newest = {}
    for x in runs:
        if not isinstance(x, dict):
            continue
        key = x.get('workflowName') or ''
        rank = (str(x.get('createdAt') or ''), x.get('databaseId') or 0)
        if key not in newest or rank >= newest[key][0]:
            newest[key] = (rank, x)
    return [v[1] for v in newest.values()]


def run_state(root, repo, head):
    """'green' (every run for the head completed successfully), 'none' (no runs), 'pending', 'red';
    None when gh cannot answer. Judges the runs of `repo` itself, not the ledger."""
    r = H.gh(root, ['run', 'list', '--repo', repo, '--commit', head, '--limit', '100',
                    '--json', 'status,conclusion,workflowName,createdAt,databaseId'])
    if not r or r[0] != 0:
        return None
    try:
        runs = json.loads(r[1])
    except ValueError:
        return None
    if not isinstance(runs, list):
        return None
    if not runs:
        return 'none'
    runs = newest_per_workflow(runs)
    if any(x.get('status') != 'completed' for x in runs):
        return 'pending'
    # 'skipped' (e.g. a draft PR skipped the job) is not a failure; failure/cancelled/timed_out still block
    return 'green' if all(x.get('conclusion') in ('success', 'skipped') for x in runs) else 'red'


def check_merge_role(seg, cfg):
    """DL-05 and DL-03 (DS303): the watcher is the only merger. A session never runs `gh pr merge`, in either merge mode.
    `--auto` is refused under DL-05; every other merge under DL-03. `checks_off: ["DL-03"]` falls back to DL-06."""
    if flag(seg, '--auto') and H.check_on(cfg, 'DL-05'):
        deny('DL-05 gh pr merge --auto is never used. The watcher merges a green PR for its proven head.')
    if not H.check_on(cfg, 'DL-03'):
        return
    if C.merge_mode(cfg) == 'manual':
        deny('DL-03 merge mode is manual (watcher.merge_mode in .delivery/config.json): the owner merges. '
             'Leave the PR ready and say it is green. To let green PRs merge, set watcher.merge_mode to "auto".')
    deny('DL-03 the watcher is the only merger (merge mode auto). It merges a green PR at once for its current head. '
         'Do not run gh pr merge in a session; check that the watcher runs (delivery_watch.py), or record a hold '
         'with its reason: delivery_ledger.py hold.')


def check_merge(root, seg, ledger, cfg=None):
    """DL-06: with DL-03 switched off, a merge needs a ledger CI success for the PR's current head."""
    target = H.gh_target(seg)
    arg, repo, number = target['selector'], target['repo'], target['number']
    ref = [arg] if arg else []
    foreign = False
    if repo:
        # the PR lives in -R/--repo (or its URL): judge it by the train that carries that repo; a repo the ledger
        # does not track (another project's) is judged by that repo's own CI runs for the PR head
        carried = [t for t in ledger['trains'] if str(t.get('repo') or '').lower() == repo.lower()]
        here = H.gh(root, ['repo', 'view', '--json', 'nameWithOwner'])
        current = None
        if here and here[0] == 0:
            try:
                current = json.loads(here[1]).get('nameWithOwner')
            except (ValueError, AttributeError):
                pass
        foreign = not carried and bool(current) and current.lower() != repo.lower()
        ref = [str(number)] if number is not None else ref
        ref += ['--repo', repo]
    r = H.gh(root, ['pr', 'view'] + ref + ['--json', 'number,headRefOid'])
    pr_no, head = None, None
    if r and r[0] == 0:
        try:
            j = json.loads(r[1])
            pr_no, head = j.get('number'), j.get('headRefOid')
        except ValueError:
            pass
    if pr_no is None:
        pr_no = number
    if foreign:
        if not head:
            return                               # cannot tell what the PR head is: fail open
        state = run_state(root, repo, head)
        if state is None or state == 'green':
            return
        deny('DL-06 %s PR %s: %s. Wait until every workflow run of its current head (%s) has completed '
             'successfully, then merge.' % (repo, pr_no if pr_no is not None else arg or 'N',
                                            {'none': 'no workflow runs for the current head',
                                             'pending': 'workflow runs for the current head are still pending',
                                             'red': 'a workflow run for the current head failed'}[state], head[:8]))
    trains = [t for t in ledger['trains'] if pr_no is not None and t.get('pr') == pr_no
              and (not repo or not t.get('repo') or str(t['repo']).lower() == repo.lower())]
    ok = [t for t in trains if (t.get('ci') or {}).get('state') == 'success'
          and (head is None or (t.get('ci') or {}).get('head_sha') == head)]
    if not ok:
        n = pr_no if pr_no is not None else arg or 'N'
        if not trains:
            branch = '<head branch>'
            rb = H.gh(root, ['pr', 'view'] + ref + ['--json', 'headRefName'])
            if rb and rb[0] == 0:
                try:
                    branch = json.loads(rb[1]).get('headRefName') or branch
                except ValueError:
                    pass
            deny('DL-06 PR %s is not linked to a train in the ledger, so no CI result can be recorded for it. '
                 'Link it, then watch its head: python delivery_ledger.py link --pr %s --sha %s '
                 '--branch %s ; then ci_watch.py %s ; then merge.'
                 % (n, n, head or '<head sha>', branch, head or '<head sha>'))
        deny('DL-06 no ledger CI success for the current head of PR %s. Run ci_watch.py for the head commit '
             '(delivery_ledger records it), then merge.' % n)


def check_unfrozen(seg, command, cfg):
    t = [x.lower() for x in H.strip_prefix(seg)]
    if '--no-frozen-lockfile' in t:
        deny('DL-23 never install without a frozen lockfile. If the gate failed at setup, the lockfile is stale '
             '(regenerate it and commit) or the install was killed for memory (exit 137: larger pool cap or fewer parallel jobs).')
    if not t or t[0] not in ('npm', 'pnpm', 'yarn', 'bun'):
        return
    sub = t[1] if len(t) > 1 else ''
    installing = sub in ('install', 'i', 'add') or (t[0] == 'yarn' and len(t) == 1)
    if installing and not any(f in t for f in ('--frozen-lockfile', '--immutable', '--ci')):
        if any(m.lower() in command.lower() for m in cfg['gate_markers']):
            deny('DL-23 no unfrozen install in a gate context. Use npm ci / pnpm install --frozen-lockfile; a stale '
                 'lockfile is regenerated and committed, never installed around; an install killed for memory (exit 137) needs a larger pool cap.')


def check_run_watch(seg):
    """DL-95: `gh run watch` polls every 3 s by default and drains the shared GitHub quota."""
    toks = H.strip_prefix(seg)
    interval = None
    for i, t in enumerate(toks):
        if t in ('--interval', '-i') and i + 1 < len(toks):
            interval = toks[i + 1]
        elif t.startswith('--interval='):
            interval = t.split('=', 1)[1]
    try:
        ok = interval is not None and float(interval) >= 60
    except ValueError:
        ok = False
    if not ok:
        deny('DL-95 never gh run watch without --interval 60 or more (the default 3 s drains the GitHub quota '
             'for every session). Watch CI with ci_watch.py, one watcher for many runs.')


D105_ESCAPE_RE = re.compile(r'#\s*D105:\s*blocks-all\b', re.I)


def cancel_run_id(seg):
    """The run id of `gh run cancel <id>` or `gh api .../actions/runs/<id>/cancel`, else None."""
    t = H.strip_prefix(seg)
    if is_cmd(seg, 'run_cancel'):
        ids = [x for x in t[3:] if not x.startswith('-')]
        return ids[0] if ids else None
    if is_cmd(seg, 'api'):
        for x in t:
            m = re.search(cmds().get('cancel_api_re') or r'(?!)', x)
            if m:
                return m.group(1)
    return None


def read_run_state(run_id, cwd):
    """`gh run view <id> --json status,jobs,headBranch` as a dict, or None when gh fails (fail open)."""
    try:
        r = forge.run(['run', 'view', run_id, '--json', 'status,jobs,headBranch'], cwd=cwd, text=True, timeout=5)
        if r.returncode != 0:
            return None
        data = json.loads(r.stdout or '{}')
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def check_cancel_red_run(seg, command, cfg, cwd):
    """DL-97 (D105): a release run that is red while jobs still run finishes; it is never cancelled.
    Returns a warning string when gh failed (the call is allowed), else None."""
    run_id = cancel_run_id(seg)
    if not run_id or D105_ESCAPE_RE.search(command):
        return None
    state = read_run_state(run_id, cwd)
    if state is None:
        return 'DL-97 warning: could not read run %s with gh; the cancel is allowed unchecked.' % run_id
    branch = state.get('headBranch')
    release = H.is_release_branch(cfg, branch)
    if not release and branch:
        for key in ('release_branch_re', 'join_branch_re'):
            try:
                if cfg.get(key) and re.search(cfg[key], branch):
                    release = True
            except re.error:
                pass
    if not release or state.get('status') == 'completed':
        return None
    jobs = [j for j in (state.get('jobs') or []) if isinstance(j, dict)]
    red = any(j.get('conclusion') in ('failure', 'timed_out', 'startup_failure') for j in jobs)
    live = any(j.get('status') in ('queued', 'in_progress', 'waiting', 'pending') for j in jobs)
    if red and live:
        deny('DL-97 D105: a red release run finishes. Run %s on %s has a failed job and jobs still running: wait for '
             'every job, fix every failure, push once. Cancel only when the failure blocks every later job (setup, '
             'lockfile, build): add the comment "# D105: blocks-all" to the command.' % (run_id, branch))
    return None


def check_kill(seg, command):
    t = [x.lower() for x in H.strip_prefix(seg)]
    prog = t[0] if t else ''
    msg = ('DL-42 stop only processes and containers you started: kill by the pid or container id you recorded in '
           'the ledger, never by name or all at once.')
    if prog in ('pkill', 'killall'):
        deny(msg)
    if prog == 'taskkill' and any(x in ('/im', '-im') for x in t):
        deny(msg)
    if is_stop_program(t):
        if any('$(' in x or '`' in x for x in t) and re.search(
                r'[$(`]\s*\(?\s*(?:docker\s+(?:ps|container\s+ls)|pgrep)\b', ' '.join(t)):
            deny(msg)
    if prog == 'xargs' and is_stop_program(t[1:]) and re.search(r'docker\s+(?:ps|container\s+ls|ls)\b', command):
        deny(msg)        # `docker ps -q | xargs docker stop`: the list comes from the segment before the pipe


def is_stop_program(t):
    """DL171: the segment stops or kills something: docker stop/kill/rm, docker compose down/stop/kill/rm, kill,
    taskkill, pkill, Stop-Process. A `$(docker ps ...)` inside docker exec, logs, inspect or cp is only a lookup."""
    if not t:
        return False
    if t[0] in ('kill', 'killall', 'pkill', 'taskkill', 'stop-process'):
        return True
    if t[0] != 'docker':
        return False
    rest = [x for x in t[1:] if not x.startswith('-')]
    if rest[:1] in (['stop'], ['kill'], ['rm']):
        return True
    if rest[:2] in (['container', 'stop'], ['container', 'kill'], ['container', 'rm']):
        return True
    return rest[:1] == ['compose'] and rest[1:2] in (['down'], ['stop'], ['kill'], ['rm'])


def norm_path(p):
    """DL133: one form for Windows, Git Bash (/c/x) and WSL (/mnt/c/x) paths: C:/x, lower case, no trailing slash."""
    p = p.replace('\\', '/')
    m = re.match(r'^/(?:mnt/)?([A-Za-z])(?=/|$)', p)
    if m:
        p = m.group(1) + ':' + p[m.end():]
    return os.path.normpath(p).replace('\\', '/').rstrip('/').lower()


def check_worktree(seg, cfg, cwd):
    t = H.strip_prefix(seg)
    if len(t) < 3 or t[0].lower() != 'git' or 'worktree' not in t or 'add' not in t[t.index('worktree'):]:
        return
    root = cfg.get('work_root')
    if not root:
        return
    args = t[t.index('add') + 1:]
    path, skip = None, False
    for a in args:
        if skip:
            skip = False
            continue
        if a in ('-b', '-B', '--reason'):
            skip = True
            continue
        if not a.startswith('-'):
            path = a
            break
    if not path:
        return
    full = path if re.match(r'^([A-Za-z]:)?[\\/]', path) else os.path.join(cwd, path)
    base = norm_path(root)
    p = norm_path(full)
    if p != base and not p.startswith(base + '/'):
        deny('DL-53 worktrees live under the work root %s, not %s. Re-run git worktree add with a path under it '
             'and remove it when done.' % (root, path))


def check_install(seg, command, ledger, cfg, at):
    t = [x.lower() for x in H.strip_prefix(seg)]
    is_install = bool(t) and (t[0] == 'msiexec' or (t[0] == 'schtasks' and '/run' in t and 'updatenow' in command.lower()))
    if not is_install:
        return
    for i in ledger['installs']:
        age = H.minutes_since(i.get('started'), at)
        if i.get('state') == 'installing' and (age is None or age < cfg['install_stale_min']):
            deny('DL-55 an install of %s is already running (started %s). Wait for it to finish (installs[] state '
                 'done/failed), then start this one.' % (i.get('product'), i.get('started')))


def check_send(seg, cfg):
    t = H.strip_prefix(seg)
    for pat in cfg['send_deny']:
        words = pat.split()
        if words and H.starts_with(t, words):
            deny('DL-73 never send in the owner\'s name (%s). Write the text to a draft file under docs/ and tell '
                 'the owner.' % pat)


def check_attribution(seg, command, cfg):
    if not cfg.get('no_attribution'):
        return
    if (H.starts_with(seg, ['git', 'commit']) or is_cmd(seg, 'pr_create')
            or is_cmd(seg, 'pr_edit')) and ATTRIBUTION_RE.search(command):
        deny('DL-74 no Co-Authored-By or AI attribution in commits or PR bodies (config no_attribution). '
             'Remove those lines from the message or body.')


def current_branch(cwd):
    try:
        r = subprocess.run(['git', 'rev-parse', '--abbrev-ref', 'HEAD'], cwd=cwd, capture_output=True, text=True,
                           timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def runs_branch_gate(seg):
    """True when the simple command runs the branch gate: pnpm/npm/yarn run check:branch, branch_gate.py, or
    run_suite.py --full."""
    t = H.strip_prefix(seg)
    low = [x.lower() for x in t]
    if any(os.path.basename(x.replace('\\', '/')) == 'branch_gate.py' for x in low):
        return True
    if low and low[0] in ('npm', 'pnpm', 'yarn', 'bun', 'npx') and 'check:branch' in low[1:]:
        return True
    return any(os.path.basename(x.replace('\\', '/')) == 'run_suite.py' for x in low) and '--full' in low


def check_join_gate(seg, cfg, branch):
    """DL-11: the branch gate never runs on a release/integration branch (`branch` is the one in force)."""
    if not runs_branch_gate(seg):
        return
    t = H.strip_prefix(seg)
    for i, x in enumerate(t[:-1]):
        if x == '--head':
            branch = t[i + 1]
    if H.is_release_branch(cfg, branch):
        deny('DL-11 a join is light: typecheck + lint of touched packages and the fast guards (fast_guards.py), then '
             'push and open the ready PR; the ready PR CI is the one full run. Do not run the branch gate on %s.'
             % branch)


def check_bash(root, cfg, ledger, data, at):
    command = (data.get('tool_input') or {}).get('command') or ''
    cwd = data.get('cwd') if isinstance(data.get('cwd'), str) else root
    branch = None            # None: ask git lazily; a `git checkout/switch <ref>` earlier in the command overrides
    for seg in H.segments(command):
        if H.starts_with(seg, ['git', 'checkout']) or H.starts_with(seg, ['git', 'switch']):
            refs = [a for a in H.strip_prefix(seg)[2:] if not a.startswith('-')]
            if refs:
                branch = refs[-1]
        if H.check_on(cfg, 'DL-11') and runs_branch_gate(seg):
            check_join_gate(seg, cfg, branch if branch is not None else current_branch(cwd))
        if is_cmd(seg, 'pr_merge'):
            check_merge_role(seg, cfg)
            if H.check_on(cfg, 'DL-06'):
                check_merge(root, seg, ledger, cfg)
        if is_cmd(seg, 'pr_checks') and flag(seg, '--watch') and H.check_on(cfg, 'DL-07'):
            deny('DL-07 do not watch the PR check list. Watch the workflow runs of the head commit: ci_watch.py <sha>.')
        if is_cmd(seg, 'run_watch') and H.check_on(cfg, 'DL-95'):
            check_run_watch(seg)
        if H.check_on(cfg, 'DL-97') and cancel_run_id(seg):
            warn = check_cancel_red_run(seg, command, cfg, cwd)
            if warn:
                print(warn, file=sys.stderr)
        if H.starts_with(seg, ['vercel', 'env', 'rm']) and H.check_on(cfg, 'DL-20'):
            deny('DL-20 never vercel env rm to narrow targets (it deletes every target). Use vercel env update or '
                 'rm and re-add with all needed targets, then re-list Production.')
        if H.check_on(cfg, 'DL-23'):
            check_unfrozen(seg, command, cfg)
        if H.check_on(cfg, 'DL-42'):
            check_kill(seg, command)
        if H.check_on(cfg, 'DL-53'):
            check_worktree(seg, cfg, cwd)
        if H.check_on(cfg, 'DL-55'):
            check_install(seg, command, ledger, cfg, at)
        if H.check_on(cfg, 'DL-73'):
            check_send(seg, cfg)
        if H.check_on(cfg, 'DL-74'):
            check_attribution(seg, command, cfg)


# --- Write ---------------------------------------------------------------------------------

def _fetch_checker():
    """DL-94: load workflow_fetch_check.py from the plugin's own templates (one copy, no second one to drift)."""
    import importlib.util
    here = os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(here, '..', 'templates', 'shared', 'scripts', 'delivery', 'workflow_fetch_check.py')
    spec = importlib.util.spec_from_file_location('workflow_fetch_check', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def check_workflow_fetch(root, cfg, data):
    """DL-94: a write to .github/workflows/ must not add an uncached, unchecked tool download. Fails open."""
    try:
        if not H.check_on(cfg, 'DL-94'):
            return
        ti = data.get('tool_input') or {}
        path = ti.get('file_path') or ''
        full = os.path.abspath(path if os.path.isabs(path) else os.path.join(root, path))
        rel = os.path.relpath(full, root).replace('\\', '/')
        if not rel.startswith('.github/workflows/') or not rel.lower().endswith(('.yml', '.yaml')):
            return
        if data.get('tool_name') == 'Write':
            texts = [ti.get('content')]
        elif data.get('tool_name') == 'MultiEdit':
            texts = [e.get('new_string') for e in (ti.get('edits') or []) if isinstance(e, dict)]
        else:
            texts = [ti.get('new_string')]
        found = []
        mod = _fetch_checker()
        for t in texts:
            if isinstance(t, str):
                found += mod.check_text(t, rel)
    except Exception:       # fail open
        return
    if found:
        deny('DL-94 %s Fetch pinned tools through the per-runner cache: '
             'python3 scripts/delivery/ci_tool.py fetch <url> --sha256 <hex> --name <tool>/<version>/<file>. '
             'A reviewed exception ends the line with "# ci-tool: ok <reason>".' % ' | '.join(found[:5]))


def check_write(root, cfg, data):
    path = (data.get('tool_input') or {}).get('file_path') or ''
    if not path.lower().endswith('.md') or not H.check_on(cfg, 'DL-75'):
        return
    full = os.path.abspath(path if os.path.isabs(path) else os.path.join(root, path))
    rel = os.path.relpath(full, root).replace('\\', '/')
    if rel.startswith('../') or rel == '..':
        return                                   # outside the project: not ours
    base = os.path.basename(rel).lower()
    if rel.startswith('docs/') or rel.startswith('.claude/') or base.startswith(('readme', 'claude')):
        return
    if any(fnmatch.fnmatch(rel, g) for g in cfg['md_allow']):
        return
    deny('DL-75 create every doc under docs/ (README, CLAUDE.md and .claude/ excepted). Write it to docs/%s.' % base)


# --- Agent and RemoteTrigger ---------------------------------------------------------------

def walk(value):
    if isinstance(value, dict):
        for k, v in value.items():
            yield k, v
            for kv in walk(v):
                yield kv
    elif isinstance(value, list):
        for v in value:
            for kv in walk(v):
                yield kv


def find_key(value, *names):
    for k, v in walk(value):
        if k in names and isinstance(v, (str, int, float)) and str(v).strip():
            return v
    return None


def brief_text(tool_input):
    return '\n'.join(v for k, v in walk(tool_input) if isinstance(v, str))


def cloud_create_connectors_ok(ti):
    """DL-93: a cloud create names its connectors. True when the body sets clear_mcp_connections: true, or lists
    connectors in mcp_connections (the brief needs them). Without either the account's connectors attach."""
    body = ti.get('body')
    if isinstance(body, str):
        try:
            body = json.loads(body)
        except ValueError:
            body = {}
    pairs = list(walk(body if isinstance(body, (dict, list)) else {}))
    if any(k == 'clear_mcp_connections' and v is True for k, v in pairs):
        return True
    return any(k == 'mcp_connections' and isinstance(v, list) and v for k, v in pairs)


# DL605: agent types whose tools cannot write a file. Their brief needs no DL-36 markers and no DL-89 e2e line.
READONLY_AGENT_TYPES = ('claude-code-guide', 'explore', 'plan')
WRITE_TOOLS = ('edit', 'write', 'multiedit', 'notebookedit', 'bash', 'powershell', '*')


def readonly_agent(ti):
    """True for a local Agent call that cannot write files: a read-only subagent_type, or an explicit tools list
    with no write-capable tool (a missing list means all tools, so it is not read-only)."""
    kind = str(ti.get('subagent_type') or '').strip().lower()
    if kind in READONLY_AGENT_TYPES:
        return True
    tools = ti.get('tools')
    if isinstance(tools, str):
        tools = [t for t in re.split(r'[\s,]+', tools) if t]
    if isinstance(tools, list) and tools and all(isinstance(t, str) for t in tools):
        return not any(t.strip().lower() in WRITE_TOOLS for t in tools)
    return False


def cloud_create_has_sources(ti):
    """DL-139: True when a cloud create body carries session_context.sources with at least one entry."""
    body = ti.get('body')
    if isinstance(body, str):
        try:
            body = json.loads(body)
        except ValueError:
            return False
    for k, v in walk(body if isinstance(body, (dict, list)) else {}):
        if k == 'session_context' and isinstance(v, dict) and isinstance(v.get('sources'), list) and v['sources']:
            return True
    return False


REPO_WORK_RE = re.compile(r'\b(?:git push|git commit|commits?|pull requests?|gh pr)\b', re.I)
E2E_BRIEF_MARKER = ('e2e specs', 'no ui change')   # DL-89: any one in the brief satisfies the check


def delivery_block(text):
    """Key/value pairs from the fenced ```delivery block of a brief; owns as a list."""
    m = re.search(r'```delivery\s*\n(.*?)```', text, re.S)
    out = {'owns': []}
    if not m:
        return out
    key = None
    for line in m.group(1).splitlines():
        item = re.match(r'^\s*-\s+(.+?)\s*$', line)
        kv = re.match(r'^\s*([A-Za-z_]+)\s*:\s*(.*?)\s*$', line)
        if item and key == 'owns':
            out['owns'].append(item.group(1).strip('\'"'))
        elif kv:
            key = kv.group(1).lower()
            if key == 'owns':
                out['owns'] += split_owns(kv.group(2).strip('[]'))
            else:
                out[key] = kv.group(2)
    return out


def split_owns(text):
    """Split an owns list on commas outside parentheses (DL158)."""
    out, depth, cur = [], 0, ''
    for ch in text:
        if ch == '(':
            depth += 1
        elif ch == ')' and depth:
            depth -= 1
        if ch == ',' and depth == 0:
            out.append(cur)
            cur = ''
        else:
            cur += ch
    out.append(cur)
    return [x.strip().strip('\'"') for x in out if x.strip()]


NOTE_RE = re.compile(r'^(.*?)\s*\(([^()]*)\)\s*$')
REQ_RE = re.compile(r'\bR\d+\.\d+\b')


def owns_entry(raw):
    """(path, note) of one owns entry. path is None for prose (no '/' and no '.')."""
    m = NOTE_RE.match(raw.strip())
    path, note = (m.group(1), m.group(2)) if m else (raw.strip(), '')
    path = path.strip().replace('\\', '/')
    while path.startswith('./'):
        path = path[2:]
    if ' ' in path or not ('/' in path or '.' in path):
        return None, note
    return path, note


def own_segments(path):
    """Segments of a path; a plain directory entry (no wildcard, no extension, or ending in '/') owns all under it."""
    segs = [x for x in path.split('/') if x]
    last = segs[-1] if segs else ''
    if path.endswith('/') or not (re.search(r'[*?\[]', last) or '.' in last):
        segs.append('**')
    return segs


def match_segs(a, b):
    if not a or not b:
        return all(x == '**' for x in (a or b))
    if a[0] == '**':
        return match_segs(a[1:], b) or match_segs(a, b[1:])
    if b[0] == '**':
        return match_segs(a, b[1:]) or match_segs(a[1:], b)
    if a[0] == b[0] or fnmatch.fnmatchcase(a[0], b[0]) or fnmatch.fnmatchcase(b[0], a[0]):
        return match_segs(a[1:], b[1:])
    return False


def overlap_info(a, b):
    """None when the entries cannot match one path; else a message part naming both notes (DL158)."""
    pa, na = owns_entry(a)
    pb, nb = owns_entry(b)
    if pa is None or pb is None or not match_segs(own_segments(pa), own_segments(pb)):
        return None
    ra, rb = set(REQ_RE.findall(na)), set(REQ_RE.findall(nb))
    if pa == pb and ra and rb and not (ra & rb) and 'only' in na.lower() and 'only' in nb.lower():
        return None
    return 'notes: "%s" / "%s"' % (na or 'none', nb or 'none')


def overlaps(a, b):
    return overlap_info(a, b) is not None


def free_gb():
    v = os.environ.get('DELIVERY_FREE_GB')
    if v:
        try:
            return float(v)
        except ValueError:
            return None
    try:
        with open('/proc/meminfo') as f:
            for line in f:
                if line.startswith('MemAvailable:'):
                    return int(line.split()[1]) / 1048576.0
    except (OSError, ValueError):
        pass
    return None


NEGATION_RE = re.compile(r"\b(?:do not|don't|dont|never|must not|mustn't|should not|shall not|no need to|without|"
                         r"not to|not allowed|forbidden|skip|avoid|instead of)\b|\bnot\s+(?:run|use|call|start|invoke)\b",
                         re.I)
SENTENCE_SPLIT_RE = re.compile(r'[.!?;]+(?=\s|$)|\n+')


def brief_asks_gate(text):
    """DL-11: the first mention of the branch gate that is not inside a prohibition, or None. A sentence that
    says do not / never / without ... is a prohibition; a sentence without one that names the gate asks for it."""
    for sentence in SENTENCE_SPLIT_RE.split(text):
        m = BRIEF_GATE_RE.search(sentence)
        if m and not NEGATION_RE.search(sentence):
            return m
    return None


def check_join_brief(cfg, text, block):
    """DL-11: a join brief never asks to run the branch gate. A join brief is one whose delivery block branch is a
    release/integration branch, or whose text mentions join.py, has a line starting 'Join', or says 'join RELEASE-'.
    A sentence that forbids the gate may name it (DL605)."""
    is_join = H.is_release_branch(cfg, (block.get('branch') or '').strip()) or bool(JOIN_LINE_RE.search(text))
    named = brief_asks_gate(text) if is_join else None
    if named:
        deny('DL-11 a join is light, so this join brief must not name the branch gate (found "%s"). Brief the light '
             'steps instead: merge, resolve conflicts, fold spec notes, typecheck + lint of touched packages, fast '
             'guards (fast_guards.py), push, open the ready PR; its CI is the one full run.' % named.group(0))


ETA_LINE_RE = re.compile(r'^\s*eta\s*:\s*(.+)$', re.M | re.I)
ETA_REASON_RE = re.compile(r'^\s*eta-reason\s*:\s*\S', re.M | re.I)
ETA_MIN_SAMPLES = 5
ETA_SLACK = 1.5


def eta_total_min(text):
    """Minutes of the brief's `eta:` line: the number after '=', else the sum of its 'word N' parts; None if none."""
    m = ETA_LINE_RE.search(text)
    if not m:
        return None
    line = m.group(1)
    tot = re.search(r'=\s*(\d+(?:\.\d+)?)\s*min', line)
    if tot:
        return float(tot.group(1))
    parts = re.findall(r'[A-Za-z]+\s+(\d+(?:\.\d+)?)', line.split('(')[0])
    return float(sum(float(x) for x in parts)) if parts else None


def check_eta_measured(ledger, text, where):
    """DL-30 (DL168): an agent ETA more than 50 % above the measured p75 needs a lower eta or an eta-reason line."""
    total = eta_total_min(text)
    if total is None or ETA_REASON_RE.search(text):
        return
    try:
        import delivery_eta as E
        est = E.estimate_ledger(ledger, 'agent', where)
    except Exception:  # noqa: BLE001 - fail open
        return
    if est['n'] < ETA_MIN_SAMPLES or est['p75'] is None or total <= est['p75'] * ETA_SLACK:
        return
    deny('DL-30 the brief eta is %g min, but %d %s agents took a median of %g min (p75 %g min). Do not pad: lower the '
         'eta, or add a line "eta-reason: <why this one is longer>" in the delivery block.'
         % (total, est['n'], where, est['median'], est['p75']))


def pc_bound_warning(reason):
    """DL-127: a note when a PC-bound reason names no PC-bound step; None when it does or there is no reason."""
    if not reason or PC_STEP_RE.search(reason):
        return None
    return ('DL-127 the PC-bound reason "%s" names no PC-bound step (a build, test, install, runner, browser or '
            'hardware step). If nothing needs this PC, launch it in the cloud with RemoteTrigger.' % reason.strip()[:80])


TASK_BRANCH_RE = re.compile(r'^[A-Z]{2,5}\d+-')


def branch_name_warning(cfg, block):
    """DL-132 (DS320): a note when the delivery block's `branch:` is not `<task-id>-<slug>`; None when it is,
    when there is no `branch:` line, or when it is a release or integration branch (a join brief)."""
    branch = str(block.get('branch') or '').strip()
    if not branch or TASK_BRANCH_RE.match(branch) or H.is_release_branch(cfg, branch):
        return None
    return ('DL-132 the brief\'s branch "%s" is not <task-id>-<slug> (2 to 5 capitals, digits, a hyphen, a slug). '
            'The hooks read the task from the name; rename the branch in the delivery block.' % branch[:80])


def dl40_siblings(root, text, block):
    """DL-126: (task, area, [other open To do/Waiting task ids of that area]); None when no task or no area is known."""
    if not root:
        return None
    reg = H.read_json(os.path.join(root, H.record_dir(root), 'registry.json'))
    if reg is None:
        reg = H.read_json(os.path.join(root, 'docs', 'artifacts', 'registry.json'))
    tasks = reg.get('tasks') if isinstance(reg, dict) else None
    if not isinstance(tasks, list):
        return None
    tid = str(block.get('task') or '').strip()
    if not tid:
        import hook_post_tool as PT
        tid = PT.infer_task(text, root).get('task') or ''
    mine = next((t for t in tasks if isinstance(t, dict) and str(t.get('id')) == tid), None)
    area = (mine or {}).get('area') or (mine or {}).get('app')
    if not mine or not area:
        return None
    key = 'area' if mine.get('area') else 'app'
    others = [str(t['id']) for t in tasks if isinstance(t, dict) and t.get('id') and str(t['id']) != tid
              and t.get('status') in ('To do', 'Waiting') and (t.get(key) or t.get('app')) == area]
    return (tid, area, others) if others else None


def mark_bundling_told(root, where, tid, others):
    """Remember that the DL-40 question was put for this task and sibling list. True when it was new and is now
    remembered; False when it was asked before, or when it cannot be remembered (never deny twice-unpassable)."""
    fp = H.fingerprint([where, tid] + others)
    path = os.path.join(root, DL40_STATE_REL)
    seen = H.read_json(path)
    seen = seen if isinstance(seen, list) else []
    if fp in seen:
        return False
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(seen[-199:] + [fp], f)
    except OSError:
        return False
    return True


def check_bundling(root, cfg, text, block, where):
    """DL-126 (DS270): deny a launch once when it names a task and another open task of the same area exists."""
    sib = dl40_siblings(root, text, block)
    if not sib:
        return
    tid, area, others = sib
    if not mark_bundling_told(root, where, tid, others):
        return
    deny('DL-40 %s shares the area "%s" with open tasks: %s. One agent and one branch carry every open task of an area: '
         'add them to this brief, or launch again if they are truly parallel.' % (tid, area, ', '.join(others[:8])))


LAUNCH_DEFAULT_MODEL = 'sonnet'       # DL-37 default for a code agent; a launch that sets none gets it
LAUNCH_DEFAULT_EFFORT = 'medium'
DELIVERY_FENCE_RE = re.compile(r'(```delivery[ \t]*\r?\n)')


def is_task_launch(root, ti, text, block, where):
    """DL-140: the launch rules are for task launches. A launch is one when its prompt carries a ```delivery block,
    or names a task of the record the way the recorder reads it (hook_post_tool.infer_task). A lookup, a review or
    any other helper agent is not, and none of the rules below apply to it."""
    if DELIVERY_FENCE_RE.search(text):
        return True
    try:
        import hook_post_tool as PT
        found = PT.infer_cloud_task(ti, root) if where == 'cloud' else PT.infer_task(text, root)
    except Exception:  # noqa: BLE001 - fail open: an unreadable record means a launch is checked
        return True
    return bool(found.get('task'))


def decoded(ti):
    """The tool input with a JSON-string `body` opened, so the brief inside it reads as text (DL-140)."""
    body = ti.get('body')
    if isinstance(body, str):
        try:
            parsed = json.loads(body)
        except ValueError:
            return ti
        if isinstance(parsed, (dict, list)):
            return dict(ti, body=parsed)
    return ti


def _body_of(ti):
    """(session_context dict or None, rebuild) for a cloud body that is a dict or a JSON string of one. `rebuild`
    puts the changed dict back into a copy of the tool input."""
    body = ti.get('body')
    as_text = isinstance(body, str)
    if as_text:
        try:
            body = json.loads(body)
        except ValueError:
            return None, None
    if not isinstance(body, dict) or not isinstance(body.get('session_context'), dict):
        return None, None

    def rebuild(ctx):
        new = dict(body, session_context=ctx)
        return dict(ti, body=json.dumps(new) if as_text else new)
    return body['session_context'], rebuild


def repair_launch(ti, where, need_model, need_effort):
    """DL-37 safe defaults through PreToolUse updatedInput: (new tool input or None, [what was filled]). Only
    what code can decide is filled (Sonnet, medium); a launch whose input has no place for the field stays refused."""
    filled = []
    new = ti
    if where == 'cloud':
        ctx, rebuild = _body_of(ti)
        if ctx is None:
            return None, []
        ctx = dict(ctx)
        if need_model:
            ctx['model'] = LAUNCH_DEFAULT_MODEL
            filled.append('model %s' % LAUNCH_DEFAULT_MODEL)
        if need_effort:
            ctx['effort_level'] = LAUNCH_DEFAULT_EFFORT
            filled.append('effort_level %s' % LAUNCH_DEFAULT_EFFORT)
        return (rebuild(ctx), filled) if filled else (None, [])
    new = dict(ti)
    if need_model:
        new['model'] = LAUNCH_DEFAULT_MODEL
        filled.append('model %s' % LAUNCH_DEFAULT_MODEL)
    prompt = new.get('prompt')
    if need_effort and isinstance(prompt, str) and DELIVERY_FENCE_RE.search(prompt):
        new['prompt'] = DELIVERY_FENCE_RE.sub(lambda m: m.group(1) + 'effort: %s\n' % LAUNCH_DEFAULT_EFFORT, prompt, 1)
        filled.append('effort %s' % LAUNCH_DEFAULT_EFFORT)
    return (new, filled) if filled else (None, [])


NO_FIELD_VALUES = ('', 'none', 'no', 'false', 'n/a', '-', 'null')


def field_value(block, name):
    """DL-144: the value of a typed `delivery` block field, without a trailing ` # comment`; '' when unset or 'none'."""
    v = re.split(r'\s+#', str(block.get(name) or ''), maxsplit=1)[0].strip().strip('\'"')
    return '' if v.lower() in NO_FIELD_VALUES else v


def pc_bound_reason(text, block):
    """The PC-bound reason of a brief: the `pc_bound:` field of the delivery block, else a `PC-bound:` line (DL-39)."""
    v = field_value(block, 'pc_bound')
    if v:
        return v
    m = PC_BOUND_LINE_RE.search(text)
    return m.group(1).strip() if m else ''


def ui_declared(block):
    """DL-89: the `ui:` field of the delivery block says `none` (no UI change) or names the screens whose e2e specs run."""
    v = re.split(r'\s+#', str(block.get('ui') or ''), maxsplit=1)[0].strip().strip('\'"')
    return bool(v)


def _collect(found, fn, *args):
    """Run a check that denies by raising; keep its reason(s) instead of stopping."""
    try:
        fn(*args)
    except Deny as d:
        found.extend(d.findings or [str(d)])


def launch_plan(cfg, ledger, data, where, root=None, notes=None, repair=False):
    """DL-141: every fault of one launch at once. Returns (findings, updated_input, filled): the refusal reasons
    (state rules first: caps, memory, file overlap, cloud or PC; then the brief), the tool input with safe defaults
    filled when `repair` is set (or None), and what was filled. A fault that only the author can decide stays a
    finding; a missing model or effort is filled, not refused."""
    ti = data.get('tool_input') or {}
    found = []
    if where == 'cloud':
        action = str(ti.get('action') or '').lower()
        if action not in ('create', 'run') or not isinstance(ti.get('body') or ti.get('prompt'), (dict, str)):  # update, list, get, list_runs, get_run_log and a bare run of a stored trigger are not launches
            return [], None, []
    view = decoded(ti)
    text = brief_text(view)
    block = delivery_block(text)
    # the API-body rules hold for every cloud create, task or not
    if where == 'cloud' and action == 'create' and H.check_on(cfg, 'DL-93') and not cloud_create_connectors_ok(ti):
        found.append('DL-93 this create body would attach all of the account\'s connectors. Set "mcp_connections": [] and '
                     '"clear_mcp_connections": true in the body (or list the connectors the brief needs in mcp_connections), '
                     'then create the routine.')
    if (where == 'cloud' and action == 'create' and H.check_on(cfg, 'DL-139') and not cloud_create_has_sources(ti)
            and (block.get('branch') or REPO_WORK_RE.search(text))):
        found.append('DL-139 this create body has no session_context.sources, so the run has no repository checkout and '
                     'cannot push (the server does not warn). Add "session_context": {"sources": [{"type": "git_repository", '
                     '"url": "<repository url>"}]} to the body, then create the routine.')
    if not is_task_launch(root, view, text, block, where):
        return found, None, []
    readonly = where == 'local' and readonly_agent(ti)
    cloud_running = len(H.running_agents(ledger, 'cloud'))
    local_running = len(H.running_agents(ledger, 'local'))
    caps = cfg['caps']
    cap_cloud, cap_local = int(caps.get('cloud', 50)), int(caps.get('local', 3))
    cap_total = int(caps.get('total', cap_cloud + cap_local))
    # 1. state rules: no edit of the brief fixes them
    if H.check_on(cfg, 'DL-38'):
        if cloud_running + local_running >= cap_total:
            found.append('DL-38 total cap reached (%d running of %d). Wait for one to finish.' % (cloud_running + local_running, cap_total))
        elif where == 'cloud' and cloud_running >= cap_cloud:
            found.append('DL-38 cloud cap reached (%d running of %d). Wait for one to finish or ask the owner to raise the cap '
                         'in .delivery/config.json.' % (cloud_running, cap_cloud))
        elif where == 'local':
            if local_running >= cap_local:
                found.append('DL-38 local cap reached (%d running of %d). Wait for one to finish.' % (local_running, cap_local))
            else:
                free = free_gb()
                if free is not None and free <= float(cfg['min_free_gb']):
                    found.append('DL-38 local agents need more than %s GB free memory (%.1f GB free). Use a cloud run or wait.'
                                 % (cfg['min_free_gb'], free))
    if H.check_on(cfg, 'DL-41') and block['owns']:
        _collect(found, check_owns_overlap, ledger, block)
    if where == 'local' and H.check_on(cfg, 'DL-39') and H.check_on(cfg, 'D4') and cloud_running < cap_cloud and not pc_bound_reason(text, block):
        found.append('DL-39 run non-PC-bound work in the cloud (cloud running %d of %d). Launch it with RemoteTrigger, or add a '
                     '"PC-bound: <reason>" line to this brief.' % (cloud_running, cap_cloud))
    # 2. the brief
    if H.check_on(cfg, 'DL-11'):
        _collect(found, check_join_brief, cfg, text, block)
    if H.check_on(cfg, 'DL-30'):
        _collect(found, check_eta_measured, ledger, text, where)
    if notes is not None and H.check_on(cfg, 'DL-132'):
        note = branch_name_warning(cfg, block)
        if note:
            notes.append(note)
    if where == 'local' and notes is not None and H.check_on(cfg, 'DL-127') and pc_bound_reason(text, block):
        note = pc_bound_warning(pc_bound_reason(text, block))
        if note:
            notes.append(note)
    model = find_key(view, 'model')
    effort = find_key(view, 'effort_level') if where == 'cloud' else (find_key(view, 'effort') or block.get('effort'))
    updated, filled = None, []
    need_model = not model and H.check_on(cfg, 'DL-37')
    need_effort = not effort and H.check_on(cfg, 'DL-37')
    if (need_model or need_effort) and repair:
        updated, filled = repair_launch(ti, where, need_model, need_effort)
        if updated is not None:
            need_model = need_model and not any(x.startswith('model') for x in filled)
            need_effort = need_effort and not any(x.startswith('effort') for x in filled)
    if need_model:
        found.append('DL-37 set the model (Sonnet at medium for code agents; Opus at medium) on this %s launch.'
                     % ('RemoteTrigger session_context' if where == 'cloud' else 'Agent call'))
    if need_effort:
        found.append('DL-37 set %s on this launch (medium for code agents).'
                     % ('session_context.effort_level' if where == 'cloud'
                        else 'effort: an "effort: medium" line in the delivery block of the brief'))
    # A marker is a string, or a list of strings of which any one satisfies it (DL-36: a project on the CI-gate
    # path accepts "CI is the gate" where another says "one affected gate").
    low = text.lower()
    missing = [' / '.join(m) if isinstance(m, list) else m for m in cfg['brief_markers']
               if not any(str(x).lower() in low for x in (m if isinstance(m, list) else [m]))]
    # DL-89: every cloud brief says the agent runs the e2e specs of the screens it changes (or that it changes no UI).
    if (H.check_on(cfg, 'DL-89') and not readonly and not ui_declared(block)
            and not any(str(x).lower() in low for x in E2E_BRIEF_MARKER)):
        found.append('DL-89 the delivery block says nothing about UI. Add "ui: none" (no UI change) or "ui: <screens>" '
                     '(the agent runs the e2e specs of those screens before CODE DONE). The launch-plan command prints '
                     'a ready block: delivery_launch_plan.py --task <ID>. The template is references/agent-brief-template.md.')
    if missing and not readonly and H.check_on(cfg, 'DL-36'):
        found.append('DL-36 the brief lacks required markers: %s. Add them (config brief_markers), then launch.'
                     % '; '.join(missing))
    if root and H.check_on(cfg, 'DL-40'):
        _collect(found, check_bundling, root, cfg, text, block, where)
    if found:
        return found, None, []           # a refused call is not changed
    return found, updated, filled


def check_owns_overlap(ledger, block):
    for a in H.running_agents(ledger):
        for mine in block['owns']:
            for theirs in a.get('owns') or []:
                info = overlap_info(mine, theirs) if isinstance(theirs, str) else None
                if info:
                    deny('DL-41 files "%s" overlap "%s" owned by running agent %s (%s). Split by file ownership, wait for that agent to finish, or merge '
                         'these tasks into that agent brief (SendMessage).' % (mine, theirs, a.get('task') or a.get('id'), info))


def refusal(findings):
    """One message for every finding: the single reason as it is, several as a list."""
    if len(findings) == 1:
        return findings[0]
    return ('%d launch rules refuse this call. Fix all of them, then launch once:\n' % len(findings)
            + '\n'.join('- ' + f for f in findings))


def check_launch(cfg, ledger, data, where, root=None, notes=None):
    """Raise Deny with every finding of the launch (no repair: a missing model or effort is a finding)."""
    found, _, _ = launch_plan(cfg, ledger, data, where, root, notes)
    if found:
        raise Deny(refusal(found), found)


# --- AskUserQuestion -------------------------------------------------------------------------

def check_question(cfg, ledger, data, at):
    qs = (data.get('tool_input') or {}).get('questions')
    minc = int(cfg['min_question_chars'])
    if H.check_on(cfg, 'Q-3') and isinstance(qs, list):
        for q in qs:
            text = q.get('question') if isinstance(q, dict) else None
            if not isinstance(text, str) or len(text.strip()) < minc:
                deny('Q-3 a question text is shorter than %d characters. Put the context inside each question text '
                     '(text before the dialog is not seen) so it stands alone.' % minc)
    if H.check_on(cfg, 'Q-4'):
        # DL414: a train with no PR and no release number has nothing to merge, so it does not block.
        # DS303: in manual merge mode the owner merges, so a green PR is not an action for the session.
        todo = []
        if C.merge_mode(cfg) != 'manual':
            todo = ['%s is green and unmerged%s (the watcher merges it: check that delivery_watch.py runs)'
                    % (H.release_name(t), H.stale_hint(t))
                    for t in H.trains_green_unmerged(ledger, at) if t.get('pr') or t.get('release_no') is not None]
        todo += ['%s is joined and not pushed' % H.release_name(t) for t in H.trains_joined_unpushed(ledger, at, 0)]
        todo += ['agent %s is queued to launch' % (a.get('task') or a.get('id')) for a in ledger['agents']
                 if a.get('state') == 'queued']
        if todo:
            deny('Q-4 do the actions that do not need the answer first (%s): push, launch or let the watcher merge, '
                 'then ask.'
                 % '; '.join(todo[:3]))


def check_postpone(ledger, data, at):
    """DL-35: a warning (never a block) when a routine is set to run within 2 hours while a question is open."""
    ti = data.get('tool_input') or {}
    if str(ti.get('action') or '').lower() not in ('create', 'update'):
        return None
    raw = find_key(ti, 'run_once_at')
    when = H.parse_ts(raw) if isinstance(raw, str) else None
    if when is None:
        return None
    mins = H.minutes_since(raw, at)
    if mins is None or mins >= 0 or -mins >= 120:     # in the past (a run now) or 2 hours or more away: fine
        return None
    open_q = [q for q in ledger.get('owner_questions') or [] if isinstance(q, dict) and not q.get('answered_at')]
    if not open_q:
        return None
    return ('DL-35 a question to the owner is open and this routine runs in %d min. A routine held for an owner '
            'answer is paused (no run_once_at in the near future), never postponed by minutes: it would start on '
            'its old brief if the dialog stays open.' % round(-mins))


def check_trickle(cfg, ledger, data, at):
    """Q-5: no second question batch while this session's agents still run (park it until the wave reports)."""
    sid = data.get('session_id')
    mine = [a for a in H.running_agents(ledger) if not sid or not a.get('launched_by') or a.get('launched_by') == sid]
    if not mine or all(a.get('blocked_on') == 'owner' for a in mine):
        return
    prompt = ledger.get('owner_prompt') if isinstance(ledger.get('owner_prompt'), dict) else {}
    if prompt.get('asked_for_questions'):
        return
    since = H.parse_ts(prompt.get('at'))
    window = float(cfg['question_window_min'])
    batch = float(cfg['question_batch_sec']) / 60.0
    recent = []
    for q in ledger['owner_questions']:
        asked = H.parse_ts(q.get('asked_at'))
        if asked is None or (since is not None and asked < since):
            continue
        age = H.minutes_since(q.get('asked_at'), at)
        if age is not None and age <= window:
            recent.append(age)
    # dialogs of one message arrive seconds apart (Q-1): only a batch older than that makes this a trickle
    if recent and min(recent) > batch:
        deny('Q-5 you already asked the owner a question batch %d min ago and %d agent(s) of this session are still '
             'running (%s). Park the question until the running agents of this wave report, then ask everything at '
             'once. Allowed when every running agent is blocked on the answer, or when the owner asked you to ask '
             'questions.' % (round(min(recent)), len(mine), ', '.join(str(a.get('task') or a.get('id')) for a in mine[:3])))


def main():
    if H.hooks_off():
        return 0
    data = H.read_input()
    root = H.find_root(data)
    if not root:
        return 0
    cfg = H.load_config(root)
    global CMDS
    CMDS = AC.for_config(cfg)
    ledger = LazyLedger(root)
    at = H.now()
    tool = data.get('tool_name')
    denied = False
    try:
        if tool in ('Bash', 'PowerShell'):
            check_bash(root, cfg, ledger, data, at)
        elif tool == 'Write':
            check_workflow_fetch(root, cfg, data)
            check_write(root, cfg, data)
        elif tool in ('Edit', 'MultiEdit'):
            check_workflow_fetch(root, cfg, data)
        elif tool in ('Agent', 'RemoteTrigger'):
            notes = []
            where = 'local' if tool == 'Agent' else 'cloud'
            found, updated, filled = launch_plan(cfg, ledger, data, where, root, notes, repair=True)
            if tool == 'RemoteTrigger':
                note = check_postpone(ledger, data, at)
                if note:
                    notes.append(note)
            if found:
                raise Deny(refusal(found), found)
            if updated is not None:          # DL-141: safe defaults filled by code, the call goes on
                out = {'hookEventName': 'PreToolUse', 'permissionDecision': 'allow',
                       'permissionDecisionReason': 'luismc-delivery filled the launch defaults: ' + ', '.join(filled),
                       'updatedInput': updated,
                       'additionalContext': 'luismc-delivery filled for you: %s (DL-37). Set them yourself next time '
                                            'if you want other values.' % ', '.join(filled)}
                print(json.dumps({'hookSpecificOutput': out}))
            elif notes:
                print(json.dumps({'systemMessage': 'luismc-delivery (warning, call allowed): ' + ' '.join(notes)}))
        elif tool == 'AskUserQuestion':
            check_question(cfg, ledger, data, at)
            if H.check_on(cfg, 'Q-5'):
                check_trickle(cfg, ledger, data, at)
    except Deny as d:
        size = len(json.dumps(data.get('tool_input') or {}))      # what a repeat of this call sends again
        sid = data.get('session_id')
        warn_mode = H.C.enforcement(cfg)['mode'] == 'warn'
        for f in (d.findings or [str(d)]):                       # DL-143: one line per rule, always
            H.log_block(root, cfg, 'pre-tool:warn' if warn_mode else 'pre-tool', f, force=True, sid=sid, size=size)
        text = H.full_paths(str(d))
        if warn_mode:          # enforcement.mode warn: say it, let the call through
            print(json.dumps({'systemMessage': 'luismc-delivery (warn mode, call allowed): ' + text}))
        else:
            print(json.dumps({'hookSpecificOutput': {'hookEventName': 'PreToolUse', 'permissionDecision': 'deny',
                                                     'permissionDecisionReason': text}}))
    return 0


if __name__ == '__main__':
    try:
        code = main()
    except Exception as exc:   # fail open
        H.warn('pre-tool hook skipped (%s: %s)' % (type(exc).__name__, exc))
        code = 0
    sys.exit(0 if code is None else code)
