#!/usr/bin/env python3
"""The forge: the one place that starts the pull request host's command line (DS349).

Every delivery script that talks to the pull request host (pull requests, CI runs, the
REST API) goes through this module. Today the host is GitHub and the program is `gh`.
A later host can sit behind the same functions.

Two copies of this file exist and must stay equal (tests/test_forge.py checks it):
claude/plugins/delivery/scripts/forge.py runs from the plugin, and
claude/plugins/delivery/templates/shared/scripts/delivery/forge.py is copied into projects.

Configuration: one environment variable, DELIVERY_FORGE_BIN, names the program to start
(default `gh`). It is read on every call, so tests can set it. Nothing else is read.

Interface (arguments never include the program name):
  program()            the program name from DELIVERY_FORGE_BIN, else `gh`
  which()              the program's full path, or None when it is not installed
  available()          True when which() finds the program
  command(args)        the full argv: [program, *args]
  args_of(argv)        the arguments of a full argv that starts the program, else None
                       (lets a generic runner send forge commands through run())
  run(args, ...)       start the program; returns subprocess.CompletedProcess
                       (returncode, stdout, stderr). No new behaviour: it passes the caller's
                       options to subprocess.run unchanged.
  json(args, ...)      run(args) and parse stdout as JSON; ForgeError when it fails
  api_get_args(path, **query)  the arguments of a GET on the REST API with JSON accept

Host contract (DL490, references/host-contract.md): the neutral operations below are methods of
GitHubForge and module functions of the same name. They return neutral field names (head_sha,
conclusion), never the host's own JSON, and None for data the host does not give. No caller
uses them yet; run/json stay for the callers not moved. OPERATIONS lists the names;
forge_contract.py checks an adapter against it.
  signed_in  pr_open  pr_update  pr_get  pr_list  pr_head_ref  pr_behind  pr_update_branch
  pr_merge  pr_close  checks_for  run_get  run_cancel  run_rerun  run_start  artifacts_list
  artifacts_delete  variables_get  variables_set  quota  rules_get  release_create
  release_edit  release_view

Python 3.9+, standard library only.
"""
from __future__ import annotations

import contextlib
import json as _json
import os
import re
import shutil
import subprocess

BIN_ENV = "DELIVERY_FORGE_BIN"
DEFAULT_BIN = "gh"
_via = None     # a caller's own seam while `via()` is active (DL504)


class ForgeError(RuntimeError):
    """The program failed or gave output that is not JSON."""

    def __init__(self, message, returncode=None, stdout="", stderr=""):
        super().__init__(message)
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


def program():
    """The program to start: DELIVERY_FORGE_BIN, else `gh`."""
    return os.environ.get(BIN_ENV) or DEFAULT_BIN


def which():
    """The full path of the program, or None when it is not on PATH."""
    return shutil.which(program())


def available():
    """True when the program is on PATH."""
    return which() is not None


def command(args, *, prog=None, resolve=False):
    """The full argv for `args`.

    prog: a program (str) or a command prefix (list) to start instead of program(); a caller
    passes it only to keep an older seam of its own. resolve: use the full path from which()
    when it finds one (prog wins over resolve).
    """
    if prog is not None:
        head = list(prog) if isinstance(prog, (list, tuple)) else [prog]
    elif resolve:
        head = [which() or program()]
    else:
        head = [program()]
    return head + list(args)


def args_of(argv):
    """The arguments of `argv` when it starts the program (argv[0] == program()), else None."""
    argv = list(argv)
    if argv and argv[0] == program():
        return argv[1:]
    return None


def run(args, *, timeout=None, check=False, capture=True, prog=None, resolve=False, **options):
    """Start the program with `args`; returns subprocess.CompletedProcess.

    capture: capture stdout and stderr. timeout and check: as subprocess.run. Every other
    keyword (cwd, env, text, encoding, errors, input, stdin, creationflags) goes to
    subprocess.run unchanged. Errors (OSError, TimeoutExpired, CalledProcessError) are the
    caller's to handle, as before.
    """
    if _via is not None:
        return _via_run(args)
    kw = {}
    if capture:
        kw["capture_output"] = True
    kw.update(options)
    if timeout is not None:
        kw["timeout"] = timeout
    if check:
        kw["check"] = True
    return subprocess.run(command(args, prog=prog, resolve=resolve), **kw)


def json(args, *, timeout=None, **options):
    """run(args) and parse stdout as JSON (empty output is None). ForgeError on a non-zero
    exit or output that is not JSON; OSError and TimeoutExpired pass through."""
    options.setdefault("text", True)
    p = run(args, timeout=timeout, **options)
    if p.returncode != 0:
        raise ForgeError("%s failed (%s): %s" % (" ".join(command(args[:2])), p.returncode,
                                                 (p.stderr or p.stdout or "").strip()[:300]),
                         p.returncode, p.stdout, p.stderr)
    try:
        return _json.loads(p.stdout or "null")
    except ValueError as exc:
        raise ForgeError("%s returned invalid JSON: %s" % (" ".join(command(args[:2])), exc),
                         p.returncode, p.stdout, p.stderr) from exc


def api_get_args(path, **query):
    """Arguments of a REST GET on `path` with the JSON accept header. Query parameters go as
    `-f key=value` fields, so no argument carries a shell metacharacter such as `&`."""
    args = ["api", "--method", "GET", "-H", "Accept: application/vnd.github+json", path]
    for key, value in query.items():
        args += ["-f", "%s=%s" % (key, value)]
    return args


# --- host contract: neutral operations (DL490) ---------------------------------------------------

OPERATIONS = (
    "signed_in", "pr_open", "pr_update", "pr_get", "pr_list", "pr_head_ref", "pr_behind",
    "pr_update_branch", "pr_merge", "pr_close", "checks_for", "run_get", "run_cancel",
    "run_rerun", "run_start", "artifacts_list", "artifacts_delete", "variables_get",
    "variables_set", "quota", "rules_get", "release_create", "release_edit", "release_view",
)

_PR_FIELDS = "number,state,isDraft,headRefName,headRefOid,baseRefName,mergeStateStatus,url"


def _none(value):
    """An empty string or empty list from the host means no data."""
    return value if value not in ("", None) else None


def _pr(raw):
    """A host pull request as the contract shape."""
    return {
        "number": raw.get("number"),
        "state": (raw.get("state") or "").lower() or None,
        "draft": raw.get("isDraft"),
        "head_ref": raw.get("headRefName"),
        "head_sha": raw.get("headRefOid"),
        "base_ref": raw.get("baseRefName"),
        "merge_state": _none((raw.get("mergeStateStatus") or "").lower()),
        "ready_at": None,
        "url": raw.get("url"),
    }


