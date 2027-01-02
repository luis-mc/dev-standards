#!/usr/bin/env python3
"""Tests for the luismc-docs hooks (ARTIFACTSPEC 1.8.0 section 8, R13.2).

Feeds sample hook input to each hook in throwaway git repos (with a bare remote)
and asserts the queue, the exit code and the output, including R8.2, R8.4, R8.5,
R8.6, the CLAUDE_ARTIFACTS_HOOKS=off switch of section 12 and INV-4 (the hooks
never modify docs/artifacts/). project_artifacts.py and gh are replaced by
small Python stubs through CLAUDE_ARTIFACTS_SCRIPT and CLAUDE_ARTIFACTS_GH.

Run: python -I claude/plugins/docs/tests/test_project_artifacts_hooks.py
Standard library only. Prints "N passed, 0 failed" and exits 0 when all pass.
"""
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.dirname(HERE)


def rule_file_text():
    """The plugin's rule file without its <!-- check/advice --> tags: what a session is shown."""
    with open(os.path.join(PLUGIN, 'rules', 'project-artifacts.md'), encoding='utf-8') as f:
        return re.sub(r'[ \t]*<!-- (?:check:[^>]*|advice) -->', '', f.read())


SCRIPTS = os.path.join(PLUGIN, 'scripts')
AFTER = os.path.join(SCRIPTS, 'hook_post_tool_use.py')
STOP = os.path.join(SCRIPTS, 'hook_stop_artifacts.py')
START = os.path.join(SCRIPTS, 'hook_session_start_artifacts.py')

TESTS = []
INV4 = {'runs': 0, 'violations': []}
TMP_ROOT = tempfile.mkdtemp(prefix='hooks-test-')

# AR50: every hook run is watched by a sitecustomize that patches subprocess.Popen. It logs each git/gh
# call and records a violation for any git write subcommand or gh command that writes; the call fails.
SPY_DIR = os.path.join(TMP_ROOT, 'spy')
SPY_CODE = '''import json, os, subprocess
_LOG = os.environ.get("SPY_LOG")
_GIT_READ = {"rev-parse", "symbolic-ref", "status", "diff", "log", "show", "ls-files", "worktree-list",
             "config-get", "cat-file", "ls-tree", "for-each-ref", "merge-base", "rev-list"}
_GH_READ = {("pr", "list"), ("pr", "view"), ("pr", "status"), ("run", "list"), ("run", "view")}
_orig = subprocess.Popen.__init__


def _sub(args):
    i = 1
    while i < len(args) and args[i].startswith("-"):
        i += 2 if args[i] in ("-C", "-c") else 1
    return args[i] if i < len(args) else ""


def _verdict(args):
    name = os.path.basename(str(args[0])).lower()
    if name in ("git", "git.exe"):
        sub = _sub(args)
        if sub == "worktree":
            sub = "worktree-" + (args[args.index("worktree") + 1] if args.index("worktree") + 1 < len(args) else "")
        if sub == "config":
            sub = "config-get" if "--get" in args else "config-write"
        return "git " + sub, sub in _GIT_READ
    if name in ("gh", "gh.exe"):
        return "gh " + " ".join(args[1:3]), tuple(args[1:3]) in _GH_READ
    return None, True


def _init(self, args, *a, **k):
    if isinstance(args, (list, tuple)) and args:
        label, ok = _verdict([str(x) for x in args])
        if label and _LOG:
            with open(_LOG, "a") as f:
                f.write(json.dumps({"call": label, "write": not ok}) + chr(10))
        if label and not ok:
            raise OSError("spy: write refused: " + label)
    _orig(self, args, *a, **k)


subprocess.Popen.__init__ = _init
'''
os.makedirs(SPY_DIR, exist_ok=True)
with open(os.path.join(SPY_DIR, 'sitecustomize.py'), 'w') as _f:
    _f.write(SPY_CODE)
SPY_LOG = os.path.join(TMP_ROOT, 'spy.log')
GIT_WRITES = []


def test(fn):
    TESTS.append(fn)
    return fn


def _rm_error(func, path, _exc):
    os.chmod(path, stat.S_IWRITE)
    func(path)


def cleanup():
    shutil.rmtree(TMP_ROOT, onerror=_rm_error)


# DS307: unittest discover over this folder imports this script. Nothing runs then,
# so drop the spy folder made above instead of leaving it in the temp directory.
if __name__ != '__main__':
    cleanup()


# --- fixtures -------------------------------------------------------------------------

def sh(args, cwd):
    p = subprocess.run(['git', '-c', 'user.name=t', '-c', 'user.email=t@t', '-c', 'commit.gpgsign=false']
                       + args, cwd=cwd, capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError('git %s failed: %s' % (' '.join(args), p.stderr))
    return p.stdout


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)


def read_json(path, default=None):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


MANIFEST = {'spec': 'ARTIFACTSPEC 1.0.0', 'project': 'Demo', 'default_branch': 'main',
            'merged_status': 'Live', 'feature_artifacts': [], 'project_prefixes': ['AR']}
TASKS = [('AR5', 'Running'), ('AR6', 'Waiting'), ('AR7', 'To do'), ('AR8', 'Needs you'),
         ('AR9', 'Running'), ('AR10', 'Running'), ('AR11', 'Live'), ('AR13', 'Running')]
REGISTRY = {'spec': 'ARTIFACTSPEC 1.0.0', 'tasks': [{'id': i, 'owner': 'project', 'status': s, 'item': 'x'}
                                                    for i, s in TASKS]}
_counter = [0]


def make_repo(manifest=True, branch='AR5-x', merged_status='Live', manifest_on_origin_only=False,
              statuses=None):
    """A working clone with a bare remote. Returns the work directory. `statuses` replaces the
    registry's task statuses (a list of status strings) in the committed record."""
    _counter[0] += 1
    base = os.path.join(TMP_ROOT, 'r%d' % _counter[0])
    remote, work = os.path.join(base, 'remote.git'), os.path.join(base, 'work')
    os.makedirs(remote)
    os.makedirs(work)
    sh(['init', '-q', '--bare', '-b', 'main'], remote)
    sh(['init', '-q', '-b', 'main'], work)
    sh(['remote', 'add', 'origin', remote], work)
    write(os.path.join(work, 'README.md'), 'demo\n')
    if manifest:
        write(os.path.join(work, '.claude', 'artifacts.json'), '{}\n')   # the record stays in docs/artifacts (D182 moved the default)
    sh(['add', '-A'], work)
    sh(['commit', '-q', '-m', 'readme'], work)
    if manifest:
        m = dict(MANIFEST, merged_status=merged_status)
        write(os.path.join(work, 'docs', 'artifacts', 'manifest.json'), json.dumps(m))
        registry = REGISTRY if statuses is None else dict(REGISTRY, tasks=[
            {'id': 'AR%d' % (20 + n), 'owner': 'project', 'status': s, 'item': 'x'}
            for n, s in enumerate(statuses)])
        write(os.path.join(work, 'docs', 'artifacts', 'registry.json'), json.dumps(registry))
        write(os.path.join(work, 'docs', 'artifacts', 'feature-demo.html'), '<title>Feature: Demo</title>\n')
        sh(['add', '-A'], work)
        sh(['commit', '-q', '-m', 'record'], work)
    sh(['push', '-q', 'origin', 'main'], work)
    if manifest_on_origin_only:
        sh(['checkout', '-q', '-b', branch, 'HEAD~1'], work)
    elif branch != 'main':
        sh(['checkout', '-q', '-b', branch], work)
    return work


def record_hash(work):
    h = hashlib.sha256()
    top = os.path.join(work, 'docs', 'artifacts')
    for d, _dirs, files in sorted(os.walk(top)):
        for name in sorted(files):
            p = os.path.join(d, name)
            h.update(os.path.relpath(p, top).encode())
            with open(p, 'rb') as f:
                h.update(f.read())
    return h.hexdigest()


def run_hook(script, stdin, work, env=None, timeout=60):
    """Run one hook; checks INV-4 around it. stdin is a dict (sent as JSON) or a raw string."""
    full = {k: v for k, v in os.environ.items()
            if not k.startswith('CLAUDE_ARTIFACTS_') and k != 'LUISMC_ARTIFACTS_WORKTREE'}
    full.update(env or {})
    full['PYTHONPATH'] = SPY_DIR + os.pathsep + full.get('PYTHONPATH', '')
    full['SPY_LOG'] = SPY_LOG
    raw = stdin if isinstance(stdin, str) else json.dumps(stdin)
    before = record_hash(work)
    t0 = time.time()
    p = subprocess.run([sys.executable, script], cwd=work, input=raw.encode('utf-8'),
                       capture_output=True, env=full, timeout=timeout)
    elapsed = time.time() - t0
    INV4['runs'] += 1
    if os.path.exists(SPY_LOG):
        with open(SPY_LOG) as f:
            for line in f:
                rec = json.loads(line)
                if rec['write']:
                    GIT_WRITES.append('%s ran %s' % (os.path.basename(script), rec['call']))
        os.remove(SPY_LOG)
    if record_hash(work) != before:
        INV4['violations'].append('%s changed docs/artifacts' % os.path.basename(script))
    return p.returncode, p.stdout.decode('utf-8', 'replace'), p.stderr.decode('utf-8', 'replace'), elapsed


def bash_input(work, command, error=None, interrupted=False, event=None):
    """Hook input for a Bash call: PostToolUse when it succeeded, PostToolUseFailure with `error`."""
    d = {'session_id': 's1', 'cwd': work, 'tool_name': 'Bash', 'tool_input': {'command': command}}
    if error is not None:
        d.update(hook_event_name='PostToolUseFailure', error=error, is_interrupt=interrupted)
    else:
        d.update(hook_event_name='PostToolUse',
                 tool_response={'stdout': 'ok', 'stderr': '', 'interrupted': interrupted, 'isImage': False})
    return d


def queue_of(work):
    data = read_json(os.path.join(work, '.claude', 'artifacts-queue.json'), {})
    return data.get('events', []) if isinstance(data, dict) else []


def after(work, command, error=None, env=None, **kw):
    return run_hook(AFTER, bash_input(work, command, error, **kw), work, env)


def statuses(work):
    return [(e['id'], e['suggested_status']) for e in queue_of(work)]


# --- after-command hook: the section 8.1 table ----------------------------------------

