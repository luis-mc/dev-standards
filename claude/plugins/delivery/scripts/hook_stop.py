#!/usr/bin/env python3
"""Stop hook (DELIVERYSPEC section 5, D3, D8 Q-2, D9).

Blocks the end of a turn with {"decision": "block", "reason": ...} while the delivery ledger
or the last assistant text breaks a rule. Each finding names its DL id and the fix. The same
set of findings blocks at most enforcement.block_ceiling (default 3) times per session, then the turn ends
with a systemMessage (artifacts R8.4), so a session that cannot fix a finding never loops. With
enforcement.mode "warn" nothing blocks: the findings are shown as a systemMessage. Every block is appended to
.delivery/blocks.log when enforcement.log_every_block is true. Reads the
ledger read-only; never writes it. A project without .delivery/ is untouched.

The loop limit (config `stop_repeat_limit`, default 3, 0 = never): a finding that blocked `limit` turn ends in a row
with its key and the ledger fields it depends on unchanged stops blocking and is announced once per session.

Checks: DL-02 DL-03 DL-14 DL-18 DL-30 DL-31 DL-32 DL-33 DL-64 DL-76 DL-124 DL-138 and Q-2.
Disable one in .delivery/config.json "checks_off", all with CLAUDE_DELIVERY_HOOKS=off.
"""
import fnmatch
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import hooklib as H  # noqa: E402
import forge  # noqa: E402  the one place that starts the forge program (DS349)

MONTHS = {m: i + 1 for i, m in enumerate(
    ['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'])}
CLOCK_RE = re.compile(r'\b(?:[01]?\d|2[0-3])[:h][0-5]\d\b')
DEPENDENCY_RE = re.compile(r'\b(?:after|once|when|since|from|depends?|dependent|based on|because|following|'
                           r'starts? at|started|waiting (?:for|on)|ci|build|run|merge|deploy|install|train)\b', re.I)
# `ETA` alone is a ledger field name or a noun ("adds the ETA for X"); it is a promise only when a time, an
# estimate or a vague "soon" follows it ("ETA 16:40", "ETA ~20 min", "the ETA is about 1 h", "ETA: soon")
ETA_RE = re.compile(r'\bETAs?\b(?=\s*[:=~]|\s+(?:(?:is|are)\s+)?(?:~|about|around|soon|shortly|later|tomorrow|in\b|by\b|at\b|\d))'
                    r'|\b(?:ready|done|finish(?:es|ed)?|due)\s+(?:soon|shortly)\b'
                    r'|\b(?:in|within|about|around|~)\s*~?\s*\d+(?:[.,]\d+)?\s*'
                    r'(?:-\s*\d+\s*)?(?:min(?:ute)?s?|h(?:ours?|rs?)?)\b|\bexpected (?:at|by|in)\b', re.I)
DURATION_RE = re.compile(r'\d+(?:[.,]\d+)?\s*(?:-\s*\d+\s*)?(?:min(?:ute)?s?|h(?:ours?|rs?)?)\b', re.I)
# a sentence that reports a measured duration, a saving or a cost is not an estimate (DL-31)
MEASURED_RE = re.compile(r'\b(?:took|taken|spent|saved?|saves|saving|savings|costs?|costing|cost|measured|lasted|elapsed|'
                         r'ran for|each|per|average|so far|already|was|were|had)\b', re.I)
# a past event ("CI failed about 2 minutes in", "started about 1 minute ago") is not a forecast either, unless the
# same sentence also looks ahead (will / should / expected / ready / due / ETA / left / until)
PAST_RE = re.compile(r'\b(?:ago|failed|started|finished|completed|passed|crashed|stopped|ended|began|begun|ran|'
                     r'went|came|got|did|reached|timed out|cancell?ed|merged|pushed|landed|arrived|opened|closed|used|held|'
                     r'needed|peaked|stayed|remained|processed|worked)\b', re.I)
FUTURE_RE = re.compile(r"\b(?:will|should|shall|expected|expect|ready|due|ETA|left|remaining|until|to go|"
                       r"estimate[ds]?|likely|soon|next)\b|'ll\b", re.I)
# DL-31 (D112): an assumed start that is a person's action is valid when it is named as such:
# "~16:40 if you approve by 15:00"
ASSUMED_START_RE = re.compile(r'(?:[01]?\d|2[0-3])[:h][0-5]\d\s+if\s+\S.*?\bby\s+(?:[01]?\d|2[0-3])[:h][0-5]\d\b', re.I)
TOMORROW_RE = re.compile(r"\btomorrow\b|\bnext round\b|\bin the morning\b|\bnext day\b|\bnext morning\b", re.I)
PAST_MIDNIGHT_RE = re.compile(r'\b(?:past|after) midnight\b|\b0[0-5][:h][0-5]\d\b', re.I)
FENCE_RE = re.compile(r'```.*?```', re.S)
CODE_SPAN_RE = re.compile(r'(`+)(?!`)(.+?)(?<!`)\1(?!`)', re.S)
TRAIN_WORD_RE = re.compile(r'^trains?\b', re.I)
LIST_ITEM_RE = re.compile(r'^\s*(?:\d+[.)]|[-*•])\s+(.*\S)\s*$')