def _check(raw):
    """A host CI run as the contract shape."""
    return {
        "id": raw.get("databaseId"),
        "name": raw.get("displayTitle") or raw.get("name"),
        "workflow": raw.get("workflowName"),
        "event": raw.get("event"),
        "status": raw.get("status"),
        "conclusion": _none(raw.get("conclusion")),
        "created_at": raw.get("createdAt"),
        "head_sha": raw.get("headSha"),
    }


def _ok(args, **options):
    """run(args) as text; ForgeError on a non-zero exit. Returns the CompletedProcess."""
    options.setdefault("text", True)
    p = run(args, **options)
    if p.returncode != 0:
        raise ForgeError("%s failed (%s): %s" % (" ".join(command(args[:2])), p.returncode,
                                                 (p.stderr or p.stdout or "").strip()[:300]),
                         p.returncode, p.stdout, p.stderr)
    return p


class GitHubForge:
    """The contract operations on GitHub, through `gh`. Callers get neutral shapes."""

    def signed_in(self):
        """True when the program is installed and logged in."""
        try:
            return available() and run(["auth", "status"], text=True).returncode == 0
        except OSError:
            return False

    def pr_open(self, branch, base, title, body="", draft=False):
        """Open a pull request; returns {number, url}."""
        args = ["pr", "create", "--head", branch, "--base", base, "--title", title, "--body", body]
        if draft:
            args.append("--draft")
        url = (_ok(args).stdout or "").strip().splitlines()[-1:] or [""]
        url = url[0].strip()
        tail = url.rsplit("/", 1)[-1]
        return {"number": int(tail) if tail.isdigit() else None, "url": url or None}

    def pr_update(self, number, title=None, body=None, ready=False):
        """Edit the title or body; ready=True takes it out of draft."""
        if title is not None or body is not None:
            args = ["pr", "edit", str(number)]
            if title is not None:
                args += ["--title", title]
            if body is not None:
                args += ["--body", body]
            _ok(args)
        if ready:
            _ok(["pr", "ready", str(number)])

    def pr_get(self, number):
        """One pull request as {number, state, draft, head_ref, head_sha, base_ref, merge_state,
        ready_at, url}. state is open, closed or merged."""
        return _pr(json(["pr", "view", str(number), "--json", _PR_FIELDS]) or {})

    def pr_list(self, state="open", head=None):
        """Pull requests of a state (open, closed, merged, all), optionally of one head branch."""
        args = ["pr", "list", "--state", state, "--limit", "200", "--json", _PR_FIELDS]
        if head:
            args += ["--head", head]
        return [_pr(r) for r in (json(args) or [])]

    def pr_head_ref(self, number):
        """The git ref to fetch for the head of a pull request."""
        return "refs/pull/%d/head" % int(number)

    def pr_behind(self, number):
        """How many commits the head is behind its base, or None when the host does not say."""
        pr = self.pr_get(number)
        if not (pr["base_ref"] and pr["head_sha"]):
            return None
        data = json(api_get_args("repos/{owner}/{repo}/compare/%s...%s" % (pr["base_ref"], pr["head_sha"])))
        value = (data or {}).get("behind_by")
        return value if isinstance(value, int) else None

    def pr_update_branch(self, number, head_sha):
        """Merge the base into the head branch if the head is still head_sha. True when started."""
        p = run(["api", "--method", "PUT", "repos/{owner}/{repo}/pulls/%d/update-branch" % int(number),
                 "-f", "expected_head_sha=%s" % head_sha], text=True)
        return p.returncode == 0

    def pr_merge(self, number, head_sha):
        """Merge with a merge commit if the head is still head_sha. Returns "merged" or
        "head_moved"; ForgeError on any other failure."""
        p = run(["pr", "merge", str(number), "--merge", "--match-head-commit", head_sha], text=True)
        if p.returncode == 0:
            return "merged"
        text = ((p.stderr or "") + (p.stdout or "")).lower()
        if "head branch was modified" in text or "match-head-commit" in text or "expected head" in text:
            return "head_moved"
        raise ForgeError("pr merge failed (%s): %s" % (p.returncode, text.strip()[:300]),
                         p.returncode, p.stdout, p.stderr)

    def pr_close(self, number):
        _ok(["pr", "close", str(number)])

    def checks_for(self, sha):
        """CI runs on a commit: [{id, name, workflow, event, status, conclusion, created_at, head_sha}]."""
        fields = "databaseId,displayTitle,workflowName,event,status,conclusion,createdAt,headSha"
        return [_check(r) for r in (json(["run", "list", "--commit", sha, "--limit", "100",
                                           "--json", fields]) or [])]

    def run_get(self, run_id):
        """One CI run with its jobs and steps."""
        fields = "databaseId,workflowName,event,status,conclusion,createdAt,updatedAt,headSha,jobs"
        raw = json(["run", "view", str(run_id), "--json", fields]) or {}
        out = _check(raw)
        out["updated_at"] = raw.get("updatedAt")
        out["jobs"] = [{
            "name": j.get("name"), "status": j.get("status"), "conclusion": _none(j.get("conclusion")),
            "started_at": j.get("startedAt"), "completed_at": _none(j.get("completedAt")),
            "steps": [{"name": s.get("name"), "status": s.get("status"),
                       "conclusion": _none(s.get("conclusion"))} for s in (j.get("steps") or [])],
        } for j in (raw.get("jobs") or [])]
        return out

    def run_cancel(self, run_id):
        _ok(["run", "cancel", str(run_id)])

    def run_rerun(self, run_id, failed_only=False):
        _ok(["run", "rerun", str(run_id)] + (["--failed"] if failed_only else []))

    def run_start(self, workflow, ref, inputs=None):
        """Start a workflow on a ref. Returns the run id, or None (gh does not say)."""
        args = ["workflow", "run", workflow, "--ref", ref]
        for key, value in (inputs or {}).items():
            args += ["-f", "%s=%s" % (key, value)]
        _ok(args)
        return None

    def artifacts_list(self, run_id):
        """Artifacts of a run: [{id, name, size, expired, created_at}]."""
        data = json(api_get_args("repos/{owner}/{repo}/actions/runs/%s/artifacts" % run_id)) or {}
        return [{"id": a.get("id"), "name": a.get("name"), "size": a.get("size_in_bytes"),
                 "expired": a.get("expired"), "created_at": a.get("created_at")}
                for a in data.get("artifacts") or []]

    def artifacts_delete(self, artifact_id):
        _ok(["api", "--method", "DELETE", "repos/{owner}/{repo}/actions/artifacts/%s" % artifact_id])

    def variables_get(self, name):
        """The value of a repository variable, or None when it is not set."""
        p = run(["variable", "get", name], text=True)
        return (p.stdout or "").strip() if p.returncode == 0 else None

    def variables_set(self, name, value):
        _ok(["variable", "set", name, "--body", str(value)])

    def quota(self):
        """API quota: {remaining, limit, reset} (reset is epoch seconds), or None."""
        data = json(["api", "rate_limit"]) or {}
        core = (data.get("resources") or {}).get("core") or data.get("rate")
        if not core:
            return None
        return {"remaining": core.get("remaining"), "limit": core.get("limit"), "reset": core.get("reset")}

    def rules_get(self, branch):
        """The required check names on a branch: {required_checks: [...]}; None when none are set."""
        rules = json(["api", "repos/{owner}/{repo}/rules/branches/%s" % branch]) or []
        names = []
        for rule in rules:
            if rule.get("type") == "required_status_checks":
                for chk in (rule.get("parameters") or {}).get("required_status_checks") or []:
                    if chk.get("context"):
                        names.append(chk["context"])
        return {"required_checks": names} if names else None

    def release_create(self, tag, title=None, notes="", draft=False):
        """Create a release; returns its url."""
        args = ["release", "create", tag, "--title", title or tag, "--notes", notes]
        if draft:
            args.append("--draft")
        return ((_ok(args).stdout or "").strip().splitlines() or [None])[-1]

    def release_edit(self, tag, title=None, notes=None):
        args = ["release", "edit", tag]
        if title is not None:
            args += ["--title", title]
        if notes is not None:
            args += ["--notes", notes]
        _ok(args)

    def release_view(self, tag):
        """{tag, title, draft, url}, or None when there is no such release."""
        p = run(["release", "view", tag, "--json", "tagName,name,isDraft,url"], text=True)
        if p.returncode != 0:
            return None
        raw = _json.loads(p.stdout or "{}")
        return {"tag": raw.get("tagName"), "title": raw.get("name"), "draft": raw.get("isDraft"),
                "url": raw.get("url")}


