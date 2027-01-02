#!/usr/bin/env python3
"""After-command hook (PostToolUse and PostToolUseFailure for Bash; PostToolUse for Agent and Task).

ARTIFACTSPEC section 8.1. Takes the task ID from the current branch name,
and when the command that just ran is one of the table rows, appends a status
event to the queue <repo>/.claude/artifacts-queue.json. It only queues: it never
writes the record (INV-4, R8.1), finishes fast and never fails the tool call
(R8.2): every error is one line on stderr and exit 0.

It also notes background work (R8.8): an `Agent`, `Task` or `Bash` call whose
`tool_input.run_in_background` is true stamps the session's entry in
<repo>/.claude/artifacts-stop-state.json so the end-of-turn hook can ask for a
Running task. A foreground call finishes within the turn and records nothing. A Bash command that
only runs `delivery_watch.py` or `ci_watch.py` is a monitor, not work, and records nothing.
That file is session state, not the record.

Claude Code sends a successful Bash call as PostToolUse and a failed one (exit
code not 0) as PostToolUseFailure, whose `error` field starts with
`Exit code N`. The plugin's hooks.json registers this script for both events.

This file also holds the helpers the other two hooks import (switch, input,
manifest lookup, subprocess seams). Standard library only.

Disable: CLAUDE_ARTIFACTS_HOOKS=off.
"""
import hashlib
import json
import os
import posixpath
import re
import shlex
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from hook_adopt import not_adopted  # noqa: E402
import forge  # noqa: E402
import adapter_commands as AC  # noqa: E402  the host command words (DL521)

try:
    import artifact_retire as AR
except ImportError:   # a broken install: the hooks still queue and block as before
    AR = None

DISABLE_VALUES = {'off', '0', 'false', 'no'}
TASK_ID_RE = re.compile(r'^([A-Z]{2,5}[0-9]+)-')
MANIFEST_REL = 'manifest.json'
STATE_NAME = os.path.join('.claude', 'artifacts-stop-state.json')
MAX_SESSIONS = 120      # stop-state entries (a session has up to four: <sid>, rule:, turn:, plan:)
BACKGROUND_TOOLS = ('Agent', 'Task')
WATCH_ONLY_SCRIPTS = ('delivery_watch.py', 'ci_watch.py')   # monitors, not work (R8.8)
WATCH_LAUNCHERS = ('python', 'python3', 'py')


# --- shared helpers (also imported by hook_stop_artifacts and hook_session_start_docs) --------

def hooks_off():
    return os.environ.get('CLAUDE_ARTIFACTS_HOOKS', 'on').strip().lower() in DISABLE_VALUES


def warn(message):
    """One line on stderr naming the dependency and the exit code (R8.2)."""
    try:
        print('luismc-docs: ' + message.replace('\n', ' '), file=sys.stderr)
    except Exception:
        pass


def read_input():
    """The hook's JSON from stdin; {} when empty or not a JSON object."""
    try:
        text = sys.stdin.buffer.read().decode('utf-8', 'replace')
        data = json.loads(text) if text.strip() else {}
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}


def command_for(path):
    """Argv prefix for a seam path: a .py file is run with this interpreter."""
    if path.lower().endswith('.py'):
        return [sys.executable, path]
    return [path]


