#!/usr/bin/env python3
"""Remove what a merged train leaves behind (STACKSPEC 13.6, last bullet).

    cleanup.py [--pr N] [--sweep] [--remote origin] [--local] [--remote-only] [--dry-run] [--json] [--delivery-log] [--repo OWNER/NAME]

A branch is FINISHED when it is not the default branch, has no open pull
request, and either (a) a pull request with it as head is merged, or (b) it is
the head of a pull request closed without merging whose base is a finished
integration branch and whose commits that branch contained (GitHub closes a
draft when its base branch is deleted). Everything else is KEPT and listed, and
so is any branch that `gh` cannot classify: an error never deletes anything.
Branches are classified by pull-request state, never by ancestry with the default
branch: an integration branch is squash-merged, so its commits are not ancestors
of the default branch.

For each finished branch:
  remote (not with --local)       delete the branch and refs/gate-results/<branch>
  local (not with --remote-only)  remove every worktree checked out on it, then
                                  delete the local branch, then `git worktree prune`
A worktree is kept (and so is its branch) when it has uncommitted changes, when
its commits are not on the remote or in the merged pull request, or when it is
the main working tree or the one this script runs in. A locked worktree (Claude
Code leaves its agent worktrees locked) is removed only after those checks.
Detached worktrees and the default branch are never touched.

SCAFFOLDING BRANCHES: a local branch with no pull request (or one gh cannot
classify, or no gh at all) that has no commit outside <remote>/<default> and whose
name is not on the remote is finished too (agent tools leave such branches,
e.g. worktree-agent-<id>). One commit outside keeps it ("commits not on <default>");
a worktree holding it must be clean. Local only; the same checks as above apply.

STALE PUSH-CHECK FOLDERS (default and --local): .delivery/push-check/<sha12>-<pid>
left by a pre-push check that was killed is removed when process <pid> is not
running: the dependency links first (never their targets), then the worktree.
Rows: `push-check <name>  deleted` / `kept: <reason>` / `would delete`.

DELIVERY LOG (OFF by default; --pr N, not --dry-run): when asked for, the script collects before
it deletes anything, per change of the train, when the branch finished, was joined, ran CI and
merged; after the deletions it appends the table to the train's GitHub release notes
(delivery_log.py creates a train tag and Release). It runs with --delivery-log, or when
`.delivery/config.json` has `cleanup.delivery_log: true`; --no-delivery-log turns it off even
then. A plain cleanup never touches releases or tags. Offline, no permission or any error:
a warning, and the cleanup is unaffected.

--keep-fresh-since EPOCH (local mode; join.py passes its start time): a local branch whose
first commit outside <remote>/<default> (with none: its tip commit or its creation in the
reflog) is newer than EPOCH is kept, and so is one a running agent in .delivery/ledger.json
works on. Each such branch prints one `cleanup: skipped <branch>: <reason>` line. A missing
ledger skips only the second check.

--pr N considers only the train of that merged pull request (its head branch,
every branch whose pull request had that head as base, and every JOINED branch:
a remote or local branch whose tip is an ancestor of the merged pull request's
head commit, `headRefOid`, that is not an ancestor of <remote>/<default> and has
no open pull request; commits outside that head keep a branch; also the `ci/<task>` refs agent_ci.py pushed
for them); N must be merged
into the default branch, or the script exits 2. Without it, every branch on the remote
(and every local branch). --local treats local branches and worktrees only.
Without a working `gh` (not installed, or failing) it deletes nothing: a local
branch whose upstream is gone from the remote is listed as `would delete (needs gh
to confirm)`, the others as kept. --dry-run changes nothing except what a
`git fetch` brings in.

CLOSE (--pr N, not --local; DL448): the open pull requests whose base is the merged pull
request's head branch are closed with `gh pr close <n> --delete-branch`, never with a
comment. Their head branches are then finished. A head on the keep list (below) is closed
without --delete-branch. A gh error keeps the pull request and prints a row.

SWEEP (--sweep, also run by --pr N; not --local; DL448): a remote branch whose task (the
leading [A-Za-z]+<digits> of its name) is Live or Dropped in docs/project/registry.json is
removed. Live: deleted when it has no open pull request. Dropped: its open pull requests are
closed as above, else it is deleted. Before the pull requests INTO a swept branch are closed
(or the branch deleted under them), its changes must be on the default branch: no diff
with <remote>/<default>, or every path changed since the merge base has the same content
there. Otherwise the branch and those pull requests stay: `kept: N file(s) not on <default>`.
The KEEP LIST is never touched: the default branch, ci-pass-records, every name or `*` glob
in `cleanup.keep_branches` of .delivery/config.json, and every branch an artifact links to
(`refs/heads/<name>` or `/tree/<name>` in a file under docs/project/ or
.claude/artifacts-publish/). Without the project record the sweep does nothing and says so.

One row per branch: `deleted`, `would delete`, `would delete (needs gh to
confirm)`, `kept: <reason>`, `failed: ...`, `pr #N closed` or `would close pr #N`.
Exit: 0 it ran (kept branches are not a failure), 1 a deletion failed, 2 usage,
no repository, or it could not decide.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

sys.dont_write_bytecode = True  # keep scripts/delivery/ free of __pycache__ (a clean tree is required)

import delivery_common as dc
import delivery_log as dlog  # the delivery log in the train's release notes
import fast_guards as fg  # the push-check folder naming and link removal
import forge  # the one place that starts the forge program (DS349)

try:  # the manual CI runs on ci/<task>, removed with their train; absent in a project without agent_ci.py
    import agent_ci
except ImportError:
    agent_ci = None

try:  # pass records of a deleted branch (DL20); absent in a project without pass_records.py
    import pass_records
except ImportError:
    pass_records = None

PR_FIELDS = "number,state,baseRefName,headRefOid,mergedAt"
MAX_PRS = "200"
NEEDS_GH = "needs gh to confirm"  # the detail of a branch that only gh can say is finished
OPEN_FIELDS = "number,state,headRefName,headRefOid,baseRefName"
REGISTRY = Path("docs/project/registry.json")  # the project record: task ID -> status
ARTIFACT_DIRS = (Path("docs/project"), Path(".claude/artifacts-publish"))
TASK_RE = re.compile(r"^[A-Za-z]+\d+")
LINK_RE = re.compile(r"(?:refs/heads/|/tree/)([A-Za-z0-9._/-]+)")
SWEEP_STATES = ("Live", "Dropped")


class GhError(Exception):
    pass


# --------------------------------------------------------------------------
# gh
# --------------------------------------------------------------------------

def gh_available() -> bool:
    return forge.available()


def gh_json(args: list[str], repo: str | None) -> object:
    gh = forge.which()
    if gh is None:
        raise GhError("gh is not installed")
    try:
        proc = forge.run([*args] + (["--repo", repo] if repo else []), prog=gh, text=True, encoding="utf-8",
                         errors="replace", timeout=120)
    except (OSError, subprocess.SubprocessError) as exc:
        raise GhError("could not run gh: %s" % exc) from exc
    if proc.returncode != 0:
        raise GhError("gh %s failed (%d): %s" % (" ".join(args[:2]), proc.returncode, (proc.stderr or proc.stdout).strip()[:200]))
    try:
        return json.loads(proc.stdout or "null")
    except json.JSONDecodeError as exc:
        raise GhError("gh %s returned invalid JSON: %s" % (" ".join(args[:2]), exc)) from exc


def pr_list(repo: str | None, *, head: str | None = None, base: str | None = None) -> list[dict]:
    fields = PR_FIELDS + (",headRefName" if base else "")
    args = ["pr", "list", "--state", "all", "--limit", MAX_PRS, "--json", fields]
    args += ["--head", head] if head else ["--base", base]
    data = gh_json(args, repo)
    if not isinstance(data, list):
        raise GhError("gh pr list did not return a list")
    return data


def open_prs(repo: str | None, *, head: str | None = None, base: str | None = None) -> list[dict]:
    """The open pull requests with this head or into this base."""
    args = ["pr", "list", "--state", "open", "--limit", MAX_PRS, "--json", OPEN_FIELDS]
    args += ["--head", head] if head else ["--base", base]
    data = gh_json(args, repo)
    if not isinstance(data, list):
        raise GhError("gh pr list did not return a list")
    return [p for p in data if isinstance(p, dict) and p.get("state", "OPEN") == "OPEN"
            and (head is None or p.get("headRefName", head) == head)
            and (base is None or p.get("baseRefName", base) == base)]


def gh_close(number: int, delete_branch: bool, repo: str | None) -> str | None:
    """Close one pull request. Never with a comment (D406). None on success, else the error."""
    gh = forge.which()
    if gh is None:
        return "gh is not installed"
    args = ["pr", "close", str(number)] + (["--delete-branch"] if delete_branch else [])
    try:
        proc = forge.run(args + (["--repo", repo] if repo else []), prog=gh, text=True, encoding="utf-8",
                         errors="replace", timeout=120)
    except (OSError, subprocess.SubprocessError) as exc:
        return "could not run gh: %s" % exc
    if proc.returncode != 0:
        return "gh pr close failed (%d): %s" % (proc.returncode, (proc.stderr or proc.stdout).strip()[:200])
    return None


# --------------------------------------------------------------------------
# state
# --------------------------------------------------------------------------

@dataclass
class Verdict:
    finished: bool
    reason: str = ""
    safe: list[str] = field(default_factory=list)  # merged head shas: a tip at or below one is not lost
    cannot_classify: bool = False  # gh is missing or failed: no verdict, nothing is deleted
    needs_gh: bool = False  # not finished, but its upstream is gone: gh would settle it


@dataclass
class Worktree:
    path: str
    branch: str | None  # short name; None when detached or bare
    locked: bool
    prunable: bool
    main: bool


@dataclass
class Row:
    branch: str
    status: str = ""  # deleted | would delete | kept | failed
    detail: str = ""
    removed: list[str] = field(default_factory=list)


class Ctx:
    def __init__(self, root: Path, remote: str, repo: str | None, default: str, protected: set[str], dry: bool):
        self.root, self.remote, self.repo, self.default = root, remote, repo, default
        self.protected, self.dry = protected, dry
        self.verdicts: dict[str, Verdict] = {}
        self.remote_heads: dict[str, str] | None = {}
        self.result_refs: set[str] = set()
        self.keep_globs: list[str] = []  # cleanup.keep_branches of .delivery/config.json
        self.linked: set[str] | None = None  # branches an artifact links to (read once)

    def git(self, args: list[str], **kw):
        return dc.run_git(args, cwd=self.root, check=False, **kw)


# --------------------------------------------------------------------------
# classification
# --------------------------------------------------------------------------

def ensure_object(ctx: Ctx, sha: str, number: int | None) -> None:
    """Best effort: a squash-merged pull request's head may be a commit no branch
    holds any more; GitHub keeps it at refs/pull/N/head."""
    if sha and dc.rev(sha, ctx.root) is None and number:
        ctx.git(["fetch", "--quiet", ctx.remote, "refs/pull/%d/head" % number])


def contained(ctx: Ctx, tip: str, safe: list[str]) -> bool:
    return any(tip == s or dc.is_ancestor(tip, s, ctx.root) for s in safe)


def assess(ctx: Ctx, branch: str, depth: int = 0) -> Verdict:
    if branch in ctx.verdicts:
        return ctx.verdicts[branch]
    v = _assess(ctx, branch, depth)
    ctx.verdicts[branch] = v
    return v


def _assess(ctx: Ctx, branch: str, depth: int) -> Verdict:
    if branch in ctx.protected:
        return Verdict(False, "default branch")
    try:
        prs = pr_list(ctx.repo, head=branch)
    except GhError as exc:
        return Verdict(False, "cannot classify (%s)" % exc, cannot_classify=True)
    if not prs:
        return Verdict(False, "no pull request")
    opened = [p for p in prs if p.get("state") == "OPEN"]
    if opened:
        return Verdict(False, "open pull request #%s" % opened[0].get("number"))
    merged = [p for p in prs if p.get("state") == "MERGED"]
    if merged:
        for p in merged:
            ensure_object(ctx, p.get("headRefOid") or "", p.get("number"))
        return Verdict(True, "pull request #%s merged" % merged[0].get("number"),
                       [p["headRefOid"] for p in merged if p.get("headRefOid")])
    if depth < 5:  # (b): closed because its integration branch was merged and deleted
        for p in prs:
            base, sha = p.get("baseRefName") or "", p.get("headRefOid") or ""
            if not base or base == branch or base in ctx.protected or not sha:
                continue
            bv = assess(ctx, base, depth + 1)
            if not bv.finished:
                continue
            ensure_object(ctx, sha, p.get("number"))
            targets = list(bv.safe)
            tip = (ctx.remote_heads or {}).get(base)
            if tip:
                targets.append(tip)
            if contained(ctx, sha, targets):
                return Verdict(True, "pull request #%s closed into finished %s" % (p.get("number"), base), [sha])
    return Verdict(False, "pull requests closed without merging (%s)"
                   % ", ".join("#%s" % p.get("number") for p in prs))


def assess_joined(ctx: Ctx, branch: str, number: int, head: str) -> Verdict:
    """A branch whose tip lies inside the merged pull request's head is finished unless
    it has an open pull request; a gh error keeps it."""
    try:
        prs = pr_list(ctx.repo, head=branch)
    except GhError as exc:
        return Verdict(False, "cannot classify the joined branch (%s)" % exc, cannot_classify=True)
    still_open = [p for p in prs if p.get("state") == "OPEN"]
    if still_open:
        return Verdict(False, "open pull request #%s" % still_open[0].get("number"))
    return Verdict(True, "joined into pull request #%d" % number, [head])


def upstream_gone(ctx: Ctx, branch: str) -> bool | None:
    """Has `branch` an upstream that is no longer on the remote? None: cannot tell."""
    merge = dc.git(["config", "branch.%s.merge" % branch], cwd=ctx.root, check=False)
    remote = dc.git(["config", "branch.%s.remote" % branch], cwd=ctx.root, check=False)
    if not merge or remote != ctx.remote or ctx.remote_heads is None:
        return None if ctx.remote_heads is None else False
    return merge.removeprefix("refs/heads/") not in ctx.remote_heads


def assess_local(ctx: Ctx, branch: str) -> Verdict:
    """Local mode. A pull request decides, so without a working gh nothing is ever
    finished here: a branch whose upstream is gone is only reported, as one that
    gh would have to confirm."""
    if gh_available():
        v = assess(ctx, branch)
        if not v.cannot_classify:
            return v
        why = v.reason
    else:
        if branch in ctx.protected:
            return Verdict(False, "default branch")
        why = "cannot classify (gh is not installed)"
    if upstream_gone(ctx, branch):
        return Verdict(False, NEEDS_GH, cannot_classify=True, needs_gh=True)
    return Verdict(False, why + " and its upstream is not gone", cannot_classify=True)


def scaffolding_verdict(ctx: Ctx, branch: str, v: Verdict, local_branches: list[str]) -> tuple[Verdict | None, str | None]:
    """A branch gh has no pull request for (or cannot classify) and that holds nothing
    the default branch on the remote lacks is scaffolding: finished. Returns
    (verdict, None) when it is, (None, reason) when it is a candidate with commits
    of its own, (None, None) when the rule does not apply."""
    if branch in ctx.protected or branch not in local_branches or v.finished:
        return None, None
    if not (v.cannot_classify or v.reason == "no pull request"):
        return None, None
    if ctx.remote_heads is None or branch in ctx.remote_heads or branch in ctx.result_refs:
        return None, None  # on the remote (or the remote cannot be read): an ordinary branch
    base = "%s/%s" % (ctx.remote, ctx.default)
    if dc.rev("refs/remotes/" + base, ctx.root) is None:
        return None, None
    p = ctx.git(["rev-list", "--count", "refs/remotes/%s..refs/heads/%s" % (base, branch)])
    if p.returncode != 0 or not p.stdout.strip().isdigit():
        return None, None
    if int(p.stdout.strip()) > 0:
        return None, "commits not on %s" % ctx.default
    return Verdict(True, "scaffolding branch: no commits outside %s" % base), None


# --------------------------------------------------------------------------
# stale push-check folders
# --------------------------------------------------------------------------

def pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        import ctypes
        k32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
        h = k32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return k32.GetLastError() == 5  # access denied: it exists
        try:
            code = ctypes.c_ulong()
            return bool(k32.GetExitCodeProcess(h, ctypes.byref(code))) and code.value == 259  # STILL_ACTIVE
        finally:
            k32.CloseHandle(h)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except OSError:
        return True  # PermissionError: it exists
    return True


def links_in(path: Path) -> list[Path]:
    """Every symlink or junction inside `path`, found without following any."""
    found: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(path):
        keep = []
        for name in dirnames:
            full = Path(dirpath) / name
            if fg.is_link(full):
                found.append(full)
            else:
                keep.append(name)
        dirnames[:] = keep
        found += [Path(dirpath) / n for n in filenames if os.path.islink(Path(dirpath) / n)]
    return found


def sweep_push_check(ctx: Ctx) -> list[Row]:
    base = ctx.root / fg.PUSH_CHECK_DIR
    if not base.is_dir():
        return []
    rows: list[Row] = []
    for entry in sorted(base.iterdir(), key=lambda e: e.name):
        row = Row("push-check " + entry.name)
        rows.append(row)
        _, _, suffix = entry.name.rpartition("-")
        if not suffix.isdigit():
            row.status, row.detail = "kept", "name is not <sha12>-<pid>"
            continue
        if pid_alive(int(suffix)):
            row.status, row.detail = "kept", "process %s is running" % suffix
            continue
        if ctx.dry:
            row.status = "would delete"
            continue
        # the links come off first, and nothing is removed unless none is left
        links = [entry] if fg.is_link(entry) else links_in(entry)
        stuck = [lk for lk in links if not fg.remove_link(lk)]
        if stuck or (not fg.is_link(entry) and entry.is_dir() and links_in(entry)):
            row.status, row.detail = "kept", "could not remove the link %s" % dc.posix(stuck[0] if stuck else entry)
            continue
        if entry.is_dir():
            fg.remove_worktree(ctx.root, entry, [])  # git worktree remove --force, else the folder itself
            ctx.git(["worktree", "prune"])
        if os.path.lexists(entry):
            row.status, row.detail = "failed", "could not remove %s" % dc.posix(entry)
        else:
            row.status = "deleted"
    try:
        base.rmdir()
    except OSError:
        pass
    return rows


# --------------------------------------------------------------------------
# remote and local actions
# --------------------------------------------------------------------------

def push_delete(ctx: Ctx, ref: str) -> str | None:
    """Delete one remote ref. None on success, else the error."""
    p = ctx.git(["push", "--quiet", "--no-verify", ctx.remote, "--delete", ref])
    if p.returncode == 0 or "remote ref does not exist" in p.stderr:
        return None
    # a workflow may have deleted it between our listing and this push: gone is deleted
    look = ctx.git(["ls-remote", ctx.remote, ref])
    if look.returncode == 0 and not look.stdout.strip():
        return None
    return p.stderr.strip().splitlines()[-1] if p.stderr.strip() else "push failed"


def delete_remote(ctx: Ctx, branch: str, row: Row) -> None:
    """Delete the remote branch, its gate-result ref and its pass records. RuntimeError on failure."""
    heads = ctx.remote_heads or {}
    for ref, here in (("refs/heads/" + branch, branch in heads),
                      (dc.RESULT_REF_PREFIX + branch, branch in ctx.result_refs)):
        if not here:
            continue
        if not ctx.dry:
            err = push_delete(ctx, ref)
            if err:
                raise RuntimeError("could not delete %s: %s" % (ref, err))
        row.removed.append("remote branch" if ref.startswith("refs/heads/") else "gate-result ref")
        if ref.startswith("refs/heads/") and not ctx.dry and pass_records is not None:
            n, perr = pass_records.drop_branch(ctx.root, ctx.remote, pass_records.RECORDS_BRANCH, branch)
            if n:
                row.removed.append("%d pass record(s)" % n)
            if perr:
                dc.eprint("cleanup: warning: pass records of %s not removed: %s" % (branch, perr))


def list_worktrees(ctx: Ctx) -> list[Worktree]:
    out = dc.git(["worktree", "list", "--porcelain"], cwd=ctx.root, check=False)
    trees: list[Worktree] = []
    for block in out.split("\n\n"):
        info: dict[str, str] = {}
        for line in block.splitlines():
            key, _, val = line.partition(" ")
            info[key] = val
        if "worktree" not in info:
            continue
        ref = info.get("branch", "")
        trees.append(Worktree(
            path=info["worktree"],
            branch=ref.removeprefix("refs/heads/") if ref.startswith("refs/heads/") else None,
            locked="locked" in info,
            prunable="prunable" in info,
            main=not trees,
        ))
    return trees


def same_path(a: str, b: str | Path) -> bool:
    return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(str(b)))


def local_tip_ok(ctx: Ctx, tip: str, v: Verdict) -> bool:
    if contained(ctx, tip, v.safe):
        return True
    p = ctx.git(["for-each-ref", "--contains", tip, "--count=1", "--format=%(refname)", "refs/remotes/%s/" % ctx.remote])
    return bool(p.stdout.strip())


def clean_local(ctx: Ctx, branch: str, v: Verdict, trees: list[Worktree], row: Row) -> str | None:
    """Remove the worktrees and the local branch. Returns why something was kept."""
    tip = dc.rev("refs/heads/" + branch, ctx.root)
    mine = [w for w in trees if w.branch == branch]
    if tip is None and not mine:
        return None
    if tip is not None and not local_tip_ok(ctx, tip, v):
        return "commits not on the remote or in the merged pull request"
    live = [w for w in mine if not w.prunable]
    for w in live:
        if w.main:
            return "checked out in the main working tree"
        if same_path(w.path, ctx.root):
            return "checked out in the working tree this runs in"
    for w in live:
        if dc.git(["status", "--porcelain", "--untracked-files=normal"], cwd=w.path, check=False):
            return "worktree %s has uncommitted changes" % dc.posix(w.path)
    for w in live:
        if ctx.dry:
            row.removed.append("worktree %s" % dc.posix(w.path))
            continue
        cmd = ["worktree", "remove"] + (["--force", "--force"] if w.locked else []) + [w.path]
        p = ctx.git(cmd)
        if p.returncode != 0:
            raise RuntimeError("git worktree remove %s: %s" % (dc.posix(w.path), p.stderr.strip()))
        row.removed.append("worktree %s" % dc.posix(w.path))
    if tip is not None:
        if not ctx.dry:
            if len(live) < len(mine):  # a worktree whose directory vanished still holds the branch
                ctx.git(["worktree", "prune"])
            p = ctx.git(["branch", "-D", branch])
            if p.returncode != 0:
                raise RuntimeError("git branch -D %s: %s" % (branch, p.stderr.strip()))
        row.removed.append("local branch")
    return None


# --------------------------------------------------------------------------
# fresh branches (DL99)
# --------------------------------------------------------------------------

def branch_born(ctx: Ctx, branch: str) -> int | None:
    """When the branch began, in epoch seconds: the commit time of its first commit
    not on <remote>/<default>; with none, the newer of its tip commit and its creation
    in the reflog. None when it cannot be told."""
    base = "refs/remotes/%s/%s" % (ctx.remote, ctx.default)
    ref = "refs/heads/" + branch
    if dc.rev(base, ctx.root) is not None:
        p = ctx.git(["log", "--reverse", "--format=%ct", "%s..%s" % (base, ref)])
        lines = [x for x in p.stdout.split() if x.isdigit()] if p.returncode == 0 else []
        if lines:
            return int(lines[0])
    times = []
    p = ctx.git(["log", "-1", "--format=%ct", ref])
    if p.returncode == 0 and p.stdout.strip().isdigit():
        times.append(int(p.stdout.strip()))
    p = ctx.git(["reflog", "show", "--format=%ct", ref])
    if p.returncode == 0:
        made = [x for x in p.stdout.split() if x.isdigit()]
        if made:
            times.append(int(made[-1]))  # the oldest reflog entry is the creation
    return max(times) if times else None


def running_agent_branches(root: Path) -> set[str]:
    """Branches of agents the ledger says are running. Read only; a missing or
    unreadable ledger gives the empty set."""
    try:
        led = json.loads((root / ".delivery" / "ledger.json").read_text(encoding="utf-8"))
        return {a["branch"] for a in led.get("agents", [])
                if isinstance(a, dict) and a.get("state") == "running" and a.get("branch")}
    except (OSError, ValueError, AttributeError, TypeError):
        return set()


def fresh_reason(ctx: Ctx, branch: str, since: int, running: set[str]) -> str | None:
    born = branch_born(ctx, branch)
    if born is not None and born > since:
        return "created after the join started"
    if branch in running:
        return "a running agent in the ledger works on it"
    return None


# --------------------------------------------------------------------------
# close and sweep (DL448)
# --------------------------------------------------------------------------

def read_config(root: Path) -> dict:
    try:
        data = json.loads((root / ".delivery" / "config.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def config_keep_branches(root: Path) -> list[str]:
    """`cleanup.keep_branches` of .delivery/config.json: exact names or `*` globs."""
    section = read_config(root).get("cleanup")
    keep = section.get("keep_branches") if isinstance(section, dict) else None
    return [k for k in keep if isinstance(k, str) and k] if isinstance(keep, list) else []


def artifact_links(root: Path) -> set[str]:
    """Every name (and each of its `/` prefixes) that a file under docs/project/ or
    .claude/artifacts-publish/ links as `refs/heads/<name>` or `/tree/<name>`."""
    found: set[str] = set()
    for rel in ARTIFACT_DIRS:
        base = root / rel
        if not base.is_dir():
            continue
        for dirpath, _dirs, files in os.walk(base):
            for name in files:
                try:
                    text = (Path(dirpath) / name).read_bytes().decode("utf-8", errors="ignore")
                except OSError:
                    continue
                for m in LINK_RE.finditer(text):
                    parts = m.group(1).strip("/.").split("/")
                    for i in range(1, len(parts) + 1):
                        found.add("/".join(parts[:i]))
    return found


def keep_reason(ctx: Ctx, branch: str) -> str | None:
    """Why a branch is on the keep list, or None."""
    if branch in ctx.protected or branch == ctx.default:
        return "default branch"
    if branch == "ci-pass-records" or (pass_records is not None and branch == pass_records.RECORDS_BRANCH):
        return "keep list: pass records"
    for pat in ctx.keep_globs:
        if branch == pat or fnmatch.fnmatchcase(branch, pat):
            return "keep list: %s" % pat
    if ctx.linked is None:
        ctx.linked = artifact_links(ctx.root)
    if branch in ctx.linked:
        return "keep list: an artifact links to it"
    return None


def task_states(root: Path) -> dict[str, str] | None:
    """Task ID -> status from the project record; None when it is missing or unreadable."""
    try:
        data = json.loads((root / REGISTRY).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    tasks = data.get("tasks") if isinstance(data, dict) else None
    if not isinstance(tasks, list):
        return None
    return {t["id"]: str(t.get("status", "")) for t in tasks
            if isinstance(t, dict) and isinstance(t.get("id"), str)}


def not_on_default(ctx: Ctx, branch: str) -> int | None:
    """How many files of `branch` (on the remote) differ from the default branch: 0 when its
    changes are there (no diff, or a squash merge brought every changed path over). None:
    it cannot be told, which counts as not on the default branch."""
    d = "refs/remotes/%s/%s" % (ctx.remote, ctx.default)
    b = "refs/remotes/%s/%s" % (ctx.remote, branch)
    if dc.rev(d, ctx.root) is None or dc.rev(b, ctx.root) is None:
        return None
    if ctx.git(["diff", "--quiet", d, b]).returncode == 0:
        return 0
    p = ctx.git(["diff", "--name-only", "-z", "%s...%s" % (d, b)])
    if p.returncode != 0:
        return None
    differ = 0
    for path in [x for x in p.stdout.split("\0") if x]:
        ours = ctx.git(["rev-parse", "--verify", "--quiet", "%s:%s" % (b, path)]).stdout.strip()
        theirs = ctx.git(["rev-parse", "--verify", "--quiet", "%s:%s" % (d, path)]).stdout.strip()
        if ours != theirs:
            differ += 1
    return differ


def close_prs(ctx: Ctx, prs: list[dict], rows: list[Row]) -> tuple[dict[str, str], bool]:
    """Close each pull request with --delete-branch (without it when the head is on the keep
    list). Returns ({closed head branch: its head sha}, every close worked)."""
    closed: dict[str, str] = {}
    ok = True
    for p in prs:
        number, headname = p.get("number"), p.get("headRefName") or ""
        if not isinstance(number, int):
            continue
        keep = keep_reason(ctx, headname) if headname else "no head branch"
        row = Row(headname or "pr-%d" % number)
        rows.append(row)
        if ctx.dry:
            row.status = "would close pr #%d" % number
            row.detail = "branch kept: %s" % keep if keep else "and delete the branch"
            if not keep:
                closed[headname] = p.get("headRefOid") or ""
            continue
        err = gh_close(number, not keep, ctx.repo)
        if err:
            row.status, row.detail = "kept", "pull request #%d not closed: %s" % (number, err)
            ok = False
            continue
        row.status = "pr #%d closed" % number
        row.detail = "branch kept: %s" % keep if keep else "branch deleted"
        if not keep:
            closed[headname] = p.get("headRefOid") or ""
    return closed, ok


def close_merged_head(ctx: Ctx, head_branch: str, rows: list[Row]) -> dict[str, str]:
    """Item 1: close the open pull requests into the merged pull request's head branch."""
    if not head_branch or head_branch in ctx.protected:
        return {}
    try:
        prs = open_prs(ctx.repo, base=head_branch)
    except GhError as exc:
        rows.append(Row(head_branch, "kept", "open pull requests into it not read: %s" % exc))
        return {}
    closed, _ = close_prs(ctx, prs, rows)
    return closed