_default = GitHubForge()
for _name in OPERATIONS:
    globals()[_name] = getattr(_default, _name)
del _name


# --- through a caller's seam (DL504) ------------------------------------------------------------
# A caller that has its own seam (a Shell that tests replace, a dry-run) runs the neutral
# operations through it: `with forge.via(runner): forge.pr_get(5)`. The runner takes the
# arguments (no program name) and returns (returncode, stdout, stderr). Nothing else changes.

def _via_run(args):
    global _via
    runner, _via = _via, None      # the runner may call run() itself: no loop
    try:
        res = runner(list(args))
    finally:
        _via = runner
    rc, out = res[0], res[1]
    err = res[2] if len(res) > 2 else ""
    return subprocess.CompletedProcess(command(args), rc, out or "", err or "")


class via:
    """Context manager: run() goes through `runner(args) -> (rc, stdout, stderr)` inside the block."""

    def __init__(self, runner):
        self.runner = runner

    def __enter__(self):
        global _via
        self._old, _via = _via, self.runner
        return self

    def __exit__(self, *exc):
        global _via
        _via = self._old
        return False


def _api_json(endpoint):
    """`api <endpoint>` parsed as JSON; None on a failure or output that is not JSON."""
    p = run(["api", endpoint], text=True)
    if p.returncode != 0:
        return None
    try:
        return _json.loads(p.stdout or "null")
    except ValueError:
        return None


def repo_get(repo):
    """{default_branch} of a repository, or None when the host cannot say."""
    data = _api_json("repos/%s" % repo)
    return {"default_branch": data.get("default_branch")} if isinstance(data, dict) else None


def runs_recent(repo, limit=30):
    """The newest CI runs of a repository, or None when the host cannot say. Each run keeps
    the host's field names (id, name, status, conclusion, run_attempt, head_branch, head_sha,
    event, pull_requests, created_at, run_started_at, updated_at)."""
    data = _api_json("repos/%s/actions/runs?per_page=%d" % (repo, limit))
    return (data.get("workflow_runs") or []) if isinstance(data, dict) else None


def run_jobs(repo, run_id):
    """The jobs (with steps and their times) of the latest attempt of a run; [] when unknown."""
    data = _api_json("repos/%s/actions/runs/%s/jobs?per_page=100&filter=latest" % (repo, run_id))
    return (data.get("jobs") or []) if isinstance(data, dict) else []


def pr_bodies(head, state="all", limit=5):
    """Pull requests of a head branch with their text: [{head_sha, body}]; None on a failure."""
    p = run(["pr", "list", "--head", head, "--state", state, "--limit", str(limit), "--json",
             "body,headRefOid"], text=True)
    if p.returncode != 0:
        return None
    try:
        raw = _json.loads(p.stdout or "[]")
    except ValueError:
        return []
    return [{"head_sha": r.get("headRefOid"), "body": r.get("body") or ""} for r in raw if isinstance(r, dict)]


def prs_open(limit=100):
    """Open pull requests: [{number, head_ref, head_sha, draft}]; None on a failure."""
    p = run(["pr", "list", "--state", "open", "--limit", str(limit), "--json",
             "number,headRefName,headRefOid,isDraft"], text=True)
    if p.returncode != 0:
        return None
    try:
        raw = _json.loads(p.stdout or "[]")
    except ValueError:
        return []
    return [{"number": r.get("number"), "head_ref": r.get("headRefName"), "head_sha": r.get("headRefOid"),
             "draft": r.get("isDraft")} for r in raw if isinstance(r, dict)]


def run_names_for(sha, limit=100):
    """CI runs on a commit by run name: [{name, status, conclusion}]; None on a failure."""
    p = run(["run", "list", "--commit", sha, "--limit", str(limit), "--json", "name,status,conclusion"],
            text=True)
    if p.returncode != 0:
        return None
    try:
        raw = _json.loads(p.stdout or "[]")
    except ValueError:
        return []
    return [{"name": r.get("name"), "status": r.get("status"), "conclusion": _none(r.get("conclusion"))}
            for r in raw if isinstance(r, dict)]

