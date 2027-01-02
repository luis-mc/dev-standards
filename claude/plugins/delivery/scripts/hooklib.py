"""Shared helpers for the luismc-delivery hooks (DELIVERYSPEC sections 2 and 5).

Config (.delivery/config.json with safe defaults), a read-only adapter over
.delivery/ledger.json (schema 1; written only by delivery_ledger.py, never here), time
helpers, command tokenising and the per-session block state (block once per fingerprint,
3-block ceiling, the pattern of the artifacts plugin R8.4). A project without a
.delivery/ folder is not opted in: every hook returns without output.

Enforcement (config `enforcement`, see delivery_config.py): `mode` block|warn, `block_ceiling` (how often the
same findings block a session, default 3) and `log_every_block` (every block is appended to
.delivery/blocks.log: time, hook, rule id, message).

Seams for tests: DELIVERY_NOW (ISO time), DELIVERY_GH (gh replacement), DELIVERY_FREE_GB.
Disable: CLAUDE_DELIVERY_HOOKS=off. Standard library only.
"""
import copy
import fnmatch
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
from datetime import datetime, timedelta, timezone

import delivery_config as C   # noqa: E402  (same folder; the hook scripts put it on sys.path)
import forge  # noqa: E402  the one place that starts the forge program (DS349)

DISABLE_VALUES = {'off', '0', 'false', 'no'}
BLOCK_LIMIT = 3               # default of enforcement.block_ceiling
BLOCK_LOG_REL = os.path.join('.delivery', 'blocks.log')
RULE_ID_RE = re.compile(r'^(DL-\d+|Q-\d+|D\d+[a-z]?)\b')
STATE_REL = os.path.join('.delivery', 'hook-state.json')
MAX_SESSIONS = 40

DEFAULTS = {
    'tz': 'Europe/Lisbon',
    'work_root': None,                        # DL-53; unset = not checked
    'caps': {'cloud': 50, 'local': 3, 'total': 53},  # DL-38
    'min_free_gb': 8,                         # DL-38 local agents need more free memory than this
    'brief_markers': [],                      # DL-36 strings every cloud brief must contain
    'min_question_chars': 60,                 # D8 Q-3
    'question_window_min': 60,                # D8 Q-5 minutes a question batch stays 'recent' while agents run
    'question_batch_sec': 90,                 # D8 Q-1 dialogs this close together are one message
    'send_deny': ['gh issue comment', 'gh issue create', 'gh pr comment', 'gh pr review',
                  'sendmail', 'mutt', 'mailx'],       # DL-73
    'no_attribution': False,                  # DL-74
    'train_label_re': r'\b(?:T-\d{4}-\d{2}-\d{2}-\d+|train[- ]?[A-Za-z0-9]+|release/\d+)\b',   # DL-64
    'gate_markers': ['gate', 'join.py', 'ci_watch'],      # DL-23 commands that count as gate context
    'md_allow': [],                           # DL-75 extra allowed globs
    'join_push_min': 5,                       # DL-02
    'check_min': 30,                          # DL-32
    'watcher_min': 20,                        # DL-33
    'install_stale_min': 90,                  # DL-55 an install older than this no longer blocks
    'pr_proven_jobs': [],                     # DL-76 job names (globs ok) that must not re-run on the default branch
    'checks_off': [],                         # ids switched off, e.g. ["DL-64"]
}
TERMINAL_TRAIN = ('cleaned', 'abandoned')
TERMINAL_AGENT = ('done', 'empty', 'failed', 'stopped')


def pid_alive(pid):
    """True when a process with this pid exists. Unknown pids (0, None) count as alive: never free on a guess."""
    if not isinstance(pid, int) or pid <= 0:
        return True
    if sys.platform.startswith('win'):
        import ctypes
        k = ctypes.windll.kernel32
        h = k.OpenProcess(0x1000, False, pid)           # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return ctypes.GetLastError() == 5            # access denied: it exists
        code = ctypes.c_ulong()
        k.GetExitCodeProcess(h, ctypes.byref(code))
        k.CloseHandle(h)
        return code.value == 259                         # STILL_ACTIVE
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except OSError:
        return True
    return True