# --- the last assistant text -------------------------------------------------------------

def tail_lines(path, block=1 << 20):
    """Yield the lines of a file as bytes, last line first, reading blocks from the end."""
    with open(path, 'rb') as f:
        pos = f.seek(0, 2)
        rest = b''
        while pos > 0:
            step = min(block, pos)
            pos -= step
            f.seek(pos)
            parts = (f.read(step) + rest).split(b'\n')
            rest = parts[0]
            for ln in reversed(parts[1:]):
                yield ln
        yield rest


def last_assistant_text(data):
    msg = data.get('last_assistant_message')
    if isinstance(msg, str) and msg.strip():
        return msg
    path = data.get('transcript_path')
    if not isinstance(path, str):
        return ''
    try:
        for raw in tail_lines(path):
            if not raw.strip():
                continue
            try:
                e = json.loads(raw.decode('utf-8', errors='replace'))
            except ValueError:
                continue
            m = e.get('message') if isinstance(e, dict) else None
            if not isinstance(m, dict) or m.get('role') != 'assistant' and e.get('type') != 'assistant':
                continue
            c = m.get('content')
            if isinstance(c, str):
                parts = [c]
            elif isinstance(c, list):
                parts = [b.get('text', '') for b in c if isinstance(b, dict) and b.get('type') == 'text']
            else:
                parts = []
            joined = '\n'.join(p for p in parts if p).strip()
            if joined:
                return joined
    except OSError:
        return ''
    return ''


def prose(text):
    """The reply without fenced code blocks."""
    return FENCE_RE.sub(' ', text)


def plain_prose(text):
    """The reply without fenced code blocks and inline code spans: words in code (a JSON key `trains`, a field
    `eta`) are names, not wording the owner reads."""
    return CODE_SPAN_RE.sub(' ', prose(text))


# --- text checks ---------------------------------------------------------------------------

def sentences(text):
    return [s for s in re.split(r'(?<=[.!?])\s+|\n+', text) if s.strip()]


def is_measured(sentence):
    """True for a sentence that states past or typical durations, not a forecast: a past/saving/cost verb, or a
    list of two or more durations (\"UI coding takes about 1 h, a full check 35-50 min, and CI about 20 min\")."""
    if PAST_RE.search(sentence) and not FUTURE_RE.search(sentence):
        return True
    return bool(MEASURED_RE.search(sentence)) or len(DURATION_RE.findall(sentence)) >= 2


def check_eta_text(text):
    """DL-31 / D9. Findings (key, message) for the reply text."""
    out = []
    body = plain_prose(text)
    if TOMORROW_RE.search(body) and not (CLOCK_RE.search(body) and PAST_MIDNIGHT_RE.search(body)):
        m = TOMORROW_RE.search(body)
        out.append(('DL-31:tomorrow', 'DL-31 the reply defers with "%s". Give a computed clock time (past midnight if it '
                    'is) from the real start plus the typical duration, naming the dependency; no "tomorrow", '
                    '"next round" or "in the morning".' % m.group(0)))
    for line in body.splitlines():
        # a clock time or a dependency anywhere in the same bullet or line covers all its sentences
        line_clock = bool(CLOCK_RE.search(line))
        line_dep = bool(DEPENDENCY_RE.search(line) or ASSUMED_START_RE.search(line))
        for s in sentences(line):
            if not ETA_RE.search(s) or is_measured(s):
                continue
            missing = []
            if not (CLOCK_RE.search(s) or line_clock):
                missing.append('a clock time')
            if not (DEPENDENCY_RE.search(s) or ASSUMED_START_RE.search(s) or line_dep):
                missing.append('the dependency it counts from')
            if missing:
                out.append(('DL-31:eta:' + s.strip()[:60], 'DL-31 an ETA lacks %s: "%s". Rewrite it as a clock time '
                            '(real start + typical duration, in the owner\'s zone) and name what it depends on. Accepted forms: '
                            '"ready 16:40, 25 min after the CI run started 16:15"; or, when a person starts it, '
                            '"~16:40 if you approve the plan by 15:00". A past duration ("took 3 hours") is a fact, '
                            'not an ETA.' % (' and '.join(missing), s.strip()[:120])))
    return out


def code_spans(body):
    return [m.span() for m in CODE_SPAN_RE.finditer(body)]


def check_label_text(text, cfg, ledger):
    """DL-64: train labels or branch names instead of RELEASE-n."""
    body = prose(text)
    hits = set()
    try:
        # the word train(s) counts in plain prose only; any other label (T-id, release/n) and branch names count
        # in inline code too, because DL-64 forbids showing them to the owner
        for m in re.finditer(cfg['train_label_re'], body):
            if TRAIN_WORD_RE.match(m.group(0)) and any(a <= m.start() < b for a, b in code_spans(body)):
                continue
            hits.add(m.group(0))
    except re.error:
        H.warn('train_label_re is not a valid regex')
    for t in ledger['trains']:
        for key in ('id', 'branch'):
            v = t.get(key)
            if isinstance(v, str) and v and v in body:
                hits.add(v)
    if not hits:
        return []
    return [('DL-64:' + '|'.join(sorted(hits)), 'DL-64 the reply says %s. Say RELEASE-n (the release number), never a '
             'train label or branch name.' % ', '.join('"%s"' % h for h in sorted(hits)))]