def sweep(ctx: Ctx, skip: set[str]) -> list[Row]:
    """Remove remote branches of Live tasks with no open pull request and of Dropped tasks.
    Returns the rows it made; a branch in `skip` was settled already."""
    states = task_states(ctx.root)
    if states is None:
        dc.eprint("cleanup: sweep: no project record (%s); nothing swept" % REGISTRY.as_posix())
        return []
    made: list[Row] = []
    for branch in sorted(set(ctx.remote_heads or {}) - skip):
        if branch in ctx.protected or branch == ctx.default:
            continue
        m = TASK_RE.match(branch)
        status = states.get(m.group(0)) if m else None
        if status not in SWEEP_STATES:
            continue  # not ours to judge: no row (a plain run reports it already)
        why = keep_reason(ctx, branch)
        if why:
            made.append(Row(branch, "kept", why))
            continue
        try:
            own = open_prs(ctx.repo, head=branch)
            into = open_prs(ctx.repo, base=branch)
        except GhError as exc:
            made.append(Row(branch, "kept", "cannot classify (%s)" % exc))
            continue
        if own and status == "Live":
            made.append(Row(branch, "kept", "open pull request #%s" % own[0].get("number")))
            continue
        if into:
            n = not_on_default(ctx, branch)
            if n != 0:
                made.append(Row(branch, "kept", "%s file(s) not on %s; pull request(s) %s stay"
                                % ("?" if n is None else n, ctx.default,
                                   ", ".join("#%s" % p.get("number") for p in into))))
                continue
            _, ok = close_prs(ctx, into, made)
            if not ok:
                made.append(Row(branch, "kept", "a pull request into it was not closed"))
                continue
        if own:  # Dropped: closing its pull request deletes the branch
            close_prs(ctx, own, made)
            continue
        row = Row(branch)
        made.append(row)
        try:
            delete_remote(ctx, branch, row)
            row.status = "would delete" if ctx.dry else "deleted"
            row.detail = "task %s" % status
        except RuntimeError as exc:
            row.status, row.detail = "failed", str(exc)
    return made