PLUGIN_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Plugin files a rule text names by their short name. A session runs in the project, where a short name finds nothing.
PLUGIN_FILE_RE = re.compile(r'(?<![\w/\\.<>-])((?:references/[\w.-]+\.md)|(?:delivery_(?:ledger|watch|doctor|wake|progress|eta|report|launch_plan)\.py))')


def full_paths(text):
    """DL-146: the absolute path of each plugin file a rule text names (`delivery_ledger.py`, `references/x.md`)."""
    def one(m):
        name = m.group(1)
        rel = name if name.startswith('references/') else os.path.join('scripts', name)
        return os.path.join(PLUGIN_ROOT, rel)
    return PLUGIN_FILE_RE.sub(one, text) if isinstance(text, str) else text


def hooks_off():
    return os.environ.get('CLAUDE_DELIVERY_HOOKS', 'on').strip().lower() in DISABLE_VALUES


def warn(message):
    try:
        print('luismc-delivery: ' + message.replace('\n', ' '), file=sys.stderr)
    except Exception:
        pass


LAST_INPUT = {}               # what read_input returned last (the load notice finds the project from its cwd)


def read_input():
    global LAST_INPUT
    LAST_INPUT = _read_input()
    return LAST_INPUT


def _read_input():
    try:
        text = sys.stdin.buffer.read().decode('utf-8', 'replace')
        data = json.loads(text) if text.strip() else {}
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}


def find_root(data):
    """The nearest directory at or above the input's cwd (else ours) that holds .delivery/; None when the
    project did not opt in."""
    cwd = data.get('cwd') if isinstance(data.get('cwd'), str) else None
    d = os.path.abspath(cwd if cwd and os.path.isdir(cwd) else os.getcwd())
    # DL90: the same lookup as the ledger, so a hook run from a release worktree (whose .delivery/ holds only
    # gate results) reaches the main checkout's ledger. The plain walk below stays as the fallback.
    try:
        import delivery_ledger as _L
        found = _L.find_root(d)
        if found is not None and os.path.isdir(os.path.join(str(found), '.delivery')):
            return str(found)
    except Exception:
        pass
    while True:
        if os.path.isdir(os.path.join(d, '.delivery')):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            return None
        d = parent


def read_json(path):
    try:
        with open(path, encoding='utf-8') as f:
            value = json.load(f)
    except (OSError, ValueError):
        return None
    return value


def record_dir(root):
    """DL171: the project record folder: `record_dir` in docs/docs.json, then in .claude/artifacts.json, default
    docs/project (the order and default of delivery_ledger.py)."""
    for rel in (('docs', 'docs.json'), ('.claude', 'artifacts.json')):
        cfg = read_json(os.path.join(root, *rel))
        if isinstance(cfg, dict) and isinstance(cfg.get('record_dir'), str) and cfg['record_dir']:
            return cfg['record_dir']
    return 'docs/project'


def load_config(root):
    cfg = copy.deepcopy(DEFAULTS)
    user = read_json(os.path.join(root, '.delivery', 'config.json'))
    if isinstance(user, dict):
        for k, v in user.items():
            if isinstance(v, dict) and isinstance(cfg.get(k), dict):
                cfg[k].update(v)
            else:
                cfg[k] = v
    return cfg


def check_on(cfg, check_id):
    return check_id not in (cfg.get('checks_off') or [])


DEFAULT_TRAIN_RE = r'^release/\d+[a-z]?$'      # the release/<n> half of hook_post_tool.py's default


def is_release_branch(cfg, branch):
    """True for a release/integration branch (DL-11): config join_branch_re (default release/<n>), any
    `release_branches` globs of the config, or a name ending -integration. Never train_branch_re or
    release_branch_re: projects widen those to agent branches (e.g. a project may set ^(release|claude)/)."""
    if not branch or not isinstance(branch, str):
        return False
    try:
        if re.search(cfg.get('join_branch_re') or DEFAULT_TRAIN_RE, branch):
            return True
    except re.error:
        pass
    globs = cfg.get('release_branches')
    if isinstance(globs, list) and any(isinstance(g, str) and fnmatch.fnmatch(branch, g) for g in globs):
        return True
    return branch.endswith('-integration')


# --- ledger adapter (read-only; schema 1) -------------------------------------------------