QUOTED_RE = re.compile(r'"[^"\n]*"|\u201c[^\u201d\n]*\u201d|\u2018[^\u2019\n]*\u2019(?=\W|$)')
NO_QUESTION_RE = re.compile(r"^\W*(?:no|zero|none|there (?:are|is) no)\b[^.\n]*\bquestions?\b[^\n]*$", re.I)


def question_text(line):
    """DL171: the line without quoted text and code spans, so a `?` inside them is not a question."""
    return QUOTED_RE.sub(' ', CODE_SPAN_RE.sub(' ', line))


def trailing_questions(text):
    """The question lines of a numbered or bulleted list that closes the reply; [] when none (D8 Q-2).
    Block quotes, code, quoted text and a closing "no questions for you" line do not count."""
    lines = [l for l in prose(text).rstrip().splitlines() if not l.lstrip().startswith('>')]
    while lines and (not lines[-1].strip() or NO_QUESTION_RE.match(lines[-1].strip())):
        lines.pop()
    items = []
    for line in reversed(lines):
        if not line.strip():
            if items:
                break
            continue
        m = LIST_ITEM_RE.match(line)
        if not m:
            if items and line.startswith((' ', '\t')):
                continue          # wrapped continuation of an item
            break
        items.append(m.group(1))
    items.reverse()
    asked = [i for i in items if '?' in question_text(i)]
    return asked if len(items) >= 2 and len(asked) * 2 >= len(items) else []


def check_questions_text(text):
    asked = trailing_questions(text)
    if not asked:
        return []
    return [('Q-2:' + asked[0][:40], 'Q-2 the reply ends with a list of %d questions for the owner. Ask them with '
             'AskUserQuestion calls (all open questions at once, context inside each question text), not as a list '
             'in the reply.' % len(asked))]


# --- ledger checks ---------------------------------------------------------------------------

_DONE_TRAIN = tuple(H.TERMINAL_TRAIN) + ('closed',)


def _ledger_py():
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), 'delivery_ledger.py')


def _prs(rows):
    return ', '.join(str(t.get('pr')) for t in rows)


MANUAL_PREFIX = 'DL-03:manual:'     # a warning said once per session (DS303), never a block
WATCHER_MERGES = ('the watcher merges it (a session never merges): check that delivery_watch.py runs, '
                  'or record a hold with its reason: delivery_ledger.py hold')


def check_trains(ledger, cfg, at, grouped=False):
    """The train findings. `grouped` (DL382): one line per rule, with a count and the PR numbers."""
    out = []
    for t in H.trains_joined_unpushed(ledger, at, cfg['join_push_min']):
        out.append(('DL-02:' + str(t.get('id')), 'DL-02 %s is joined but not pushed and the previous train has been green '
                    'for more than %d min. Push it now (join.py --push), then open its ready PR.'
                    % (H.release_name(t), cfg['join_push_min'])))
    nopr, merge, clean, smoke = [], [], [], []
    for t in H.trains_green_unmerged(ledger, at):
        (merge if t.get('pr') else nopr).append(t)
    if merge and H.C.merge_mode(cfg) == 'manual':
        # DS303 (DL-03): in manual merge mode the owner merges. A green PR is said once, as a warning, never a block.
        out.append((MANUAL_PREFIX + ','.join(str(t.get('pr')) for t in merge),
                    'DL-03 green, waiting for the owner to merge (merge mode manual): PRs %s.' % _prs(merge)))
        merge = []
    for t in ledger['trains']:
        if not t.get('merged_at') or t.get('state') in _DONE_TRAIN:
            continue
        if H.on_hold(t, at):        # a recorded hold (delivery_ledger.py hold) suspends DL-14 and DL-18 until its `until`
            continue
        if not t.get('pr'):
            if t not in nopr:
                nopr.append(t)
            continue
        if not t.get('cleaned_at'):
            clean.append(t)
        if H.C.smoke_required(cfg) and not (t.get('smoke') or {}).get('state'):   # DL-18: not applicable when the repo opts out
            smoke.append(t)
    led_py = _ledger_py()
    if nopr:        # a train with no PR is never told to merge; it is told once how to close it
        ids = ', '.join(str(t.get('id')) for t in nopr)
        out.append(('DL-03:nopr:' + ','.join(str(t.get('id')) for t in nopr),
                    'DL-03 %d train%s no PR (%s): close each with `python %s close <id> --reason ...`.'
                    % (len(nopr), ' has' if len(nopr) == 1 else 's have', ids, led_py)))
    if grouped:
        if merge:
            out.append(('DL-03:' + ','.join(str(t.get('id')) for t in merge),
                        'DL-03 green and not merged (%d): PRs %s (%s).' % (len(merge), _prs(merge), WATCHER_MERGES)))
        if clean:
            out.append(('DL-14:' + ','.join(str(t.get('id')) for t in clean),
                        'DL-14 merged and not cleaned (%d): PRs %s (%s)' % (
                            len(clean), _prs(clean), record_hint(cfg, 'cleanup_command', 'cleaned', 'N',
                                                                 'Run cleanup.py --pr N'))))
        if smoke:
            out.append(('DL-18:' + ','.join(str(t.get('id')) for t in smoke),
                        'DL-18 not smoke-tested (%d): PRs %s (%s)' % (
                            len(smoke), _prs(smoke), record_hint(cfg, 'smoke_command', 'smoke', 'N',
                                                                 'Run the smoke step after its deploy'))))
        return out
    for t in merge:
        out.append(('DL-03:' + str(t.get('id')), 'DL-03 %s (PR %s) is green and not merged. %s.'
                    % (H.release_name(t), t.get('pr', 'N'), WATCHER_MERGES[0].upper() + WATCHER_MERGES[1:])))
    for t in clean:
        pr = t.get('pr', 'N')
        out.append(('DL-14:' + str(t.get('id')), 'DL-14 %s is merged and not cleaned. %s'
                    % (H.release_name(t), record_hint(cfg, 'cleanup_command', 'cleaned', pr,
                                                      'Run cleanup.py --pr %s' % pr))))
    for t in smoke:
        pr = t.get('pr', 'N')
        out.append(('DL-18:' + str(t.get('id')), 'DL-18 %s is merged and production was not smoke-tested. %s'
                    % (H.release_name(t), record_hint(cfg, 'smoke_command', 'smoke', pr,
                                                      'Run the smoke step after its deploy'))))
    return out