# --------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------

def default_branch(root: Path, remote: str) -> str:
    try:
        return dc.load_gate(root)["default_branch"]
    except dc.DeliveryError:
        ref = dc.git(["symbolic-ref", "--quiet", "--short", "refs/remotes/%s/HEAD" % remote], cwd=root, check=False)
        return ref.split("/", 1)[1] if "/" in ref else "main"


def ls_remote(ctx: Ctx) -> None:
    p = ctx.git(["ls-remote", ctx.remote, "refs/heads/*", "refs/gate-results/*"])
    if p.returncode != 0:
        ctx.remote_heads = None
        return
    ctx.remote_heads = {}
    for line in p.stdout.splitlines():
        sha, _, ref = line.partition("\t")
        if ref.startswith("refs/heads/"):
            ctx.remote_heads[ref[len("refs/heads/"):]] = sha
        elif ref.startswith(dc.RESULT_REF_PREFIX):
            ctx.result_refs.add(ref[len(dc.RESULT_REF_PREFIX):])
    sym = ctx.git(["ls-remote", "--symref", ctx.remote, "HEAD"])
    for line in sym.stdout.splitlines():
        if line.startswith("ref: "):
            ctx.protected.add(line.split()[1].removeprefix("refs/heads/"))


def pre_merge_base(ctx: Ctx, head: str, default_ref: str) -> str | None:
    """The default branch just before `head` was merged into it with a merge commit: the
    first parent of the first-parent merge whose second parent is `head`; None if none."""
    out = dc.git(["rev-list", "--first-parent", "--merges", "--parents", "-n", "500", default_ref],
                 cwd=ctx.root, check=False) or ""
    for line in out.splitlines():
        shas = line.split()
        if len(shas) >= 3 and shas[2] == head:
            return shas[1]
    return None