def load_ledger(root):
    """The ledger as a dict with every list present; empty lists when missing or unreadable."""
    raw = read_json(os.path.join(root, '.delivery', 'ledger.json'))
    ledger = raw if isinstance(raw, dict) else {}
    for key in ('trains', 'agents', 'installs', 'publishes', 'watchers', 'owner_questions',
                'events'):
        v = ledger.get(key)
        ledger[key] = [x for x in v if isinstance(x, dict)] if isinstance(v, list) else []
    try:                          # DL96: one launch with a trig_ and a cse_ row reads as one agent
        import delivery_ledger as _L
        _L.merge_agent_rows(ledger)
        _L.overlay_beats(root, ledger)      # DL575: the watcher beats in its own file
    except Exception:             # a broken adapter never stops a hook
        pass
    return ledger


def now():
    override = os.environ.get('DELIVERY_NOW')
    if override:
        t = parse_ts(override)
        if t:
            return t
    return datetime.now(timezone.utc)


def parse_ts(value):
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.strip().replace('Z', '+00:00')
    try:
        t = datetime.fromisoformat(text)
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def minutes_since(value, at):
    t = parse_ts(value)
    return None if t is None else (at - t).total_seconds() / 60.0


def on_hold(train, at):
    h = train.get('hold')
    if not h:
        return False
    if isinstance(h, dict):
        until = parse_ts(h.get('until'))
        if until is not None and until <= at:
            return False
    return True


_RELEASE_MAP = {}
_RECORD_LOADED = [False]


def use_record(root):
    """DS275: read the project record's task -> release numbers for release_name (an unreadable record: none)."""
    _RELEASE_MAP.clear()
    _RECORD_LOADED[0] = True
    for rel in (os.path.join(record_dir(root), 'registry.json'), os.path.join('docs', 'artifacts', 'registry.json')):
        reg = read_json(os.path.join(root, rel))
        tasks = reg.get('tasks') if isinstance(reg, dict) else None
        if not isinstance(tasks, list):
            continue
        by_id = {str(t['id']): t for t in tasks if isinstance(t, dict) and t.get('id')}

        def number(t):
            n = t.get('release')
            return n if isinstance(n, int) and not isinstance(n, bool) and n > 0 else None
        for tid, t in by_id.items():
            cur, seen = t, set()
            while cur is not None and number(cur) is None and str(cur.get('id')) not in seen:
                seen.add(str(cur.get('id')))
                cur = by_id.get(str(cur.get('rides') or ''))
            if cur is not None and number(cur) is not None:
                _RELEASE_MAP[tid] = number(cur)
        return


def _branch_task(branch):
    """DL528: the task id at the start of a branch name (DL503-integration -> DL503); a branch with none: ''."""
    m = re.match(r'^([A-Za-z]+[0-9]+)(?:[-_/]|$)', str(branch or ''))
    return m.group(1) if m else ''


def release_numbers(train):
    """DS275: every release number a pull request carries: the entry's own, one per cargo task in the record, and
    (DL528) the one of the task its branch is named for, for an entry planned without a release number or cargo."""
    if not _RECORD_LOADED[0] and not _RELEASE_MAP:      # DL528: the watcher never calls use_record; read the cwd's
        try:
            use_record(find_root({}) or os.getcwd())
        except Exception:
            pass
    nums = set()
    if train.get('release_no') is not None:
        nums.add(train['release_no'])
    tasks = [c.get('task') for c in train.get('cargo') or [] if isinstance(c, dict)] + list(train.get('tasks') or [])
    tasks.append(_branch_task(train.get('branch')))
    for task in tasks:
        if task and str(task) in _RELEASE_MAP:
            nums.add(_RELEASE_MAP[str(task)])
    return sorted(nums, key=lambda n: (str(type(n)), n if isinstance(n, int) else str(n)))


def release_name(train):
    names = ['RELEASE-%s' % n for n in release_numbers(train)]
    if not names:
        return 'the train'
    return names[0] if len(names) == 1 else '%s and %s' % (', '.join(names[:-1]), names[-1])


def stale_hint(train):
    """For a train with no release number: its ledger id and the command that closes a stale entry (DL414)."""
    if train.get('release_no') is not None:
        return ''
    return (' (ledger id %s; if it is dead, close it: python delivery_ledger.py '
            'close %s --reason "stale")' % (train.get('id'), train.get('id')))


def trains_green_unmerged(ledger, at):
    return [t for t in ledger['trains']
            if t.get('green_at') and not t.get('merged_at') and t.get('state') in ('green', 'ci', 'pushed', None)
            and not on_hold(t, at)]