def record_hint(cfg, cfg_key, subcommand, pr, fallback):
    """The sentence that names the command doing the work (the project's configured one, else `fallback`) and the
    plugin command that records its result in the ledger, which the hook reads (the project's scripts may not)."""
    configured = cfg.get(cfg_key)
    if isinstance(configured, str) and configured.strip():
        todo = 'Run `%s`' % configured.replace('{pr}', str(pr))
    else:
        todo = fallback
    ledger_py = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'delivery_ledger.py')
    return '%s, then record it with `python %s %s --pr %s` (it checks the facts and writes the ledger).' % (
        todo, ledger_py, subcommand, pr)


# --- loop limit (stop_repeat_limit) --------------------------------------------------------------

DEPENDS_TRAIN = ('state', 'pr', 'pushed_at', 'green_at', 'merged_at', 'live_at', 'cleaned_at', 'smoke', 'hold',
                 'release_no')
DEPENDS_AGENT = ('state', 'last_checked', 'eta', 'started')


def depends_on(ledger, key):
    """The ledger fields a finding depends on, as a JSON-able value: a train's or an agent's fields for a key that
    names one (DL-02/03/14/18/76, DL-30/32), nothing for the rest."""
    ident = key.split(':', 1)[1] if ':' in key else None
    if ident and ident.startswith('nopr:'):
        ident = ident[5:]
    if ident and ',' in ident:          # DL382: a grouped finding depends on each of its trains
        return [depends_on(ledger, 'x:' + i) for i in ident.split(',')]
    if ident:
        for rows, fields in ((ledger['trains'], DEPENDS_TRAIN), (ledger['agents'], DEPENDS_AGENT)):
            for r in rows:
                if str(r.get('id')) == ident:
                    return {f: r.get(f) for f in fields}
    return None


def repeat_limit(found, ledger, root, sid, limit):
    """(still_blocking, newly_limited). A finding whose key and dependent ledger fields were the same on `limit`
    earlier turn ends stops blocking (the loop limit); one notice per session is returned for the findings that just
    hit the limit. A changed field or a new finding counts from 1 again. limit 0 = never."""
    if limit <= 0 or not found:
        return found, []
    state = H.read_state(root)
    skey = 'repeat:' + sid
    old = state.get(skey) if isinstance(state.get(skey), dict) else {}
    new, blocking, noticed = {}, [], []
    for key, msg in found:
        fp = H.fingerprint([key, json.dumps(depends_on(ledger, key), sort_keys=True, default=str)])
        prev = old.get(key) if isinstance(old.get(key), dict) else {}
        n = prev.get('n', 0) + 1 if prev.get('fp') == fp and isinstance(prev.get('n'), int) else 1
        entry = {'fp': fp, 'n': n, 'noticed': bool(prev.get('noticed')) if prev.get('fp') == fp else False}
        if n > limit:
            if not entry['noticed']:
                entry['noticed'] = True
                noticed.append((key, msg))
        else:
            blocking.append((key, msg))
        new[key] = entry
    state.pop(skey, None)
    state[skey] = new
    H.write_state(root, state)
    return blocking, noticed


def limit_notice(noticed, limit):
    rules = sorted({k.split(':')[0] for k, _ in noticed})
    names = sorted({(re.match(r'DL-\d+ (RELEASE-\d+(?:(?:, | and )RELEASE-\d+)*|the train)\b', m) or [None, k])[1] for k, m in noticed})
    return ('luismc-delivery: letting the turn end after %d blocks with no change. %s for %s still open after %d tries; '
            'the turn is no longer blocked for it. Record it with the command named below, or ask the owner. %s'
            % (limit, '/'.join(rules), ', '.join(names), limit, ' '.join(m for _, m in noticed)))


def _past_eta(a, eta, due, at):
    """Start plus the setup+work+checks estimate is behind us."""
    if due is None:
        start = H.parse_ts(a.get('started'))
        try:
            mins = float(eta.get('total_min') or 0)
        except (TypeError, ValueError):
            mins = 0
        if start is None or not mins:
            return False
        return H.minutes_since(a.get('started'), at) >= mins
    return due <= at


