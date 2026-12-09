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

import json as _json
import os
import shutil
import subprocess

BIN_ENV = "DELIVERY_FORGE_BIN"
DEFAULT_BIN = "gh"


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
def repo_name(timeout=None):
    """OWNER/NAME of the repository of the current directory. ForgeError when there is none."""
    p = _ok(["repo", "view", "--json", "nameWithOwner", "--jq", ".nameWithOwner"], resolve=True,
            encoding="utf-8", errors="replace", timeout=timeout)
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