def trains_joined_unpushed(ledger, at, grace_min):
    """Joined trains not pushed while an earlier train went green more than grace_min ago (DL-02)."""
    out = []
    for t in ledger['trains']:
        if t.get('state') != 'joined' or t.get('pushed_at') or on_hold(t, at):
            continue
        for p in ledger['trains']:
            if p is t or p.get('state') == 'abandoned' or not p.get('green_at'):
                continue
            if (p.get('release_no') is not None and t.get('release_no') is not None
                    and p['release_no'] >= t['release_no']):
                continue
            age = minutes_since(p['green_at'], at)
            if age is not None and age > grace_min:
                out.append(t)
                break
    return out


def running_agents(ledger, where=None):
    return [a for a in ledger['agents'] if a.get('state') in ('queued', 'running')
            and (where is None or a.get('where') == where)]


# --- commands -------------------------------------------------------------------------------

# --- command lines (CO688) -------------------------------------------------------------------------------

_HEREDOC_RE = re.compile(r"<<(-?)[ \t]*(?:'([^'\n]*)'|\"([^\"\n]*)\"|\\?([A-Za-z0-9_.\-]+))")


def split_shell(command):
    """The simple commands of a Bash command line, as text, each with its quoting kept.

    Splits on unquoted && || ; & | and newlines; respects single quotes, double quotes and backslashes; skips
    the body of a heredoc (<<EOF, <<'EOF', <<"EOF", <<-EOF, up to its terminator line); drops redirections
    (2>&1, >file, >>file, <file, &>file). The old regex split inside quotes and returned heredoc lines as commands."""
    text = command or ''
    parts, cur = [], []
    pending = []                    # heredocs opened on this line: (terminator, strip_tabs)
    i, n = 0, len(text)
    quote = ''

    def flush():
        seg = ''.join(cur).strip()
        if seg:
            parts.append(seg)
        cur.clear()

    def skip_word(j):
        """Index after one shell word starting at j (quotes and escapes kept together)."""
        q = ''
        while j < n:
            c = text[j]
            if q:
                if c == '\\' and q == '"' and j + 1 < n:
                    j += 2
                    continue
                if c == q:
                    q = ''
            elif c in '\'"':
                q = c
            elif c == '\\' and j + 1 < n:
                j += 2
                continue
            elif c.isspace() or c in ';&|<>':
                break
            j += 1
        return j

    while i < n:
        c = text[i]
        if quote:
            cur.append(c)
            if c == '\\' and quote == '"' and i + 1 < n:
                cur.append(text[i + 1])
                i += 2
                continue
            if c == quote:
                quote = ''
            i += 1
            continue
        if c == '\\' and i + 1 < n:
            cur.append(text[i:i + 2])
            i += 2
            continue
        if c in '\'"':
            quote = c
            cur.append(c)
            i += 1
            continue
        if c == '\n':
            flush()
            i += 1
            for term, strip in pending:             # the heredoc bodies start on the next line
                while i < n:
                    j = text.find('\n', i)
                    line = text[i:] if j < 0 else text[i:j]
                    i = n if j < 0 else j + 1
                    if (line.lstrip('\t') if strip else line).rstrip('\r') == term:
                        break
            pending = []
            continue
        if c == '<' and text.startswith('<<', i) and not text.startswith('<<<', i):
            m = _HEREDOC_RE.match(text, i)
            if m:
                term = m.group(2) if m.group(2) is not None else m.group(3) if m.group(3) is not None else m.group(4)
                pending.append((term, m.group(1) == '-'))
                i = m.end()
                continue
        if c in '<>' or (c == '&' and text.startswith('&>', i)):
            # a redirection: drop a file-descriptor number just before it, the operator, and its target
            tok = ''.join(cur)
            m = re.search(r'(?:^|\s)(\d+)$', tok)
            if m:
                cur[:] = [tok[:m.start(1)]]
            j = i
            while j < n and text[j] in '<>&|':
                j += 1
            while j < n and text[j] in ' \t':
                j += 1
            i = skip_word(j)
            cur.append(' ')
            continue
        if c == ';' or c == '|' or c == '&':
            flush()
            i += 2 if text.startswith(('&&', '||'), i) else 1
            continue
        cur.append(c)
        i += 1
    flush()
    return parts