def check_agents(ledger, cfg, at):
    out = []
    for a in ledger['agents']:
        if a.get('state') in H.TERMINAL_AGENT:
            continue
        name = a.get('task') or ','.join(a.get('tasks') or []) or a.get('id')
        eta = a.get('eta') if isinstance(a.get('eta'), dict) else {}
        if not (isinstance(eta.get('breakdown'), dict) and eta['breakdown']):
            out.append(('DL-30:' + str(a.get('id')), 'DL-30 agent %s was launched without an ETA breakdown. Record it '
                        'with: delivery_ledger.py agent-eta %s --setup N --work N --checks N --basis "<files touched>" '
                        '(minutes from the files touched, with the basis).' % (name, a.get('id') or name)))
        if a.get('state') not in ('running', 'stalled', 'pushed'):    # DL54 F8: the watcher sets stalled / pushed
            continue
        # DL303: the newest sign of life counts: the check, or the branch commit / run event it recorded
        since = max((x for x in (a.get('last_checked'), a.get('liveness_at')) if H.parse_ts(x)),
                    key=H.parse_ts, default=None) or a.get('started')
        age = H.minutes_since(since, at)
        due = H.parse_ts(eta.get('due'))
        overdue = due is not None and due <= at and (H.parse_ts(a.get('last_checked')) or due) <= due
        cloud_late = a.get('where') == 'cloud' and (due is not None or eta.get('total_min')) and \
            _past_eta(a, eta, due, at)
        stalled = a.get('stalled') is True or a.get('state') == 'stalled'       # DS33: the watcher flags it when it checks
        alive_at = H.parse_ts(a.get('alive_checked_at'))
        if stalled and alive_at is not None and (H.parse_ts(a.get('last_checked')) or alive_at) <= alive_at:
            stalled = False      # DL564: the latest check found it alive; a stall flag older than that never blocks
        if cloud_late:
            trig = a.get('trigger_id') or (a.get('id') if str(a.get('id', '')).startswith('trig_') else None)
            out.append(('DL-32:' + str(a.get('id')), 'DL-32 cloud agent %s is past its ETA and its branch gave no done '
                        'signal. %sThen record it with: delivery_ledger.py agent-done %s --by session '
                        '--result ready|not-ready|failed.'
                        % (name, 'Call RemoteTrigger list_runs for trigger %s. ' % trig if trig
                           else 'Call RemoteTrigger list_runs for its trigger. ', a.get('id') or name)))
        elif overdue or stalled or (age is not None and age > cfg['check_min']):
            out.append(('DL-32:' + str(a.get('id')), 'DL-32 agent %s %s. Check its log, branch and run status now '
                        '(a log older than the step\'s typical time means investigate), then the check is recorded.'
                        % (name, 'is past its due time without a check' if overdue
                           else 'is stalled (%s)' % (a.get('check_note') or 'no recent activity') if stalled
                           else 'was not checked for %d min' % age)))
    return out


# --- DL-76: one CI per release -----------------------------------------------------------------

def _forge_call(root, gh, fn, *args):
    """A neutral forge operation, None on any failure (the check then stays silent). `gh` is the test seam:
    a function (argv, root) -> parsed JSON or None that answers the forge argv the operation builds."""
    if gh is None:
        ctx = forge.scoped(cwd=root, timeout=25)
    else:
        def runner(argv):
            out = gh(list(argv), root)
            return (1, '') if out is None else (0, json.dumps(out))
        ctx = forge.scoped(runner=runner)
    try:
        with ctx:
            return fn(*args)
    except (forge.ForgeError, OSError, subprocess.SubprocessError, ValueError):
        return None


DL76_CACHE_REL = os.path.join('.delivery', 'state', 'dl76-checked.json')
DL76_MAX_TRAINS = 3         # trains that need `gh` calls per turn end, newest first; the rest wait for the next turn


def _dl76_load(root):
    c = H.read_json(os.path.join(root, DL76_CACHE_REL))
    if not isinstance(c, dict):
        return {'merge': {}, 'verdicts': {}}
    return {k: c[k] if isinstance(c.get(k), dict) else {} for k in ('merge', 'verdicts')}


def _dl76_save(root, cache):
    """Own small file, not the ledger. Atomic; any failure is ignored (the cache is only a speed-up)."""
    import tempfile
    path = os.path.join(root, DL76_CACHE_REL)
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), suffix='.tmp')
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump(cache, f)
        os.replace(tmp, path)
    except OSError:
        pass


