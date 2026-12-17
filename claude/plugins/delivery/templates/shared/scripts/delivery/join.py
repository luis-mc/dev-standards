#!/usr/bin/env python3
"""Join gated branches into the integration branch (STACKSPEC 13.6).

    join.py --into INTEGRATION BRANCH [BRANCH ...] [--no-gate] [--ci-gate] [--push] [--remote origin]

Runs `cleanup.py --local` (best effort), fetches, checks out INTEGRATION at its
remote head, and for each BRANCH in order:
requires a trusted, passing gate result (a base older than INTEGRATION's head is
fine), then merges it with `git merge --no-ff -m "Join BRANCH"`. A conflict that
touches only a lockfile is resolved by taking INTEGRATION's version and re-running
gate.json's `setup`; any other conflict aborts that merge only (DL111),
and the join goes on with the next branch: every clean merge is kept, each conflicting branch is
skipped and reported with its files ("conflicting" in .delivery/join-result.json). With --push the clean
merges are pushed; without it they stay committed on the local branch. Exit 3. A partial join skips
docs stripping, the gallery rebuild, the light check and the ready pull request text; they run when the
rest is joined. A gate-result refusal stops at once, keeps the earlier clean merges the same way, and
exits with the refusal's code. After the last merge a light check runs on the
joined head (unless --no-gate; or unless the joined tree equals the tree of a joined
branch head whose gate result is trusted for that head and for the base the gate would use,
in which case it is skipped and the output says so): setup (install from the lockfile), then
the typecheck and lint steps of gate.json for the packages the merges touched, then the fast
guards (the pre_push steps of fast_guards.py). It is never a branch gate and never runs the
tests: the ready pull request's CI is the one full suite, so no result is published and a
fix made after a failed check is not re-gated. gate.json picks the steps ("join": true or
false on a step) and may turn the guards off ("join_guards": false). Each step's time is
printed and written to join-result.json ("quick_check"). --push then pushes INTEGRATION.

DL449: after a successful push (full or partial join), the open pull request of each joined branch is closed
(`gh pr close`, no comment, the branch kept for cleanup) and listed in join-result.json ("closed_prs").
A pull request based on the default branch is never closed. A forge failure prints
`join: could not close PR for <branch>: <reason>` and changes neither the exit code nor the push.
Without --push nothing is closed.

--ci-gate (or "ci_gate": true in gate.json; DELIVERYSPEC DL-81, DL-83) is the light join of urgent work at code
push: a branch whose agent's gate is its branch CI run (agent_ci.py) needs no gate result, so it is joined as
soon as its code is pushed; a branch that does have a gate result is still checked. Without the flag nothing changes.

DOCSPEC R10.3: after the last merge, when the luismc-docs plugin is present (found through $LUISMC_DOCS_WORK, the plugin
cache `~/.claude/plugins/cache/*/luismc-docs/<newest>/scripts/`, or the marketplace checkout), join.py runs
`docs_work.py strip --apply` on the joined head (briefs and reports under docs/work/ never reach the default branch),
commits the removal as "Strip temporary agent docs", and saves each report's summary line to
join-result.json ("docs_summaries") and to .delivery/docs-summaries.md for the ready pull request body. Without the
plugin it says so and goes on.

DL128: when a branch to join already contains an older head of another branch in the same call (stacked), the
join stops that branch with "B is stacked on an older A; prefer B's side for files B rewrote" (git merge-base
--is-ancestor), unless B alone carries A (A's head is already in B). DL480: a branch built on the head of a squash-merged PR (refs/pull/N/head, fetched when missing) is carried with
`git rebase --onto <integration> $(git merge-base branch pr-head)`: only its own commits join, and one line says so; if
it cannot decide it merges as before. With --create, a worktree with pnpm-lock.yaml and no node_modules prints that
`pnpm install --frozen-lockfile` is needed; `.delivery/config.json` `join_pnpm_install: true` runs it. DL129: `--into X` with X missing on the remote
stops with the exact command to create it; `--create` pushes origin/<default> as X and goes on. DL543: with `--create`,
an X on the remote that does not contain origin/<default> is started from origin/<default> when X holds nothing more
(a fast-forward); when X has commits origin/<default> lacks, the join refuses with one line that says how to start X fresh. DL135: a failed
light check whose output has an api-mock "unhandled API call" teardown error is reported as a join-interaction
failure. DL140, DL444: the last steps of a join are docs/work strip, docs_index.py build, the next-version gallery
rebuild (design_system.py visuals next-version, when docs/design-system/next-version exists) and docs_check.py
--strict on a detached HEAD of the result (no branch-name exemptions, as CI sees it); it lists the specs with T2
findings. A missing script is skipped with a note. A failing strict check exits 1 and pushes nothing; the joined
branch stays local for the orchestrator to fix. The docs scripts are found in the project's own
claude/plugins/docs/scripts/ too. DL444: a merge conflict in generated docs (DL249 list plus any
review-visuals/index.html) takes INTEGRATION's side; one in docs/**/CHANGES.md, docs/features/*/spec.md or
docs/design-system/next-version/*.md keeps both sides (git merge-file --union); any other file is a real
conflict and aborts that branch's merge with all its files named. DL145: when local INTEGRATION is ahead of
origin/INTEGRATION the join builds on it; it refuses when local has commits that are not descendants of
origin/INTEGRATION (they would be lost). Conflicts under docs/work/ resolve by taking either side.

DL225: a branch argument `origin/X` (any configured remote) means X. `--into` may be left out: the
integration branch is then `<first task id>-integration`, the head the ready-PR guard accepts. A new
INTEGRATION (neither local nor remote) is created from origin/<default> and pushed, with or without
--create. A Cargo.lock conflict takes INTEGRATION's lock, runs `cargo fetch` (then `cargo update -w` if
needed) and verifies with `cargo fetch --locked`; without cargo it stops and names the file.

DL241: a branch cut from a shared contract branch is not stacked on its sibling; stacked means B holds an older
head of A and the files both sides touched are listed (never an empty list). Every skipped branch prints
`skipped <branch>: <reason>`. A partial join ends with `joined N of M branches; skipped: <names>`; it exits 5 when a
branch was missing on the remote, and `--allow-partial` makes any skip (conflict, stacked, missing) exit 0.

Exit: 0 joined, 1 a result is not trusted or the gate/push failed, 2 usage or
configuration error (or no result), 3 stopped at a conflict or a stacked branch,
5 partial join: a branch was skipped because it is missing on the remote.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True  # keep scripts/delivery/ free of __pycache__ (a clean tree is required)

import delivery_common as dc
import forge  # noqa: E402  the one place that starts the forge program (DS349)
import gate_verify

# The steps of gate.json the light check runs, by name; a step's own "join": true/false wins.
QUICK_STEPS = ("typecheck", "lint")
EXIT_PARTIAL = 5  # DL241: a partial join with a branch missing on the remote (conflicts keep exit 3)


def write_join_result(root: Path, joined: list[str], stopped_at: str | None, conflicts: list[str],
                      reason: str | None = None, extra: dict | None = None) -> None:
    data: dict = {"joined": joined, "stopped_at": stopped_at, "conflicts": conflicts}
    if reason:
        data["reason"] = reason
    if extra:
        data.update(extra)
    dc.write_json(root / dc.JOIN_RESULT_PATH, data)


DOCS_SUMMARIES_PATH = ".delivery/docs-summaries.md"


def close_task_prs(root: Path, joined: list[str], default_branch: str) -> list[dict]:
    """DL449: close the open pull request of each joined branch, after the push of the integration branch.

    The merge is local, so the host never sees it and the task's draft pull request would stay open. It is closed
    without a comment (a comment speaks in the owner's name) and without deleting the branch (cleanup does that
    after the release, DL448). A pull request based on the default branch is the release path and is never closed.
    A branch with no open pull request is skipped. A forge failure prints one line and changes nothing else.
    Returns [{"branch", "pr"}] for each closed pull request."""
    closed: list[dict] = []
    for branch in joined:
        try:
            prs = forge.pr_find(state="open", head=branch, cwd=root, timeout=60)
            for pr in prs:
                if pr.get("number") is None:
                    continue
                if pr.get("base_ref") == default_branch:
                    continue
                forge.pr_close_in(pr["number"], cwd=root, timeout=60)
                closed.append({"branch": branch, "pr": pr["number"]})
                print("join: closed pull request #%s of %s" % (pr["number"], branch), flush=True)
        except (forge.ForgeError, OSError, subprocess.TimeoutExpired) as exc:
            print("join: could not close PR for %s: %s" % (branch, str(exc).strip().splitlines()[0] if str(exc).strip()
                                                            else type(exc).__name__), flush=True)
    return closed


def find_docs_script(name: str, home: str | None = None, root: Path | None = None) -> Path | None:
    """A luismc-docs script: next to $LUISMC_DOCS_WORK, else the project's own docs plugin (DL444), else the newest
    plugin cache copy, else the marketplace checkout."""
    env = os.environ.get("LUISMC_DOCS_WORK")
    if env:
        found_env = Path(env).parent / name
        return found_env if found_env.is_file() else None
    if root is not None:
        local = Path(root) / "claude" / "plugins" / "docs" / "scripts" / name
        if local.is_file():
            return local
    home = home or os.path.expanduser("~")
    found = glob.glob(os.path.join(home, ".claude", "plugins", "cache", "*", "luismc-docs", "*", "scripts", name))
    found.sort(key=lambda f: [int(x) if x.isdigit() else 0 for x in f.split(os.sep)[-3].split(".")])
    if found:
        return Path(found[-1])
    market = glob.glob(os.path.join(home, ".claude", "plugins", "marketplaces", "*", "claude", "plugins", "docs", "scripts", name))
    return Path(market[0]) if market else None


def find_docs_work(home: str | None = None, root: Path | None = None) -> Path | None:
    """The luismc-docs `docs_work.py`."""
    return find_docs_script("docs_work.py", home, root)


DRAFT_DIR = "docs/design-system/next-version"


def rebuild_draft_gallery(root: Path, start: str) -> dict:
    """The join rebuilds the next-version review gallery when a joined branch changed that folder, and commits it.
    Skips cleanly (with a reason) when nothing changed there or the docs plugin is missing."""
    changed = dc.run_git(["diff", "--name-only", start, "HEAD", "--", DRAFT_DIR + "/"], cwd=root, check=False)
    if changed.returncode != 0 or not changed.stdout.strip():
        return {"rebuilt": False, "reason": "next-version unchanged"}
    script = find_docs_script("design_system.py", root=root)
    if script is None:
        print("join: luismc-docs is not installed; the next-version gallery was not rebuilt", flush=True)
        return {"rebuilt": False, "reason": "luismc-docs not present"}
    done = subprocess.run([sys.executable, str(script), "--root", str(root), "visuals", "next-version"],
                          capture_output=True, text=True, cwd=root)
    if done.returncode != 0:
        dc.eprint("join: design_system.py visuals failed (exit %d); going on: %s" % (done.returncode, (done.stderr or done.stdout).strip()))
        return {"rebuilt": False, "reason": "visuals failed"}
    dc.run_git(["add", "--", DRAFT_DIR], cwd=root, check=False)
    if dc.run_git(["diff", "--cached", "--quiet"], cwd=root, check=False).returncode != 0:
        dc.run_git(["commit", "-q", "-m", "Rebuild the next-version design-system gallery"], cwd=root, check=False, env=dc.git_env())
        print("join: rebuilt the next-version design-system gallery", flush=True)
        return {"rebuilt": True}
    return {"rebuilt": False, "reason": "gallery already current"}


def strip_temporary_docs(root: Path, base_ref: str | None = None) -> dict:
    """DOCSPEC R10.3: strip docs/work/ from the joined head and return {"stripped": bool, "summaries": [...]}.
    DL197: when `base_ref` has a docs/work/ folder, it is restored from there after the strip, so only paths the
    joined branches added or changed are removed (a changed file goes back to the base's content).
    Skips cleanly (stripped false, with a reason) when the docs plugin is absent or has nothing to strip."""
    script = find_docs_work(root=root)
    if script is None:
        print("join: luismc-docs is not installed; temporary agent docs not stripped", flush=True)
        return {"stripped": False, "reason": "luismc-docs not present", "summaries": []}
    base = [sys.executable, str(script), "--root", str(root)]
    got = subprocess.run(base + ["summaries"], capture_output=True, text=True, cwd=root)
    summaries = [l for l in got.stdout.splitlines() if l.strip()] if got.returncode == 0 else []
    had = (root / "docs" / "work").is_dir()
    if not had:
        return {"stripped": False, "reason": "no docs/work/", "summaries": summaries}
    done = subprocess.run(base + ["strip", "--apply"], capture_output=True, text=True, cwd=root)
    if done.returncode != 0:
        dc.eprint("join: docs_work.py strip failed (exit %d); going on: %s" % (done.returncode, (done.stderr or done.stdout).strip()))
        return {"stripped": False, "reason": "strip failed", "summaries": summaries}
    dc.run_git(["add", "-A", "--", "docs/work"], cwd=root, check=False)   # the docs plugin never stages (C4)
    if base_ref and dc.run_git(["ls-tree", "-r", "--name-only", base_ref, "--", "docs/work"], cwd=root, check=False).stdout.strip():
        dc.run_git(["checkout", base_ref, "--", "docs/work"], cwd=root, check=False)
        dc.run_git(["add", "-A", "--", "docs/work"], cwd=root, check=False)
    if dc.run_git(["diff", "--cached", "--quiet"], cwd=root, check=False).returncode != 0:
        dc.run_git(["commit", "-q", "-m", "Strip temporary agent docs"], cwd=root, check=False, env=dc.git_env())
    print("join: stripped docs/work/ (%d report summaries kept for the PR body)" % len(summaries), flush=True)
    return {"stripped": True, "summaries": summaries}


def _names(root: Path, args: list[str]) -> set[str]:
    done = dc.run_git(["diff", "--name-only", *args], cwd=root, check=False)
    return {ln.strip() for ln in done.stdout.splitlines() if ln.strip()} if done.returncode == 0 else set()


def stacked_on_older(root: Path, remote: str, branch: str, others: list[str], trunk: str = "HEAD") -> tuple[str, list[str]] | None:
    """DL128, DL241: (A, files) when `branch` (B) contains an older head of another joined branch A but not A's
    current head, and both sides touch the same files: A's old work sits in B and A rewrote it later. A shared
    ancestor that is not a head of a joined branch (a contract branch the siblings are cut from) is not stacking.
    None when there is none."""
    b_ref = "refs/remotes/%s/%s" % (remote, branch)
    heads = {dc.rev("refs/remotes/%s/%s" % (remote, o), root) for o in others}
    for a in others:
        if a == branch:
            continue
        a_ref = "refs/remotes/%s/%s" % (remote, a)
        if dc.rev(a_ref, root) is None or dc.rev(b_ref, root) is None:
            continue
        a_in_b = dc.run_git(["merge-base", "--is-ancestor", a_ref, b_ref], cwd=root, check=False).returncode == 0
        if a_in_b:
            continue  # B carries A's whole head: nothing older
        base = dc.run_git(["merge-base", a_ref, b_ref], cwd=root, check=False)
        mb = base.stdout.strip() if base.returncode == 0 else ""
        if not mb:
            continue
        # The merge-base must be A's own older commit: not in the integration head, not a head of another
        # joined branch's sibling base, and not the tip of a remote branch outside this call (a contract branch).
        if dc.run_git(["merge-base", "--is-ancestor", mb, trunk], cwd=root, check=False).returncode == 0:
            continue
        tips = dc.run_git(["for-each-ref", "--format=%(objectname) %(refname)", "refs/remotes/%s/" % remote],
                          cwd=root, check=False).stdout.splitlines()
        shared = any(t.split(" ")[0] == mb and t.split(" ", 1)[1] not in
                     ("refs/remotes/%s/%s" % (remote, o) for o in others) for t in tips if " " in t)
        if shared:
            continue
        # DL272: mb held by a third joined branch (a sibling of B, or A's own sibling) is shared work, not A's own.
        holders = [o for o in others if o not in (a, branch)
                   and dc.rev("refs/remotes/%s/%s" % (remote, o), root) is not None
                   and dc.run_git(["merge-base", "--is-ancestor", mb, "refs/remotes/%s/%s" % (remote, o)],
                                  cwd=root, check=False).returncode == 0]
        if holders:
            continue
        # B carries A's old work (trunk...mb); A rewrote those files after mb (mb..A).
        files = sorted(_names(root, [trunk + "..." + mb]) & _names(root, [mb, a_ref]))
        if files:
            return a, files
    return None


def is_docs_work(path: str) -> bool:
    return path.replace("\\", "/").startswith("docs/work/")


def resolve_docs_work(root: Path, paths: list[str]) -> bool:
    """DL145: a conflict under docs/work/ takes the branch's side (the strip removes them anyway)."""
    for path in paths:
        if dc.run_git(["checkout", "--theirs", "--", path], cwd=root, check=False).returncode != 0:
            if dc.run_git(["rm", "-q", "--", path], cwd=root, check=False).returncode != 0:
                return False
            continue
        dc.run_git(["add", "--", path], cwd=root, check=False)
    return True


MOCK_ERROR = "unhandled api call"


def mock_interaction_note(root: Path) -> str | None:
    """DL135: the note for a failed check whose logs hold an api-mock 'unhandled API call' error."""
    logs = root / dc.LOG_DIR / "join"
    if not logs.is_dir():
        return None
    for f in sorted(logs.rglob("*")):
        if f.is_file():
            try:
                if MOCK_ERROR in f.read_text(encoding="utf-8", errors="replace").lower():
                    return ("join-interaction failure: the e2e teardown reports an api-mock 'unhandled API call'. Each branch "
                            "passed alone; a call one branch added is not mocked by another branch's test. Add the mock "
                            "to the other branch's test (see %s)." % f.name)
            except OSError:
                continue
    return None


def pre_pr_docs(root: Path) -> dict:
    """DL140, DL444: the last steps of a join, in order: docs index build, next-version gallery rebuild (when
    docs/design-system/next-version exists), then docs_check.py --strict on a detached HEAD of the result, where the
    branch-name exemptions do not apply (that is what CI sees). Each step is skipped with a printed reason when its
    script is absent. out["strict_failed"] is True when the strict check ran and failed."""
    out: dict = {"steps": {}, "t2_specs": [], "strict_failed": False}

    def run(label: str, name: str, args: list[str]):
        script = find_docs_script(name, root=root)
        if script is None:
            print("join: luismc-docs %s not found; %s not run" % (name, label), flush=True)
            out["steps"][label] = "skipped: script absent"
            return None
        done = subprocess.run([sys.executable, str(script), "--root", str(root)] + args, capture_output=True, text=True, cwd=root)
        out["steps"][label] = "ok" if done.returncode == 0 else "failed (exit %d)" % done.returncode
        print("join: %s: %s" % (label, out["steps"][label]), flush=True)
        return done

    run("docs index build", "docs_index.py", ["build"])
    if (root / DRAFT_DIR).is_dir():
        run("next-version gallery rebuild", "design_system.py", ["visuals", "next-version"])
    else:
        print("join: no %s; next-version gallery rebuild not run" % DRAFT_DIR, flush=True)
        out["steps"]["next-version gallery rebuild"] = "skipped: no next-version folder"
    dc.run_git(["add", "--", "docs"], cwd=root, check=False)
    if dc.run_git(["diff", "--cached", "--quiet"], cwd=root, check=False).returncode != 0:
        dc.run_git(["commit", "-q", "-m", "Rebuild generated docs"], cwd=root, check=False, env=dc.git_env())
    branch = dc.run_git(["symbolic-ref", "-q", "--short", "HEAD"], cwd=root, check=False).stdout.strip()
    detached = dc.run_git(["switch", "-q", "--detach"], cwd=root, check=False).returncode == 0
    if not detached:
        print("join: could not detach HEAD; the strict check runs on the branch", flush=True)
    try:
        done = run("docs check --strict (detached HEAD)", "docs_check.py", ["--strict"])
    finally:
        if detached and branch:
            dc.run_git(["switch", "-q", branch], cwd=root, check=False)
    if done is not None:
        out["strict_failed"] = done.returncode != 0
        if out["strict_failed"]:
            dc.eprint((done.stdout + done.stderr).strip()[-4000:])
        specs = sorted({l.split()[2].rstrip(":") for l in done.stdout.splitlines()
                        if l.split()[:2] and len(l.split()) > 2 and l.split()[1] == "T2"})
        out["t2_specs"] = specs
        if specs:
            print("join: specs with T2 findings, verify before push:", flush=True)
            for sp in specs:
                print("    " + sp, flush=True)
    return out


def merge_in_progress(root: Path) -> bool:
    return dc.run_git(["rev-parse", "-q", "--verify", "MERGE_HEAD"], cwd=root, check=False).returncode == 0


def abort_merge(root: Path) -> None:
    if merge_in_progress(root):
        dc.run_git(["merge", "--abort"], cwd=root, check=False)


def unmerged(root: Path) -> list[str]:
    out = dc.git(["diff", "--name-only", "--diff-filter=U", "-z"], cwd=root, check=False)
    return sorted(p for p in out.split("\0") if p)


GENERATED_DOCS = ("docs/index.html", "docs/llms.txt", "docs/features/index.md",
                  "docs/architecture/decisions.md", "docs/docs-map.json")
GENERATED_DOCS_DIRS = ("docs/_site/", "docs/reference/")


def is_generated_doc(path: str) -> bool:
    """DL249, DL444: a file the docs tools regenerate (index build, review-visuals galleries)."""
    p = path.replace("\\", "/")
    return (p in GENERATED_DOCS or p.startswith(GENERATED_DOCS_DIRS)
            or p == "review-visuals/index.html" or p.endswith("/review-visuals/index.html"))


UNION_DOCS = (re.compile(r"^docs/(?:.+/)?CHANGES\.md$"), re.compile(r"^docs/features/[^/]+/spec\.md$"),
              re.compile(r"^docs/design-system/next-version/[^/]+\.md$"))


def is_union_doc(path: str) -> bool:
    """DL444: a text doc where both sides add lines; a conflict keeps both sides (union merge)."""
    p = path.replace("\\", "/")
    return any(r.match(p) for r in UNION_DOCS)


def union_merge(root: Path, path: str) -> str | None:
    """DL444: resolve one conflicted file with `git merge-file --union` (both sides' lines kept). None on success."""
    import tempfile
    stages = {}
    for n in (1, 2, 3):
        got = subprocess.run(["git", "show", ":%d:%s" % (n, path)], cwd=root, capture_output=True)
        stages[n] = got.stdout if got.returncode == 0 else None
    if stages[2] is None or stages[3] is None:
        return "%s was deleted on one side" % path
    with tempfile.TemporaryDirectory() as tmp:
        names = []
        for n in (2, 1, 3):
            f = Path(tmp) / str(n)
            f.write_bytes(stages[n] or b"")
            names.append(str(f))
        done = subprocess.run(["git", "merge-file", "-p", "--union", *names], cwd=root, capture_output=True)
    if done.returncode < 0 or done.returncode > 127:
        return "git merge-file failed on %s" % path
    (root / path).write_bytes(done.stdout)
    if dc.run_git(["add", "--", path], cwd=root, check=False).returncode != 0:
        return "could not stage %s" % path
    return None


def resolve_generated_docs(root: Path, files: list[str]) -> str | None:
    """DL249, DL444: take INTEGRATION's version (ours) of generated docs, then rebuild them when docs_index.py is
    there. A missing or failing build is not a conflict: the last steps of the join rebuild the index and report.
    None on success, else why not."""
    for path in files:
        if dc.run_git(["checkout", "--ours", "--", path], cwd=root, check=False).returncode != 0:
            if dc.run_git(["rm", "-q", "--cached", "--", path], cwd=root, check=False).returncode != 0:  # absent on integration
                return "could not take %s's side of %s" % ("the integration branch", path)
        elif dc.run_git(["add", "--", path], cwd=root, check=False).returncode != 0:
            return "could not stage %s" % path
    script = find_docs_script("docs_index.py", root=root)
    if script is None:
        print("join: docs_index.py not found; generated docs kept as on the integration branch", flush=True)
        return None
    done = subprocess.run([sys.executable, str(script), "--root", str(root), "build"], capture_output=True, text=True, cwd=root)
    if done.returncode != 0:
        print("join: docs index build failed (exit %d) during the merge; the last steps rebuild it" % done.returncode, flush=True)
        return None
    dc.run_git(["add", "--", "docs"], cwd=root, check=False)
    return None


def conflict_files(files: list[str] | None, reason: str = "files unknown") -> list[str]:
    """DL249, DL272: the list a conflict line prints; never empty. With no file, it prints the reason."""
    return list(files) if files else ["(%s)" % reason]


def is_cargo_lock(path: str) -> bool:
    return path.replace("\\", "/").rsplit("/", 1)[-1] == "Cargo.lock"


def resolve_cargo_lock(root: Path, path: str, run=None, which=None) -> str | None:
    """DL225: Cargo.lock already holds INTEGRATION's version. `cargo fetch` (not --locked) adds the
    branch's crates to it, then `cargo fetch --locked` proves the lock is complete. When fetch leaves
    the lock short, `cargo update -w` is tried once. Returns None on success, else why not."""
    run = run or dc.run_command
    which = which or shutil.which
    if which("cargo") is None:
        return "cargo is not installed, so %s cannot be updated for the branch's crates" % path
    print("==> cargo fetch (adds the branch's crates to %s)" % path, flush=True)
    if run("cargo fetch", root)[0] != 0:
        return "cargo fetch failed, so %s was not updated" % path
    if run("cargo fetch --locked", root)[0] != 0:
        print("==> cargo update -w (fetch left %s short)" % path, flush=True)
        if run("cargo update -w", root)[0] != 0 or run("cargo fetch --locked", root)[0] != 0:
            return "%s is still not complete after cargo fetch and cargo update -w" % path
    return None


def resolve_lockfiles(root: Path, cfg: dict, branch: str, lock: list[str], run=None, which=None) -> str | None:
    """Take INTEGRATION's lockfiles and re-run setup. Cargo.lock is updated by cargo instead
    (DL225). Returns None on success, else why it could not."""
    run = run or dc.run_command
    for path in lock:
        if dc.run_git(["checkout", "--ours", "--", path], cwd=root, check=False).returncode != 0:
            return "no integration version of %s to take" % path
        dc.run_git(["add", "--", path], cwd=root)
    cargo = [p for p in lock if is_cargo_lock(p)]
    for path in cargo:
        problem = resolve_cargo_lock(root, path, run, which)
        if problem is not None:
            return problem
    others = [p for p in lock if not is_cargo_lock(p)]
    if others or not cargo:
        for cmd in cfg["setup"]:
            if cargo and "cargo" in cmd:
                continue  # cargo was handled above, without --locked
            print("==> setup after lockfile resolution\n    $ %s" % cmd, flush=True)
            code, _ = run(cmd, root)
            if code != 0:
                return "setup failed (exit %d): %s" % (code, cmd)
    for path in lock:  # setup or cargo may have regenerated the lockfile
        dc.run_git(["add", "--", path], cwd=root)
    return None


def strip_remote(name: str, remotes: list[str]) -> str:
    """DL225: `origin/X` names the branch X. Strips one leading `<remote>/` of a configured remote."""
    for r in sorted(remotes, key=len, reverse=True):
        if name.startswith(r + "/") and len(name) > len(r) + 1:
            return name[len(r) + 1:]
    return name


def default_integration(branches: list[str]) -> str:
    """DL225: `<first task id>-integration`, the name the ready-PR guard accepts."""
    first = branches[0]
    m = re.match(r"^[A-Za-z]+[0-9]+[a-z]?(?=-|$)", first)
    tid = m.group(0) if m else first.split("-")[0].split("/")[-1]
    return "%s-integration" % tid


def trusted_same_tree(root: Path, remote: str, base_ref: str, joined: list[str]) -> str | None:
    """The first joined branch whose head has the joined head's tree and a gate result
    trusted for that head and for `base_ref` (the base the gate would use): running the
    gate again would test the same files against the same base. None when there is none."""
    def tree_of(ref: str) -> str | None:
        p = dc.run_git(["rev-parse", "--verify", "--quiet", ref + "^{tree}"], cwd=root, check=False)
        return p.stdout.strip() or None if p.returncode == 0 else None

    tree = tree_of("HEAD")
    for branch in joined:
        if tree is None or tree_of("refs/remotes/%s/%s" % (remote, branch)) != tree:
            continue
        if gate_verify.verify(branch, base_ref, remote, root=root)["trusted"]:
            return branch
    return None


def quick_steps(cfg: dict) -> list[dict]:
    """The gate.json steps the light check runs: typecheck and lint by default, any step with
    "join": true, never one with "join": false. A step keeps its own scope, so it sees the packages
    the merges touched ({changed_dirs}); no test step runs here."""
    return [dict(step) for step in cfg["steps"]
            if step.get("join") is True or (step.get("join") is None and step["name"] in QUICK_STEPS)]


def fast_guards_check(root: Path, base_ref: str) -> tuple[int, float]:
    """The pre_push steps on the joined head, through fast_guards.py. Returns (exit code, seconds)."""
    print("\njoin: fast guards of the joined head", flush=True)
    t0 = time.monotonic()
    code = subprocess.run(
        [sys.executable, str(Path(__file__).resolve().parent / "fast_guards.py"), "--base-ref", base_ref],
        cwd=root).returncode
    return code, round(time.monotonic() - t0, 1)


def quick_check(root: Path, cfg: dict, base_ref: str) -> tuple[int, dict]:
    """Setup, typecheck/lint of the touched packages and the fast guards on the joined head.
    Returns (exit code, report)."""
    ctx = dc.build_context(root, cfg, base_ref)
    steps = quick_steps(cfg)
    minutes = cfg["timeout_minutes"]
    guards = cfg.get("join_guards", True) and any(s["pre_push"] for s in cfg["steps"])
    print("\njoin: light check of the joined head (setup, then %s%s)" % (
        ", ".join(s["name"] for s in steps) or "no step", ", fast guards" if guards else ""))
    print("      packages: %s" % (", ".join(ctx.changed_dirs) or "(none)")
          + ("  (widened: %s)" % ", ".join(ctx.widen_reasons[:3]) if ctx.widened else ""), flush=True)
    t0 = time.monotonic()
    entries, timed_out = dc.execute_steps(
        steps, ctx, setup_cmds=cfg["setup"], limit_seconds=minutes * 60, log_dir=dc.LOG_DIR + "/join")
    # No package changed is a pass here (nothing to check); overall_pass would call it "nothing ran".
    ok = not timed_out and not any(e["outcome"] == "fail" for e in entries)
    print("\n" + dc.summary_table(entries))
    dc.print_failures(entries, root)
    steps_report = [{"name": e["name"], "outcome": e["outcome"], "seconds": e["seconds"]} for e in entries]
    if ok and guards:
        gcode, gsec = fast_guards_check(root, base_ref)
        ok = gcode == 0
        steps_report.append({"name": "fast-guards", "outcome": "pass" if ok else "fail", "seconds": gsec})
    total = round(time.monotonic() - t0, 1)
    print("join: light check %s in %.1fs (%s)" % (
        "passed" if ok else "FAILED", total,
        ", ".join("%s %.1fs" % (e["name"], e["seconds"]) for e in steps_report if e["outcome"] != "skip") or "nothing ran"))
    report = {
        "base_ref": ctx.base_ref, "head": ctx.head, "widened": ctx.widened,
        "changed_dirs": ctx.changed_dirs, "affected_dirs": ctx.affected_dirs,
        "pass": ok, "timed_out": timed_out, "seconds": total, "steps": steps_report,
    }
    code = dc.EXIT_OK if ok else dc.EXIT_TIMEOUT if timed_out else dc.EXIT_FAIL
    return code, report


def finish_partial(root: Path, args, into: str, joined: list[str], conflicting: dict[str, list[str]],
                   stop_code: int | None, stop_branch: str | None, stop_reason: str | None,
                   skips: dict[str, str] | None = None) -> int:
    """DL111: some branch conflicted or was refused. The clean merges stay on the branch and are pushed with --push.

    The steps after the merges (docs stripping, gallery rebuild, light check, ready pull request text) do not run:
    they judge the whole join, and the join is not whole. They run in the call that joins the rest, which sees the
    full head. Exit is EXIT_CONFLICT for conflicts, or the refusal's own code when a refusal stopped the join."""
    skips = dict(skips or {})
    first = stop_branch or next(iter(conflicting or skips))
    for b in args.branches:  # DL241: a branch the loop never reached is skipped too
        if b not in joined and b not in skips:
            skips[b] = "not reached, the join stopped at %s" % stop_branch if stop_branch else "not joined"
    flat = [f for files in conflicting.values() for f in files]
    extra: dict = {"partial": True, "conflicting": conflicting, "skipped": skips, "pushed": False,
                   "skipped_steps": "docs stripping, gallery rebuild, light check and ready pull request text "
                                    "wait for the join of the remaining branches"}
    if stop_branch is not None:
        extra["refused"] = {"branch": stop_branch, "reason": stop_reason}
    for b, files in conflicting.items():
        dc.eprint("join: %s conflicts with %s in:" % (b, into))
        for f in conflict_files(files):
            dc.eprint("    " + f)
    if stop_branch is not None:
        dc.eprint("join: stopped at %s: %s" % (stop_branch, stop_reason))
    remote = args.remote
    head = dc.rev("HEAD", root)
    if joined:
        if args.push:
            pushed = dc.run_git(["push", "--quiet", "--no-verify", remote, into], cwd=root, check=False)
            if pushed.returncode != 0:
                dc.eprint("join: push of %s failed: %s; the clean merges stay committed on local %s"
                          % (into, pushed.stderr.strip(), into))
                write_join_result(root, joined, first, flat, stop_reason, extra=extra)
                return dc.EXIT_FAIL
            extra["pushed"] = True
            dc.ledger_record(root, "train_state", branch=into, state="pushed", by="join.py", create=True)
            if not getattr(args, "dry_run", False):
                extra["closed_prs"] = close_task_prs(root, joined, dc.load_gate(root)["default_branch"]
                                                     if (root / dc.GATE_JSON_PATH).is_file() else "main")
            dc.eprint("join: kept the clean merges (%s) and pushed %s; the other branches are left to do"
                      % (", ".join(joined), into))
        else:
            dc.eprint("join: kept the clean merges (%s), committed on local %s; not pushed (no --push)"
                      % (", ".join(joined), into))
        for b in joined:
            dc.ledger_record(root, "cargo", branch=into, task=b, by="join.py", create=True,
                             fields={"branch": b, "gate": "ci" if args.ci_gate else "pass", "joined_sha": head})
    else:
        dc.eprint("join: no branch merged cleanly; nothing kept")
    write_join_result(root, joined, first, flat, stop_reason, extra=extra)
    for b, why in skips.items():
        print("skipped %s: %s" % (b, why), flush=True)
    names = [b for b in args.branches if b not in joined]
    print("joined %d of %d branches; skipped: %s" % (len(joined), len(args.branches), ", ".join(names)), flush=True)
    if stop_code is not None:
        return stop_code
    if getattr(args, "allow_partial", False):
        return dc.EXIT_OK
    return dc.EXIT_CONFLICT if conflicting else EXIT_PARTIAL


def merged_pr_head(root: Path, remote: str, branch_ref: str, base_ref: str, limit: int = 40) -> tuple[str, str] | None:
    """DL480: (pr_number, head sha) of a squash-merged PR whose head branch_ref is built on, or None.
    The numbers come from the (#N) and 'Merge pull request #N' subjects on base_ref; refs/pull/N/head is fetched when missing."""
    log = dc.run_git(["log", "-n", str(limit), "--format=%s", base_ref], cwd=root, check=False).stdout
    seen: list[str] = []
    for m in re.finditer(r"\(#(\d+)\)|Merge pull request #(\d+)", log):
        n = m.group(1) or m.group(2)
        if n not in seen:
            seen.append(n)
    for n in seen:
        ref = "refs/remotes/%s/pull/%s/head" % (remote, n)
        if dc.rev(ref, root) is None:
            dc.run_git(["fetch", "--quiet", remote, "+%s:%s" % (forge.pr_head_ref(n), ref)], cwd=root, check=False)
        head = dc.rev(ref, root)
        if head is None:
            continue
        under = lambda a, b: dc.run_git(["merge-base", "--is-ancestor", a, b], cwd=root, check=False).returncode == 0  # noqa: E731
        if under(head, branch_ref) and not under(head, base_ref) and not under(branch_ref, base_ref) and head != dc.rev(branch_ref, root):
            return n, head
    return None


def carry_own_commits(root: Path, remote: str, branch: str, onto: str, into: str) -> str | None:
    """DL480: when branch is built on a squash-merged PR head, rebase only its own commits onto `onto`.
    Returns the new tip sha, or None to merge as before (nothing to do, or it could not decide)."""
    branch_ref = "%s/%s" % (remote, branch)
    try:
        found = merged_pr_head(root, remote, branch_ref, onto)
        if found is None:
            return None
        number, head = found
        base = dc.run_git(["merge-base", branch_ref, head], cwd=root, check=False).stdout.strip()
        if not base:
            return None
        if dc.run_git(["checkout", "--quiet", "--detach", branch_ref], cwd=root, check=False).returncode != 0:
            return None
        done = dc.run_git(["rebase", "--onto", onto, base], cwd=root, check=False, env=dc.git_env())
        tip = dc.rev("HEAD", root) if done.returncode == 0 else None
        if done.returncode != 0:
            dc.run_git(["rebase", "--abort"], cwd=root, check=False)
        dc.run_git(["checkout", "--quiet", into], cwd=root, check=False)
        if tip is None:
            return None
        count = dc.run_git(["rev-list", "--count", "%s..%s" % (onto, tip)], cwd=root, check=False).stdout.strip()
        print("join: %s is built on the merged head of PR #%s; carried its %s own commit(s) onto %s" % (branch, number, count, onto[:10]), flush=True)
        return tip
    except (OSError, dc.DeliveryError) as exc:
        dc.eprint("join: could not carry %s past a merged PR (%s); merging it as it is" % (branch, exc))
        dc.run_git(["rebase", "--abort"], cwd=root, check=False)
        dc.run_git(["checkout", "--quiet", into], cwd=root, check=False)
        return None


def install_note(root: Path) -> str | None:
    """DL480: a fresh worktree has no node_modules, so pre-push fails first. Say so up front, or run the install
    when .delivery/config.json sets "join_pnpm_install": true (default false). Returns the line printed."""
    if not (root / "pnpm-lock.yaml").is_file() or (root / "node_modules").exists():
        return None
    allowed = False
    try:
        allowed = json.loads((root / ".delivery" / "config.json").read_text(encoding="utf-8")).get("join_pnpm_install") is True
    except (OSError, ValueError, AttributeError):
        pass
    if not allowed:
        line = ("join: node_modules is missing here; run `pnpm install --frozen-lockfile` before pre-push "
                "(or set join_pnpm_install to true in .delivery/config.json)")
        print(line, flush=True)
        return line
    print("join: node_modules is missing; running pnpm install --frozen-lockfile (join_pnpm_install)", flush=True)
    pnpm = shutil.which("pnpm")
    done = subprocess.run([pnpm, "install", "--frozen-lockfile"], cwd=root).returncode if pnpm else 127
    line = "join: pnpm install --frozen-lockfile %s" % ("done" if done == 0 else "failed (exit %d); run it by hand before pre-push" % done)
    print(line, flush=True)
    return line


def stale_integration(root: Path, remote: str, into: str, default_branch: str) -> str | None:
    """DL543: with --create, the default branch ref to start INTEGRATION from when the remote INTEGRATION does not
    contain the current default branch; None when it does (or when there is no default ref). The remote and the
    local INTEGRATION must hold nothing the default branch lacks, or nothing would carry those commits: then it
    refuses with one line that says how to start it fresh."""
    default_ref = "%s/%s" % (remote, default_branch)
    integ = dc.rev("%s/%s" % (remote, into), root)
    base = dc.rev(default_ref, root)
    if integ is None or base is None or dc.is_ancestor(base, integ, root):
        return None
    local = dc.rev("refs/heads/%s" % into, root)
    for name, sha in (("%s/%s" % (remote, into), integ), (into, local)):
        if sha is not None and not dc.is_ancestor(sha, base, root):
            raise dc.DeliveryError(
                "--create: %s is built on an older %s and has commits that %s lacks; joining on it would ship a stale "
                "base. Start it fresh (git push --force-with-lease=%s %s %s:refs/heads/%s; git branch -f %s %s) "
                "or join without --create to build on it." % (name, default_branch, default_ref, into, remote,
                                                               default_ref, into, into, default_ref))
    return default_ref


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="join.py", description=__doc__.split("\n\n")[0])
    ap.add_argument("--into", default=None, metavar="INTEGRATION",
                    help="integration branch; default <first task id>-integration (DL225)")
    ap.add_argument("branches", nargs="+", metavar="BRANCH", help="branches to join, in order")
    ap.add_argument("--no-gate", action="store_true", help="skip the light check on the joined head")
    ap.add_argument("--ci-gate", action="store_true",
                    help="join branches whose gate is their branch CI run: no gate result required (DL-83)")
    ap.add_argument("--allow-partial", action="store_true",
                    help="exit 0 when branches were skipped (conflict, stacked, missing); the summary still prints")
    ap.add_argument("--push", action="store_true", help="push INTEGRATION (and its gate result) when done")
    ap.add_argument("--remote", default="origin")
    ap.add_argument("--create", action="store_true",
                    help="DL129: when INTEGRATION is not on the remote, push the default branch as INTEGRATION")
    args = ap.parse_args(argv)

    root = dc.repo_root()
    # STACKSPEC 13.8: a repository with no gate.json still joins; it says so and records that no gate ran.
    gated = (root / dc.GATE_JSON_PATH).is_file()
    cfg = dc.load_gate(root) if gated else {"setup": [], "lockfiles": [], "default_branch": "main", "steps": []}
    if not gated:
        print("join: the gate is not configured (no %s); joining without any gate" % dc.GATE_JSON_PATH, flush=True)
    dirty = dc.dirty_paths(root)
    if dirty:
        dc.eprint("error: working tree is not clean; commit or stash first:")
        for p in dirty[:10]:
            dc.eprint("    " + p)
        return dc.EXIT_USAGE
    if merge_in_progress(root):
        raise dc.DeliveryError("a merge is already in progress; finish or abort it first")

    remote = args.remote
    remotes = dc.run_git(["remote"], cwd=root, check=False).stdout.split()
    args.branches = [strip_remote(b, remotes) for b in args.branches]
    into = strip_remote(args.into, remotes) if args.into else default_integration(args.branches)
    if not args.into:
        print("join: no --into; using %s" % into, flush=True)
    started = int(time.time())  # branches born after this are left alone by the cleanup (DL99)
    # Worktrees of trains already merged go first. Best effort: it never stops a join.
    try:
        cleaned = subprocess.run(
            [sys.executable, str(Path(__file__).resolve().parent / "cleanup.py"), "--local", "--remote", remote,
             "--keep-fresh-since", str(started)],
            cwd=root,
        ).returncode
        if cleaned != 0:
            dc.eprint("join: cleanup.py --local exited %d; going on" % cleaned)
    except OSError as exc:
        dc.eprint("join: cleanup.py --local could not run (%s); going on" % exc)
    dc.git(["fetch", "--quiet", remote], cwd=root)
    integ_ref = "%s/%s" % (remote, into)
    if dc.rev(integ_ref, root) is None:
        default_ref = "%s/%s" % (remote, cfg["default_branch"])
        create_cmd = "git push %s %s:refs/heads/%s" % (remote, default_ref, into)
        if not args.create and dc.rev("refs/heads/%s" % into, root) is not None:
            raise dc.DeliveryError("integration branch '%s' not found on remote '%s'; run again with --create, or create it: %s"
                                   % (into, remote, create_cmd))
        if dc.rev(default_ref, root) is None:
            raise dc.DeliveryError("cannot create '%s': %s not found" % (into, default_ref))
        if not args.create:
            print("join: %s is new (not local, not on %s); creating it (DL225)" % (into, remote), flush=True)
        made = dc.run_git(["push", "--quiet", "--no-verify", remote, "%s:refs/heads/%s" % (default_ref, into)], cwd=root, check=False)
        if made.returncode != 0:
            raise dc.DeliveryError("could not create '%s' on '%s': %s; create it yourself: %s"
                                   % (into, remote, made.stderr.strip(), create_cmd))
        print("join: created %s on %s from %s" % (into, remote, default_ref), flush=True)
        dc.git(["fetch", "--quiet", remote], cwd=root)
    # DL145: build on the local branch when it is ahead of the remote one; never drop local commits.
    local = dc.rev("refs/heads/%s" % into, root)
    remote_head = dc.rev(integ_ref, root)
    start_ref = integ_ref
    fresh = stale_integration(root, remote, into, cfg["default_branch"]) if args.create else None
    if fresh is not None:   # DL543: --create starts a stale INTEGRATION from the current default branch
        start_ref = fresh
        print("join: %s on %s does not contain %s; starting it from %s (--create)" % (into, remote, fresh, fresh),
              flush=True)
    elif local is not None and local != remote_head:
        if dc.run_git(["merge-base", "--is-ancestor", remote_head, local], cwd=root, check=False).returncode == 0:
            start_ref = "refs/heads/%s" % into
            print("join: local %s is ahead of %s; building on the local branch" % (into, integ_ref), flush=True)
        elif dc.run_git(["merge-base", "--is-ancestor", local, remote_head], cwd=root, check=False).returncode != 0:
            raise dc.DeliveryError(
                "local %s has commits that are not in %s and %s is not built on them; joining would lose them. "
                "Push or rebase local %s first." % (into, integ_ref, integ_ref, into))
    dc.git(["checkout", "--quiet", "-B", into, start_ref], cwd=root)
    print("join: %s at %s" % (into, dc.rev("HEAD", root)[:10]))
    if args.create:
        install_note(root)  # DL480

    ci_gate = args.ci_gate or bool(cfg.get("ci_gate"))
    join_start = dc.rev("HEAD", root)
    joined: list[str] = []
    conflicting: dict[str, list[str]] = {}  # DL111: branch -> its conflict files; skipped, the loop goes on
    stop_code: int | None = None  # DL111: set by a refusal or a failed merge; the loop ends, clean merges are kept
    stop_branch: str | None = None
    stop_reason: str | None = None
    skips: dict[str, str] = {}  # DL241: branch -> why it was skipped
    for branch in args.branches:
        if dc.rev("refs/remotes/%s/%s" % (remote, branch), root) is None:
            dc.eprint("join: %s is missing on %s" % (branch, remote))
            skips[branch] = "missing on %s" % remote
            continue
        verdict = gate_verify.verify(branch, integ_ref, remote, allow_older_base=True, root=root) if gated else None
        if verdict is not None and not verdict["trusted"] and ci_gate:
            print("join: %s has no gate result; joined at code push, its branch CI run is its gate (ci_gate)" % branch,
                  flush=True)
        elif verdict is not None and not verdict["trusted"]:
            dc.eprint("join: %s has no trusted passing gate result:" % branch)
            for reason in verdict["reasons"]:
                dc.eprint("  - " + reason)
            stop_code, stop_branch, stop_reason = verdict["exit"], branch, "; ".join(verdict["reasons"])
            skips[branch] = "not ready, no trusted passing gate result: " + stop_reason
            break

        if gated:  # D462: a branch whose required e2e did not pass for its head is skipped; the others still join
            e2e_why = gate_verify.e2e_gate_check(branch, integ_ref, remote, root=root)
            if e2e_why:
                dc.eprint("join: %s is skipped, its e2e specs are required and did not pass for its head:" % branch)
                for reason in e2e_why:
                    dc.eprint("  - " + reason)
                dc.eprint("  run on %s: %s (add --no-publish in a cloud session)" % (branch, dc.E2E_COMMAND))
                skips[branch] = "e2e not passed for its head; run on %s: %s (--no-publish in a cloud session)" % (
                    branch, dc.E2E_COMMAND)
                continue

        older = stacked_on_older(root, remote, branch, args.branches, join_start)  # DL272: only a hint; the merge decides
        older_name = older[0] if older is not None else None

        carried = carry_own_commits(root, remote, branch, dc.rev("HEAD", root), into)  # DL480
        print("join: merging %s" % branch, flush=True)
        merge = dc.run_git(
            ["merge", "--no-ff", "-m", "Join %s" % branch, carried or "%s/%s" % (remote, branch)],
            cwd=root,
            check=False,
            env=dc.git_env(),
        )
        if merge.returncode == 0:
            print(merge.stdout.strip())
            if older_name:
                print("join: %s was cut from an older head of %s; the merge is clean" % (branch, older_name), flush=True)
            joined.append(branch)
            continue

        conflicts = unmerged(root)
        if not conflicts:
            abort_merge(root)
            dc.eprint("join: git merge failed for %s: %s" % (branch, (merge.stderr or merge.stdout).strip()))
            stop_code, stop_branch, stop_reason = dc.EXIT_USAGE, branch, "merge failed"
            skips[branch] = "merge failed"
            break

        work_files = [c for c in conflicts if is_docs_work(c)]
        if work_files:
            if resolve_docs_work(root, work_files):
                print("join: %s: took the branch's side of %s under docs/work/ (the strip removes them)" % (branch, ", ".join(work_files)), flush=True)
                conflicts = unmerged(root)
                if not conflicts:
                    commit = dc.run_git(["commit", "--no-edit"], cwd=root, check=False, env=dc.git_env())
                    if commit.returncode == 0:
                        joined.append(branch)
                        continue
                    abort_merge(root)
                    conflicting[branch] = work_files
                    continue
        lock = [c for c in conflicts if dc.is_lockfile(c, cfg)]
        if len(lock) == len(conflicts):
            print("join: %s conflicts only in %s; taking %s's version and re-running setup" % (branch, ", ".join(lock), into))
            problem = resolve_lockfiles(root, cfg, branch, lock)
            if problem is not None:
                abort_merge(root)
                dc.eprint("join: could not resolve the lockfile conflict: %s" % problem)
                conflicting[branch] = conflicts
                continue
            commit = dc.run_git(["commit", "--no-edit"], cwd=root, check=False, env=dc.git_env())
            if commit.returncode != 0:
                abort_merge(root)
                dc.eprint("join: could not commit the resolved merge: %s" % (commit.stderr or commit.stdout).strip())
                conflicting[branch] = conflicts
                continue
            joined.append(branch)
            continue

        # DL444: generated docs take INTEGRATION's side; additive docs keep both sides; anything else is real.
        gen = [c for c in conflicts if is_generated_doc(c)]
        union = [c for c in conflicts if not is_generated_doc(c) and is_union_doc(c)]
        real = [c for c in conflicts if c not in gen and c not in union]
        if real and (gen or union):
            dc.eprint("join: %s has real conflicts in: %s" % (branch, ", ".join(real)))
        if not real:
            problem = resolve_generated_docs(root, gen) if gen else None
            for path in union:
                if problem is None:
                    problem = union_merge(root, path)
            if problem is None and unmerged(root):
                problem = "files still unmerged: %s" % ", ".join(unmerged(root))
            if problem is None:
                commit = dc.run_git(["commit", "--no-edit"], cwd=root, check=False, env=dc.git_env())
                if commit.returncode != 0:
                    problem = "could not commit the resolved merge: %s" % (commit.stderr or commit.stdout).strip()
            if problem is None:
                if gen and not union:
                    print("join: %s conflicts only in generated docs (%s); took %s's version and rebuilt them with docs index build"
                          % (branch, ", ".join(gen), into), flush=True)
                else:
                    if gen:
                        print("join: %s: took %s's version of generated docs: %s" % (branch, into, ", ".join(gen)), flush=True)
                    print("join: %s: kept both sides (union merge) of %s" % (branch, ", ".join(union)), flush=True)
                joined.append(branch)
                continue
            dc.eprint("join: could not resolve the docs conflict: %s" % problem)

        abort_merge(root)
        conflicting[branch] = conflicts
        if older_name:
            shown = ", ".join(conflict_files(conflicts, "stacked on an older %s; no file conflicts found" % older_name))
            dc.eprint("join: %s was cut from an older head of %s and both changed: %s. Merge %s alone, or rebase %s on the current %s."
                      % (branch, older_name, shown, branch, branch, older_name))
            skips[branch] = "stacked on an older %s, files: %s" % (older_name, shown)
            stop_reason = "%s is stacked on an older %s" % (branch, older_name)

    for b, files in conflicting.items():
        skips.setdefault(b, "conflict with %s in: %s" % (into, ", ".join(conflict_files(files))))
    if conflicting or skips or stop_code is not None:
        return finish_partial(root, args, into, joined, conflicting, stop_code, stop_branch, stop_reason, skips)

    write_join_result(root, joined, None, [])

    docs = strip_temporary_docs(root, "%s/%s" % (remote, cfg["default_branch"]))
    docs_extra: dict = {"docs": {k: v for k, v in docs.items() if k != "summaries"}, "docs_summaries": docs["summaries"]}
    if docs["summaries"]:
        out = root / DOCS_SUMMARIES_PATH
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text("\n".join(docs["summaries"]) + "\n", encoding="utf-8", newline="\n")

    base_ref = "%s/%s" % (remote, cfg["default_branch"])
    same = None if args.no_gate or not gated else trusted_same_tree(root, remote, base_ref, joined)
    extra: dict = dict(docs_extra)
    if not gated:
        extra["gate"] = "not configured"
        extra["quick_check"] = {"skipped": "gate not configured"}
        print("join: no gate ran: the gate is not configured", flush=True)
    elif same is not None:
        print("\njoin: gate on the joined head skipped: its tree equals that of %s, whose gate result "
              "is trusted for that head and for %s" % (same, base_ref), flush=True)
        extra["quick_check"] = {"skipped": "tree equals that of %s" % same}
    elif not args.no_gate:
        code, qc = quick_check(root, cfg, base_ref)
        extra["quick_check"] = qc
        write_join_result(root, joined, None, [], extra=extra)
        if code != 0:
            note = mock_interaction_note(root)
            if note:
                dc.eprint("join: " + note)
                extra["quick_check"]["join_interaction"] = note
                write_join_result(root, joined, None, [], extra=extra)
            dc.eprint("join: the light check on the joined head did not pass (exit %d); nothing pushed" % code)
            return code if code in (dc.EXIT_FAIL, dc.EXIT_USAGE, dc.EXIT_TIMEOUT) else dc.EXIT_FAIL

    extra["pre_pr_docs"] = pre_pr_docs(root)
    write_join_result(root, joined, None, [], extra=extra)
    if extra["pre_pr_docs"]["strict_failed"]:
        dc.eprint("join: docs_check.py --strict failed on the joined head (detached, as CI sees it); nothing pushed. "
                  "%s is left joined on the local branch for the orchestrator to fix." % into)
        return dc.EXIT_FAIL

    if args.push:
        pushed = dc.run_git(["push", "--quiet", "--no-verify", remote, into], cwd=root, check=False)
        if pushed.returncode != 0:
            dc.eprint("join: push of %s failed: %s" % (into, pushed.stderr.strip()))
            return dc.EXIT_FAIL
        print("join: pushed %s" % into)
        dc.ledger_record(root, "train_state", branch=into, state="pushed", by="join.py", create=True)
        if not getattr(args, "dry_run", False):
            extra["closed_prs"] = close_task_prs(root, joined, cfg["default_branch"])
            write_join_result(root, joined, None, [], extra=extra)

    head = dc.rev("HEAD", root)
    for b in joined:
        dc.ledger_record(root, "cargo", branch=into, task=b, by="join.py", create=True,
                         fields={"branch": b, "gate": "pass" if gated else "none", "joined_sha": head})
    dc.ledger_record(root, "train_state", branch=into, state="joined", by="join.py", create=True)
    print("join: joined %s" % ", ".join(joined))
    return dc.EXIT_OK


if __name__ == "__main__":
    dc.main_guard(main)