def segments(command):
    """Token lists of the simple commands in a shell line (split on ; & | and newlines). Quoted text stays one
    token, so a commit message or an echo never matches a command pattern."""
    out = []
    for line in (command or '').splitlines() or ['']:
        try:
            # non-posix keeps backslashes (Windows paths); matching outer quotes are stripped per token
            lex = shlex.shlex(line, posix=False, punctuation_chars=';&|')
            lex.whitespace_split = True
            toks = [t[1:-1] if len(t) > 1 and t[0] == t[-1] and t[0] in '"\'' else t for t in lex]
        except ValueError:
            toks = line.split()
        cur = []
        for tok in toks:
            if tok and set(tok) <= set(';&|'):
                if cur:
                    out.append(cur)
                cur = []
            else:
                cur.append(tok)
        if cur:
            out.append(cur)
    return out


def strip_prefix(tokens):
    """Drop env assignments, sudo, env and a path prefix of the program: ['VAR=1', '/usr/bin/gh', ...]."""
    i = 0
    while i < len(tokens) and (re.match(r'^[A-Za-z_][A-Za-z0-9_]*=', tokens[i]) or tokens[i] in ('sudo', 'env', 'command')):
        i += 1
    rest = list(tokens[i:])
    if rest:
        base = os.path.basename(rest[0].replace('\\', '/'))
        rest[0] = re.sub(r'\.(exe|cmd|bat)$', '', base, flags=re.I)
    return rest


def starts_with(tokens, words):
    t = strip_prefix(tokens)
    return len(t) >= len(words) and [x.lower() for x in t[:len(words)]] == [w.lower() for w in words]


PR_URL_FULL_RE = re.compile(r'^https?://[^/\s]+/([^/\s]+)/([^/\s]+)/pull/(\d+)(?:[/?#].*)?$', re.I)
GH_VALUE_FLAGS = ('--body', '-b', '--subject', '-t', '--match-head-commit', '--body-file', '-F', '--repo', '-R',
                  '--title', '--base', '-B', '--head', '-H', '--author-email', '-A', '--assignee', '--label')


def gh_target(tokens):
    """The PR a `gh pr <verb> ...` command names, the one parser every hook shares.

    Returns {'repo': OWNER/NAME or None, 'number': int or None, 'selector': the PR argument or None}.
    The repo comes from -R <r>, -R<r>, --repo <r>, --repo=<r>, or a full PR URL
    (https://github.com/<owner>/<repo>/pull/<n>); the URL wins nothing over an explicit flag."""
    rest = strip_prefix(tokens)[3:]
    repo, selector, skip = None, None, False
    for i, t in enumerate(rest):
        if skip:
            skip = False
            continue
        if t in ('--repo', '-R'):
            if i + 1 < len(rest):
                repo = rest[i + 1]
            skip = True
        elif t.startswith('--repo='):
            repo = t[len('--repo='):]
        elif t.startswith('-R') and len(t) > 2 and not t.startswith('--'):
            repo = t[2:]
        elif t in GH_VALUE_FLAGS:
            skip = True
        elif not t.startswith('-') and selector is None:
            selector = t
    number = None
    if selector:
        m = PR_URL_FULL_RE.match(selector)
        if m:
            number = int(m.group(3))
            repo = repo or '%s/%s' % (m.group(1), m.group(2))
        elif selector.isdigit():
            number = int(selector)
    return {'repo': repo.strip('\'"') if repo else None, 'number': number, 'selector': selector}