def check_one_ci_per_release(root, ledger, cfg, gh=None):
    """DL-76. From each merged, not yet cleaned train's merge commit, list the default-branch workflow runs and flag
    every job named in `pr_proven_jobs` that ran there on a tree the release PR already proved. `gh` is the seam.
    The verdict for a merge commit never changes, so it is cached per merge SHA in .delivery/state/dl76-checked.json
    (a cached finding still reports; only the `gh` calls are skipped). At most DL76_MAX_TRAINS trains cost `gh` calls
    per turn end, newest first. A `gh` failure is never cached."""
    names = [n.lower() for n in H.C.pr_proven_jobs(cfg)]
    if not names:
        return []
    cache = _dl76_load(root)
    before = json.dumps(cache, sort_keys=True)
    out = []
    trains = [t for t in ledger['trains']
              if t.get('merged_at') and t.get('pr') and t.get('state') not in H.TERMINAL_TRAIN]
    trains.sort(key=lambda t: str(t.get('merged_at')), reverse=True)
    budget = DL76_MAX_TRAINS
    for t in trains:
        merge = cache['merge'].get(str(t['pr']))
        verdict = cache['verdicts'].get(merge) if merge else None
        if verdict is None:
            if budget <= 0:
                continue
            budget -= 1
            verdict = _dl76_verdict(root, t, names, gh, cache)
        if verdict and verdict != 'ok':
            out.append(('DL-76:' + str(t.get('id')), verdict))
    if json.dumps(cache, sort_keys=True) != before:
        _dl76_save(root, cache)
    return out


def _dl76_verdict(root, t, names, gh, cache):
    pr = _forge_call(root, gh, forge.pr_merge_info, t['pr'])
    merge = (pr or {}).get('merge_sha')
    if not merge or not pr.get('base_ref'):
        return None
    base = pr['base_ref']
    cache['merge'][str(t['pr'])] = merge
    trees = [(_forge_call(root, gh, forge.commit_tree, sha) if sha else None) for sha in (merge, pr.get('head_sha') or '')]
    if not trees[0] or trees[0] != trees[1]:
        # the base moved: the merge commit is a new tree and may be tested once. Cache only a real answer.
        if trees[0] and trees[1]:
            cache['verdicts'][merge] = 'ok'
        return None
    runs = _forge_call(root, gh, forge.checks_for, merge)
    if runs is None:
        return None
    # An 'ok' is cached only when runs exist and all have finished: a run still queued, or one not listed yet
    # right after the merge, may still repeat a proved job.
    repeated, complete = [], bool(runs) and all(r.get('status') == 'completed' for r in runs)
    for r in runs:
        if r.get('conclusion') == 'skipped':
            continue        # a skipped run ran no job
        view = _forge_call(root, gh, forge.run_get, r.get('id'))
        if view is None:
            complete = False
            continue
        for j in view.get('jobs') or []:
            n = str(j.get('name', ''))
            if j.get('conclusion') != 'skipped' and any(fnmatch.fnmatchcase(n.lower(), g) for g in names):
                repeated.append('%s / %s' % (r.get('workflow'), n))
    verdict = None
    if repeated:
        verdict = ('DL-76 %s merged and %s re-ran on %s on the same tree the PR proved: '
                   '%s. A release runs CI once: nothing after the merge re-runs what the release PR proved on the '
                   'same tree; only publish, deploy and production smoke run on the default branch. Remove those '
                   'jobs from the default-branch triggers (or gate them with a tree check).'
                   % (H.release_name(t), 'job' if len(repeated) == 1 else 'jobs', base,
                      ', '.join(sorted(set(repeated))[:6])))
    if verdict or complete:
        cache['verdicts'][merge] = verdict or 'ok'
    return verdict


def in_flight(ledger):
    items = ['agent %s' % (a.get('task') or a.get('id')) for a in ledger['agents'] if a.get('state') == 'running']
    items += ['%s CI' % H.release_name(t) for t in ledger['trains'] if t.get('state') in ('pushed', 'ci')]
    items += ['install %s' % i.get('product') for i in ledger['installs'] if i.get('state') == 'installing']
    return items


def check_watcher(ledger, cfg, at):
    items = in_flight(ledger)
    if not items:
        return []
    for w in ledger['watchers']:
        age = H.minutes_since(w.get('heartbeat_at'), at)
        if age is not None and age < cfg['watcher_min']:
            return []
    return [('DL-33', 'DL-33 work is in flight (%s) and no watcher has a heartbeat in the last %d min. Start '
             'delivery_watch.py in the background (run_in_background) before ending the turn.'
             % (', '.join(items[:4]), cfg['watcher_min']))]


# DL-63 is retired (merged into ARTIFACTSPEC R8.19, DS303): the docs plugin's end-of-turn hook owns the
# past-due Expected check, so this hook no longer reads the record's Expected times.

FOLD_PREFIX = 'DL-133:'      # a warning said once per session, never a block


def check_fold(ledger):
    """DL-133 (D362): a release whose fold failed after the merge (`fold.state` pending) is said once per session."""
    out = []
    for t in ledger['trains']:
        f = t.get('fold') if isinstance(t.get('fold'), dict) else {}
        if f.get('state') == 'pending':
            how = ('the watcher stopped retrying after 24 h' if f.get('exhausted')
                   else 'the watcher retries it')       # DL531
            out.append((FOLD_PREFIX + str(t.get('id')), 'DL-133 the release fold of %s is pending (%s; %s): run the '
                        'fold commands on the default branch and push the fold commit.' % (
                            H.release_name(t), f.get('detail') or 'no detail', how)))
    return out


DRIFT_PREFIX = 'DL-138:'      # said once per session for one set of rows, never a block