def run(argv, cwd, timeout):
    """(returncode, stdout, stderr), or None when it cannot start or times out."""
    try:
        p = subprocess.run(argv, cwd=cwd, capture_output=True, timeout=timeout,
                           stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return None
    return (p.returncode, p.stdout.decode('utf-8', 'replace'),
            p.stderr.decode('utf-8', 'replace'))


def git(root, *args, timeout=10):
    return run(['git'] + list(args), root, timeout)


def record_rel_of(root):
    """The record folder of the project, relative to its root (docs/artifacts unless .claude/artifacts.json says
    otherwise); an unusable setting reads as the default here, project_artifacts.py check reports it."""
    from artifact_queue import record_rel_safe
    return record_rel_safe(root)


def candidate_branches(root):
    """Possible default branch names, most likely first."""
    names = []
    r = git(root, 'symbolic-ref', '--short', '-q', 'refs/remotes/origin/HEAD')
    if r and r[0] == 0 and r[1].strip().startswith('origin/'):
        names.append(r[1].strip()[len('origin/'):])
    for n in ('main', 'master'):
        if n not in names:
            names.append(n)
    return names


def origin_record_file(root, branch, rel):
    r = git(root, 'show', 'origin/%s:%s/%s' % (branch, record_rel_of(root), rel))
    return r[1] if r and r[0] == 0 else None


def parse_json(text, what):
    try:
        data = json.loads(text)
    except ValueError:
        warn('%s is not valid JSON' % what)
        return None
    return data if isinstance(data, dict) else None


def load_manifest(root):
    """The manifest in the current checkout, else on origin/<default branch>; None if neither."""
    path = os.path.join(root, *record_rel_of(root).split('/'), MANIFEST_REL)
    if os.path.isfile(path):
        try:
            with open(path, encoding='utf-8') as f:
                return parse_json(f.read(), path)
        except OSError:
            warn('cannot read %s' % path)
            return None
    for branch in candidate_branches(root):
        text = origin_record_file(root, branch, MANIFEST_REL)
        if text is not None:
            return parse_json(text, 'origin/%s:%s/manifest.json' % (branch, record_rel_of(root)))
    return None


def merged_status_of(manifest):
    """The status a merge suggests: `Live` (default) or `Built`; the old `Done` reads as `Built`."""
    value = manifest.get('merged_status')
    return 'Built' if value in ('Built', 'Done') else 'Live'


_SNAPSHOTS = {}     # path -> what read_state returned, so write_state can tell what this process changed
LOCK_WAIT = 3.0
LOCK_STALE = 10.0


def read_state(path):
    """The per-session stop state (see hook_stop_artifacts); {} when missing or unreadable."""
    try:
        with open(path, encoding='utf-8') as f:
            data = json.load(f)
    except (OSError, ValueError):
        data = {}
    if not isinstance(data, dict):
        data = {}
    _SNAPSHOTS[path] = json.loads(json.dumps(data))
    return data


def _take_lock(path):
    """DL619: a lock file next to the state file. Returns its path, or None when it could not be taken in
    LOCK_WAIT seconds (the write then goes ahead without it: a state write never fails a hook)."""
    lock = path + '.lock'
    end = time.time() + LOCK_WAIT
    while True:
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.close(fd)
            return lock
        except FileExistsError:
            try:
                if time.time() - os.path.getmtime(lock) > LOCK_STALE:
                    os.remove(lock)
                    continue
            except OSError:
                pass
        except OSError:
            return None
        if time.time() >= end:
            return None
        time.sleep(0.01)


def _merge_changes(disk, before, state):
    """DL619: apply to `disk` what this process changed between `before` (what it read) and `state` (what it wants)."""
    merged = dict(disk)
    for key in before:
        if key not in state:
            merged.pop(key, None)
    for key, value in state.items():
        if key not in before or before[key] != value:
            merged.pop(key, None)       # keeps the most recently used session last
            merged[key] = value
    return merged


def write_state(path, state):
    """Write the state file. DL619: under a lock, it re-reads the file and applies only the keys this process
    changed since its read_state, so parallel hooks of other sessions keep their entries."""
    lock = _take_lock(path)
    try:
        before = _SNAPSHOTS.get(path, {})
        try:
            with open(path, encoding='utf-8') as f:
                disk = json.load(f)
            if not isinstance(disk, dict):
                disk = {}
        except (OSError, ValueError):
            disk = {}
        merged = _merge_changes(disk, before, state)
        state.clear()
        state.update(merged)
        _write_state_file(path, state)
        _SNAPSHOTS[path] = json.loads(json.dumps(state))
    finally:
        if lock:
            remove_quietly(lock)


def _write_state_file(path, state):
    if len(state) > MAX_SESSIONS:
        for k in list(state)[:len(state) - MAX_SESSIONS]:
            del state[k]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = '%s.%d.tmp' % (path, os.getpid())
    try:
        with open(tmp, 'w', encoding='utf-8', newline='\n') as f:
            json.dump(state, f, indent=1)
            f.write('\n')
        for attempt in range(REPLACE_TRIES):
            try:
                os.replace(tmp, path)
                break
            except PermissionError:     # Windows: another hook holds the target for a moment
                if attempt == REPLACE_TRIES - 1:
                    raise
                time.sleep(REPLACE_WAIT)
    except OSError as exc:              # AR60: a state write never fails the hook; the next write catches up
        remove_quietly(tmp)
        warn('could not save %s (%s); skipped this time' % (os.path.basename(path), exc))
    except BaseException:
        remove_quietly(tmp)             # AR60: never leave the temp file behind
        raise
    finally:
        sweep_stale_temps(path)


REPLACE_TRIES = 5
REPLACE_WAIT = 0.05
STALE_TEMP_SECONDS = 60


def remove_quietly(path):
    try:
        os.remove(path)
    except OSError:
        pass


def sweep_stale_temps(path):
    """AR60: remove `<path>.<pid>.tmp` files over STALE_TEMP_SECONDS old, left by a write that was killed."""
    folder, base = os.path.split(path)
    pattern = re.compile(re.escape(base) + r'\.\d+\.tmp$')
    now = time.time()
    try:
        names = os.listdir(folder)
    except OSError:
        return
    for name in names:
        if not pattern.match(name):
            continue
        full = os.path.join(folder, name)
        try:
            if now - os.path.getmtime(full) > STALE_TEMP_SECONDS:
                os.remove(full)
        except OSError:
            pass


def adopted_root(data):
    """DL619: the repository root when the project is adopted, else None. The test is on files only (hook_adopt),
    so a project that never adopted the plugin pays no git call and writes nothing."""
    if not_adopted(data):
        return None
    return hook_root(data)


def hook_root(data):
    """Repository root for the hook: the input's cwd when it is a directory, else our cwd."""
    from artifact_queue import repo_root
    cwd = data.get('cwd')
    start = cwd if isinstance(cwd, str) and os.path.isdir(cwd) else None
    return repo_root(start)


# --- the rule and what a session must be told (R8.9, R8.12 to R8.15) -----------------------

RULE_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                         'rules', 'project-artifacts.md')
RULE_HEADING = 'luismc-docs: rules for work in this project (ARTIFACTSPEC)'
UPDATED_LINE = ('luismc-docs was updated; this rule replaces earlier instructions about publishing '
                'feature artifacts.')