# DL505: callers that keep a test seam (a function that answers a forge argv) run neutral operations through scoped().
# DL505
@contextlib.contextmanager
def scoped(runner=None, cwd=None, timeout=None, prog=None):
    """Within the block every start of the program goes through `runner(args) -> (code, stdout)` when given;
    otherwise it runs for real with `cwd`, `timeout` and `prog` as defaults. One thread at a time."""
    global run
    real = run

    def patched(args, **options):
        if runner is not None:
            out = runner(list(args))
            code, text = out if out else (1, "")
            return subprocess.CompletedProcess(command(args), code, text or "", "")
        if cwd is not None:
            options.setdefault("cwd", str(cwd))
        if prog is not None:
            options.setdefault("prog", prog)
        if timeout is not None and options.get("timeout") is None:
            options["timeout"] = timeout
        return real(args, **options)

    run = patched
    try:
        yield
    finally:
        run = real


# DL505
def pr_merge_info(number):
    """{merge_sha, base_ref, head_sha} of a pull request; merge_sha is None until it is merged."""
    raw = json(["pr", "view", str(number), "--json", "mergeCommit,baseRefName,headRefOid"]) or {}
    return {"merge_sha": (raw.get("mergeCommit") or {}).get("oid"), "base_ref": raw.get("baseRefName"),
            "head_sha": raw.get("headRefOid")}


# DL505
def commit_tree(sha):
    """The tree id of a commit, or None."""
    data = json(["api", "repos/{owner}/{repo}/git/commits/" + str(sha), "--jq", "{tree: .tree.sha}"]) or {}
    return data.get("tree")


# DL505
def commit_date(ref):
    """The committer date (ISO text) of the newest commit on a branch or sha, or None."""
    p = run(["api", "repos/{owner}/{repo}/commits/%s" % ref, "--jq", ".commit.committer.date"], text=True)
    return (p.stdout or "").strip() or None if p.returncode == 0 else None


# DL505
def runs_of(sha, workflow=None, limit=20, **options):
    """CI runs on a commit, optionally of one workflow, with the run url: [{id, name, workflow, event,
    status, conclusion, created_at, head_sha, url}]."""
    fields = "databaseId,displayTitle,workflowName,event,status,conclusion,createdAt,headSha,url"
    args = ["run", "list"] + (["--workflow", workflow] if workflow else []) + [
        "--commit", sha, "--limit", str(limit), "--json", fields]
    data = json(args, **options) or []
    if not isinstance(data, list):
        raise ForgeError("run list did not return a list")
    out = []
    for raw in data:
        row = _check(raw)
        row["url"] = raw.get("url")
        out.append(row)
    return out


# DL505
def run_brief(run_id):
    """One CI run with its url: {id, name, workflow, event, status, conclusion, created_at, head_sha, url}."""
    raw = json(["run", "view", str(run_id), "--json",
                "databaseId,displayTitle,workflowName,event,status,conclusion,createdAt,headSha,url"]) or {}
    row = _check(raw)
    row["url"] = raw.get("url")
    return row


# DL505
def prs_for_head(branch, state="open", limit=20):
    """Pull requests of one head branch, in the contract shape of pr_list."""
    args = ["pr", "list", "--head", branch, "--state", state, "--json", _PR_FIELDS, "--limit", str(limit)]
    return [_pr(r) for r in (json(args) or [])]

# DL506
def pr_head_name(number, repo=None, cwd=None, timeout=None):
    """The head branch name of a pull request (of `repo` when given), or None when the host gives
    none. Does not look at the exit code: an unknown pull request gives None. OSError and
    TimeoutExpired pass through."""
    where = ["-R", repo] if repo else []
    p = run(["pr", "view", str(number), *where, "--json", "headRefName", "-q", ".headRefName"],
            cwd=cwd, text=True, timeout=timeout)
    return (p.stdout or "").strip() or None


# DL506
def runs_on_branch(workflow, branch, event=None, limit=20):
    """CI runs of a workflow on a branch (optionally of one event) as [{head_sha}], newest first.
    None when the host's answer cannot be read as a list. An empty answer is an empty list."""
    args = ["run", "list", "--workflow", workflow, "--branch", branch]
    if event:
        args += ["--event", event]
    args += ["--limit", str(limit), "--json", "headSha"]
    out = run(args, text=True, encoding="utf-8").stdout
    try:
        data = _json.loads(out or "[]")
        return [{"head_sha": r.get("headSha")} for r in data]
    except (ValueError, AttributeError, TypeError):
        return None

# DL507: reads and writes for the delivery scripts that pass `--repo` or their own run options.
# Each takes `repo` (None: the program's own repository) and run options (cwd, timeout, ...).

# DL507
def _in_repo(args, repo):
    return list(args) + (["--repo", repo] if repo else [])


# DL507
def pr_find(repo=None, state="open", head=None, base=None, **options):
    """Pull requests of a state with one head or one base branch, as the contract shape.
    ForgeError when the host fails or does not answer with a list."""
    args = ["pr", "list", "--state", state, "--limit", "200", "--json", _PR_FIELDS]
    args += ["--head", head] if head else (["--base", base] if base else [])
    data = json(_in_repo(args, repo), **options)
    if not isinstance(data, list):
        raise ForgeError("pr list did not return a list")
    return [_pr(r) for r in data if isinstance(r, dict)]


# DL507
def pr_close_in(number, repo=None, delete_branch=False, **options):
    """Close a pull request, never with a comment; delete_branch also deletes its branch."""
    _ok(_in_repo(["pr", "close", str(number)] + (["--delete-branch"] if delete_branch else []), repo),
        **options)


# DL507
def pr_get_in(number, repo=None, **options):
    """One pull request as the contract shape; ForgeError when the host fails."""
    return _pr(json(_in_repo(["pr", "view", str(number), "--json", _PR_FIELDS], repo), **options) or {})


# DL507
def pr_train(number, repo=None, **options):
    """The facts of a pull request for the delivery log: {number, head_ref, head_sha, merged_at,
    merge_commit, created_at}, or None when the host gives no object."""
    fields = "number,headRefName,headRefOid,mergedAt,mergeCommit,createdAt"
    raw = json(_in_repo(["pr", "view", str(number), "--json", fields], repo), **options)
    if not isinstance(raw, dict):
        return None
    mc = raw.get("mergeCommit")
    return {"number": raw.get("number"), "head_ref": raw.get("headRefName"),
            "head_sha": raw.get("headRefOid"), "merged_at": raw.get("mergedAt"),
            "merge_commit": mc.get("oid") if isinstance(mc, dict) else None,
            "created_at": raw.get("createdAt")}