def check_drift(root):
    """DL-138: rows of the project record that disagree with the ledger and git (a merged train, a tag, a merged
    branch, a record write the lock refused), with the one command that fixes them. Local files and local git only."""
    import delivery_progress as P
    lines = P.drift(root)
    if not lines:
        return []
    return [(DRIFT_PREFIX + hashlib.sha1('|'.join(lines).encode('utf-8')).hexdigest()[:8], 'DL-138 the record drifts from the ledger and git: '
             + '; '.join(lines[:6]))]


WARN_ONLY = ('DL-124', 'DL-138')
# DL-31, DL-64 and DL-124 are wording or bookkeeping notes: they never block and never cost a model turn. They go
# to the hook state and hook_prompt_notes.py says them as one line at the owner's next prompt (DL475).
NOTE_RULES = {'DL-31': 'an ETA needs a clock time and its dependency, no "tomorrow"',
              'DL-64': 'say RELEASE-n, not a train or branch label',
              'DL-124': 'Running with no agent',
              'WAKE': 'no wake is running for this session (DL-142: the plugin starts one at the next turn end; it never blocks)'}
NOTES_SLOT = 'notes'


def note_line(found):
    """One short line from the findings of the note rules, or ''."""
    seen, parts = set(), []
    for k, _ in found:
        rule, _, ident = k.partition(':')
        if rule not in NOTE_RULES:
            continue
        item = rule + ' ' + NOTE_RULES[rule]
        if rule == 'DL-124':
            item = 'DL-124 %s Running with no agent' % ident
        if item not in seen:
            seen.add(item)
            parts.append(item)
    return '; '.join(parts)


def save_notes(root, line):
    """Keep the note line in the hook state (replaced at every Stop, so a fixed finding disappears)."""
    state = H.read_state(root)
    if not line and NOTES_SLOT not in state:
        return
    state.pop(NOTES_SLOT, None)
    if line:
        state[NOTES_SLOT] = line
    H.write_state(root, state)


def check_running_idle(root, ledger, cfg):
    """DL-124 (DS267, warn only): a task is Running, no agent row is open for it and no CI run is active for it.
    DS276 (DL-130): a merged entry not yet cleaned and smoked counts as active. DS303: the key is DL-124 (it was
    DL-123, so `checks_off: ["DL-124"]` did nothing)."""
    reg = H.read_json(os.path.join(root, H.record_dir(root), 'registry.json'))
    if reg is None:
        reg = H.read_json(os.path.join(root, 'docs', 'artifacts', 'registry.json'))
    tasks = reg.get('tasks') if isinstance(reg, dict) else None
    if not isinstance(tasks, list):
        return []
    busy = set()
    for a in ledger['agents']:
        if a.get('state') not in H.TERMINAL_AGENT:
            busy.update(str(x) for x in [a.get('task')] + list(a.get('tasks') or []) if x)
    for t in ledger['trains']:
        # DS276: a merged entry is work until it is cleaned and smoked
        merged_open = (t.get('merged_at') and t.get('state') not in _DONE_TRAIN
                       and not (t.get('cleaned_at') and (t.get('smoke') or {}).get('state')))
        if t.get('state') in ('pushed', 'ci') or merged_open:
            busy.update(str(c.get('task')) for c in t.get('cargo') or [] if isinstance(c, dict) and c.get('task'))
            busy.update(str(x) for x in t.get('tasks') or [])
            m = re.match(r'[A-Z]{2,5}\d+', str(t.get('branch') or ''))
            if m:
                busy.add(m.group(0))
    out = []
    for t in tasks:
        if isinstance(t, dict) and t.get('status') == 'Running' and t.get('id') and str(t['id']) not in busy:
            out.append(('DL-124:' + str(t['id']), 'DL-124 %s is Running but no agent is working on it: set it Built, Waiting or '
                        'Needs you. A cloud routine counts once its row names this task: start the routine name '
                        'with the task ID, or put a ```delivery block with the task at the top of its prompt.' % t['id']))
    return out


def first_warning(root, sid, key):
    """True the first time this session sees `key` (DS303: the manual-mode DL-03 line is said once)."""
    state = H.read_state(root)
    slot = 'warned:' + sid
    seen = state.get(slot) if isinstance(state.get(slot), list) else []
    if key in seen:
        return False
    state[slot] = (seen + [key])[-20:]
    H.write_state(root, state)
    return True


USER_LINES = 3    # DS280: findings of one rule shown in full in a message to the person


def user_text(found):
    """The findings as one line for the person (a systemMessage), never for the model.

    More than USER_LINES findings of one rule fold to the first one, a count and the
    ids; the model's block reason keeps every finding in full.
    """
    groups, order = {}, []
    for k, m in found:
        rule, _, ident = k.partition(':')
        if rule not in groups:
            groups[rule] = []
            order.append(rule)
        groups[rule].append((ident, m))
    parts = []
    for rule in order:
        items = groups[rule]
        if len(items) <= USER_LINES:
            parts.extend(m for _, m in items)
            continue
        ids = ', '.join(i for i, _ in items[1:] if i)
        parts.append('%s (+%d more%s)' % (items[0][1], len(items) - 1, ': ' + ids if ids else ''))
    return '; '.join(parts)


# --- main ------------------------------------------------------------------------------------