def worktree_dir(root):
    """Where the record lives: the working tree itself (<root>/<record_dir>, docs/artifacts by default). The old record worktree is
    retired (AR50); the name stays for the callers."""
    return root


STALE_RULE_REL = '.claude/rules/project-artifacts.md'


def script_path():
    return os.environ.get('CLAUDE_ARTIFACTS_SCRIPT') or os.path.join(
        os.path.dirname(os.path.abspath(__file__)), 'project_artifacts.py')


RULE_TAG_RE = re.compile(r'[ \t]*<!-- (?:check:[^>]*|advice) -->')


def strip_rule_tags(text):
    """The rule text without its trailing `<!-- check: ... -->` / `<!-- advice -->` tags: they are for
    maintainers and claude/plugins/delivery/tests/test_rule_tags.py, not for the session."""
    return RULE_TAG_RE.sub('', text)


def rule_text():
    """The rule file's text, tags stripped; '' when the plugin has none (R8.9)."""
    try:
        with open(RULE_PATH, encoding='utf-8') as f:
            return strip_rule_tags(f.read()).strip()
    except OSError:
        warn('rules/project-artifacts.md cannot be read; the rule was not delivered')
        return ''


def rule_digest(text):
    return hashlib.sha256(text.replace('\r\n', '\n').encode('utf-8')).hexdigest()[:16]


def record_text(root, manifest, rel):
    """A record file as text: the working tree first, then origin/<branch> (read-only)."""
    branch = manifest.get('default_branch') if isinstance(manifest.get('default_branch'), str) else 'main'
    base = record_rel_of(root).split('/')
    paths = [os.path.join(worktree_dir(root), *base, rel)]
    for source in paths + ['origin', os.path.join(root, *base, rel)]:
        if source == 'origin':
            text = origin_record_file(root, branch, rel)
        else:
            try:
                with open(source, encoding='utf-8') as f:
                    text = f.read()
            except OSError:
                continue
        if text is not None:
            return text
    return None