# DL507
def runs_timed(commit=None, branch=None, repo=None, limit=100, **options):
    """CI runs of a commit or a branch with their times: [{id, workflow, status, conclusion,
    created_at, started_at, updated_at}]; None when the host does not answer with a list."""
    fields = "databaseId,workflowName,status,conclusion,createdAt,startedAt,updatedAt"
    args = ["run", "list"] + (["--commit", commit] if commit else ["--branch", branch])
    data = json(_in_repo(args + ["--limit", str(limit), "--json", fields], repo), **options)
    if not isinstance(data, list):
        return None
    return [{"id": r.get("databaseId"), "workflow": r.get("workflowName"), "status": r.get("status"),
             "conclusion": _none(r.get("conclusion")), "created_at": r.get("createdAt"),
             "started_at": r.get("startedAt"), "updated_at": r.get("updatedAt")}
            for r in data if isinstance(r, dict)]


# DL507
def release_body(tag, repo=None, **options):
    """{tag, body} of a release; ForgeError when it does not exist or the host fails."""
    raw = json(_in_repo(["release", "view", tag, "--json", "body,tagName"], repo), **options)
    if not isinstance(raw, dict):
        return None
    return {"tag": raw.get("tagName"), "body": raw.get("body") or ""}


# DL507
def release_write(tag, notes_file, repo=None, create=False, title=None, target=None, **options):
    """Set the notes of a release from a file; create=True makes the release first (with title
    and, for a tag that does not exist yet, the target commit). ForgeError on a failure."""
    if create:
        args = ["release", "create", tag, "--title", title or tag, "--notes-file", str(notes_file)]
        if target:
            args += ["--target", target]
    else:
        args = ["release", "edit", tag, "--notes-file", str(notes_file)]
    _ok(_in_repo(args, repo), **options)


# DL507
def commit_pulls(repo, sha, **options):
    """The pull requests that hold a commit, with the host's own field names (number, head.sha)."""
    return json(api_get_args("repos/%s/commits/%s/pulls" % (repo, sha)), **options)


# DL507
def runs_of_head(repo, head_sha, event="pull_request", status="success", **options):
    """CI runs on a head commit by event and status, with the host's own field names (id, path,
    head_sha); [] when none."""
    data = json(api_get_args("repos/%s/actions/runs" % repo, head_sha=head_sha, event=event,
                             status=status), **options)
    return [r for r in ((data or {}).get("workflow_runs") or []) if isinstance(r, dict)] \
        if isinstance(data, dict) else []


# DL507
def run_conclusions(repo, run_id, **options):
    """The job conclusions of a CI run; [] when it has no jobs."""
    data = json(api_get_args("repos/%s/actions/runs/%s/jobs" % (repo, run_id), per_page="100"), **options)
    jobs = data.get("jobs", []) if isinstance(data, dict) else []
    return [j.get("conclusion") for j in jobs if isinstance(j, dict)]

# DL508
def _pages(text):
    """Every JSON value in `text`, however the pages are joined (none, spaces, newlines)."""
    decoder = _json.JSONDecoder()
    values, pos, end = [], 0, len(text)
    while True:
        while pos < end and text[pos].isspace():
            pos += 1
        if pos >= end:
            return values
        try:
            value, pos = decoder.raw_decode(text, pos)
        except ValueError as exc:
            raise ForgeError("the host returned invalid JSON near offset %d: %s" % (pos, exc), 0, text) from exc
        values.append(value)


# DL508
def _api_pages(path, paginate=True, timeout=None):
    """GET `path` on the REST API; one parsed JSON value per page. ForgeError on a failure."""
    args = ["api"] + (["--paginate"] if paginate else []) + [path]
    p = _ok(args, resolve=True, encoding="utf-8", errors="replace", timeout=timeout)
    return _pages(p.stdout or "")


# DL508
def repo_name(timeout=None, **options):
    """OWNER/NAME of the repository of the current directory. ForgeError when there is none.
    Options (DL510) replace the defaults: resolve, encoding, errors."""
    opts = {"resolve": True, "encoding": "utf-8", "errors": "replace", "timeout": timeout}
    opts.update(options)
    p = _ok(["repo", "view", "--json", "nameWithOwner", "--jq", ".nameWithOwner"], **opts)
    return (p.stdout or "").strip()


# DL508
def artifacts_repo(repo, timeout=None):
    """Every artifact of a repository (all pages): [{id, name, size, expired, created_at, run_id,
    head_sha}]. Like artifacts_list, but for the whole repository. ForgeError on a failure."""
    out = []
    for page in _api_pages("repos/%s/actions/artifacts?per_page=100" % repo, timeout=timeout):
        if isinstance(page, dict):
            items = page.get("artifacts")
            if not isinstance(items, list):
                raise ForgeError("a page from the host has no `artifacts` list")
        elif isinstance(page, list):
            items = page
        else:
            raise ForgeError("a page from the host is neither an object nor a list")
        for a in items:
            if not isinstance(a, dict):
                continue
            run = a.get("workflow_run") if isinstance(a.get("workflow_run"), dict) else {}
            out.append({"id": a.get("id"), "name": a.get("name"), "size": a.get("size_in_bytes"),
                        "expired": a.get("expired"), "created_at": a.get("created_at"),
                        "run_id": run.get("id"), "head_sha": run.get("head_sha")})
    return out


# DL508
def artifact_delete_in(repo, artifact_id, timeout=None):
    """Delete one artifact of `repo`. Like artifacts_delete, but names the repository.
    ForgeError (with the host's text in stderr) on a failure."""
    _ok(["api", "--method", "DELETE", "repos/%s/actions/artifacts/%s" % (repo, artifact_id)],
        resolve=True, encoding="utf-8", errors="replace", timeout=timeout)


# DL508
def _run_row(r):
    prs = [p.get("number") for p in r.get("pull_requests") or [] if isinstance(p, dict)]
    return {"id": r.get("id"), "head_sha": r.get("head_sha"), "status": r.get("status"),
            "conclusion": r.get("conclusion"), "created_at": r.get("created_at"),
            "updated_at": r.get("updated_at"), "url": r.get("html_url"), "pr_numbers": prs}