def joined_of(ctx: Ctx, head: str, train: list[str], local_branches: list[str],
              do_remote: bool, do_local: bool) -> list[str]:
    """Branches (other than the train's and the default branch) whose every tip is an
    ancestor of `head`, the merged pull request's head commit, and not of the default
    branch on the remote (a branch with no work of its own is not a joined branch)."""
    if not head or dc.rev(head, ctx.root) is None:
        return []
    default_ref = "refs/remotes/%s/%s" % (ctx.remote, ctx.default)
    # A train merged with a merge commit puts every joined branch on the default branch, so
    # "no work of its own" is judged against the default branch as it was just before that
    # merge (the merge commit's first parent); a squash merge leaves the tip as it is.
    before = pre_merge_base(ctx, head, default_ref)
    if before:
        default_ref = before
    has_default = dc.rev(default_ref, ctx.root) is not None
    found = []
    names = set(local_branches if do_local else []) | set((ctx.remote_heads or {}) if do_remote else [])
    for name in sorted(names - ctx.protected - set(train)):
        tips = []
        if do_local and name in local_branches:
            tips.append(dc.rev("refs/heads/" + name, ctx.root))
        if do_remote and name in (ctx.remote_heads or {}):
            tips.append(ctx.remote_heads[name])
        if not tips or any(tip is None for tip in tips):
            continue
        if all(tip == head or dc.is_ancestor(tip, head, ctx.root) for tip in tips) and not (
                has_default and any(dc.is_ancestor(tip, default_ref, ctx.root) for tip in tips)):
            found.append(name)
    return found