def record_dir_and_rev(root, manifest):
    """(directory to run the history scan in, revision) or (None, None)."""
    branch = manifest.get('default_branch') if isinstance(manifest.get('default_branch'), str) else 'main'
    r = git(root, 'rev-parse', '--verify', '-q', 'refs/remotes/origin/' + branch)
    rev = 'origin/' + branch if r and r[0] == 0 else 'HEAD'
    base = record_rel_of(root).split('/')
    for d in (os.path.join(worktree_dir(root), *base), os.path.join(root, *base)):
        if os.path.isdir(d):
            return d, rev
    return None, None


def fresh_manifest(root, fallback):
    text = record_text(root, fallback, 'manifest.json')
    data = parse_json(text, 'manifest.json') if text is not None else None
    return data if data is not None else fallback


def retired_pages_now(root, manifest):
    """Read-only (R8.13): the manifest's retired list plus feature URLs found in the history of manifest.json
    that are neither retired, deleted nor Full Progress's. [{key, title, url}]"""
    if AR is None:
        return []
    m = fresh_manifest(root, manifest)
    out = [{'key': e.get('key', ''), 'title': e.get('title', ''), 'url': e.get('url', '')}
           for e in AR.retired_pages(m) if e.get('url')]
    known = AR.known_urls(m)
    d, rev = record_dir_and_rev(root, m)
    if d:
        for h in AR.history_feature_urls(d, rev):
            if h['url'] not in known:
                known.add(h['url'])
                out.append(h)
    return out


def migration_reasons_now(root, manifest):
    """Read-only (R8.14, INV-4): why the record needs migrating, or []."""
    if AR is None:
        return []
    m = fresh_manifest(root, manifest)
    text = record_text(root, m, 'registry.json')
    registry = parse_json(text, 'registry.json') if text is not None else None
    return AR.migration_reasons(m, registry or {}, lambda rel: record_text(root, m, rel))


def stale_rule_present(root, manifest):
    if os.path.isfile(os.path.join(root, *STALE_RULE_REL.split('/'))):
        return True
    branch = manifest.get('default_branch') if isinstance(manifest.get('default_branch'), str) else 'main'
    r = git(root, 'show', 'origin/%s:%s' % (branch, STALE_RULE_REL))
    return bool(r and r[0] == 0)


def context_text(root, manifest, updated=False):
    """The rule plus what this session must do about the record (R8.9, R8.12 to R8.15); '' without a rule."""
    text = rule_text()
    if not text:
        return ''
    parts = ['%s\n\n%s' % (RULE_HEADING, text)]
    if updated:
        parts.append(UPDATED_LINE)
    py = 'python "%s"' % script_path()
    try:
        if stale_rule_present(root, manifest):
            parts.append('If `%s` exists in this repo, it is an older copy; this rule replaces it (the next '
                         'writing command removes it when it is unedited).' % STALE_RULE_REL)
        reasons = migration_reasons_now(root, manifest)
        if reasons:
            parts.append('This project\'s artifact record is in an older format (%s). Run `%s render` now to '
                         'migrate the record.' % ('; '.join(reasons), py))
        retired = retired_pages_now(root, manifest)
        if retired:
            parts.append('Old claude.ai pages of feature artifacts are still up. At the start of the session, offer '
                         'the owner to delete them:\n' + AR.pending_text(retired, py))
    except Exception as exc:   # the rule itself is still delivered
        warn('record checks skipped (%s: %s)' % (type(exc).__name__, exc))
    return '\n\n'.join(parts)


def mark_delivered(root, sid, text, **more):
    """Record in the stop state that this session has the current rule (R8.12)."""
    path = os.path.join(root, STATE_NAME)
    state = read_state(path)
    key = 'rule:' + sid
    entry = state.get(key) if isinstance(state.get(key), dict) else {}
    entry['rule'] = rule_digest(text)
    entry.update(more)
    state.pop(key, None)   # keeps the most recently used session last
    state[key] = entry
    write_state(path, state)