FAIL1 = 'Exit code 1\nsomething failed'
TABLE = [
    # (command, error or None, expected status)
    ('gh pr create --title "t" --body "b"', None, 'Running'),
    ('gh pr ready', None, 'Waiting'),
    ('gh pr merge 12 --squash', None, 'Live'),
    ('python scripts/delivery/ci_watch.py HEAD', FAIL1, 'Failed'),
    ('python scripts/delivery/ci_watch.py HEAD', None, 'Waiting'),
    ('gh run watch 99 --exit-status', FAIL1, 'Failed'),
    ('gh run watch 99', None, 'Waiting'),
    ('vercel deploy --prod', None, 'Live'),
    ('fly deploy', None, 'Live'),
    ('wrangler deploy', None, 'Live'),
    ('firebase deploy --only hosting', None, 'Live'),
]


RUN_STUB = '''import json, sys
print(json.dumps({"headBranch": "AR5-x", "headSha": open(__file__ + ".sha").read().strip()}))
'''


def run_stub_env(work):
    """A gh stub whose `run view` answers with the head of `work` (DL275)."""
    d = os.path.join(os.path.dirname(work), 'runstub')
    os.makedirs(d, exist_ok=True)
    write(os.path.join(d, 'gh.py'), RUN_STUB)
    write(os.path.join(d, 'gh.py.sha'), sh(['rev-parse', 'HEAD'], work))
    return {'CLAUDE_ARTIFACTS_GH': os.path.join(d, 'gh.py')}


def _row(command, error, status):
    def t():
        work = make_repo()
        env = run_stub_env(work) if 'run watch' in command else None
        rc, _out, err, _ = after(work, command, error, env=env)
        assert rc == 0, (rc, err)
        assert statuses(work) == [('AR5', status)], queue_of(work)
        ev = queue_of(work)[0]
        assert set(ev) >= {'id', 'suggested_status', 'event', 'command', 'time'}, ev
        # the same command on main or without a manifest queues nothing
        main_repo = make_repo(branch='main')
        assert after(main_repo, command, error)[0] == 0
        assert queue_of(main_repo) == [], 'queued on main'
        bare = make_repo(manifest=False)
        assert after(bare, command, error)[0] == 0
        assert queue_of(bare) == [], 'queued without a manifest'
    t.__name__ = 'after_command_row: %s [%s] -> %s' % (command, 'fail' if error else 'ok', status)
    return t


for _c, _e, _s in TABLE:
    test(_row(_c, _e, _s))


@test
def after_merged_status_built_from_manifest():
    work = make_repo(merged_status='Built')
    after(work, 'gh pr merge 3')
    assert statuses(work) == [('AR5', 'Built')], queue_of(work)
    old = make_repo(merged_status='Done')          # the retired name reads as Built (R6.9)
    after(old, 'gh pr merge 3')
    assert statuses(old) == [('AR5', 'Built')], queue_of(old)


@test
def after_failed_commands_queue_nothing_unless_watch_or_ci():
    work = make_repo()
    for cmd in ('gh pr create', 'gh pr ready', 'gh pr merge 3', 'vercel deploy --prod', 'fly deploy',
                'wrangler deploy', 'firebase deploy'):
        assert after(work, cmd, FAIL1)[0] == 0
    assert queue_of(work) == [], queue_of(work)


@test
def after_interrupted_queues_nothing():
    work = make_repo()
    after(work, 'gh run watch 1', 'Exit code 130\n', interrupted=True)
    after(work, 'gh pr create', interrupted=True)
    assert queue_of(work) == [], queue_of(work)


@test
def after_non_matching_and_quoted_text_queue_nothing():
    work = make_repo()
    for cmd in ('git status', 'echo hello', 'git commit -m "docs: how gh pr create works"',
                'gh pr view 3', 'gh pr merge 3 --auto', 'vercel deploy', 'npm test'):
        assert after(work, cmd)[0] == 0
    assert queue_of(work) == [], queue_of(work)


@test
def after_matches_inside_chains_wrappers_and_windows_paths():
    for cmd, status in (('cd sub && gh pr create --title "t"', 'Running'),
                        ('rtk gh pr ready', 'Waiting'),
                        ('CI=1 gh pr merge 3', 'Live'),
                        ('python3 .\\scripts\\delivery\\ci_watch.py HEAD', 'Waiting'),
                        ('git push && gh pr create --fill', 'Running')):
        work = make_repo()
        after(work, cmd)
        assert statuses(work) == [('AR5', status)], (cmd, queue_of(work))


@test
def after_same_event_is_queued_once():
    work = make_repo()
    after(work, 'gh pr ready')
    after(work, 'gh pr ready')
    assert len(queue_of(work)) == 1, queue_of(work)


@test
def after_task_id_follows_the_branch():
    work = make_repo(branch='DS12-agent-rules')
    after(work, 'gh pr ready')
    assert statuses(work) == [('DS12', 'Waiting')], queue_of(work)
    other = make_repo(branch='feature-without-an-id')
    after(other, 'gh pr ready')
    assert queue_of(other) == [], queue_of(other)


@test
def after_manifest_found_on_origin_default_branch():
    work = make_repo(manifest_on_origin_only=True)
    assert not os.path.exists(os.path.join(work, 'docs', 'artifacts', 'manifest.json'))
    after(work, 'gh pr ready')
    assert statuses(work) == [('AR5', 'Waiting')], queue_of(work)


@test
def after_errors_never_fail_garbage_stdin():
    work = make_repo()
    for raw in ('not json {', '', '[]', '"text"', '{"tool_input": null}', '{"tool_input": {"command": 5}}',
                '{"tool_name": "Bash"}', json.dumps({'cwd': os.path.join(work, 'nope'),
                                                     'tool_input': {'command': 'gh pr create'}})):
        rc, _out, _err, _ = run_hook(AFTER, raw, work)
        assert rc == 0, (raw, rc)


@test
def after_internal_error_exits_zero_with_one_line_on_stderr():
    work = make_repo()
    os.makedirs(os.path.join(work, '.claude', 'artifacts-queue.json'))   # a folder where the queue file should be
    rc, out, err, _ = after(work, 'gh pr create')
    assert rc == 0 and out == '', (rc, out)
    lines = [ln for ln in err.splitlines() if ln.strip()]
    assert len(lines) == 1 and 'luismc-docs' in lines[0], err


@test
def after_finishes_in_under_two_seconds():
    work = make_repo()
    best = min(after(work, 'gh pr ready')[3] for _ in range(3))
    assert best < 2.0, best


@test
def after_hooks_off_queues_nothing():
    work = make_repo()
    rc, out, _e, _ = after(work, 'gh pr create', env={'CLAUDE_ARTIFACTS_HOOKS': 'off'})
    assert rc == 0 and out == '' and queue_of(work) == []
    after(work, 'gh pr create', env={'CLAUDE_ARTIFACTS_HOOKS': 'on'})
    assert queue_of(work) != []


# --- after-command hook: background work (R8.8) ----------------------------------------

def tool_input_for(work, tool, session='s1', failed=False, **tool_input):
    d = {'session_id': session, 'cwd': work, 'tool_name': tool, 'tool_input': tool_input,
         'hook_event_name': 'PostToolUseFailure' if failed else 'PostToolUse'}
    if failed:
        d['error'] = 'Exit code 1\nboom'
    else:
        d['tool_response'] = {'stdout': 'ok', 'stderr': '', 'interrupted': False}
    return d


def marker(work, session='s1'):
    entry = stop_state(work).get(session)
    return entry.get('background') if isinstance(entry, dict) else None


def background(work, tool, **kw):
    session = kw.pop('session', 's1')
    return run_hook(AFTER, tool_input_for(work, tool, session, **kw), work)


@test
def after_background_agent_and_bash_mark_the_session():
    for tool, args in (('Agent', {'prompt': 'do it', 'subagent_type': 'general-purpose', 'run_in_background': True}),
                       ('Task', {'prompt': 'do it', 'run_in_background': True}),
                       ('Agent', {'run_in_background': True}),
                       ('Bash', {'command': 'sleep 600', 'run_in_background': True})):
        work = make_repo(branch='main')       # no task ID in the branch is needed
        rc, out, err, _ = background(work, tool, **args)
        assert rc == 0 and '"decision"' not in out, (tool, rc, out, err)     # the first call also delivers the rule (R8.12)
        m = marker(work)
        assert m and m['session_id'] == 's1' and m['started'], (tool, stop_state(work))
        assert queue_of(work) == [], 'the marker is not a queued status change'
    # another session has its own marker
    background(work, 'Agent', session='s2', run_in_background=True)
    assert marker(work, 's2') and marker(work, 's1')


@test
def after_foreground_calls_do_not_mark_the_session():
    """R8.8: only run_in_background true arms the check; a foreground Agent or Task finishes within the turn."""
    work = make_repo()
    for ti in ({'command': 'ls'}, {'command': 'ls', 'run_in_background': False},
               {'command': 'ls', 'run_in_background': 'true'}):
        assert after_raw(work, ti)[0] == 0
    assert stop_state(work) == {}, stop_state(work)
    for tool in ('Agent', 'Task'):
        for args in ({'prompt': 'do it'}, {}, {'prompt': 'x', 'run_in_background': False},
                     {'prompt': 'x', 'run_in_background': 'true'}, {'prompt': 'x', 'run_in_background': None},
                     {'prompt': 'x', 'run_in_background': 1}):
            rc, out, err, _ = background(work, tool, **args)
            assert rc == 0 and out == '' and stop_state(work) == {}, (tool, args, stop_state(work), err)
    other = tool_input_for(work, 'Read', file_path='x')       # tools the hook is not registered for
    assert run_hook(AFTER, other, work)[0] == 0 and stop_state(work) == {}
    # a launch that failed started nothing
    rc = background(work, 'Bash', failed=True, command='sleep 9', run_in_background=True)[0]
    assert rc == 0 and stop_state(work) == {}, stop_state(work)
    rc = background(work, 'Agent', failed=True, prompt='x', run_in_background=True)[0]
    assert rc == 0 and stop_state(work) == {}, stop_state(work)


def after_raw(work, tool_input):
    return run_hook(AFTER, tool_input_for(work, 'Bash', **tool_input), work)


@test
def after_watch_only_commands_do_not_mark_the_session():
    """R8.8: a background watcher is a monitor, not work."""
    work = make_repo()
    for cmd in ('python3 .claude/plugins/delivery/scripts/delivery_watch.py --root . --interval 120',
                'python ci_watch.py abc1234 --workflow x.yml', 'py -3 C:\\\\tools\\\\ci_watch.py abc',
                'cd /c/repo && python3 claude/plugins/delivery/scripts/delivery_watch.py --root . --interval 120',
                'cd "C:/my repo" && python ci_watch.py abc --workflow x.yml'):
        rc = background(work, 'Bash', command=cmd, run_in_background=True)[0]
        assert rc == 0 and marker(work) is None, (cmd, stop_state(work))