def train_of(ctx: Ctx, number: int) -> tuple[list[str], str]:
    """The merged pull request N's head branch and every branch whose pull request
    had one of the train's branches as base. Refuses unless N is merged into the default branch."""
    try:
        pr = gh_json(["pr", "view", str(number), "--json", "number,state,headRefName,baseRefName,headRefOid"], ctx.repo)
    except GhError as exc:
        raise dc.DeliveryError("cannot read pull request #%d: %s" % (number, exc))
    if not isinstance(pr, dict) or pr.get("state") != "MERGED":
        raise dc.DeliveryError("pull request #%d is not merged; nothing to clean up" % number)
    if pr.get("baseRefName") != ctx.default:
        raise dc.DeliveryError("pull request #%d was merged into '%s', not the default branch '%s'; "
                               "a train is removed only when its ready pull request lands on the default branch"
                               % (number, pr.get("baseRefName"), ctx.default))
    train, queue = [], [pr["headRefName"]]
    while queue:
        name = queue.pop(0)
        if name in train:
            continue
        train.append(name)
        try:
            children = pr_list(ctx.repo, base=name)
        except GhError as exc:
            raise dc.DeliveryError("cannot list the pull requests into '%s': %s" % (name, exc))
        queue += [c["headRefName"] for c in children if c.get("headRefName")]
    head = pr.get("headRefOid") or ""
    ensure_object(ctx, head, number)
    return [b for b in train if b not in ctx.protected], head


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="cleanup.py", description=__doc__.split("\n\n")[0])
    ap.add_argument("--pr", type=int, metavar="N", help="only the train of this merged pull request")
    ap.add_argument("--remote", default="origin")
    ap.add_argument("--local", action="store_true", help="local branches and worktrees only")
    ap.add_argument("--remote-only", action="store_true", help="the remote only (what CI runs)")
    ap.add_argument("--dry-run", action="store_true", help="say what would be removed; remove nothing")
    ap.add_argument("--json", action="store_true", help="print the rows as JSON")
    ap.add_argument("--delivery-log", action="store_true",
                    help="with --pr: append the delivery log to the release notes (creates a train tag and Release; "
                         "off by default, or set cleanup.delivery_log in .delivery/config.json)")
    ap.add_argument("--no-delivery-log", action="store_true",
                    help="with --pr: never append the delivery log, even when the config turns it on")
    ap.add_argument("--keep-fresh-since", type=int, metavar="EPOCH",
                    help="keep a local branch born after EPOCH or with a running agent in the ledger (join passes its start)")
    ap.add_argument("--sweep", action="store_true",
                    help="also remove remote branches of Live tasks with no open pull request and of Dropped tasks "
                         "(--pr N does this too; cleanup.keep_branches in .delivery/config.json keeps names or globs)")
    ap.add_argument("--repo", metavar="OWNER/NAME", help="repository for gh (default: the current one)")
    return ap