def repo_marker(root, sid, text):
    """DS271: a temp-dir marker for (session, rule text, repository). The key uses the git common directory, which
    every worktree of one repository shares; '' when it cannot be found (then only the per-root state counts)."""
    try:
        out = subprocess.run(['git', '-C', root, 'rev-parse', '--path-format=absolute', '--git-common-dir'],
                             capture_output=True, text=True, timeout=5)
        common = out.stdout.strip() if out.returncode == 0 else ''
        if not common:
            return ''
        import tempfile
        key = hashlib.sha256(('%s|%s|%s' % (os.path.normcase(common), sid, rule_digest(text))).encode('utf-8')).hexdigest()[:24]
        return os.path.join(tempfile.gettempdir(), 'luismc-docs-rule-' + key)
    except Exception:  # noqa: BLE001 - never fails the tool call
        return ''


def deliver_rule(data):
    """R8.12: print the rule once per session and per rule text, for a session that did not get it at start."""
    root = hook_root(data)
    if not root:
        return
    manifest = load_manifest(root)
    if manifest is None:
        return
    text = rule_text()
    if not text:
        return
    sid = str(data.get('session_id') or 'default')
    entry = read_state(os.path.join(root, STATE_NAME)).get('rule:' + sid)
    if isinstance(entry, dict) and entry.get('rule') == rule_digest(text):
        return
    marker = repo_marker(root, sid, text)       # DS271: a new worktree of the same repository is not a new session
    if marker and not isinstance(entry, dict) and os.path.exists(marker):
        mark_delivered(root, sid, text)
        return
    context = context_text(root, manifest, updated=True)
    mark_delivered(root, sid, text)
    if marker:
        try:
            with open(marker, 'w', encoding='utf-8') as f:
                f.write('1')
        except OSError:
            pass
    event = data.get('hook_event_name')
    print(json.dumps({'hookSpecificOutput': {
        'hookEventName': event if event in ('PostToolUse', 'PostToolUseFailure') else 'PostToolUse',
        'additionalContext': context}}))


# --- after-command hook ----------------------------------------------------------------

MERGED = object()   # sentinel: the manifest's merged_status
SEPARATORS = re.compile(r'&&|\|\||[;|&\n]')
WRAPPERS = {'rtk', 'proxy', 'env', 'time', 'command', 'exec', 'nohup', 'npx', 'bunx', 'sudo'}
PYTHONS = {'python', 'python3', 'py', 'python.exe', 'python3.exe', 'py.exe'}
EXIT_RE = re.compile(r'(?m)^\s*Exit code (-?\d+)')


def exit_code(data):
    """Exit code of the Bash call, or None when unknown or interrupted (queue nothing).

    PostToolUse means the call succeeded (0). PostToolUseFailure carries
    `Exit code N` as the first line of `error`. As a fallback for other shapes a
    numeric exit field of tool_response, or a string tool_response with an
    `Exit code N` line, is honoured.
    """
    if data.get('is_interrupt') is True:
        return None
    resp = data.get('tool_response')
    if isinstance(resp, dict):
        if resp.get('interrupted'):
            return None
        for key in ('exit_code', 'exitCode', 'returncode', 'code'):
            if isinstance(resp.get(key), int) and not isinstance(resp.get(key), bool):
                return resp[key]
    text = data.get('error') if isinstance(data.get('error'), str) else (
        resp if isinstance(resp, str) else '')
    m = EXIT_RE.match(text) if data.get('error') else EXIT_RE.search(text)
    if m:
        return int(m.group(1))
    if data.get('hook_event_name') == 'PostToolUseFailure' or data.get('error'):
        return None   # failed, but no exit code to read
    return 0


def strip_prefix(tokens):
    """Drop leading wrappers, env assignments and python launchers from one command's tokens."""
    tokens = [t for t in tokens]
    while tokens and tokens[0] in ('{', '!'):
        tokens.pop(0)
    while tokens:
        t = tokens[0]
        if re.match(r'^[A-Za-z_][A-Za-z0-9_]*=', t) or t in WRAPPERS:
            tokens.pop(0)
        elif t.lower() in PYTHONS:
            tokens.pop(0)
            while tokens and tokens[0].startswith('-'):
                tokens.pop(0)
        else:
            break
    return tokens