@test
def after_chained_watch_commands_and_agents_still_mark_the_session():
    for tool, args in (('Bash', {'command': 'python3 delivery_watch.py && pytest'}),
                       ('Bash', {'command': 'python3 delivery_watch.py; sleep 9'}),
                       ('Bash', {'command': 'pytest delivery_watch.py'}),
                       ('Bash', {'command': 'cd x && python3 delivery_watch.py && pytest'}),
                       ('Bash', {'command': 'cd x && pytest'}),
                       ('Agent', {'prompt': 'python3 delivery_watch.py'})):
        work = make_repo()
        assert background(work, tool, run_in_background=True, **args)[0] == 0
        assert marker(work), (tool, args)


@test
def after_background_marker_needs_a_manifest():
    work = make_repo(manifest=False)
    assert background(work, 'Agent', prompt='x', run_in_background=True)[0] == 0
    assert stop_state(work) == {} and not os.path.exists(os.path.join(work, '.claude')), 'wrote without a manifest'


@test
def after_background_bash_still_queues_its_status_event():
    work = make_repo()
    background(work, 'Bash', command='gh pr create --title t', run_in_background=True)
    assert statuses(work) == [('AR5', 'Running')] and marker(work), (queue_of(work), stop_state(work))


@test
def after_background_marker_survives_a_broken_state_file_and_hooks_off():
    work = make_repo()
    write(os.path.join(work, '.claude', 'artifacts-stop-state.json'), '{not json')
    assert background(work, 'Agent', prompt='x', run_in_background=True)[0] == 0 and marker(work)
    off = make_repo()
    run_hook(AFTER, tool_input_for(off, 'Agent', prompt='x', run_in_background=True), off,
             {'CLAUDE_ARTIFACTS_HOOKS': 'off'})
    assert stop_state(off) == {}


# --- end-of-turn hook -----------------------------------------------------------------

STUB_SCRIPT = '''import json, os, sys
here = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(here, "calls.log"), "a") as f:
    f.write(" ".join(sys.argv[1:]) + "\\n")
mode = open(os.path.join(here, "mode")).read().strip() if os.path.exists(os.path.join(here, "mode")) else ""
if sys.argv[1:2] == ["migrate"]:
    if mode == "migrate-note":
        print("luismc-docs: the record now lives in docs/artifacts/ and is never committed or pushed by the plugin; copied it from OLD")
    sys.exit(0)
if mode == "broken":
    sys.stderr.write("boom")
    sys.exit(2)
data = json.load(open(os.path.join(here, "pending.json")))
if data["artifacts"] or data["queue"]:
    print(json.dumps(data))
    sys.exit(1)
print(json.dumps(data))
sys.exit(0)
'''


def stub_dir(work):
    d = os.path.join(os.path.dirname(work), 'stubs')
    os.makedirs(d, exist_ok=True)
    write(os.path.join(d, 'project_artifacts.py'), STUB_SCRIPT)
    return d


def set_pending(work, artifacts=(), queue=(), mode='', retired=(), deferred=()):
    d = stub_dir(work)
    data = {'artifacts': list(artifacts), 'queue': list(queue), 'retired': list(retired)}
    if deferred:
        data['deferred'] = list(deferred)
    write(os.path.join(d, 'pending.json'), json.dumps(data))
    write(os.path.join(d, 'mode'), mode)
    return {'CLAUDE_ARTIFACTS_SCRIPT': os.path.join(d, 'project_artifacts.py')}


def art(key, reason='html changed since the last publish'):
    """A `pending` entry for Full Progress (the only artifact pending lists, R9.5); `key` only tells two
    different pending sets apart."""
    return {'key': key, 'kind': 'full-progress', 'title': 'Full Progress: ' + key.title(),
            'file': 'full-progress-%s.html' % key, 'path': '/publish/copy/full-progress-%s.html' % key,
            'url': 'https://claude.ai/artifact/' + key, 'reason': reason}


def feature_entry(key='site'):
    """What an older script would still list: a feature artifact (R8.11 ignores it)."""
    return {'key': key, 'kind': 'feature', 'title': 'Feature: ' + key.title(), 'file': 'feature-%s.html' % key,
            'path': '/record/feature-%s.html' % key, 'url': '', 'reason': 'never published'}


def stop(work, env, session='s1', extra=None):
    d = {'session_id': session, 'cwd': work, 'hook_event_name': 'Stop', 'stop_hook_active': False}
    d.update(extra or {})
    return run_hook(STOP, d, work, env)


def stop_state(work):
    """The per-session stop entries; the delivered-rule entries (`rule:<session>`, R8.12) are rule_state."""
    state = read_json(os.path.join(work, '.claude', 'artifacts-stop-state.json'), {})
    return {k: v for k, v in state.items() if not k.startswith('rule:')}


def rule_state(work):
    state = read_json(os.path.join(work, '.claude', 'artifacts-stop-state.json'), {})
    return {k: v for k, v in state.items() if k.startswith('rule:')}


def parse_stop(out):
    return json.loads(out) if out.strip() else {}


@test
def stop_blocks_when_an_artifact_is_pending():
    work = make_repo()
    env = set_pending(work, artifacts=[art('demo')])
    rc, out, err, _ = stop(work, env)
    res = parse_stop(out)
    assert rc == 0 and res.get('decision') == 'block', (rc, out, err)
    r = res['reason']
    assert 'Full Progress: Demo' in r and 'mark-published demo' in r and 'full-progress-demo.html' in r, r
    assert 'https://claude.ai/artifact/demo' in r, r
    assert '/publish/copy/full-progress-demo.html' in r and 'once' in r and 'end of the turn' in r, r   # R3.1, R5.31
    assert 'never published' in r, r
    calls = open(os.path.join(os.path.dirname(work), 'stubs', 'calls.log')).read().split('\n')
    assert 'pending --json' in calls, calls


@test
def stop_counts_only_full_progress():
    """R8.11: a feature artifact in `pending` neither blocks the stop nor counts towards the give-up."""
    work = make_repo()
    env = set_pending(work, artifacts=[feature_entry('site'), feature_entry('other')])
    rc, out, err, _ = stop(work, env)
    assert rc == 0 and out.strip() == '' and stop_state(work) == {}, (rc, out, err, stop_state(work))
    # an entry with no kind and a key that is not full-progress is a feature too
    legacy = {'key': 'site', 'title': 'Feature: Site', 'file': 'feature-site.html', 'url': '', 'reason': 'x'}
    env = set_pending(work, artifacts=[legacy])
    assert stop(work, env)[1].strip() == ''
    # beside Full Progress it is left out of the reason, the fingerprint and the count
    env = set_pending(work, artifacts=[feature_entry('site'), art('demo')])
    res = parse_stop(stop(work, env)[1])
    assert res['decision'] == 'block' and 'Full Progress: Demo' in res['reason'], res
    assert 'Feature: Site' not in res['reason'] and 'feature-site.html' not in res['reason'], res['reason']
    first = stop_state(work)['s1']['last']
    set_pending(work, artifacts=[art('demo')])
    stop(work, env)
    assert stop_state(work)['s1']['last'] == first and stop_state(work)['s1']['blocks'] == 2, stop_state(work)
    # a feature artifact appearing later does not restart the count
    set_pending(work, artifacts=[feature_entry('late'), art('demo')])
    stop(work, env)
    assert stop_state(work)['s1']['blocks'] == 3
    res = parse_stop(stop(work, env)[1])
    assert 'decision' not in res and 'Full Progress: Demo' in res['systemMessage'], res
    assert 'Feature' not in res['systemMessage'], res


@test
def stop_blocks_on_events_reported_by_pending():
    work = make_repo()
    env = set_pending(work, queue=[{'id': 'AR5', 'suggested_status': 'Waiting', 'event': 'gh pr ready'}])
    res = parse_stop(stop(work, env)[1])
    assert res.get('decision') == 'block', res
    assert 'AR5' in res['reason'] and 'set-task-status AR5 "Waiting"' in res['reason'], res['reason']


@test
def stop_blocks_on_the_queue_file_even_when_pending_is_empty():
    work = make_repo()
    env = set_pending(work)
    after(work, 'gh pr ready')
    res = parse_stop(stop(work, env)[1])
    assert res.get('decision') == 'block' and 'AR5' in res['reason'], res


@test
def stop_passes_with_nothing_pending():
    work = make_repo()
    env = set_pending(work)
    rc, out, _e, _ = stop(work, env)
    assert rc == 0 and out.strip() == '', (rc, out)


@test
def stop_does_nothing_without_a_manifest():
    work = make_repo(manifest=False)
    env = set_pending(work, artifacts=[art('demo')])
    rc, out, _e, _ = stop(work, env)
    assert rc == 0 and out.strip() == '', (rc, out)
    assert not os.path.exists(os.path.join(os.path.dirname(work), 'stubs', 'calls.log'))


@test
def stop_hooks_off_does_nothing():
    work = make_repo()
    env = set_pending(work, artifacts=[art('demo')])
    env['CLAUDE_ARTIFACTS_HOOKS'] = 'off'
    rc, out, _e, _ = stop(work, env)
    assert rc == 0 and out.strip() == '', (rc, out)
    assert stop_state(work) == {}


@test
def stop_lets_go_after_three_unchanged_blocks_with_a_system_message():
    work = make_repo()
    env = set_pending(work, artifacts=[art('demo')])
    for n in (1, 2, 3):
        res = parse_stop(stop(work, env)[1])
        assert res.get('decision') == 'block', (n, res)
        assert stop_state(work)['s1']['blocks'] == n, stop_state(work)
    rc, out, _e, _ = stop(work, env)
    res = parse_stop(out)
    assert rc == 0 and 'decision' not in res, res
    assert 'Full Progress: Demo' in res['systemMessage'] and 'full-progress-demo.html' in res['systemMessage'], res
    assert 'decision' not in parse_stop(stop(work, env)[1])   # stays open while unchanged


@test
def stop_block_count_resets_when_what_is_pending_changes():
    work = make_repo()
    env = set_pending(work, artifacts=[art('demo')])
    stop(work, env)
    stop(work, env)
    assert stop_state(work)['s1']['blocks'] == 2
    set_pending(work, artifacts=[art('other')])
    assert parse_stop(stop(work, env)[1]).get('decision') == 'block'
    assert stop_state(work)['s1']['blocks'] == 1, stop_state(work)
    stop(work, env)
    assert parse_stop(stop(work, env)[1]).get('decision') == 'block'      # third block of the new set
    assert 'decision' not in parse_stop(stop(work, env)[1])               # fourth lets go