# DL508
def workflow_runs(repo, workflow, branch=None, event=None, status=None, limit=100, paginate=False,
                  timeout=None):
    """CI runs of one workflow file: [{id, head_sha, status, conclusion, created_at, updated_at,
    url, pr_numbers}]. Optional filters: head branch, event, status. paginate reads every page."""
    import urllib.parse as _up
    query = []
    for key, value in (("branch", branch), ("event", event), ("status", status)):
        if value:
            query.append("%s=%s" % (key, _up.quote(str(value), safe="/")))
    query.append("per_page=%d" % limit)
    path = "repos/%s/actions/workflows/%s/runs?%s" % (repo, _up.quote(workflow), "&".join(query))
    out = []
    for page in _api_pages(path, paginate=paginate, timeout=timeout):
        items = page.get("workflow_runs") if isinstance(page, dict) else None
        out.extend(_run_row(r) for r in items or [] if isinstance(r, dict))
    return out


# DL508
def runs_with_status(repo, status, timeout=None):
    """Ids of the CI runs of a repository in one status (queued, in_progress, ...), all pages."""
    ids = []
    for page in _api_pages("repos/%s/actions/runs?status=%s&per_page=100" % (repo, status), timeout=timeout):
        runs = page.get("workflow_runs") if isinstance(page, dict) else None
        ids.extend(r.get("id") for r in runs or [] if isinstance(r, dict))
    return ids


# DL508
def run_job_results(repo, run_id, timeout=None):
    """The jobs of a CI run: [{name, conclusion}] (the first 100)."""
    pages = _api_pages("repos/%s/actions/runs/%s/jobs?per_page=100" % (repo, run_id), paginate=False,
                       timeout=timeout)
    data = pages[0] if pages else None
    jobs = data.get("jobs") if isinstance(data, dict) else None
    return [{"name": j.get("name"), "conclusion": j.get("conclusion")} for j in jobs or [] if isinstance(j, dict)]


# DL508
def prs_open_in(repo, timeout=None):
    """Open pull requests of a repository, all pages: [{head_ref, head_sha, base_ref}]."""
    out = []
    for page in _api_pages("repos/%s/pulls?state=open&per_page=100" % repo, timeout=timeout):
        for pr in page if isinstance(page, list) else []:
            head, base = pr.get("head") or {}, pr.get("base") or {}
            out.append({"head_ref": head.get("ref"), "head_sha": head.get("sha"), "base_ref": base.get("ref")})
    return out


# DL508
def pr_in(repo, number, timeout=None):
    """{head_ref, base_ref} of one pull request of `repo`; None when the host gives no object."""
    pages = _api_pages("repos/%s/pulls/%s" % (repo, number), paginate=False, timeout=timeout)
    data = pages[0] if pages else None
    if not isinstance(data, dict):
        return None
    return {"head_ref": (data.get("head") or {}).get("ref"), "base_ref": (data.get("base") or {}).get("ref")}


# DL508
def commit_prs(repo, sha, timeout=None):
    """Pull requests that contain a commit: [{number, head_ref, merge_sha, merged_at}]."""
    pages = _api_pages("repos/%s/commits/%s/pulls" % (repo, sha), paginate=False, timeout=timeout)
    data = pages[0] if pages else None
    return [{"number": pr.get("number"), "head_ref": (pr.get("head") or {}).get("ref"),
             "merge_sha": pr.get("merge_commit_sha"), "merged_at": pr.get("merged_at")}
            for pr in (data if isinstance(data, list) else []) if isinstance(pr, dict)]


# DL508
def commit_status_set(repo, sha, state, context, description, target_url="", timeout=None):
    """Set a commit status (pending, success, failure, error) on `sha`. ForgeError on a failure."""
    args = ["api", "--method", "POST", "-H", "Accept: application/vnd.github+json",
            "repos/%s/statuses/%s" % (repo, sha), "-f", "state=%s" % state, "-f", "context=%s" % context,
            "-f", "description=%s" % description]
    if target_url:
        args += ["-f", "target_url=%s" % target_url]
    _ok(args, resolve=True, encoding="utf-8", errors="replace", timeout=timeout)

# DL509
def _try_json(args, **options):
    """`args` parsed as JSON; None on any failure (no program, non-zero exit, empty or invalid output)."""
    try:
        p = run(args, text=True, **options)
        if p.returncode != 0 or not (p.stdout or "").strip():
            return None
        return _json.loads(p.stdout)
    except Exception:
        return None


# DL509
_RUN_ROW_FIELDS = "name,status,conclusion,url,createdAt,updatedAt,headBranch,event"


# DL509
def _run_list_row(raw):
    """A host CI run as {name, status, conclusion, url, created_at, updated_at, head_branch, event}."""
    return {"name": raw.get("name"), "status": raw.get("status"), "conclusion": raw.get("conclusion"),
            "url": raw.get("url"), "created_at": raw.get("createdAt"), "updated_at": raw.get("updatedAt"),
            "head_branch": raw.get("headBranch"), "event": raw.get("event")}


# DL509
def ci_runs_for(sha, timeout=40):
    """CI runs on a commit as [{name, status, conclusion, url, created_at, updated_at, head_branch, event}];
    None when the host cannot say."""
    data = _try_json(["run", "list", "--commit", sha, "--json", _RUN_ROW_FIELDS], timeout=timeout)
    return None if not isinstance(data, list) else [_run_list_row(r) for r in data if isinstance(r, dict)]


# DL509
def ci_runs_latest(limit=100, timeout=40):
    """The newest CI runs of the repository, same shape as ci_runs_for; None when the host cannot say."""
    data = _try_json(["run", "list", "--limit", str(limit), "--json", _RUN_ROW_FIELDS], timeout=timeout)
    return None if not isinstance(data, list) else [_run_list_row(r) for r in data if isinstance(r, dict)]


# DL509
def pr_commits(number, timeout=40):
    """{head_sha, merge_sha} of a pull request (merge_sha is '' until merged); None when the host cannot say."""
    data = _try_json(["pr", "view", str(number), "--json", "headRefOid,mergeCommit"], timeout=timeout)
    if not isinstance(data, dict) or not data.get("headRefOid"):
        return None
    merge = data.get("mergeCommit")
    return {"head_sha": data["headRefOid"], "merge_sha": (merge.get("oid") or "") if isinstance(merge, dict) else ""}