def segment_tokens(segment):
    seg = segment.replace('\\', '/').strip().lstrip('({ ')
    try:
        tokens = shlex.split(seg)
    except ValueError:
        tokens = seg.split()
    return strip_prefix(tokens)


OPERATORS = ('&&', '||', ';', '|', '&', '\n')


def split_segments(command):
    """[(tokens, operator after it or '')] for a command line. Quoted text stays inside its token, so an
    operator inside quotes never splits (F23). An unbalanced quote falls back to the plain split."""
    text = command.replace('\\', '/')
    try:
        lex = shlex.shlex(text, posix=True, punctuation_chars=';&|()\n')
        lex.whitespace_split = True
        lex.whitespace = ' \t\r'
        raw = list(lex)
    except ValueError:
        raw = []
        for part in re.split(r'(&&|\|\||[;|&\n])', text):
            raw.extend([part] if part in OPERATORS else part.split())
    out, cur = [], []
    for tok in raw:
        if tok in OPERATORS:
            out.append((cur, tok))
            cur = []
        elif tok in ('(', ')'):
            continue
        else:
            cur.append(tok)
    out.append((cur, ''))
    return out


def trusted_code(code):
    return code is not NOT_TRUSTED


NOT_TRUSTED = object()


CMDS = None  # the command table of config ci.service, read once per run (DL521)


def cmds():
    global CMDS
    if CMDS is None:
        CMDS = AC.load()
    return CMDS


def load_cmds(data):
    """Read `ci.service` from the nearest .delivery/config.json above the hook's cwd (no git call), once."""
    global CMDS
    cwd = data.get('cwd') if isinstance(data.get('cwd'), str) else os.getcwd()
    cfg = None
    here = os.path.abspath(cwd)
    while True:
        path = os.path.join(here, '.delivery', 'config.json')
        if os.path.isfile(path):
            try:
                with open(path, encoding='utf-8') as f:
                    cfg = json.load(f)
            except (OSError, ValueError):
                cfg = None
            break
        up = os.path.dirname(here)
        if up == here:
            break
        here = up
    CMDS = AC.for_config(cfg)


def is_cmd(tokens, key):
    """True when the segment starts with the adapter command `key`; the program name may carry a path."""
    w = AC.words(cmds(), key)
    if not w or len(tokens) < len(w) or posixpath.basename(tokens[0]).lower() != w[0].lower():
        return False
    return tuple(tokens[1:len(w)]) == tuple(w[1:])


def classify_segment(tokens, code):
    """List of (suggested status or MERGED, event) for one command segment."""
    if not tokens:
        return []
    head = posixpath.basename(tokens[0]).lower()
    if is_cmd(tokens, 'pr_group') and len(tokens) >= 3:
        if code == 0 and is_cmd(tokens, 'pr_create'):
            return [('Running', 'gh pr create')]
        if code == 0 and is_cmd(tokens, 'pr_ready'):
            return [('Waiting', 'gh pr ready')]
        if code == 0 and is_cmd(tokens, 'pr_merge'):
            if '--auto' in tokens or '--disable-auto' in tokens:
                return []   # merge is only scheduled, not done
            return [(MERGED, 'gh pr merge')]
    if is_cmd(tokens, 'run_watch') and trusted_code(code):
        return [('Failed', 'gh run watch failed')] if code else [('Waiting', 'gh run watch passed')]
    if head == 'ci_watch.py' and trusted_code(code):
        return [('Failed', 'ci_watch failed')] if code else [('Waiting', 'ci_watch passed')]
    if code == 0:
        if head == 'vercel' and ('--prod' in tokens or '--production' in tokens):
            return [('Live', 'vercel deploy --prod')]
        if head in ('fly', 'flyctl') and len(tokens) > 1 and tokens[1] == 'deploy':
            return [('Live', 'fly deploy')]
        if head == 'wrangler' and len(tokens) > 1 and tokens[1] == 'deploy':
            return [('Live', 'wrangler deploy')]
        if head == 'firebase' and len(tokens) > 1 and tokens[1] == 'deploy':
            return [('Live', 'firebase deploy')]
    return []


