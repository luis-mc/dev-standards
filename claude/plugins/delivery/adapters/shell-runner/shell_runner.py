#!/usr/bin/env python3
"""The shell runner: the host contract with no vendor (DL525, D391 stage 3 piece I).

A reference implementation of references/host-contract.md. It answers the forge's calls from
local files: pull requests, CI runs, statuses, variables and releases are JSON files in one
folder (the store), and git gives the refs and does the merge. No network, no model.

Two ways to use it:
  1. As an adapter object: `ShellRunner(store, git_dir)` has one method per contract operation
     (forge_contract.missing(ShellRunner(...)) is empty).
  2. As the program named by DELIVERY_FORGE_BIN. The delivery scripts still start the forge program
     with `gh`-style arguments, so `main()` reads those arguments and answers in `gh`'s JSON.
     `--make-launcher DIR` writes the small program file (a `.cmd` on Windows, a script elsewhere)
     and prints its path:  DELIVERY_FORGE_BIN=<that path>

Where things are:
  store   $SHELL_RUNNER_DIR, else <current folder>/.delivery/shell-runner
            prs/<number>.json      neutral pull request fields (see PR_KEYS)
            runs/<id>.json         one CI run (see RUN_KEYS), jobs in the neutral shape
            statuses/<sha>.json    list of {context, state, id}
            artifacts/<run>.json   list of {id, name, size, expired, created_at}
            variables.json         {name: value}
            releases/<tag>.json    {tag, title, notes, draft, url}
            rules.json             {branch: [required check names]}
  git     $SHELL_RUNNER_GIT, else the folder `origin` points to when it is local, else the current
          folder. Heads are refs/heads/<branch> there. A merge is made with git plumbing in that
          repository (merge-tree, commit-tree, update-ref), so it also works in a bare one.

Python 3.9+, standard library only.
"""
from __future__ import annotations

import json
import os
import re
import stat
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

try:                                    # the contract check lives with the delivery scripts
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
    from forge_contract import CONTRACT
except ImportError:                     # copied elsewhere: the names are enough
    CONTRACT = {}

OPERATIONS = (
    "signed_in", "pr_open", "pr_update", "pr_get", "pr_list", "pr_head_ref", "pr_behind",
    "pr_update_branch", "pr_merge", "pr_close", "checks_for", "run_get", "run_cancel",
    "run_rerun", "run_start", "artifacts_list", "artifacts_delete", "variables_get",
    "variables_set", "quota", "rules_get", "release_create", "release_edit", "release_view",
)
STORE_ENV = "SHELL_RUNNER_DIR"
GIT_ENV = "SHELL_RUNNER_GIT"
PR_REF = "refs/shell-runner/pull/%d/head"     # adapter.json pr_ref
URL_BASE = "https://shell-runner.invalid"