@test
def stop_block_count_resets_when_nothing_is_pending():
    work = make_repo()
    env = set_pending(work, artifacts=[art('demo')])
    stop(work, env)
    stop(work, env)
    set_pending(work)
    assert stop(work, env)[1].strip() == ''
    assert 's1' not in stop_state(work), stop_state(work)
    set_pending(work, artifacts=[art('demo')])
    stop(work, env)
    assert stop_state(work)['s1']['blocks'] == 1


@test
def stop_counts_each_session_separately():
    work = make_repo()
    env = set_pending(work, artifacts=[art('demo')])
    for _ in range(3):
        stop(work, env, session='a')
    assert 'decision' not in parse_stop(stop(work, env, session='a')[1])
    assert parse_stop(stop(work, env, session='b')[1]).get('decision') == 'block'


@test
def stop_fails_open_when_pending_cannot_be_read():
    work = make_repo()
    env = set_pending(work, artifacts=[art('demo')], mode='broken')
    rc, out, err, _ = stop(work, env)
    assert rc == 0 and out.strip() == '' and 'pending failed (exit 2)' in err, (rc, out, err)
    env2 = {'CLAUDE_ARTIFACTS_SCRIPT': os.path.join(work, 'missing.py')}
    rc, out, err, _ = stop(work, env2)
    assert rc == 0 and 'decision' not in parse_stop(out), (rc, out)       # at most the push message (R8.17)
    # ... but a queued event in the queue file still blocks
    after(work, 'gh pr ready')
    res = parse_stop(stop(work, env)[1])
    assert res.get('decision') == 'block' and 'set-task-status AR5' in res['reason'], res


@test
def hooks_json_registers_no_before_command_hook():
    """AR50: the PreToolUse hook only pushed, so it is no longer registered."""
    cfg = read_json(os.path.join(PLUGIN, 'hooks', 'hooks.json'))
    assert 'PreToolUse' not in cfg['hooks'], list(cfg['hooks'])
    assert 'push the record' not in cfg['description'], cfg['description']
    assert not os.path.exists(os.path.join(SCRIPTS, 'hook_before_command.py')), 'U4: the retired script is gone'


@test
def start_runs_migrate_and_passes_its_note_to_the_context():
    """AR50: the session-start hook calls `migrate`; a note goes into the context and the system message."""
    work = make_repo()
    os.makedirs(os.path.join(work, '.claude', 'worktrees', 'artifacts-record'))     # DL619: migrate runs only when the old worktree may exist
    env = set_pending(work, mode='migrate-note')
    rc, out, err, _ = start(work, dict(env, **gh_env(work)))
    res = json.loads(out)
    assert rc == 0 and 'copied it from OLD' in res['hookSpecificOutput']['additionalContext'], (rc, out, err)
    assert 'copied it from OLD' in res['systemMessage'], res
    calls = open(os.path.join(os.path.dirname(work), 'stubs', 'calls.log')).read().split('\n')
    assert 'migrate' in calls, calls
    # a silent migrate leaves no note anywhere
    work = make_repo()
    env = set_pending(work)
    res = json.loads(start(work, dict(env, **gh_env(work)))[1])
    assert 'copied it from' not in json.dumps(res), res


@test
def start_runs_no_git_write():
    """AR50: no fetch, reset or worktree handling at session start (the spy refuses and records it)."""
    work = make_repo()
    env = set_pending(work)
    start(work, dict(env, **gh_env(work)))
    assert GIT_WRITES == [], GIT_WRITES


@test
def worktree_dir_is_the_working_tree():
    """AR50: the record worktree is retired; the hooks ignore any setting for it."""
    work = make_repo()
    sys.path.insert(0, SCRIPTS)
    try:
        import hook_post_tool_use
    finally:
        sys.path.remove(SCRIPTS)
    write(os.path.join(work, '.claude', 'artifacts-local.json'),
          json.dumps({'record_worktree': os.path.join(TMP_ROOT, 'x')}))
    assert hook_post_tool_use.worktree_dir(work) == work


@test
def stop_reads_the_registry_from_the_working_tree():
    work = make_repo(statuses=NO_ACTIVE)
    env = set_pending(work)
    bg_started(work)
    assert parse_stop(stop(work, env)[1]).get('decision') == 'block'
    write(os.path.join(work, 'docs', 'artifacts', 'registry.json'), json.dumps({
        'spec': 'ARTIFACTSPEC 1.0.0', 'tasks': [{'id': 'AR30', 'owner': 'project', 'status': 'Running', 'item': 'y'}]}))
    rc, out, _e, _ = stop(work, env)
    assert rc == 0 and out.strip() == '' and 's1' not in stop_state(work), (out, stop_state(work))


@test
def stop_garbage_stdin_exits_zero():
    work = make_repo()
    env = set_pending(work, artifacts=[art('demo')])
    for raw in ('garbage', '', '[]', '{"session_id": 5}'):
        assert run_hook(STOP, raw, work, env)[0] == 0, raw


# --- end-of-turn hook: background work (R8.10) -----------------------------------------

NO_ACTIVE = ['Live', 'Built', 'To do', 'On hold', 'Failed']
BG_REASON = 'started in the background'


def bg_started(work, session='s1'):
    assert background(work, 'Agent', prompt='x', session=session, run_in_background=True)[0] == 0


@test
def stop_blocks_background_work_without_an_active_task():
    work = make_repo(statuses=NO_ACTIVE)
    env = set_pending(work)
    assert stop(work, env)[1].strip() == ''          # nothing started: nothing asked
    bg_started(work)
    rc, out, err, _ = stop(work, env)
    res = parse_stop(out)
    assert rc == 0 and res.get('decision') == 'block', (rc, out, err)
    r = res['reason']
    assert BG_REASON in r and 'no task is Running' in r and 'task-add' in r and 'set-task-status' in r, r
    assert marker(work), 'the marker stays until the next stop'
    assert marker(work).get('told') is True
    assert stop_state(work)['s1']['blocks'] == 1


@test
def stop_background_blocks_for_background_bash_and_task_calls_too():
    """... and a foreground sub-agent, however many, asks for nothing."""
    quiet = make_repo(statuses=NO_ACTIVE)
    for tool in ('Agent', 'Task'):
        assert background(quiet, tool, prompt='x')[0] == 0
    assert stop(quiet, set_pending(quiet))[1].strip() == ''
    assert stop_state(quiet) == {}
    for tool, args in (('Task', {'prompt': 'x', 'run_in_background': True}),
                       ('Bash', {'command': 'x', 'run_in_background': True})):
        work = make_repo(statuses=NO_ACTIVE)
        env = set_pending(work)
        assert background(work, tool, **args)[0] == 0
        assert parse_stop(stop(work, env)[1]).get('decision') == 'block', tool


@test
def stop_allows_background_work_with_an_active_task_and_clears_the_marker():
    for status in ('Running', 'Waiting', 'Needs you'):
        work = make_repo(statuses=['Built', status])
        env = set_pending(work)
        bg_started(work)
        rc, out, err, _ = stop(work, env)
        assert rc == 0 and out.strip() == '', (status, rc, out, err)
        assert 's1' not in stop_state(work), (status, stop_state(work))
        # armed again by the next background launch
        bg_started(work)
        assert marker(work)


def _running_registry(path):
    write(os.path.join(path, 'docs', 'artifacts', 'registry.json'), json.dumps({
        'spec': 'ARTIFACTSPEC 1.0.0', 'tasks': [{'id': 'AR30', 'owner': 'project', 'status': 'Running', 'item': 'y'}]}))


@test
def stop_background_fires_once_per_marker():
    """R8.10: a told marker with no active task is dropped at the next stop; a new launch arms it again."""
    work = make_repo(statuses=NO_ACTIVE)
    env = set_pending(work)
    bg_started(work)
    assert parse_stop(stop(work, env)[1]).get('decision') == 'block'
    rc, out, err, _ = stop(work, env)
    assert rc == 0 and out.strip() == '', (rc, out, err)
    assert marker(work) is None
    assert stop(work, env)[1].strip() == ''
    bg_started(work)
    assert not marker(work).get('told')
    assert parse_stop(stop(work, env)[1]).get('decision') == 'block'


@test
def stop_background_block_limit_removes_the_marker():
    """R8.10: a turn let through after the block limit leaves no marker; the old three-block give-up
    for background work alone is now the once-per-marker rule, so it is driven with pending artifacts."""
    work = make_repo(statuses=NO_ACTIVE)
    env = set_pending(work, artifacts=[art('demo')])
    bg_started(work)
    for n in range(1, 8):
        res = parse_stop(stop(work, env)[1])
        if 'decision' not in res:
            break
    assert 'decision' not in res and 'systemMessage' in res, res
    assert marker(work) is None, stop_state(work)


@test
def stop_background_shares_the_give_up_rule_with_pending_artifacts():
    work = make_repo(statuses=NO_ACTIVE)
    env = set_pending(work, artifacts=[art('demo')])
    bg_started(work)
    res = parse_stop(stop(work, env)[1])
    assert res['decision'] == 'block' and 'Full Progress: Demo' in res['reason'] and BG_REASON in res['reason'], res
    # the background reason is given once (R8.10); the artifact keeps R8.4's three blocks
    for _ in range(8):
        res = parse_stop(stop(work, env)[1])
        if 'decision' not in res:
            break
        assert BG_REASON not in res['reason'], res
    assert 'decision' not in res and 'Full Progress: Demo' in res['systemMessage'], res
    assert marker(work) is None
    # the artifact gets published: nothing is pending and the marker is gone
    env = set_pending(work)
    assert stop(work, env)[1].strip() == ''


@test
def stop_background_is_per_session():
    work = make_repo(statuses=NO_ACTIVE)
    env = set_pending(work)
    bg_started(work, 'a')
    assert parse_stop(stop(work, env, session='a')[1]).get('decision') == 'block'
    assert stop(work, env, session='b')[1].strip() == ''


@test
def stop_background_is_a_no_op_without_a_manifest_or_when_off():
    work = make_repo(manifest=False)
    write(os.path.join(work, '.claude', 'artifacts-stop-state.json'),
          json.dumps({'s1': {'background': {'started': 'now', 'session_id': 's1'}}}))
    env = set_pending(work)
    rc, out, _e, _ = stop(work, env)
    assert rc == 0 and out.strip() == '', (rc, out)
    off = make_repo(statuses=NO_ACTIVE)
    bg_started(off)
    env = set_pending(off)
    env['CLAUDE_ARTIFACTS_HOOKS'] = 'off'
    assert stop(off, env)[1].strip() == ''


@test
def stop_background_fails_open_when_the_registry_cannot_be_read():
    work = make_repo(statuses=NO_ACTIVE)
    bg_started(work)
    # no registry in any source: the check cannot tell, so the turn may end
    sh(['rm', '-q', '-f', 'docs/artifacts/registry.json'], work)
    sh(['commit', '-q', '-m', 'drop registry'], work)
    sh(['push', '-q', 'origin', 'HEAD:main'], work)
    rc, out, err, _ = stop(work, set_pending(work))
    assert rc == 0 and out.strip() == '', (rc, out, err)