def classify(command, code):
    """Events for a command line. The exit code speaks for a segment only when it is the last one or every
    operator after it is && (F23); a quoted operator never splits."""
    found = []
    segments = split_segments(command)
    for i, (tokens, _op) in enumerate(segments):
        later = [op for _t, op in segments[i:] if op]
        trusted = all(op == '&&' for op in later)
        seg_code = code if trusted else NOT_TRUSTED
        for item in classify_segment(strip_prefix(tokens), seg_code):
            if item not in found:
                found.append(item)
    return found


def current_task_id(root):
    r = git(root, 'symbolic-ref', '--short', '-q', 'HEAD')
    if not r or r[0] != 0:
        return None
    m = TASK_ID_RE.match(r[1].strip())
    return m.group(1) if m else None


WATCH_KINDS = ('ci_watch', 'gh run watch')
REF_RE = re.compile(r'^[0-9A-Za-z][0-9A-Za-z._/-]*$')


def watch_args(command):
    """{'ci_watch': first non-option argument, 'gh run watch': first non-option argument} of a command line."""
    found = {}
    for tokens, _op in split_segments(command):
        tokens = strip_prefix(tokens)
        if not tokens:
            continue
        head = posixpath.basename(tokens[0]).lower()
        if head == 'ci_watch.py':
            kind, rest = 'ci_watch', tokens[1:]
        elif is_cmd(tokens, 'run_watch'):
            kind, rest = 'gh run watch', tokens[len(AC.words(cmds(), 'run_watch')):]
        else:
            continue
        arg = next((t for t in rest if not t.startswith('-')), None)
        if arg and REF_RE.match(arg) and kind not in found:
            found[kind] = arg
    return found


def branch_names_at(root, sha):
    """Remote branch names (without the remote), then local ones, whose head is sha."""
    names = []
    for args, remote in ((('branch', '-r'), True), (('branch',), False)):
        r = git(root, *args, '--points-at', sha, '--format=%(refname:short)')
        if not r or r[0] != 0:
            continue
        for line in r[1].split():
            name = line.split('/', 1)[1] if remote and '/' in line else line
            if name and name != 'HEAD' and name not in names:
                names.append(name)
    return names


def watched_task_id(root, kind, arg, adapter=None):
    """The task of the head a watch looked at: this checkout's task when the head is its own head, else the
    task of a branch whose head is it. None when the head maps to no task branch (never the current branch)."""
    names = []
    if kind == 'gh run watch':
        if not arg.isdigit():
            return None
        info = (adapter or forge).run_head(arg, cwd=root, timeout=20, prog=command_for(os.environ.get('CLAUDE_ARTIFACTS_GH') or 'gh'))
        if not info or not isinstance(info.get('head_sha'), str):
            return None
        sha = info['head_sha']
        if isinstance(info.get('head_branch'), str):
            names.append(info['head_branch'])
    else:
        r = git(root, 'rev-parse', '--verify', '-q', arg + '^{commit}')
        if not r or r[0] != 0 or not r[1].strip():
            return None
        sha = r[1].strip()
    head = git(root, 'rev-parse', '--verify', '-q', 'HEAD')
    if head and head[0] == 0 and head[1].strip() == sha:
        return current_task_id(root)
    if not re.match(r'^[0-9a-f]{7,64}$', sha):
        return None
    for name in names + branch_names_at(root, sha):
        m = TASK_ID_RE.match(name)
        if m:
            return m.group(1)
    return None


def task_status(root, manifest, task_id):
    """The status of a task in the record, or None when it cannot be read."""
    text = record_text(root, manifest, 'registry.json')
    registry = parse_json(text, 'registry.json') if text is not None else None
    for t in (registry or {}).get('tasks') or []:
        if isinstance(t, dict) and t.get('id') == task_id:
            return t.get('status')
    return None