# DL509
def prs_all(limit=200, cwd=None, timeout=None, prog=None):
    """Every pull request, any state: [{number, head_ref, state, merged_at}]. ForgeError when the host fails
    (returncode is the exit code) or prints output that is not JSON (returncode 0); OSError and
    TimeoutExpired pass through."""
    options = {"encoding": "utf-8", "errors": "replace", "stdin": subprocess.DEVNULL}
    if cwd is not None:
        options["cwd"] = cwd
    p = run(["pr", "list", "--state", "all", "--json", "number,headRefName,state,mergedAt", "--limit", str(limit)],
            timeout=timeout, prog=prog, text=True, **options)
    if p.returncode != 0:
        raise ForgeError("pr list failed (%s)" % p.returncode, p.returncode, p.stdout, p.stderr)
    try:
        raw = _json.loads(p.stdout)
    except ValueError as exc:
        raise ForgeError("pr list returned invalid JSON: %s" % exc, 0, p.stdout, p.stderr) from exc
    if not isinstance(raw, list):
        return []
    return [{"number": r.get("number"), "head_ref": r.get("headRefName"), "state": r.get("state"),
             "merged_at": r.get("mergedAt")}
            for r in raw if isinstance(r, dict)]


# DL509
def run_head(run_id, cwd=None, timeout=None, prog=None):
    """{head_branch, head_sha} of a CI run; None when the host cannot say. Either value may be None."""
    options = {"encoding": "utf-8", "errors": "replace", "stdin": subprocess.DEVNULL}
    if cwd is not None:
        options["cwd"] = cwd
    try:
        p = run(["run", "view", str(run_id), "--json", "headBranch,headSha"], timeout=timeout, prog=prog,
                text=True, **options)
        data = _json.loads(p.stdout) if p.returncode == 0 else None
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    return {"head_branch": data.get("headBranch"), "head_sha": data.get("headSha")}


# DL510: the rest of the raw calls of the watcher and the CI scripts. Every function takes `repo`
# (None: the program's own repository) and run options (timeout, prog, resolve, encoding, ...).
# A row keeps a host value as it is (an empty conclusion stays empty) and has a key only when the host gave it.

# DL510
_RUN_PAIRS = (("databaseId", "id"), ("status", "status"), ("conclusion", "conclusion"), ("headSha", "head_sha"),
              ("headBranch", "head_branch"), ("event", "event"), ("workflowName", "workflow"),
              ("startedAt", "started_at"), ("updatedAt", "updated_at"), ("createdAt", "created_at"),
              ("workflowDatabaseId", "workflow_id"))


# DL510
def _renamed(raw, pairs):
    return {new: raw[old] for old, new in pairs if old in raw}


# DL510
def runs_list(commit=None, branch=None, workflow=None, status=None, limit=100, workflow_ids=False,
              repo=None, **options):
    """CI runs of a commit, a branch, a workflow or a status: [{id, status, conclusion, head_sha,
    head_branch, event, workflow, started_at, updated_at, created_at[, workflow_id]}]. ForgeError when
    the host fails or does not answer with a list."""
    fields = ",".join(old for old, _ in _RUN_PAIRS[:-1]) + (",workflowDatabaseId" if workflow_ids else "")
    args = ["run", "list"]
    for flag, value in (("--commit", commit), ("--branch", branch), ("--workflow", workflow),
                        ("--status", status)):
        if value:
            args += [flag, value]
    data = json(_in_repo(args + ["--limit", str(limit), "--json", fields], repo), **options)
    if not isinstance(data, list):
        raise ForgeError("run list did not return a list")
    return [_renamed(r, _RUN_PAIRS) for r in data if isinstance(r, dict)]


# DL510
def pr_facts(number, repo=None, **options):
    """{created_at, draft} of a pull request, or None when the host gives no object."""
    raw = json(_in_repo(["pr", "view", str(number), "--json", "createdAt,isDraft"], repo), **options)
    if not isinstance(raw, dict):
        return None
    return {"created_at": raw.get("createdAt"), "draft": raw.get("isDraft")}


# DL510
def pr_ready_stamps(repo, number, **options):
    """The times a pull request was marked ready for review (text, oldest first as the host lists them).
    `repo` is OWNER/NAME or the placeholder "{owner}/{repo}". ForgeError on a failure."""
    p = _ok(["api", "repos/%s/issues/%s/timeline" % (repo, number), "--paginate", "--jq",
             '.[] | select(.event=="ready_for_review") | .created_at'], **options)
    return [x.strip().strip('"') for x in (p.stdout or "").splitlines() if x.strip()]


# DL510
def commit_statuses(repo, sha, **options):
    """The newest status of each context of a commit: [{id, context, state}]. ForgeError when the host
    fails or gives no status list."""
    data = json(["api", "repos/%s/commits/%s/status" % (repo, sha)], **options)
    if not isinstance(data, dict) or not isinstance(data.get("statuses"), list):
        raise ForgeError("commit status did not return a status list")
    return [{"id": st.get("id"), "context": st.get("context"), "state": st.get("state")}
            for st in data["statuses"] if isinstance(st, dict)]


# DL510
def commit_logins(repo, sha, **options):
    """The lower-case logins of the author and the committer of a commit; [] when it has none.
    ForgeError when the host fails or gives no object."""
    data = json(["api", "repos/%s/commits/%s" % (repo, sha)], **options)
    if not isinstance(data, dict):
        raise ForgeError("commit did not return an object")
    out = []
    for key in ("author", "committer"):
        who = data.get(key)
        if isinstance(who, dict) and who.get("login"):
            out.append(str(who["login"]).lower())
    return out


# DL510
def commit_full_sha(repo, sha, **options):
    """The full commit id the host knows for `sha`, or None. ForgeError when the host fails."""
    data = json(["api", "repos/%s/commits/%s" % (repo, sha)], **options)
    return str(data.get("sha", "")).lower() if isinstance(data, dict) else None


# DL510
def commit_pr_states(repo, sha, **options):
    """The pull requests that hold a commit: [{state, draft, head_sha}]. ForgeError when the host fails
    or gives no list."""
    data = json(["api", "repos/%s/commits/%s/pulls" % (repo, sha)], **options)
    if not isinstance(data, list):
        raise ForgeError("commit pulls did not return a list")
    return [{"state": p.get("state"), "draft": p.get("draft"), "head_sha": (p.get("head") or {}).get("sha")}
            for p in data if isinstance(p, dict)]


# DL510
def compare_behind(repo, base, head, **options):
    """How many commits `base` has that `head` lacks, or None when the host does not say."""
    data = _api_json_with("repos/%s/compare/%s...%s" % (repo, base, head), **options)
    value = data.get("behind_by") if isinstance(data, dict) else None
    return value if isinstance(value, int) and not isinstance(value, bool) else None