# --- session-start hook ---------------------------------------------------------------

GH_STUB = '''import json, os, sys
here = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(here, "gh.log"), "a") as f:
    f.write(" ".join(sys.argv[1:]) + "\\n")
if os.path.exists(os.path.join(here, "gh_fail")):
    sys.stderr.write("gh: not logged in")
    sys.exit(4)
sys.stdout.write(open(os.path.join(here, "prs.json")).read())
'''

PRS = [
    {'headRefName': 'AR5-first', 'state': 'MERGED', 'mergedAt': '2026-10-09T10:00:00Z'},
    {'headRefName': 'AR6-second', 'state': 'MERGED', 'mergedAt': '2026-10-09T10:00:00Z'},
    {'headRefName': 'AR7-third', 'state': 'MERGED', 'mergedAt': '2026-10-09T10:00:00Z'},
    {'headRefName': 'AR8-needs-you', 'state': 'MERGED', 'mergedAt': '2026-10-09T10:00:00Z'},
    {'headRefName': 'AR9-abandoned', 'state': 'CLOSED', 'mergedAt': None},
    {'headRefName': 'AR10-in-review', 'state': 'OPEN', 'mergedAt': None},
    {'headRefName': 'AR11-shipped', 'state': 'MERGED', 'mergedAt': '2026-10-09T10:00:00Z'},
    {'headRefName': 'AR12-no-task', 'state': 'MERGED', 'mergedAt': '2026-10-09T10:00:00Z'},
    {'headRefName': 'feature/plain', 'state': 'MERGED', 'mergedAt': '2026-10-09T10:00:00Z'},
    {'headRefName': 'AR13-retry', 'state': 'CLOSED', 'mergedAt': None},
    {'headRefName': 'AR13-retry-2', 'state': 'MERGED', 'mergedAt': '2026-10-09T11:00:00Z'},
]


def gh_env(work, prs=PRS, fail=False):
    d = os.path.join(os.path.dirname(work), 'ghstub')
    os.makedirs(d, exist_ok=True)
    write(os.path.join(d, 'gh.py'), GH_STUB)
    write(os.path.join(d, 'prs.json'), json.dumps(prs))
    flag = os.path.join(d, 'gh_fail')
    if fail:
        write(flag, '1')
    elif os.path.exists(flag):
        os.remove(flag)
    return {'CLAUDE_ARTIFACTS_GH': os.path.join(d, 'gh.py')}


def start(work, env, raw=None):
    return run_hook(START, raw if raw is not None else
                    {'session_id': 's1', 'cwd': work, 'hook_event_name': 'SessionStart', 'source': 'startup'},
                    work, env)


@test
def start_queues_merged_closed_and_ignores_the_rest():
    work = make_repo(branch='main')
    rc, out, err, _ = start(work, gh_env(work))
    assert rc == 0, err
    got = sorted(statuses(work))
    assert got == sorted([('AR5', 'Live'), ('AR6', 'Live'), ('AR7', 'Live'), ('AR9', 'On hold'),
                          ('AR13', 'Live')]), got
    # AR8 (Needs you), AR10 (open PR), AR11 (already Live), AR12 (no task), feature/plain: nothing
    res = json.loads(out)
    assert sorted(res) == ['hookSpecificOutput', 'systemMessage'], res
    for frag in ('AR5 -> Live', 'AR9 -> On hold'):
        assert frag in res['systemMessage'], res
    args = open(os.path.join(os.path.dirname(work), 'ghstub', 'gh.log')).read().split('\n')
    assert 'pr list --state all --json number,headRefName,state,mergedAt --limit 200' in args, args


@test
def start_uses_merged_status_built_from_manifest():
    work = make_repo(branch='main', merged_status='Built')
    start(work, gh_env(work))
    got = dict(statuses(work))
    assert got['AR5'] == 'Built' and got['AR9'] == 'On hold', got


@test
def start_does_not_queue_twice():
    work = make_repo(branch='main')
    env = gh_env(work)
    start(work, env)
    n = len(queue_of(work))
    start(work, env)
    assert len(queue_of(work)) == n > 0


@test
def start_skips_with_one_system_message_when_gh_fails():
    work = make_repo(branch='main')
    rc, out, err, _ = start(work, gh_env(work, fail=True))
    assert rc == 0 and queue_of(work) == [], (rc, queue_of(work))
    res = json.loads(out)
    assert sorted(res) == ['hookSpecificOutput', 'systemMessage'] and 'skipped' in res['systemMessage'], res
    assert out.strip().count('\n') == 0   # one message, one line
    assert 'exit 4' in res['systemMessage'], res


@test
def start_skips_when_gh_is_missing():
    work = make_repo(branch='main')
    rc, out, _e, _ = start(work, {'CLAUDE_ARTIFACTS_GH': os.path.join(work, 'no-such-gh-binary')})
    res = json.loads(out)
    assert rc == 0 and queue_of(work) == [] and 'skipped' in res['systemMessage'], (rc, out)


@test
def start_lists_events_already_queued():
    work = make_repo(branch='AR5-x')
    after(work, 'gh pr ready')
    rc, out, _e, _ = start(work, gh_env(work, prs=[]))
    res = json.loads(out)
    assert 'AR5 -> Waiting' in res['systemMessage'], res


@test
def start_prints_only_the_rule_with_nothing_to_report():
    work = make_repo(branch='main')
    rc, out, _e, _ = start(work, gh_env(work, prs=[]))
    assert rc == 0 and list(json.loads(out)) == ['hookSpecificOutput'], (rc, out)


@test
def start_does_nothing_without_a_manifest():
    work = make_repo(manifest=False, branch='main')
    rc, out, _e, _ = start(work, gh_env(work))
    assert rc == 0 and out.strip() == '' and queue_of(work) == [], (rc, out)
    assert not os.path.exists(os.path.join(os.path.dirname(work), 'ghstub', 'gh.log'))


@test
def start_hooks_off_does_nothing():
    work = make_repo(branch='main')
    env = gh_env(work)
    env['CLAUDE_ARTIFACTS_HOOKS'] = 'off'
    rc, out, _e, _ = start(work, env)
    assert rc == 0 and out.strip() == '' and queue_of(work) == []
    assert not os.path.exists(os.path.join(os.path.dirname(work), 'ghstub', 'gh.log'))


@test
def start_garbage_stdin_exits_zero():
    work = make_repo(branch='main')
    for raw in ('garbage', '', '[]'):
        assert start(work, gh_env(work, prs=[]), raw=raw)[0] == 0, raw


@test
def start_delivers_the_rule_as_additional_context():
    rule = rule_file_text().strip()
    work = make_repo(branch='main')
    rc, out, err, _ = start(work, gh_env(work, prs=[]))
    res = json.loads(out)
    assert rc == 0 and out.strip().count('\n') == 0, (rc, out, err)
    hso = res['hookSpecificOutput']
    assert hso['hookEventName'] == 'SessionStart' and rule in hso['additionalContext'], hso
    # with a system message too, still in one document
    res = json.loads(start(make_repo(branch='main'), gh_env(work))[1])
    assert 'AR5 -> Live' in res['systemMessage'] and rule in res['hookSpecificOutput']['additionalContext'], res
    # every session: a second start prints it again
    assert rule in json.loads(start(work, gh_env(work, prs=[]))[1])['hookSpecificOutput']['additionalContext']


@test
def start_delivers_the_rule_when_gh_is_missing():
    rule = rule_file_text().strip()
    work = make_repo(branch='main')
    for env in ({'CLAUDE_ARTIFACTS_GH': os.path.join(work, 'no-such-gh-binary')}, gh_env(work, fail=True)):
        rc, out, _e, _ = start(work, env)
        res = json.loads(out)
        assert rc == 0 and 'skipped' in res['systemMessage'], out
        assert rule in res['hookSpecificOutput']['additionalContext'], out


@test
def start_delivers_the_rule_even_when_the_catch_up_breaks():
    rule = rule_file_text().strip()
    work = make_repo(branch='main')
    write(os.path.join(work, '.claude', 'artifacts-queue.json'), '{"events": 5}')
    rc, out, _e, _ = start(work, gh_env(work, prs=[{'headRefName': 'AR5-x', 'state': 'MERGED'}]))
    assert rc == 0 and rule in json.loads(out)['hookSpecificOutput']['additionalContext'], out


@test
def start_delivers_the_rule_on_a_task_branch_with_the_manifest_only_on_origin():
    rule = rule_file_text().strip()
    work = make_repo(manifest_on_origin_only=True)
    rc, out, _e, _ = start(work, gh_env(work, prs=[]))
    assert rc == 0 and rule in json.loads(out)['hookSpecificOutput']['additionalContext'], out


@test
def start_delivers_no_rule_without_a_manifest():
    work = make_repo(manifest=False, branch='main')
    rc, out, _e, _ = start(work, gh_env(work, prs=[]))
    assert rc == 0 and out.strip() == '', (rc, out)


@test
def rule_file_carries_the_activity_rules():
    """R3.2, R3.5, R10.3: the activity lines are in the plugin's rule file; the definitions of R3.3 and R3.4 and
    the lines that only repeated another line are not (E19, E20: DS304)."""
    lines = [ln[2:] for ln in rule_file_text().splitlines() if ln.startswith('- ')]
    for old in ('Start branch names with the task ID.', 'Change status only with `set-task-status`.'):
        assert old in lines, old
    for gone in ('Record work as a task before starting it.', 'Never type a status row by hand.',
                 'Put every doc under `docs/`.'):
        assert gone not in lines, gone
    assert 'Publish what `pending` lists in the same turn.' not in lines        # R3.1: not after every change
    publish = [ln for ln in lines if ln.startswith('Publish Full Progress')]
    assert len(publish) == 1 and 'once, at the end of the turn, never mid-turn' in publish[0], publish
    assert 'feature artifacts are files in the repo' in publish[0] and 'never published' in publish[0], publish
    joined = '\n'.join(lines)
    for frag in ('Every activity is a task before it starts, whoever does it',
                 "the session's own", 'contracts', 'joins', 'test runs', 'releases', 'deploys', 'cleanup',
                 'Before ending a turn that leaves work running in the background, its task is Running'):
        assert frag in joined, frag
    assert all(len(ln) < 260 for ln in lines), 'one short imperative line per rule'
    assert 'A task is Running while' not in joined and 'Built means' not in joined, 'definitions live in ARTIFACTSPEC 1.4'