def findings(root, data, cfg):
    at = H.now()
    try:                              # DL382: close stale trains first; a failure changes nothing
        import delivery_ledger as _L
        _L.autoclose(root)
    except Exception:  # noqa: BLE001
        pass
    try:                              # DS267: a local agent whose end no hook sees is closed here
        _L.close_local_agents(root, at)
    except Exception:  # noqa: BLE001
        pass
    ledger = H.load_ledger(root)
    H.use_record(root)                # DS275 (DL-129): names every release of a pull request
    text = last_assistant_text(data)
    out = []
    out += check_trains(ledger, cfg, at, grouped=True)
    out += check_agents(ledger, cfg, at)
    out += check_watcher(ledger, cfg, at)
    out += check_running_idle(root, ledger, cfg)
    out += check_one_ci_per_release(root, ledger, cfg)
    out += check_fold(ledger)
    out += check_drift(root)
    if text:
        out += check_eta_text(text)
        out += check_label_text(text, cfg, ledger)
        out += check_questions_text(text)
    return [(k, m) for k, m in out if H.check_on(cfg, k.split(':')[0])]


WAKE_STALE_S = 90


def wake_missing(root, sid, cfg):
    """DL477, DL-142: one line when a writer is live but this session's wake heartbeat is older than 90 seconds and
    the pane module is not waking it. The line is a note for the owner at the next prompt, never a block."""
    import delivery_wake as W
    if not W.writer_live(root, int((cfg.get('wake') or {}).get('every_s') or W.DEFAULT_EVERY_S)):
        return None
    if W.pane_alive(root, sid):         # DL-142: the pane module wakes this session with no model call
        return None
    hb = W.state_dir(root) / ('wake-heartbeat-%s' % W.safe_id(sid))
    try:
        age = time.time() - hb.stat().st_mtime
    except OSError:
        age = None
    if age is not None and age <= WAKE_STALE_S:
        return None
    return ('Start the wake: run `python3 "%s" --wake --session %s` with run_in_background.'
            % (os.path.join(os.path.dirname(os.path.abspath(__file__)), 'delivery_wake.py'), W.safe_id(sid)))


def main():
    if H.hooks_off():
        return 0
    data = H.read_input()
    root = H.find_root(data)
    if not root:
        return 0
    cfg = H.load_config(root)
    found = findings(root, data, cfg)
    sid = str(data.get('session_id') or 'default')
    if os.environ.get('DELIVERY_NO_WAKE_CHECK') != '1' and H.C.enforcement(cfg)['mode'] != 'warn':
        try:
            line = wake_missing(root, sid, cfg)
        except Exception:   # noqa: BLE001 - fail open
            line = None
        if line:
            found = found + [('WAKE:heartbeat', line)]
    save_notes(root, note_line(found))
    found = [(k, m) for k, m in found if k.split(':')[0] not in NOTE_RULES]    # DL475: said at the next prompt
    warns = [m for k, m in found if k.split(':')[0] in WARN_ONLY]       # DS267: said, never blocking
    once = (MANUAL_PREFIX, FOLD_PREFIX, DRIFT_PREFIX)
    warns += [m for k, m in found if k.startswith(once) and first_warning(root, sid, k)]
    found = [(k, m) for k, m in found if k.split(':')[0] not in WARN_ONLY and not k.startswith(once)]
    if warns and not found:
        print(json.dumps({'systemMessage': 'luismc-delivery: ' + '; '.join(warns)}))
        return 0
    if warns:
        found[0] = (found[0][0], found[0][1] + ' (Warning only: ' + '; '.join(warns) + ')')
    enf = H.C.enforcement(cfg)
    if enf['mode'] == 'warn':
        if found:
            for _, m in found:
                H.log_block(root, cfg, 'stop:warn', m, force=True, sid=data.get('session_id'))   # R5.70
            print(json.dumps({'systemMessage': 'luismc-delivery (warn mode, nothing blocked): '
                              + user_text(found)}))
        return 0
    limit = H.repeat_limit(cfg, enf['block_ceiling'])
    found, noticed = repeat_limit(found, H.load_ledger(root), root, sid, limit)
    notice = {'systemMessage': limit_notice(noticed, limit)} if noticed else {}
    verdict, blocks = H.block_decision(root, sid, [k for k, _ in found], enf['block_ceiling'])
    if verdict == 'clear':
        if notice:
            print(json.dumps(notice))
        return 0
    if verdict == 'release':
        print(json.dumps({'systemMessage': 'luismc-delivery: letting the turn end after %d blocks with no change. '
                          'Still open: %s' % (enf['block_ceiling'], '; '.join(m for _, m in found))}))
        return 0
    for _, m in found:
        H.log_block(root, cfg, 'stop', m, sid=data.get('session_id'), size=len(m))       # DL-143: always logged
    reason = H.full_paths('Delivery checks failed. Fix these in this turn:\n' + '\n'.join('- ' + m for _, m in found))
    print(json.dumps(dict(notice, decision='block', reason=reason)))
    return 0


if __name__ == '__main__':
    try:
        code = main()
    except Exception as exc:   # fail open: a broken hook must not trap the session
        H.warn('stop hook skipped (%s: %s)' % (type(exc).__name__, exc))
        code = 0
    sys.exit(0 if code is None else code)