def is_watch_only(command):
    """True for a Bash command that only runs a watch script (R8.8): any path before the
    script name, a python launcher in front, arguments after. One leading `cd <dir> &&` is allowed,
    as the session often starts it that way. Other chained work is not exempt."""
    if not isinstance(command, str):
        return False
    command = re.sub(r'''^\s*cd\s+("[^"]*"|'[^']*'|[^\s&;|]+)\s*&&\s*''', '', command)
    if re.search(r'[&;|\n`<>]|\$\(', command):
        return False
    try:
        words = shlex.split(command)
    except ValueError:
        return False
    base = lambda w: posixpath.basename(w.replace('\\', '/'))
    if words and re.sub(r'\.exe$', '', base(words[0]).lower()) in WATCH_LAUNCHERS:
        words = words[1:]
        while words and words[0].startswith('-'):
            words = words[1:]
    return bool(words) and base(words[0]) in WATCH_ONLY_SCRIPTS


def starts_background_work(data):
    """True for a successful Agent, Task or Bash call run in the background (R8.8): only
    `tool_input.run_in_background` true arms the end-of-turn check."""
    if data.get('hook_event_name') == 'PostToolUseFailure' or data.get('error'):
        return False   # nothing was started
    tool = data.get('tool_name', 'Bash')
    tool_input = data.get('tool_input')
    if not (tool in BACKGROUND_TOOLS + ('Bash',) and isinstance(tool_input, dict)
            and tool_input.get('run_in_background') is True):
        return False
    return not (tool == 'Bash' and is_watch_only(tool_input.get('command')))


def note_background_work(data):
    """Stamp the session's entry in the stop state; the record is not touched (INV-4)."""
    root = hook_root(data)
    if not root or load_manifest(root) is None:
        return
    path = os.path.join(root, STATE_NAME)
    sid = str(data.get('session_id') or 'default')
    state = read_state(path)
    entry = state.get(sid) if isinstance(state.get(sid), dict) else {}
    entry['background'] = {'started': time.strftime('%Y-%m-%dT%H:%M:%S%z'), 'session_id': sid,
                           'tool': str(data.get('tool_name', 'Bash'))}
    state.pop(sid, None)   # keeps the most recently used session last
    state[sid] = entry
    write_state(path, state)


def main():
    if hooks_off():
        return 0
    data = read_input()
    if not_adopted(data):      # DL619: not adopted, so no git call, no state file
        return 0
    code = queue_events(data)
    try:
        deliver_rule(data)
    except Exception as exc:   # R8.2: a rule that cannot be delivered must not fail the tool call
        warn('rule delivery skipped (%s: %s)' % (type(exc).__name__, exc))
    return code


def queue_events(data):
    if starts_background_work(data):
        try:
            note_background_work(data)
        except Exception as exc:   # a marker that cannot be written must not stop the queueing below
            warn('background marker skipped (%s: %s)' % (type(exc).__name__, exc))
    if data.get('tool_name', 'Bash') != 'Bash':
        return 0
    tool_input = data.get('tool_input')
    command = tool_input.get('command') if isinstance(tool_input, dict) else None
    if not isinstance(command, str) or not command.strip():
        return 0
    code = exit_code(data)
    if code is None:
        return 0
    load_cmds(data)
    events = classify(command, code)
    if not events:
        return 0
    root = hook_root(data)
    if not root:
        return 0
    manifest = load_manifest(root)
    if manifest is None:
        return 0
    from artifact_queue import append_event
    merged_status = merged_status_of(manifest)
    current = current_task_id(root)
    watches = watch_args(command)
    for status, event in events:
        kind = next((k for k in WATCH_KINDS if event.startswith(k + ' ')), None)
        if kind is None:
            task_id = current
        else:   # R8.8: a watch speaks for the watched head, never for the checkout it runs in
            task_id = watched_task_id(root, kind, watches.get(kind)) if watches.get(kind) else None
            if task_id and task_status(root, manifest, task_id) == 'Live':
                task_id = None
        if not task_id:
            continue
        append_event(root, task_id, merged_status if status is MERGED else status, event, command)
    return 0


if __name__ == '__main__':
    try:
        code = main()
    except Exception as exc:   # R8.2: never fail the tool call
        warn('after-command hook skipped (%s: %s)' % (type(exc).__name__, exc))
        code = 0
    sys.exit(0 if code is None else code)