@test
def definitions_carry_running_and_built():
    """R3.3, R3.4 (E20): ARTIFACTSPEC section 1.4 defines Running and Built; the rule file does not repeat them."""
    with open(os.path.join(PLUGIN, 'references', 'artifactspec.md'), encoding='utf-8') as f:
        spec = f.read()
    defs = spec.split('### 1.4 Definitions', 1)[1].split('\n## ', 1)[0]
    running = [ln for ln in defs.splitlines() if ln.startswith('| Running (task) |')]
    built = [ln for ln in defs.splitlines() if ln.startswith('| Built (task) |')]
    assert running and 'Any work for the task runs now' in running[0] and 'Waiting or Needs you' in running[0], running
    assert built and 'finished but not released' in built[0] and 'its own task, Running or To do' in built[0], built


# --- upgrading a project: the rule, migration, old pages (R8.12 to R8.15) -------------------

RULE = rule_file_text().strip()
UPDATED = 'luismc-docs was updated; this rule replaces earlier instructions about publishing feature artifacts.'
OLD_URL_A = 'https://claude.ai/artifact/old-a'
OLD_URL_B = 'https://claude.ai/artifact/old-b'


def feature(key='demo', **extra):
    e = {'key': key, 'title': 'Feature: ' + key.title(), 'file': 'feature-%s.html' % key, 'prefix': 'DE', 'apps': []}
    e.update(extra)
    return e


def set_record(work, manifest=None, registry=None, files=None, message='record change'):
    """Change the committed record (as an older plugin, or the owner, would) and push it to main."""
    mp = os.path.join(work, 'docs', 'artifacts', 'manifest.json')
    m = read_json(mp)
    m.update(manifest or {})
    write(mp, json.dumps(m, indent=2))
    if registry is not None:
        write(os.path.join(work, 'docs', 'artifacts', 'registry.json'), json.dumps(registry))
    for name, text in (files or {}).items():
        write(os.path.join(work, 'docs', 'artifacts', name), text)
    sh(['add', '-A'], work)
    sh(['commit', '-q', '-m', message], work)
    sh(['push', '-q', 'origin', 'HEAD:main'], work)


DOC = '<!doctype html>\n<title>Feature: Demo</title>\n'


def context_of(out):
    return json.loads(out)['hookSpecificOutput']['additionalContext']


@test
def after_does_not_deliver_the_rule_again_in_a_new_worktree_of_the_same_repository():
    """DS271: a second worktree of one repository, same session, has no per-root mark but the repository marker."""
    work = make_repo()
    assert RULE in context_of(after(work, 'git status')[1])
    other = work + '-wt'
    git_out = subprocess.run(['git', '-C', work, 'worktree', 'add', '-q', '--detach', other], capture_output=True, text=True)
    assert git_out.returncode == 0, git_out.stderr
    assert after(other, 'git status')[1] == '', 'rule printed again in a new worktree'
    assert rule_state(other)['rule:s1']['rule']          # the new worktree is marked too
    d2 = bash_input(other, 'ls')
    d2['session_id'] = 's2'
    assert RULE in context_of(run_hook(AFTER, d2, other)[1])   # another session still gets it


@test
def after_delivers_the_rule_once_per_session_and_again_when_it_changes():
    work = make_repo()
    rc, out, err, _ = after(work, 'git status')
    hso = json.loads(out)['hookSpecificOutput']
    assert rc == 0 and hso['hookEventName'] == 'PostToolUse', (rc, out, err)
    assert RULE in hso['additionalContext'] and UPDATED in hso['additionalContext'], hso
    digest = rule_state(work)['rule:s1']['rule']
    assert digest and '"decision"' not in out
    # once per session: the same session, any later call
    assert after(work, 'git status')[1] == '' and after(work, 'gh pr ready')[1] == ''
    assert background(work, 'Agent', prompt='x')[1] == ''
    # another session gets it
    d2 = bash_input(work, 'ls')
    d2['session_id'] = 's2'
    assert RULE in context_of(run_hook(AFTER, d2, work)[1])
    # after the rule text changes (the stored hash is of an older text) it is delivered again, once
    state = read_json(os.path.join(work, '.claude', 'artifacts-stop-state.json'))
    state['rule:s1']['rule'] = 'an-older-rule-hash'
    write(os.path.join(work, '.claude', 'artifacts-stop-state.json'), json.dumps(state))
    assert RULE in context_of(after(work, 'git status')[1])
    assert rule_state(work)['rule:s1']['rule'] == digest and after(work, 'git status')[1] == ''
    # an agent call delivers it too, a failed Bash call as the failure event
    fresh = make_repo()
    assert RULE in context_of(background(fresh, 'Agent', prompt='x')[1])
    failing = make_repo()
    out = after(failing, 'false', FAIL1)[1]
    assert json.loads(out)['hookSpecificOutput']['hookEventName'] == 'PostToolUseFailure', out
    # it still queues what it queued, and never fails
    q = make_repo()
    rc, out, _e, _ = after(q, 'gh pr ready')
    assert rc == 0 and statuses(q) == [('AR5', 'Waiting')] and RULE in context_of(out)


@test
def after_delivers_nothing_without_a_manifest_or_when_off_and_stays_fast():
    bare = make_repo(manifest=False)
    rc, out, _e, _ = after(bare, 'git status')
    assert rc == 0 and out == '' and rule_state(bare) == {}, (rc, out)
    work = make_repo()
    rc, out, _e, _ = after(work, 'git status', env={'CLAUDE_ARTIFACTS_HOOKS': 'off'})
    assert rc == 0 and out == '' and rule_state(work) == {}
    assert min(after(work, 'git status')[3] for _ in range(3)) < 2.0


@test
def start_records_the_delivery_so_after_stays_quiet():
    work = make_repo(branch='main')
    rc, out, _e, _ = start(work, gh_env(work, prs=[]))
    assert rc == 0 and RULE in context_of(out) and UPDATED not in context_of(out)
    assert rule_state(work)['rule:s1']['rule']
    assert after(work, 'git status')[1] == ''                 # this session has the rule
    d2 = bash_input(work, 'git status')
    d2['session_id'] = 's2'
    assert RULE in context_of(run_hook(AFTER, d2, work)[1])  # another session does not


@test
def start_context_names_an_older_rule_copy():
    work = make_repo(branch='main')
    assert 'older copy' not in context_of(start(work, gh_env(work, prs=[]))[1])
    write(os.path.join(work, '.claude', 'rules', 'project-artifacts.md'), '- Publish what `pending` lists.\n')
    ctx = context_of(start(work, gh_env(work, prs=[]))[1])
    assert ('If `.claude/rules/project-artifacts.md` exists in this repo, it is an older copy; '
            'this rule replaces it') in ctx, ctx
    other = make_repo(branch='main')
    write(os.path.join(other, '.claude', 'rules', 'project-artifacts.md'), 'x\n')
    assert 'older copy' in context_of(after(other, 'ls')[1])


def retired_record(work, history=False):
    """A record with two retired pages: listed in the manifest, or only left in the history of manifest.json."""
    if history:
        set_record(work, {'feature_artifacts': [feature('demo', url=OLD_URL_A), feature('site', url=OLD_URL_B)]})
        set_record(work, {'feature_artifacts': [feature('demo'), feature('site')]}, files={
            'feature-demo.html': DOC, 'feature-site.html': DOC})
    else:
        set_record(work, {'feature_artifacts': [feature('demo'), feature('site')], 'retired': [
            {'key': 'demo', 'title': 'Feature: Demo', 'url': OLD_URL_A, 'retired': '2026-10-11T10:00:00+00:00'},
            {'key': 'site', 'title': 'Feature: Site', 'url': OLD_URL_B, 'retired': '2026-10-11T10:00:00+00:00'}]},
            files={'feature-demo.html': DOC, 'feature-site.html': DOC})


@test
def start_context_offers_deleting_retired_pages():
    for history in (False, True):
        work = make_repo(branch='main')
        retired_record(work, history)
        rc, out, err, _ = start(work, gh_env(work, prs=[]))
        ctx = context_of(out)
        assert rc == 0 and RULE in ctx, (rc, out, err)
        assert OLD_URL_A in ctx and OLD_URL_B in ctx and 'Feature: Demo' in ctx, ctx
        assert 'offer the owner to delete them' in ctx and 'start of the session' in ctx, ctx
        assert 'confirm' in ctx and 'Artifact tool' in ctx and 'action: delete' in ctx and 'mark-deleted' in ctx, ctx
        # the after-command hook says it too, to a session that did not get the start context
        assert OLD_URL_A in context_of(after(make_repo_like(work), 'ls')[1])
    # a page recorded as deleted is not listed, however the history shows it
    work = make_repo(branch='main')
    retired_record(work, history=True)
    set_record(work, {'deleted': [{'key': 'demo', 'url': OLD_URL_A, 'deleted': '2026-10-11T10:00:00+00:00'}]})
    ctx = context_of(start(work, gh_env(work, prs=[]))[1])
    assert OLD_URL_B in ctx and OLD_URL_A not in ctx, ctx
    # Full Progress's url is never offered
    fp = make_repo(branch='main')
    set_record(fp, {'full_progress_artifact': {'key': 'full-progress', 'url': 'https://claude.ai/artifact/fp'}})
    set_record(fp, {'full_progress_artifact': {'key': 'full-progress', 'url': 'https://claude.ai/artifact/fp2'}})
    ctx = context_of(start(fp, gh_env(fp, prs=[]))[1])
    assert 'claude.ai/artifact/fp' not in ctx and 'offer the owner' not in ctx, ctx


@test
def stop_tells_retired_pages_once_and_does_not_block():
    work = make_repo()
    retired = [{'key': 'demo', 'title': 'Feature: Demo', 'url': OLD_URL_A, 'retired': '2026-10-11T10:00:00+00:00'}]
    env = set_pending(work, retired=retired)
    rc, out, err, _ = stop(work, env)
    res = json.loads(out)
    assert rc == 0 and 'decision' not in res, (rc, out, err)
    assert OLD_URL_A in res['systemMessage'] and 'owner' in res['systemMessage'] and 'mark-deleted' in res['systemMessage']
    assert stop_state(work) == {}
    assert stop(work, env)[1].strip() == ''                                   # once per session
    assert OLD_URL_A in json.loads(stop(work, env, session='s2')[1])['systemMessage']
    # beside a pending Full Progress it is a message on the block, and does not count towards the give-up
    work = make_repo()
    env = set_pending(work, artifacts=[art('demo')], retired=retired)
    res = parse_stop(stop(work, env)[1])
    assert res['decision'] == 'block' and OLD_URL_A in res['systemMessage'] and OLD_URL_A not in res['reason'], res
    assert 'systemMessage' not in parse_stop(stop(work, env)[1])