def gh(root, args, timeout=20):
    """(rc, stdout) of the forge program (or DELIVERY_GH); None when it cannot run."""
    prog = os.environ.get('DELIVERY_GH')
    prog = [sys.executable, prog] if prog and prog.endswith('.py') else prog or None
    try:
        p = forge.run(list(args), prog=prog, cwd=root, timeout=timeout, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return None
    return p.returncode, p.stdout.decode('utf-8', 'replace')


def forge_call(root, fn, *args, timeout=20):
    """A neutral forge operation (`forge.pr_get` and the others) run in `root` with DELIVERY_GH honoured.
    Returns its result, or None when it fails or cannot run."""
    prog = os.environ.get('DELIVERY_GH')
    prog = [sys.executable, prog] if prog and prog.endswith('.py') else prog or None
    try:
        with forge.scoped(cwd=root, timeout=timeout, prog=prog):
            return fn(*args)
    except (forge.ForgeError, OSError, subprocess.SubprocessError, ValueError):
        return None


# --- per-session block state (artifacts R8.4 pattern) ---------------------------------------

def repeat_limit(cfg, default=3):
    """stop_repeat_limit: how many turn ends the same unchanged finding may block; 0 = never limit.
    Unset, it follows enforcement.block_ceiling (passed as `default`)."""
    v = cfg.get('stop_repeat_limit')
    return v if isinstance(v, int) and not isinstance(v, bool) and v >= 0 else default


def fingerprint(keys):
    return hashlib.sha256(json.dumps(sorted(keys)).encode('utf-8')).hexdigest()[:16]


_STATE_SEEN = {}      # state file -> the JSON text last read or written by this process


def read_state(root):
    path = os.path.join(root, STATE_REL)
    s = read_json(path)
    s = s if isinstance(s, dict) else {}
    _STATE_SEEN[path] = json.dumps(s, sort_keys=True)
    return s


SHARED_STATE_SLOTS = ('notes',)      # keys that are not a session id: the size cap never drops them


def write_state(root, state):
    """DL-143: one atomic write of the hook state. Unchanged content is not written. The temp file name carries the
    pid, so two hooks never share one. The size cap drops the oldest session key, never a shared slot."""
    path = os.path.join(root, STATE_REL)
    while len(state) > MAX_SESSIONS:
        victim = next((k for k in state if k not in SHARED_STATE_SLOTS), None)
        if victim is None:
            break
        state.pop(victim)
    text = json.dumps(state, sort_keys=True)
    if _STATE_SEEN.get(path) == text:
        return
    tmp = '%s.%d.tmp' % (path, os.getpid())
    try:
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(state, f)
        os.replace(tmp, path)
        _STATE_SEEN[path] = text
    except OSError as exc:
        warn('state not written (%s)' % exc)
        try:
            os.unlink(tmp)
        except OSError:
            pass


def rule_id(message):
    """The DL/Q/D id a finding or denial starts with ('DL-31 the reply ...'); 'other' when it has none."""
    m = RULE_ID_RE.match((message or '').strip())
    return m.group(1) if m else 'other'


def log_block(root, cfg, hook, message, force=False, sid=None, size=None):
    """Append `time<TAB>hook<TAB>rule<TAB>message[<TAB>session<TAB>chars]` to .delivery/blocks.log. A refusal or a
    Stop block is always logged (DL-143); `force` logs a warn-mode line too (R5.70). `sid` adds the session, so the
    warn report counts a rule once per session (DP17); `size` is the characters of the refused input, which the
    report turns into the tokens a repeat costs. Never raises."""
    if not force and not C.enforcement(cfg)['log_every_block']:
        force = True
    cols = [now().strftime('%Y-%m-%dT%H:%M:%SZ'), hook, rule_id(message), ' '.join(str(message).split())]
    if sid or size is not None:
        cols += [str(sid or ''), str(int(size or 0))] if size is not None else [str(sid)]
    try:
        with open(os.path.join(root, BLOCK_LOG_REL), 'a', encoding='utf-8') as f:
            f.write('\t'.join(cols) + '\n')
    except OSError as exc:
        warn('blocks.log not written (%s)' % exc)


def block_decision(root, sid, keys, ceiling=None):
    """('block'|'release'|'clear', blocks_so_far). Same fingerprint blocks up to `ceiling` (enforcement.block_ceiling,
    default BLOCK_LIMIT) times, then lets the turn end; a changed fingerprint starts again."""
    ceiling = BLOCK_LIMIT if ceiling is None else ceiling
    state = read_state(root)
    if not keys:
        if sid in state:
            del state[sid]
            write_state(root, state)
        return 'clear', 0
    digest = fingerprint(keys)
    entry = state.get(sid) if isinstance(state.get(sid), dict) else {}
    blocks = entry.get('blocks', 0) if entry.get('last') == digest else 0
    if not isinstance(blocks, int):
        blocks = 0
    if blocks >= ceiling:
        return 'release', blocks
    state.pop(sid, None)
    state[sid] = {'blocks': blocks + 1, 'last': digest}
    write_state(root, state)
    return 'block', blocks + 1