class ForgeError(RuntimeError):
    """A call failed. forge.ForgeError is the same idea; main() turns either into exit code 1."""


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _read(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _write(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp%d" % os.getpid())
    tmp.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")
    os.replace(str(tmp), str(path))


def _none(value):
    return value if value not in ("", None) else None


class ShellRunner:
    """The contract operations over a store folder and a git repository."""

    def __init__(self, store=None, git_dir=None, cwd=None):
        self.cwd = str(cwd or os.getcwd())
        self.store = Path(store or os.environ.get(STORE_ENV) or Path(self.cwd) / ".delivery" / "shell-runner")
        self._git_dir = git_dir or os.environ.get(GIT_ENV)

    # -- git --
    def _git(self, args, cwd=None, check=True, env=None):
        full = dict(os.environ, **(env or {}))
        p = subprocess.run(["git"] + list(args), cwd=cwd or self.host(), capture_output=True, text=True,
                           encoding="utf-8", errors="replace", env=full)
        if check and p.returncode != 0:
            raise ForgeError("git %s failed: %s" % (" ".join(args[:2]), (p.stderr or p.stdout).strip()[:300]))
        return p

    def host(self):
        """The git repository that holds the heads."""
        if self._git_dir:
            return str(self._git_dir)
        p = subprocess.run(["git", "remote", "get-url", "origin"], cwd=self.cwd, capture_output=True, text=True)
        url = p.stdout.strip()
        if p.returncode == 0 and url and os.path.isdir(url):
            self._git_dir = url
        else:
            self._git_dir = self.cwd
        return self._git_dir

    def _rev(self, ref):
        p = self._git(["rev-parse", "--verify", "--quiet", ref + "^{commit}"], check=False)
        return p.stdout.strip() or None if p.returncode == 0 else None

    def _head_sha(self, pr):
        """The commit of the head branch now; a `head_sha` key in the file wins (a test can pin it)."""
        return pr.get("head_sha") or self._rev("refs/heads/%s" % pr.get("head_ref"))

    # -- store --
    def _pr_path(self, number):
        return self.store / "prs" / ("%d.json" % int(number))

    def _load_pr(self, number):
        raw = _read(self._pr_path(number))
        if not isinstance(raw, dict):
            raise ForgeError("no pull request #%s" % number)
        return raw

    def _prs(self):
        out = []
        for p in sorted((self.store / "prs").glob("*.json"), key=lambda x: int(x.stem) if x.stem.isdigit() else 0):
            raw = _read(p)
            if isinstance(raw, dict):
                out.append(raw)
        return out

    def _runs(self):
        out = []
        for p in sorted((self.store / "runs").glob("*.json"), key=lambda x: int(x.stem) if x.stem.isdigit() else 0):
            raw = _read(p)
            if isinstance(raw, dict):
                out.append(raw)
        return out

    def _next(self, folder):
        nums = [int(p.stem) for p in (self.store / folder).glob("*.json") if p.stem.isdigit()]
        return max(nums or [0]) + 1

    def _neutral_pr(self, raw):
        number = raw.get("number")
        head = self._head_sha(raw)
        if head and number:
            self._git(["update-ref", PR_REF % int(number), head], check=False)
        return {
            "number": number, "state": raw.get("state") or "open", "draft": bool(raw.get("draft")),
            "head_ref": raw.get("head_ref"), "head_sha": head, "base_ref": raw.get("base_ref"),
            "merge_state": _none(raw.get("merge_state")), "ready_at": raw.get("ready_at"),
            "url": raw.get("url"),
        }

    @staticmethod
    def _check(raw):
        return {
            "id": raw.get("id"), "name": raw.get("name"), "workflow": raw.get("workflow"),
            "event": raw.get("event"), "status": raw.get("status"), "conclusion": _none(raw.get("conclusion")),
            "created_at": raw.get("created_at"), "head_sha": raw.get("head_sha"),
        }

    # -- contract --
    def signed_in(self):
        return True

    def pr_open(self, branch, base, title, body="", draft=False):
        number = self._next("prs")
        url = "%s/pull/%d" % (URL_BASE, number)
        _write(self._pr_path(number), {
            "number": number, "state": "open", "draft": bool(draft), "head_ref": branch, "base_ref": base,
            "title": title, "body": body, "url": url, "created_at": now_iso(),
            "ready_at": None if draft else now_iso()})
        return {"number": number, "url": url}

    def pr_update(self, number, title=None, body=None, ready=False):
        raw = self._load_pr(number)
        if title is not None:
            raw["title"] = title
        if body is not None:
            raw["body"] = body
        if ready and raw.get("draft"):
            raw["draft"], raw["ready_at"] = False, now_iso()
        _write(self._pr_path(number), raw)

    def pr_get(self, number):
        return self._neutral_pr(self._load_pr(number))

    def pr_list(self, state="open", head=None):
        rows = [p for p in self._prs() if (state in ("all", None) or p.get("state") == state)
                and (not head or p.get("head_ref") == head)]
        return [self._neutral_pr(p) for p in rows]

    def pr_head_ref(self, number):
        return PR_REF % int(number)

    def pr_behind(self, number):
        pr = self.pr_get(number)
        base = self._rev("refs/heads/%s" % pr["base_ref"]) if pr["base_ref"] else None
        if not (base and pr["head_sha"]):
            return None
        p = self._git(["rev-list", "--count", "%s..%s" % (pr["head_sha"], base)], check=False)
        return int(p.stdout.strip()) if p.returncode == 0 and p.stdout.strip().isdigit() else None

    def pr_update_branch(self, number, head_sha):
        """Merge the base into the head branch when the head is still head_sha. True when done."""
        raw = self._load_pr(number)
        head, base = self._head_sha(raw), self._rev("refs/heads/%s" % raw.get("base_ref"))
        if not head or not base or head != head_sha:
            return False
        merged = self._merge_commit(base, head, "Merge branch '%s' into %s" % (raw["base_ref"], raw["head_ref"]),
                                    first=head, second=base)
        if merged is None:
            return False
        self._git(["update-ref", "refs/heads/%s" % raw["head_ref"], merged, head])
        raw.pop("head_sha", None)
        _write(self._pr_path(number), raw)
        return True

    def _merge_commit(self, base, head, message, first=None, second=None):
        """A merge commit of `head` into `base` (parents: first, second), or None on a conflict."""
        p = self._git(["merge-tree", "--write-tree", base, head], check=False)
        tree = p.stdout.split()[0] if p.returncode == 0 and p.stdout.strip() else ""
        if not re.fullmatch(r"[0-9a-f]{40,64}", tree):
            return None
        who = {"GIT_AUTHOR_NAME": "shell-runner", "GIT_AUTHOR_EMAIL": "shell-runner@invalid",
               "GIT_COMMITTER_NAME": "shell-runner", "GIT_COMMITTER_EMAIL": "shell-runner@invalid"}
        return self._git(["commit-tree", tree, "-p", first or base, "-p", second or head, "-m", message],
                         env=who).stdout.strip()

    def pr_merge(self, number, head_sha):
        raw = self._load_pr(number)
        if raw.get("state") != "open":
            raise ForgeError("pull request #%s is %s" % (number, raw.get("state")))
        head = self._head_sha(raw)
        if head_sha and head != head_sha:
            return "head_moved"
        base_ref = "refs/heads/%s" % raw.get("base_ref")
        base = self._rev(base_ref)
        if not base or not head:
            raise ForgeError("pull request #%s has no base or head commit" % number)
        merged = self._merge_commit(base, head, "Merge pull request #%s from %s" % (number, raw.get("head_ref")))
        if merged is None:
            raise ForgeError("pull request #%s does not merge cleanly" % number)
        self._git(["update-ref", base_ref, merged, base])
        raw.update({"state": "merged", "merged_at": now_iso(), "merge_commit": merged})
        _write(self._pr_path(number), raw)
        return "merged"

    def pr_close(self, number, delete_branch=False):
        raw = self._load_pr(number)
        if raw.get("state") == "open":
            raw["state"] = "closed"
            _write(self._pr_path(number), raw)
        if delete_branch and raw.get("head_ref"):
            self._git(["update-ref", "-d", "refs/heads/%s" % raw["head_ref"]], check=False)

    def checks_for(self, sha):
        return [self._check(r) for r in self._runs() if r.get("head_sha") == sha]

    def run_get(self, run_id):
        for raw in self._runs():
            if str(raw.get("id")) == str(run_id):
                out = self._check(raw)
                out["updated_at"] = raw.get("updated_at")
                out["jobs"] = [{"name": j.get("name"), "status": j.get("status"),
                                "conclusion": _none(j.get("conclusion")), "started_at": j.get("started_at"),
                                "completed_at": _none(j.get("completed_at")),
                                "steps": [{"name": s.get("name"), "status": s.get("status"),
                                           "conclusion": _none(s.get("conclusion"))} for s in j.get("steps") or []]}
                               for j in raw.get("jobs") or []]
                return out
        raise ForgeError("no run %s" % run_id)

    def _set_run(self, run_id, **fields):
        path = self.store / "runs" / ("%s.json" % int(run_id))
        raw = _read(path)
        if not isinstance(raw, dict):
            raise ForgeError("no run %s" % run_id)
        raw.update(fields, updated_at=now_iso())
        _write(path, raw)

    def run_cancel(self, run_id):
        self._set_run(run_id, status="completed", conclusion="cancelled")

    def run_rerun(self, run_id, failed_only=False):
        self._set_run(run_id, status="queued", conclusion=None, rerun_failed_only=bool(failed_only))

    def run_start(self, workflow, ref, inputs=None):
        run_id = self._next("runs")
        _write(self.store / "runs" / ("%d.json" % run_id), {
            "id": run_id, "name": workflow, "workflow": workflow, "event": "workflow_dispatch",
            "status": "queued", "conclusion": None, "created_at": now_iso(), "updated_at": now_iso(),
            "head_sha": self._rev(ref), "head_branch": ref, "inputs": inputs or {}, "jobs": []})
        return run_id

    def artifacts_list(self, run_id):
        rows = _read(self.store / "artifacts" / ("%s.json" % run_id), []) or []
        return [{"id": a.get("id"), "name": a.get("name"), "size": a.get("size"), "expired": bool(a.get("expired")),
                 "created_at": a.get("created_at")} for a in rows if isinstance(a, dict)]

    def artifacts_delete(self, artifact_id):
        for path in (self.store / "artifacts").glob("*.json"):
            rows = _read(path, []) or []
            keep = [a for a in rows if str(a.get("id")) != str(artifact_id)]
            if len(keep) != len(rows):
                _write(path, keep)

    def variables_get(self, name):
        value = (_read(self.store / "variables.json", {}) or {}).get(name)
        return None if value is None else str(value)

    def variables_set(self, name, value):
        data = _read(self.store / "variables.json", {}) or {}
        data[name] = str(value)
        _write(self.store / "variables.json", data)

    def quota(self):
        """A local store has no quota. The file `quota.json` ({remaining, limit, reset}) can say one."""
        data = _read(self.store / "quota.json")
        if isinstance(data, dict):
            return {"remaining": data.get("remaining"), "limit": data.get("limit"), "reset": data.get("reset")}
        return None

    def rules_get(self, branch):
        names = (_read(self.store / "rules.json", {}) or {}).get(branch)
        return {"required_checks": list(names)} if names else None

    def _release_path(self, tag):
        return self.store / "releases" / ("%s.json" % re.sub(r"[^A-Za-z0-9._-]", "_", tag))

    def release_create(self, tag, title=None, notes="", draft=False):
        url = "%s/releases/tag/%s" % (URL_BASE, tag)
        _write(self._release_path(tag), {"tag": tag, "title": title or tag, "notes": notes, "draft": bool(draft),
                                         "url": url})
        return url

    def release_edit(self, tag, title=None, notes=None):
        raw = _read(self._release_path(tag))
        if not isinstance(raw, dict):
            raise ForgeError("no release %s" % tag)
        if title is not None:
            raw["title"] = title
        if notes is not None:
            raw["notes"] = notes
        _write(self._release_path(tag), raw)

    def release_view(self, tag):
        raw = _read(self._release_path(tag))
        if not isinstance(raw, dict):
            return None
        return {"tag": raw.get("tag"), "title": raw.get("title"), "draft": raw.get("draft"), "url": raw.get("url")}


# --- the `gh`-style command line ------------------------------------------------------------------
# The delivery scripts start the forge program with gh arguments and read gh's JSON. This part
# reads those arguments, calls the operations above and writes gh's field names.

def _upper(value):
    return value.upper() if isinstance(value, str) and value else value


def gh_pr(sr, raw):
    pr = sr._neutral_pr(raw)
    return {"number": pr["number"], "state": _upper(pr["state"]), "isDraft": pr["draft"], "headRefName": pr["head_ref"],
            "headRefOid": pr["head_sha"], "baseRefName": pr["base_ref"],
            "mergeStateStatus": _upper(pr["merge_state"]) or "", "url": pr["url"], "title": raw.get("title"),
            "body": raw.get("body") or "", "createdAt": raw.get("created_at"), "mergedAt": raw.get("merged_at"),
            "mergeCommit": {"oid": raw["merge_commit"]} if raw.get("merge_commit") else None}


def gh_run(raw):
    jobs = [{"name": j.get("name"), "status": j.get("status"), "conclusion": j.get("conclusion") or "",
             "startedAt": j.get("started_at"), "completedAt": j.get("completed_at"),
             "steps": [{"name": s.get("name"), "status": s.get("status"), "conclusion": s.get("conclusion") or ""}
                       for s in j.get("steps") or []]} for j in raw.get("jobs") or []]
    return {"databaseId": raw.get("id"), "displayTitle": raw.get("name"), "name": raw.get("name"),
            "workflowName": raw.get("workflow"), "workflowDatabaseId": raw.get("workflow_id"),
            "event": raw.get("event"), "status": raw.get("status"), "conclusion": raw.get("conclusion") or "",
            "createdAt": raw.get("created_at"), "startedAt": raw.get("started_at") or raw.get("created_at"),
            "updatedAt": raw.get("updated_at"), "headSha": raw.get("head_sha"), "headBranch": raw.get("head_branch"),
            "url": raw.get("url") or "%s/runs/%s" % (URL_BASE, raw.get("id")), "jobs": jobs}


def _project(row, fields):
    return {k: row.get(k) for k in fields.split(",") if k}


def _jq(data, expr):
    """Only a plain path such as `.headRefName` or `.a.b`; anything else is not served."""
    if not re.fullmatch(r"(\.[A-Za-z_][A-Za-z0-9_]*)+", expr or ""):
        raise ForgeError("jq expression not served: %s" % expr)
    for key in expr.strip(".").split("."):
        data = data.get(key) if isinstance(data, dict) else None
    return data


class Cli:
    def __init__(self, sr, argv, out, err):
        self.sr, self.out, self.err = sr, out, err
        self.pos, self.opt = [], {}
        i = 0
        flags_with_value = {"--json", "--limit", "--state", "--head", "--base", "--commit", "--workflow", "--branch",
                            "--event", "--status", "--title", "--body", "--ref", "--expected-head-sha",
                            "--match-head-commit", "--repo", "-R", "--jq", "-q", "--method", "-H", "-f", "-F",
                            "--notes", "--notes-file", "--target", "--search", "--tag"}
        while i < len(argv):
            a = argv[i]
            if a in flags_with_value and i + 1 < len(argv):
                self.opt.setdefault(a, []).append(argv[i + 1])
                i += 2
            else:
                if a.startswith("-"):
                    self.opt.setdefault(a, []).append(True)
                else:
                    self.pos.append(a)
                i += 1

    def get(self, *names, default=None):
        for n in names:
            if n in self.opt:
                return self.opt[n][-1]
        return default

    def has(self, name):
        return name in self.opt

    def emit(self, data):
        jq = self.get("--jq", "-q")
        if jq:
            data = _jq(data, jq)
            self.out.write((data if isinstance(data, str) else json.dumps(data)) + "\n" if data is not None else "\n")
        else:
            self.out.write(json.dumps(data) + "\n")

    def pr_row(self, raw):
        return _project(gh_pr(self.sr, raw), self.get("--json", default=""))

    def run(self):
        group = self.pos[0] if self.pos else ""
        sub = self.pos[1] if len(self.pos) > 1 else ""
        sr = self.sr
        arg = self.pos[2] if len(self.pos) > 2 else (self.pos[1] if len(self.pos) > 1 else None)
        if group == "auth":
            return 0
        if group == "pr":
            if sub == "list":
                state = self.get("--state", default="open")
                head, base = self.get("--head"), self.get("--base")
                rows = [p for p in sr._prs() if (state == "all" or p.get("state") == state)
                        and (not head or p.get("head_ref") == head) and (not base or p.get("base_ref") == base)]
                if self.get("--search"):
                    rows = []
                limit = int(self.get("--limit", default=30))
                self.emit([self.pr_row(p) for p in rows[:limit]])
            elif sub == "view":
                self.emit(self.pr_row(sr._load_pr(arg)))
            elif sub == "create":
                res = sr.pr_open(self.get("--head"), self.get("--base", default="main"), self.get("--title", default=""),
                                 self.get("--body", default=""), self.has("--draft"))
                self.out.write(res["url"] + "\n")
            elif sub == "edit":
                sr.pr_update(arg, self.get("--title"), self.get("--body"))
            elif sub == "ready":
                sr.pr_update(arg, ready=True)
            elif sub == "close":
                sr.pr_close(arg, delete_branch=self.has("--delete-branch"))
            elif sub == "merge":
                if sr.pr_merge(arg, self.get("--match-head-commit")) == "head_moved":
                    self.err.write("head branch was modified (match-head-commit)\n")
                    return 1
            elif sub == "update-branch":
                if not sr.pr_update_branch(arg, self.get("--expected-head-sha")):
                    self.err.write("could not update the branch\n")
                    return 1
            else:
                return self.unknown()
            return 0
        if group == "run":
            return self.run_cmd(sub, arg)
        if group == "workflow" and sub == "run":
            sr.run_start(arg, self.get("--ref", default="main"), {})
            return 0
        if group == "variable":
            if sub == "get":
                value = sr.variables_get(arg)
                if value is None:
                    self.err.write("variable not found\n")
                    return 1
                self.out.write(value + "\n")
            elif sub == "set":
                sr.variables_set(arg, self.get("--body", default=""))
            else:
                return self.unknown()
            return 0
        if group == "release":
            return self.release_cmd(sub, arg)
        if group == "api":
            return self.api(self.pos[1] if len(self.pos) > 1 else "")
        return self.unknown()

    def unknown(self):
        self.err.write("shell-runner: not served: %s\n" % " ".join(self.pos))
        return 1

    def run_cmd(self, sub, arg):
        sr = self.sr
        if sub == "list":
            rows = sr._runs()
            for key, field in (("--commit", "head_sha"), ("--branch", "head_branch"), ("--event", "event"),
                               ("--status", "status")):
                want = self.get(key)
                if want and field == "head_sha":
                    rows = [r for r in rows if (r.get(field) or "").startswith(want)]
                elif want:
                    rows = [r for r in rows if r.get(field) == want]
            wf = self.get("--workflow")
            if wf:
                stem = wf.rsplit(".", 1)[0] if wf.endswith((".yml", ".yaml", ".json")) else wf
                rows = [r for r in rows if wf in (r.get("workflow"), r.get("workflow_file"), r.get("name"))
                        or stem == r.get("workflow")]
            rows = sorted(rows, key=lambda r: r.get("id") or 0, reverse=True)[:int(self.get("--limit", default=20))]
            self.emit([_project(gh_run(r), self.get("--json", default="")) for r in rows])
        elif sub == "view":
            if self.has("--log-failed"):
                self.out.write("")
                return 0
            raw = next((r for r in sr._runs() if str(r.get("id")) == str(arg)), None)
            if raw is None:
                self.err.write("no run %s\n" % arg)
                return 1
            self.emit(_project(gh_run(raw), self.get("--json", default="")))
        elif sub == "cancel":
            sr.run_cancel(arg)
        elif sub == "rerun":
            sr.run_rerun(arg, failed_only=self.has("--failed"))
        else:
            return self.unknown()
        return 0

    def release_cmd(self, sub, tag):
        sr = self.sr
        notes = self.get("--notes")
        if self.get("--notes-file"):
            notes = Path(self.get("--notes-file")).read_text(encoding="utf-8")
        if sub == "create":
            self.out.write(sr.release_create(tag, self.get("--title"), notes or "", self.has("--draft")) + "\n")
        elif sub == "edit":
            sr.release_edit(tag, self.get("--title"), notes)
        elif sub == "view":
            raw = _read(sr._release_path(tag))
            if not isinstance(raw, dict):
                self.err.write("release not found\n")
                return 1
            self.emit(_project({"tagName": raw["tag"], "name": raw["title"], "isDraft": raw["draft"],
                                "url": raw["url"], "body": raw.get("notes") or ""}, self.get("--json", default="")))
        else:
            return self.unknown()
        return 0

    def api(self, path):
        sr = self.sr
        path = re.sub(r"^/", "", path)
        route = path.split("?")[0]
        method = (self.get("--method", default="GET") or "GET").upper()
        m = re.fullmatch(r"repos/[^/]+/[^/]+(?:/(.*))?", route) if route.startswith("repos/") else None
        rest = (m.group(1) or "") if m else None
        if route == "rate_limit":
            q = sr.quota() or {"remaining": 5000, "limit": 5000, "reset": 0}
            self.emit({"resources": {"core": q}, "rate": q})
        elif m is not None and not rest:
            self.emit({"default_branch": sr._default_branch()})
        elif rest is not None and (cmp := re.fullmatch(r"compare/(.+)\.\.\.(.+)", rest)):
            base, head = (sr._rev("refs/heads/" + cmp.group(1)) or cmp.group(1)), (
                sr._rev("refs/heads/" + cmp.group(2)) or cmp.group(2))
            p = sr._git(["rev-list", "--count", "%s..%s" % (head, base)], check=False)
            if p.returncode != 0:
                self.err.write(p.stderr)
                return 1
            self.emit({"behind_by": int(p.stdout.strip() or 0)})
        elif rest is not None and (st := re.fullmatch(r"commits/([^/]+)/status", rest)):
            rows = _read(sr.store / "statuses" / ("%s.json" % st.group(1)), []) or []
            self.emit({"state": "pending", "statuses": rows})
        elif rest is not None and (cm := re.fullmatch(r"commits/([^/]+)", rest)):
            p = sr._git(["log", "-1", "--format=%cI", cm.group(1)], check=False)
            if p.returncode != 0:
                self.err.write("no such commit\n")
                return 1
            self.emit({"sha": cm.group(1), "commit": {"committer": {"date": p.stdout.strip()}}})
        elif rest is not None and (tm := re.fullmatch(r"issues/(\d+)/timeline", rest)):
            raw = sr._load_pr(tm.group(1))
            if raw.get("ready_at") and raw.get("ready_at") != raw.get("created_at"):
                self.out.write(raw["ready_at"] + "\n")
        elif rest is not None and re.fullmatch(r"pulls/(\d+)/update-branch", rest) and method == "PUT":
            number = rest.split("/")[1]
            sha = next((v for v in self.opt.get("-f", []) if str(v).startswith("expected_head_sha=")), "=")
            return 0 if sr.pr_update_branch(number, sha.split("=", 1)[1]) else 1
        elif rest is not None and (jb := re.fullmatch(r"actions/runs/(\d+)/jobs", rest)):
            run = next((r for r in sr._runs() if str(r.get("id")) == jb.group(1)), None)
            self.emit({"jobs": [{"name": j["name"], "status": j.get("status"), "conclusion": j.get("conclusion"),
                                 "started_at": j.get("started_at"), "completed_at": j.get("completed_at"),
                                 "steps": j.get("steps") or []} for j in (run or {}).get("jobs") or []]})
        elif rest is not None and rest == "actions/runs":
            rows = [dict(r, id=r["id"], head_branch=r.get("head_branch"), run_started_at=r.get("started_at")) for r in
                    sorted(sr._runs(), key=lambda r: r.get("id") or 0, reverse=True)]
            self.emit({"workflow_runs": rows})
        elif rest is not None and (ar := re.fullmatch(r"actions/runs/(\d+)/artifacts", rest)):
            self.emit({"artifacts": [{"id": a["id"], "name": a["name"], "size_in_bytes": a["size"],
                                      "expired": a["expired"], "created_at": a["created_at"]}
                                     for a in sr.artifacts_list(ar.group(1))]})
        elif rest is not None and (ad := re.fullmatch(r"actions/artifacts/(\d+)", rest)) and method == "DELETE":
            sr.artifacts_delete(ad.group(1))
        elif rest is not None and (rb := re.fullmatch(r"rules/branches/(.+)", rest)):
            names = (sr.rules_get(rb.group(1)) or {}).get("required_checks") or []
            self.emit([{"type": "required_status_checks",
                        "parameters": {"required_status_checks": [{"context": n} for n in names]}}] if names else [])
        else:
            return self.unknown()
        return 0


def _default_branch(self):
    p = self._git(["symbolic-ref", "--short", "HEAD"], check=False)
    return p.stdout.strip() or "main"


ShellRunner._default_branch = _default_branch


def make_launcher(folder):
    """Write the program file DELIVERY_FORGE_BIN can name, in `folder`; returns its path."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    here = Path(__file__).resolve().parent
    if os.name == "nt":
        path = folder / "shell-runner.cmd"
        path.write_text('@"%s" "%s" %%*\r\n' % (sys.executable, here / "shell_runner.py"), encoding="utf-8")
    else:
        path = folder / "shell-runner"
        path.write_text("#!%s\nimport sys\nsys.path.insert(0, %r)\nimport shell_runner\nsys.exit(shell_runner.main())\n"
                        % (sys.executable, str(here)), encoding="utf-8")
        path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return path


def main(argv=None, out=None, err=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    out, err = out or sys.stdout, err or sys.stderr
    if argv[:1] == ["--make-launcher"] and len(argv) > 1:
        out.write(str(make_launcher(argv[1])) + "\n")
        return 0
    # --repo/-R name a repository on the host; a local store has one, so they are dropped
    clean, skip = [], False
    for a in argv:
        if skip:
            skip = False
        elif a in ("--repo", "-R"):
            skip = True
        else:
            clean.append(a)
    try:
        return Cli(ShellRunner(), clean, out, err).run()
    except ForgeError as exc:
        err.write("shell-runner: %s\n" % exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