@test
def end_of_turn_reminds_once_while_deferred():
    """R9.7: while the publish is deferred the hook does not block; it prints one line, once per session."""
    work = make_repo()
    wait = {'key': 'full-progress', 'kind': 'full-progress', 'title': 'Full Progress: Demo',
            'file': 'full-progress-demo.html', 'until': '2026-10-13T01:00+01:00',
            'reason': 'deferred until 01:00 (Lisbon)'}
    env = set_pending(work, deferred=[wait])
    rc, out, err, _ = stop(work, env)
    res = json.loads(out)
    assert rc == 0 and 'decision' not in res, (rc, out, err)
    assert res['systemMessage'].count('\n') == 0 and 'deferred' in res['systemMessage'] and '01:00 (Lisbon)' in res['systemMessage'], res
    assert stop_state(work) == {}
    assert stop(work, env)[1].strip() == ''                                   # once per session
    assert 'deferred' in json.loads(stop(work, env, session='s2')[1])['systemMessage']
    # a later deferral is told again; after the reset pending lists the artifact and the hook blocks as before
    later = dict(wait, until='2026-10-14T01:00+01:00', reason='deferred until 01:00 (Lisbon) tomorrow')
    assert 'tomorrow' in json.loads(stop(work, set_pending(work, deferred=[later]))[1])['systemMessage']
    env = set_pending(work, artifacts=[art('demo')])
    assert parse_stop(stop(work, env, session='s3')[1]).get('decision') == 'block'


@test
def stop_blocks_while_the_record_needs_migrating():
    # a feature entry that still holds a url
    work = make_repo()
    set_record(work, {'feature_artifacts': [feature('demo', url=OLD_URL_A)]}, files={'feature-demo.html': DOC})
    env = set_pending(work)
    rc, out, err, _ = stop(work, env)
    res = parse_stop(out)
    assert rc == 0 and res.get('decision') == 'block', (rc, out, err)
    assert 'older format' in res['reason'] and 'claude.ai url' in res['reason'], res
    assert 'project_artifacts.py' in res['reason'] and ' render' in res['reason'], res
    assert stop_state(work)['s1']['blocks'] == 1
    # the retired status Done
    done = make_repo()
    set_record(done, {'merged_status': 'Done'})
    assert 'Done' in parse_stop(stop(done, set_pending(done))[1])['reason']
    # a feature file in the old fragment form
    frag = make_repo()
    set_record(frag, {'feature_artifacts': [feature('demo')]}, files={'feature-demo.html': '<title>Feature: Demo</title>\n'})
    assert 'fragment' in parse_stop(stop(frag, set_pending(frag))[1])['reason']
    # migrated: a complete document, no url, no Done: nothing to ask
    ok = make_repo()
    set_record(ok, {'feature_artifacts': [feature('demo')]}, files={'feature-demo.html': DOC})
    assert stop(ok, set_pending(ok))[1].strip() == ''
    # the migration is the script's: the hook wrote nothing but the stop state (INV-4 checks the record)
    assert read_json(os.path.join(work, 'docs', 'artifacts', 'manifest.json'))['feature_artifacts'][0]['url'] == OLD_URL_A


@test
def stop_migration_gives_up_after_three_blocks():
    work = make_repo()
    set_record(work, {'feature_artifacts': [feature('demo', url=OLD_URL_A)]}, files={'feature-demo.html': DOC})
    env = set_pending(work)
    for n in (1, 2, 3):
        assert parse_stop(stop(work, env)[1]).get('decision') == 'block'
        assert stop_state(work)['s1']['blocks'] == n, stop_state(work)
    res = parse_stop(stop(work, env)[1])
    assert 'decision' not in res and 'letting the turn end after 3 blocks' in res['systemMessage'], res
    assert 'migrating' in res['systemMessage']


@test
def contexts_tell_the_session_to_migrate_an_older_record():
    work = make_repo(branch='main')
    set_record(work, {'feature_artifacts': [feature('demo', url=OLD_URL_A)]}, files={'feature-demo.html': DOC})
    for out in (start(work, gh_env(work, prs=[]))[1], after(make_repo_like(work), 'ls')[1]):
        ctx = context_of(out)
        assert 'older format' in ctx and 'render' in ctx and 'now to migrate the record' in ctx, ctx
    clean = make_repo(branch='main')
    assert 'migrate' not in context_of(start(clean, gh_env(clean, prs=[]))[1])


def make_repo_like(work):
    """The same work directory with a session that has not had the rule: after reads the record from `work`."""
    state = os.path.join(work, '.claude', 'artifacts-stop-state.json')
    if os.path.exists(state):
        os.remove(state)
    return work


@test
def rule_file_carries_the_retired_pages_rule():
    """R4.23, R10.3: old claude.ai pages are deleted only with the owner's confirmation."""
    lines = [ln[2:] for ln in RULE.splitlines() if ln.startswith('- ')]
    want = ("Old claude.ai pages of feature artifacts are deleted only with the owner's confirmation: when pending "
            "lists retired pages, ask the owner, delete each confirmed one with the Artifact tool, then run "
            "mark-deleted.")
    assert want in lines, lines


@test
def rule_file_carries_the_basis_rule():
    """R6.11, R10.3: an Expected time comes with its basis."""
    lines = [ln[2:] for ln in RULE.splitlines() if ln.startswith('- ')]
    assert "When you give an Expected time, give its basis too (what it waits on and how long)." in lines, lines


@test
def rule_file_carries_the_release_rule():
    """R5.41: a release's Expected is the end of its last phase; a risk is named, not padded in."""
    lines = [ln[2:] for ln in RULE.splitlines() if ln.startswith('- ')]
    assert any("release's Expected is the end of its last phase" in ln and '--risk' in ln and 'instead of padding' in ln
               for ln in lines), lines


@test
def rule_file_carries_the_rides_rule():
    """R5.47: every Running or Built task rides a release; --release gives the release its number."""
    lines = [ln[2:] for ln in RULE.splitlines() if ln.startswith('- ')]
    assert any('Running or Built' in ln and '--rides' in ln and '--release' in ln and 'RELEASE-n' in ln for ln in lines), lines


# --- registration and invariants ------------------------------------------------------

@test
def hooks_json_registers_the_three_hooks():
    cfg = read_json(os.path.join(PLUGIN, 'hooks', 'hooks.json'))
    assert cfg and isinstance(cfg.get('hooks'), dict), cfg
    # luismc-docs holds the artifacts hooks and its own docs hooks (Stop, SessionStart): the artifacts one is among them
    # DL619: Stop and SessionStart are one process each, hook_dispatch.py, which runs both handlers
    want = {'PostToolUse': 'hook_post_tool_use.py', 'PostToolUseFailure': 'hook_post_tool_use.py',
            'Stop': 'hook_dispatch.py', 'SessionStart': 'hook_dispatch.py'}
    sys.path.insert(0, SCRIPTS)
    import hook_dispatch
    assert 'hook_stop_artifacts' in hook_dispatch.EVENTS['stop'] and 'hook_session_start_artifacts' in hook_dispatch.EVENTS['session-start']
    for event, script in want.items():
        groups = cfg['hooks'].get(event)
        assert groups, event
        cmds = [h['command'] for g in groups for h in g['hooks'] if h.get('type') == 'command']
        assert any('${CLAUDE_PLUGIN_ROOT}/scripts/' + script in c for c in cmds), (event, cmds)
        assert all(c.startswith('if hash python3 ') and '; else exec python ' in c and '||' not in c for c in cmds), cmds
        assert os.path.isfile(os.path.join(SCRIPTS, script)), script
    # R8.8: Agent and Task start background work, so PostToolUse also covers them
    assert [g.get('matcher') for g in cfg['hooks']['PostToolUse']] == ['Bash|Agent|Task']
    assert [g.get('matcher') for g in cfg['hooks']['PostToolUseFailure']] == ['Bash']


@test
def hooks_never_write_record():
    """INV-4: docs/artifacts/ is byte-identical around every hook run above (and these)."""
    work = make_repo()
    env = set_pending(work, artifacts=[art('demo')])
    env.update(gh_env(work))
    after(work, 'gh pr ready')
    background(work, 'Agent', prompt='x', run_in_background=True)
    stop(work, env)
    start(work, env)
    assert INV4['runs'] > 40, INV4['runs']
    assert INV4['violations'] == [], INV4['violations']
    assert GIT_WRITES == [], GIT_WRITES      # AR50: no hook ran a git write or a gh write


# --- hourly fail-safe, release changes and overdue rows (R9.8, R9.9, R6.12) -------------------

PUBLISHED = '2026-10-14T10:00+01:00'


def published_repo(tasks=(), published_at=PUBLISHED, timezone='Europe/Lisbon'):
    """A repo whose Full Progress was published at `published_at`, with the given registry tasks."""
    work = make_repo()
    m = dict(MANIFEST, timezone=timezone, full_progress_artifact={
        'key': 'full-progress', 'file': 'full-progress.html', 'url': 'https://claude.ai/artifact/fp',
        'published_sha256': 'a' * 64, 'published_at': published_at})
    write(os.path.join(work, 'docs', 'artifacts', 'manifest.json'), json.dumps(m))
    base = {'owner': 'project', 'item': 'x'}
    write(os.path.join(work, 'docs', 'artifacts', 'registry.json'),
          json.dumps({'spec': 'ARTIFACTSPEC 1.0.0', 'tasks': [dict(base, **t) for t in tasks]}))
    return work


def at(work, when, stub=True):
    env = set_pending(work) if stub else {}
    env['CLAUDE_ARTIFACTS_NOW'] = when
    return env


@test
def stop_blocks_when_full_progress_is_over_an_hour_old():
    # R9.8 (D20): with no open work the daily fail-safe (DL460) asks for nothing
    idle = published_repo([{'id': 'AR30', 'status': 'Live', 'expected': '14 Oct'}])
    assert parse_stop(stop(idle, at(idle, '2026-10-14T11:10:00+01:00'))[1]) == {}
    work = published_repo([{'id': 'AR30', 'status': 'Running', 'expected': '16 Oct ~23:00'}])
    res = parse_stop(stop(work, at(work, '2026-10-14T10:30:00+01:00'))[1])
    assert res == {}, res                                       # 30 minutes: fine (the fail-safe is daily)
    res = parse_stop(stop(work, at(work, '2026-10-15T11:10:00+01:00'))[1])        # 25 hours 10 minutes
    assert res.get('decision') == 'block', res
    r = res['reason']
    assert '1510 minutes ago' in r and 'daily fail-safe' in r and 'pending --json --refresh' in r and 'mark-published full-progress' in r, r
    # exactly 24 hours is still fine
    res = parse_stop(stop(work, at(work, '2026-10-15T10:00:00+01:00'), session='s3')[1])
    assert res == {}, res