# DL510
def _api_json_with(endpoint, **options):
    """`api <endpoint>` parsed as JSON; None on a failure or output that is not JSON."""
    options.setdefault("text", True)
    p = run(["api", endpoint], **options)
    if p.returncode != 0:
        return None
    try:
        return _json.loads(p.stdout or "null")
    except ValueError:
        return None


# DL510
def prs_cloud(head=None, search=None, repo=None, **options):
    """Pull requests of any state by head branch or by search text: [{number, head_ref, head_sha, draft,
    state, updated_at, commit_dates}]. ForgeError when the host fails or gives no list."""
    args = ["pr", "list"] + (["--head", head] if head else []) + ["--state", "all"] \
        + (["--search", search] if search else [])
    fields = "number,headRefName,headRefOid,isDraft,state,updatedAt,commits"
    data = json(_in_repo(args + ["--json", fields], repo), **options)
    if not isinstance(data, list):
        raise ForgeError("pr list did not return a list")
    out = []
    for r in data:
        if not isinstance(r, dict):
            continue
        commits = r.get("commits") if isinstance(r.get("commits"), list) else []
        out.append({"number": r.get("number"), "head_ref": r.get("headRefName"), "head_sha": r.get("headRefOid"),
                    "draft": r.get("isDraft"), "state": (r.get("state") or "").lower() or None,
                    "updated_at": r.get("updatedAt"),
                    "commit_dates": [c.get("committedDate") for c in commits if isinstance(c, dict)]})
    return out


# DL510
def pr_merge_try(number, head_sha, repo=None, **options):
    """Merge with a merge commit if the head is still head_sha. {merged, text}: text is the host's
    message of a failure. Never raises for a host answer; OSError and TimeoutExpired pass through."""
    options.setdefault("text", True)
    p = run(_in_repo(["pr", "merge", str(number), "--merge", "--match-head-commit", head_sha], repo), **options)
    return {"merged": p.returncode == 0, "text": "" if p.returncode == 0 else (p.stderr or p.stdout or "")}


# DL510
def pr_sync_branch(number, head_sha, repo=None, **options):
    """Merge the base into the head branch if the head is still head_sha: {ok, text} as pr_merge_try."""
    options.setdefault("text", True)
    p = run(_in_repo(["pr", "update-branch", str(number), "--expected-head-sha", head_sha], repo), **options)
    return {"ok": p.returncode == 0, "text": "" if p.returncode == 0 else (p.stderr or p.stdout or "")}


# DL510
def pr_create_in(branch, base, title, body, repo=None, **options):
    """Open a pull request: {number, url} (number is None when the host prints no pull request address).
    ForgeError on a failure."""
    p = _ok(_in_repo(["pr", "create", "--base", base, "--head", branch, "--title", title, "--body", body], repo),
            **options)
    out = p.stdout or ""
    m = re.search(r"/pull/(\d+)", out)
    lines = out.strip().splitlines()
    return {"number": int(m.group(1)) if m else None, "url": lines[-1].strip() if lines else None}


# DL510
def run_log_failed(run_id, repo=None, **options):
    """The log text of the failed steps of a CI run. ForgeError on a failure."""
    return _ok(_in_repo(["run", "view", str(run_id), "--log-failed"], repo), **options).stdout or ""


# DL510
def run_jobs_timed(run_id, repo=None, **options):
    """The jobs of a CI run with their times: [{name, status, conclusion, started_at, completed_at,
    steps: [{name, status, conclusion, started_at, completed_at}]}]. ForgeError when the host fails."""
    raw = json(_in_repo(["run", "view", str(run_id), "--json", "jobs"], repo), **options)
    pairs = (("name", "name"), ("status", "status"), ("conclusion", "conclusion"),
             ("startedAt", "started_at"), ("completedAt", "completed_at"))
    out = []
    for j in (raw.get("jobs") if isinstance(raw, dict) else None) or []:
        if not isinstance(j, dict):
            continue
        row = _renamed(j, pairs)
        if "steps" in j:
            row["steps"] = [_renamed(s, pairs) for s in (j.get("steps") or []) if isinstance(s, dict)]
        out.append(row)
    return out


# DL510
def run_head_of(run_id, repo=None, **options):
    """{head_sha, head_branch} of a CI run. ForgeError when the host fails."""
    raw = json(_in_repo(["run", "view", str(run_id), "--json", "headSha,headBranch"], repo), **options)
    raw = raw if isinstance(raw, dict) else {}
    return {"head_sha": raw.get("headSha"), "head_branch": raw.get("headBranch")}


# DL510
def run_jobs_page(repo, run_id, **options):
    """The first 100 jobs of a CI run with the host's own field names (id, name, status, labels,
    created_at, started_at, conclusion); [] when the host gives none. ForgeError when it fails."""
    data = json(["api", "repos/%s/actions/runs/%s/jobs?per_page=100" % (repo, run_id)], **options)
    jobs = data.get("jobs") if isinstance(data, dict) else None
    return [j for j in jobs or [] if isinstance(j, dict)]


# DL510
def run_cancel_in(run_id, repo=None, **options):
    """Cancel a CI run. ForgeError on a failure."""
    _ok(_in_repo(["run", "cancel", str(run_id)], repo), **options)


# DL510
def workflow_dispatch(workflow, ref, inputs=None, repo=None, **options):
    """Start a workflow on a ref with inputs. ForgeError on a failure."""
    args = ["workflow", "run", workflow, "--ref", ref]
    for key, value in (inputs or {}).items():
        args += ["-f", "%s=%s" % (key, value)]
    _ok(_in_repo(args, repo), **options)


# DL510
def workflows_list(repo=None, **options):
    """The workflows of a repository: [{name, path}]. ForgeError on a failure."""
    data = json(_in_repo(["workflow", "list", "--all", "--json", "name,path"], repo), **options)
    return [{"name": w.get("name"), "path": w.get("path")} for w in data if isinstance(w, dict)] \
        if isinstance(data, list) else []


# DL510
def quota_core(**options):
    """{remaining, reset} of the core API quota (reset is epoch seconds). ForgeError when the host fails
    or gives no core quota."""
    data = json(["api", "rate_limit"], **options)
    try:
        core = data["resources"]["core"]
        return {"remaining": int(core["remaining"]), "reset": float(core["reset"])}
    except (KeyError, TypeError, ValueError) as exc:
        raise ForgeError("rate limit has no core quota: %s" % exc) from exc