def config_delivery_log(root: Path) -> bool:
    """`cleanup.delivery_log` of .delivery/config.json; false when missing or unreadable."""
    section = read_config(root).get("cleanup")
    return isinstance(section, dict) and section.get("delivery_log") is True


def delivery_log_wanted(args: argparse.Namespace, root: Path | None = None) -> bool:
    """The delivery log (a train tag and Release) is written only on request: --delivery-log, or the config."""
    if args.pr is None or args.dry_run or args.no_delivery_log:
        return False
    return bool(args.delivery_log or (root is not None and config_delivery_log(root)))


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.local and args.remote_only:
        raise dc.DeliveryError("--local and --remote-only exclude each other")

    root = dc.repo_root()
    if args.remote not in dc.remotes(root):
        raise dc.DeliveryError("remote '%s' not found" % args.remote)
    do_remote, do_local = not args.local, not args.remote_only
    default = default_branch(root, args.remote)
    ctx = Ctx(root, args.remote, args.repo, default,
              {default} | ({pass_records.RECORDS_BRANCH} if pass_records else set()), args.dry_run)
    ctx.keep_globs = config_keep_branches(root)

    fetch = ["fetch", "--quiet"] + ([] if args.dry_run else ["--prune"]) + [args.remote]
    if ctx.git(fetch).returncode != 0:
        dc.eprint("cleanup: warning: git fetch failed; deciding from what is local")
    ls_remote(ctx)
    if ctx.remote_heads is None and do_remote:
        raise dc.DeliveryError("cannot list the branches on remote '%s'" % args.remote)
    heads = ctx.remote_heads or {}

    local_branches = [b for b in dc.git(["for-each-ref", "--format=%(refname:short)", "refs/heads/"], cwd=root).splitlines() if b]
    joined: set[str] = set()
    log_info = None
    pr_head = pr_branch = ""
    ci_refs: set[str] = set()
    if args.pr is not None:
        candidates, pr_head = train_of(ctx, args.pr)
        pr_branch = candidates[0] if candidates else "pr-%d" % args.pr
        joined = set(joined_of(ctx, pr_head, candidates, local_branches, do_remote, do_local))
        candidates += sorted(joined)
        # the manual CI runs of agent_ci.py: <ci_prefix><task> for every <branch_prefix><task>-... branch
        acfg = agent_ci.settings() if agent_ci else None
        ci_refs = {agent_ci.ci_branch(c, acfg) for c in candidates if c.startswith(acfg["branch_prefix"])} if acfg else set()
        candidates += sorted(r for r in ci_refs if r in heads and r not in candidates)
    else:
        names = set()
        if do_remote:
            names |= set(heads) | ctx.result_refs
        if do_local:
            names |= set(local_branches)
        candidates = sorted(names - ctx.protected)

    # The delivery log is collected now, while the branches (and their commit times) still
    # exist, and written to the release notes after the deletions. Best effort, never fatal.
    log_tips: dict[str, str] = {}
    want_log = delivery_log_wanted(args, root)
    if want_log:
        for name in candidates:
            tip = heads.get(name) or dc.rev("refs/heads/" + name, root)
            if tip:
                log_tips[name] = tip
        if pr_head and not any(t == pr_head for t in log_tips.values()):
            log_tips.setdefault(pr_branch, pr_head)
        try:
            log_info = dlog.collect(root, args.repo, args.pr, log_tips)
        except Exception as exc:  # noqa: BLE001
            dc.eprint("cleanup: warning: delivery log not collected: %s" % exc)
            log_info = None

    trees = list_worktrees(ctx) if do_local else []
    running = running_agent_branches(root) if args.keep_fresh_since is not None else set()
    rows: list[Row] = []
    if args.pr is not None and do_remote:
        # DL448: the drafts into the merged head stay open after a squash merge; close them,
        # and their head branches are finished with the commit the pull request had
        for name, sha in close_merged_head(ctx, pr_branch, rows).items():
            if name and name not in ctx.protected:
                ctx.verdicts[name] = Verdict(True, "pull request into %s closed" % pr_branch, [sha] if sha else [])
                if name not in candidates:
                    candidates.append(name)
    for branch in candidates:
        row = Row(branch)
        rows.append(row)
        local_here = do_local and (branch in local_branches or any(w.branch == branch for w in trees))
        remote_here = do_remote and (branch in heads or branch in ctx.result_refs)
        # a branch only a local-mode run can see may be classified without gh
        if branch in ci_refs:
            v = Verdict(True, "manual CI run ref", safe=[heads[branch]])
        elif branch in joined:
            v = assess_joined(ctx, branch, args.pr, pr_head)
        else:
            v = assess_local(ctx, branch) if (args.local or (local_here and not remote_here)) else assess(ctx, branch)
        if do_local and args.pr is None:
            sv, commits_why = scaffolding_verdict(ctx, branch, v, local_branches)
            if sv is not None:
                v = sv
            elif commits_why and not v.needs_gh:
                v = Verdict(False, "%s (%s)" % (commits_why, v.reason), cannot_classify=v.cannot_classify)
        if v.needs_gh:
            row.status, row.detail = "would delete", NEEDS_GH  # listed, never done
            continue
        if not v.finished:
            row.status, row.detail = "kept", v.reason
            continue
        tip = heads.get(branch)
        if do_remote and tip and not contained(ctx, tip, v.safe):
            row.status, row.detail = "kept", "commits on the remote after the merged pull request"
            continue
        verb = "would delete" if ctx.dry else "deleted"
        try:
            if do_remote:
                delete_remote(ctx, branch, row)
            if do_local and args.keep_fresh_since is not None and branch in local_branches:
                fresh = fresh_reason(ctx, branch, args.keep_fresh_since, running)
                if fresh:
                    row.status, row.detail = "kept", fresh
                    dc.eprint("cleanup: skipped %s: %s" % (branch, fresh))
                    continue
            if do_local:
                why = clean_local(ctx, branch, v, trees, row)
                if why:
                    row.status, row.detail = "kept", why
                    continue
            row.status = verb
            if not row.removed:
                row.detail = "already gone"
        except RuntimeError as exc:
            row.status, row.detail = "failed", str(exc)

    if do_remote and (args.pr is not None or args.sweep):
        settled = {r.branch for r in rows if r.status != "kept"}
        swept = sweep(ctx, settled)
        seen = {r.branch for r in swept}  # the sweep's row replaces a plain "kept" row
        rows = [r for r in rows if not (r.status == "kept" and r.branch in seen)] + swept

    if want_log and log_info is not None:
        try:
            dlog.write_release(root, args.repo, log_info, log_info["rows"], False)
        except Exception as exc:  # noqa: BLE001
            dc.eprint("cleanup: warning: delivery log not published: %s" % exc)

    if do_local:
        rows += sweep_push_check(ctx)
    if do_local and not ctx.dry:
        ctx.git(["worktree", "prune"])

    if args.json:
        print(json.dumps([{"branch": r.branch, "status": r.status, "detail": r.detail, "removed": r.removed}
                          for r in rows], indent=2))
    else:
        for r in rows:
            done = "removed: " + ", ".join(r.removed) if r.removed else ""
            if r.status in ("kept", "failed"):
                text = "%s: %s" % (r.status, r.detail) + ("  [%s]" % done if done else "")
            elif r.detail == NEEDS_GH:
                text = "%s (%s)" % (r.status, r.detail)
            else:
                text = r.status + "  (%s)" % (done[len("removed: "):] if done else r.detail)
            print("%s  %s" % (r.branch, text))
        if not rows:
            print("cleanup: nothing to consider")
    failed = any(r.status == "failed" for r in rows)
    if args.pr is not None and not args.dry_run and not failed:
        dc.ledger_record(root, "train_state", pr=args.pr, state="cleaned", by="cleanup.py")
        # DL127: the agents of the shipped train's cargo are finished; close them (agent-done) so none stays "running"
        dc.ledger_record(root, "agents_done", pr=args.pr, branches=sorted(candidates), by="cleanup.py")
    return dc.EXIT_FAIL if failed else dc.EXIT_OK


if __name__ == "__main__":
    dc.main_guard(main)