@test
def stop_blocks_when_a_release_task_changed_since_the_publish():
    release = {'id': 'AR31', 'status': 'Running', 'release': 2, 'expected': '14 Oct ~18:00', 'changed': '2026-10-14T10:20+01:00'}
    work = published_repo([release, {'id': 'AR32', 'status': 'Running', 'expected': '14 Oct ~18:00', 'changed': '2026-10-14T10:25+01:00'}])
    res = parse_stop(stop(work, at(work, '2026-10-14T10:30:00+01:00'))[1])
    assert res.get('decision') == 'block' and 'release task AR31 changed to Running' in res['reason'], res
    assert 'AR32' not in res['reason'], res                    # only release tasks count
    # a release task that changed BEFORE the publish does not
    old = dict(release, changed='2026-10-14T09:55+01:00')
    work = published_repo([old])
    assert parse_stop(stop(work, at(work, '2026-10-14T10:30:00+01:00'))[1]) == {}


@test
def stop_warns_once_on_open_rows_past_their_expected_time():
    # DP7 (D2): one message, no block; the same row is silent at the next stop; Live and not-yet-due rows are not named
    rows = [{'id': 'AR33', 'status': 'Running', 'expected': '14 Oct ~10:27'},
            {'id': 'AR34', 'status': 'Live', 'expected': '14 Oct ~10:27'},
            {'id': 'AR35', 'status': 'Waiting', 'expected': '14 Oct ~23:00'},
            {'id': 'AR36', 'status': 'To do', 'expected': '13 Oct'}]
    work = published_repo(rows)
    env = at(work, '2026-10-14T10:30:00+01:00')
    res = parse_stop(stop(work, env)[1])
    assert res.get('decision') is None, res
    r = res['systemMessage']
    assert 'AR33' in r and 'AR36' in r and 'AR34' not in r and 'AR35' not in r and '"14 Oct ~10:27" has passed' in r, r
    assert parse_stop(stop(work, env, session='s2')[1]) == {}      # told once
    # a new Expected on the same row is told again when it passes
    work = published_repo([dict(rows[0], expected='14 Oct ~12:00'), rows[1], rows[2]])
    assert parse_stop(stop(work, at(work, '2026-10-14T10:30:00+01:00'))[1]) == {}


@test
def stop_blocks_once_for_a_row_over_five_minutes_past_due_and_never_recommends_a_move():
    # DP7 (D2), DL565: 6 minutes past due, a Running row blocks once, asking for a real status or a new Expected; a Needs you row is never named
    rows = [{'id': 'AR37', 'status': 'Running', 'expected': '14 Oct ~09:00'},
            {'id': 'AR38', 'status': 'Needs you', 'expected': '14 Oct ~09:00'}]
    work = published_repo(rows)
    env = at(work, '2026-10-14T09:06:00+01:00')
    res = parse_stop(stop(work, env)[1])
    assert res.get('decision') == 'block', res
    assert 'AR37' in res['reason'] and 'AR38' not in res['reason'] and 'overdue-sweep' not in res['reason'] and 'new Expected' in res['reason'], res
    again = parse_stop(stop(work, env, session='s2')[1])
    assert again.get('decision') is None and 'AR37' not in json.dumps(again), again
    # at exactly 5 minutes it is still only a warning
    work = published_repo(rows[:1])
    res = parse_stop(stop(work, at(work, '2026-10-14T09:05:00+01:00'))[1])
    assert res.get('decision') is None and 'AR37' in res['systemMessage'], res


@test
def stop_stays_quiet_while_the_full_progress_publisher_is_alive():
    # DL463: the publisher module writes auto-publish.alive; the hook then asks the model to publish nothing
    work = published_repo([{'id': 'AR50', 'status': 'Running', 'expected': '16 Oct ~23:00'}])
    env = at(work, '2026-10-15T11:10:00+01:00')                       # past the daily fail-safe
    assert parse_stop(stop(work, env)[1]).get('decision') == 'block'
    base = os.path.join(work, '.claude', 'artifacts-publish')
    os.makedirs(base, exist_ok=True)
    alive = os.path.join(base, 'auto-publish.alive')
    open(alive, 'w').write('1')
    assert parse_stop(stop(work, env, session='q1')[1]) == {}
    open(os.path.join(base, 'auto-publish.log'), 'w').write('2026-10-15T10:00:00Z stop: publish refused: x\n')
    assert parse_stop(stop(work, env, session='q2')[1]).get('decision') == 'block'     # a failing publisher is not alive
    open(os.path.join(base, 'auto-publish.log'), 'w').write('2026-10-15T10:00:00Z stop: published u (changed)\n')
    old = time.time() - 600
    os.utime(alive, (old, old))
    assert parse_stop(stop(work, env, session='q3')[1]).get('decision') == 'block'     # a stale heartbeat is not alive


@test
def stop_still_blocks_on_the_other_noisy_checks_with_an_overdue_row_present():
    # DP7 (D2): the daily fail-safe (R9.8, DL460) blocks as before while an overdue row is only warned about
    work = published_repo([{'id': 'AR39', 'status': 'Running', 'expected': '15 Oct ~10:15'}])
    res = parse_stop(stop(work, at(work, '2026-10-15T11:20:00+01:00'))[1])
    assert res.get('decision') == 'block' and 'daily fail-safe' in res['reason'], res


@test
def stop_hourly_and_overdue_checks_need_a_published_record_and_respect_the_ceiling():
    # never published: nothing is hourly or release-driven (pending covers the first publish)
    work = make_repo()
    env = at(work, '2026-10-20T10:00:00+01:00')
    assert parse_stop(stop(work, env)[1]) == {}
    # the 3-block ceiling applies: the fourth stop with no change lets the turn end with a message
    work = published_repo([{'id': 'AR40', 'status': 'Running', 'expected': '16 Oct ~23:00'}])
    env = at(work, '2026-10-15T11:30:00+01:00')
    outs = [parse_stop(stop(work, env)[1]) for _ in range(4)]
    assert [o.get('decision') for o in outs] == ['block', 'block', 'block', None], outs
    assert 'last published' in outs[3]['systemMessage'], outs[3]
    # hooks off
    off = dict(env, CLAUDE_ARTIFACTS_HOOKS='off')
    assert stop(work, off, session='other')[1].strip() == ''


# --- DS168: lighter hooks ---------------------------------------------------------------

def gh_log(work):
    path = os.path.join(os.path.dirname(work), 'ghstub', 'gh.log')
    return open(path).read() if os.path.exists(path) else ''


@test
def start_does_not_call_gh_when_no_task_is_open():
    work = make_repo(branch='main', statuses=['Built', 'Live', 'On hold', 'Needs you'])
    for env in (gh_env(work), {'CLAUDE_ARTIFACTS_GH': os.path.join(work, 'no-such-gh-binary')}):
        rc, out, err, _ = start(work, env)
        res = json.loads(out)
        assert rc == 0 and queue_of(work) == [] and list(res) == ['hookSpecificOutput'], (rc, out, err)
    assert gh_log(work) == '', gh_log(work)


@test
def start_asks_gh_for_200_pull_requests_whatever_the_open_count():
    # A limit sized to the open tasks could miss an older merged pull request, so it stays 200.
    for statuses in (['Running'] * 3, ['To do'] * 30, ['Running', 'Built', 'Live']):
        work = make_repo(branch='main', statuses=statuses)
        start(work, gh_env(work, prs=[]))
        line = 'pr list --state all --json number,headRefName,state,mergedAt --limit 200'
        assert line in gh_log(work).split('\n'), (statuses[:1], len(statuses), gh_log(work))


@test
def start_queues_a_merge_for_an_open_task_only():
    work = make_repo(branch='main', statuses=['Running', 'Built'])
    start(work, gh_env(work, prs=[{'headRefName': 'AR20-x', 'state': 'MERGED', 'mergedAt': '2026-10-09T10:00:00Z'},
                                   {'headRefName': 'AR21-x', 'state': 'MERGED', 'mergedAt': '2026-10-09T10:00:00Z'}]))
    assert statuses(work) == [('AR20', 'Live')], statuses(work)


@test
def stop_runs_pending_in_process_with_the_same_result_as_the_child_process():
    """F4: the in-process call and `project_artifacts.py pending --json` give the same exit code and JSON."""
    sys.path.insert(0, SCRIPTS)
    import hook_stop_artifacts as E
    from hook_post_tool_use import command_for, run
    own = os.path.join(SCRIPTS, 'project_artifacts.py')
    for queued in (False, True):
        work = make_repo(branch='main')
        if queued:
            write(os.path.join(work, '.claude', 'artifacts-queue.json'), json.dumps({'events': [
                {'id': 'AR5', 'suggested_status': 'Live', 'event': 'pull request merged', 'command': '', 'time': 't'}]}))
        child = run(command_for(own) + ['pending', '--json'], work, 60)
        mine = E.run_pending_in_process(work)
        assert child is not None and mine is not None, (child, mine)
        assert child[0] == mine[0] and json.loads(child[1]) == json.loads(mine[1]), (child, mine)
        got = E.pending_items(work, own)
        assert bool(got[1]) == queued, got


@test
def stop_with_the_real_script_blocks_on_a_queued_event_and_passes_when_empty():
    work = make_repo(branch='main')
    rc, out, err, _ = stop(work, {})
    assert rc == 0 and out.strip() == '', (rc, out, err)
    write(os.path.join(work, '.claude', 'artifacts-queue.json'), json.dumps({'events': [
        {'id': 'AR5', 'suggested_status': 'Live', 'event': 'pull request merged', 'command': '', 'time': 't'}]}))
    rc, out, err, _ = stop(work, {})
    res = parse_stop(out)
    assert rc == 0 and res.get('decision') == 'block' and 'AR5 -> Live' in res['reason'], (rc, out, err)


@test
def stop_falls_back_to_the_child_process_when_the_in_process_call_fails():
    sys.path.insert(0, SCRIPTS)
    import hook_stop_artifacts as E
    saved = E.run_pending_in_process
    E.run_pending_in_process = lambda root: None
    try:
        work = make_repo(branch='main')
        got = E.pending_items(work, os.path.join(SCRIPTS, 'project_artifacts.py'))
        assert got == ([], [], [], []), got
    finally:
        E.run_pending_in_process = saved



def main():
    passed = failed = 0
    for fn in TESTS:
        try:
            fn()
            passed += 1
        except Exception:
            failed += 1
            print('FAIL %s' % fn.__name__)
            traceback.print_exc()
    cleanup()
    print('%d passed, %d failed' % (passed, failed))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
