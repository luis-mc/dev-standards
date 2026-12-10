#!/usr/bin/env python3
"""Pass a default-branch push whose tree equals a fully green pull-request head (DL453, D408).

A squash merge done with `gh pr merge --squash --match-head-commit` makes a commit on the
default branch whose tree is the tree of the pull-request head. When every workflow run on
that head passed, running the suite again on the default branch proves nothing new.

The check, for the pushed commit GITHUB_SHA:
  1. `gh api repos/<repo>/commits/<sha>/pulls` finds the merged pull request. One merged
     pull request is used when its merge commit is GITHUB_SHA (or not given). With more than
     one, only the one whose merge commit is GITHUB_SHA is used.
  2. `git rev-parse <sha>^{tree}` must equal `git rev-parse <head>^{tree}`.
  3. Every workflow run on the head sha (`gh api repos/<repo>/actions/runs -f head_sha=<head>`)
     is completed with conclusion `success`. The listing must be complete (total_count equals
     the runs returned), and it must hold a `pull_request` run of this workflow file (from
     GITHUB_WORKFLOW_REF) with at least one job that passed and none that failed.

All three hold: writes `passed=true` and `reason=same tree as PR #N at <head sha>` to
$GITHUB_OUTPUT and prints that line. Anything else, any `gh` or `git` error, or any doubt:
`passed=false` and the reason, so the full CI runs. Fail closed: the default and every error
path is "run everything". Always exits 0.

The helpers (gh calls, tree of a commit, fetching the head, the job check) are the ones of
ci_skip_check.py, its sibling. Python 3.11+, standard library only; `gh` and `git` are the
external tools.
"""
from __future__ import annotations

import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I leaves the script dir off sys.path
from ci_skip_check import (  # noqa: E402  one set of helpers for both skip checks
    Undecided, ensure_commit, gh_api, run_really_passed, tree_of, workflow_path)

FULL_SHA = re.compile(r"[0-9a-f]{40}")


def pick_pull(pulls: object, sha: str) -> dict:
    """The merged pull request whose merge made `sha`. Raises Undecided on any doubt."""
    if not isinstance(pulls, list) or not pulls:
        raise Undecided(f"no pull request is associated with {sha[:10]}")
    merged = [p for p in pulls if isinstance(p, dict) and p.get("merged_at")]
    exact = [p for p in merged if p.get("merge_commit_sha") == sha]
    if len(exact) == 1:
        return exact[0]
    if len(pulls) == 1 and len(merged) == 1 and not merged[0].get("merge_commit_sha"):
        return merged[0]
    if len(pulls) == 1:
        raise Undecided(f"pull request #{pulls[0].get('number') if isinstance(pulls[0], dict) else '?'} "
                        f"was not merged as {sha[:10]}")
    raise Undecided(f"{len(pulls)} pull requests and {len(exact)} merged as {sha[:10]}")


def head_runs_all_green(repo: str, head: str, wf_path: str) -> None:
    """Every workflow run on `head` passed, and this workflow ran for the pull request. Raises Undecided."""
    data = gh_api(f"repos/{repo}/actions/runs", head_sha=head, per_page="100")
    if not isinstance(data, dict) or not isinstance(data.get("workflow_runs"), list):
        raise Undecided(f"unreadable run list for {head[:10]}")
    runs = [r for r in data["workflow_runs"] if isinstance(r, dict)]
    if not runs:
        raise Undecided(f"no workflow run on {head[:10]}")
    if data.get("total_count") != len(runs):
        raise Undecided(f"run list for {head[:10]} is incomplete ({len(runs)} of {data.get('total_count')})")
    for r in runs:
        if r.get("head_sha", head) != head:
            raise Undecided(f"run {r.get('id')} is for {str(r.get('head_sha'))[:10]}, not {head[:10]}")
        if r.get("status") != "completed" or r.get("conclusion") != "success":
            raise Undecided(f"run {r.get('id')} ({r.get('name') or r.get('path')}) on {head[:10]} is "
                            f"{r.get('status')}/{r.get('conclusion')}, not completed/success")
    own = [r for r in runs if r.get("event") == "pull_request"
           and str(r.get("path", "")).split("@", 1)[0] == wf_path]
    if not own:
        raise Undecided(f"no pull_request run of {wf_path} on {head[:10]}")
    for r in own:
        if not run_really_passed(repo, r.get("id")):
            raise Undecided(f"run {r.get('id')} of {wf_path} had no job that passed, or a failed job")


def decide(env: dict[str, str]) -> tuple[bool, str]:
    sha = env.get("GITHUB_SHA", "")
    repo = env.get("GITHUB_REPOSITORY", "")
    wf_ref = env.get("GITHUB_WORKFLOW_REF", "")
    missing = [n for n, v in (("GITHUB_SHA", sha), ("GITHUB_REPOSITORY", repo),
                              ("GITHUB_WORKFLOW_REF", wf_ref)) if not v]
    if missing:
        raise Undecided("missing environment: " + ", ".join(missing))
    if not FULL_SHA.fullmatch(sha):
        raise Undecided(f"GITHUB_SHA {sha!r} is not a full sha")
    wf_path = workflow_path(wf_ref, repo)

    pr = pick_pull(gh_api(f"repos/{repo}/commits/{sha}/pulls"), sha)
    number = pr.get("number")
    head = str((pr.get("head") or {}).get("sha") or "")
    if not FULL_SHA.fullmatch(head):
        raise Undecided(f"pull request #{number} has no head sha")
    ensure_commit(head, number)
    sha_tree, head_tree = tree_of(sha), tree_of(head)
    if not sha_tree or sha_tree != head_tree:
        raise Undecided(f"tree of {sha[:10]} differs from tree of PR #{number} head {head[:10]}")
    head_runs_all_green(repo, head, wf_path)
    return True, f"same tree as PR #{number} at {head}"


def emit(passed: bool, reason: str) -> None:
    reason = " ".join(reason.split())  # one line: $GITHUB_OUTPUT is line oriented
    print(reason if passed else f"same-tree check: full CI runs ({reason})")
    target = os.environ.get("GITHUB_OUTPUT")
    if not target:
        return
    try:
        with open(target, "a", encoding="utf-8") as fh:
            fh.write(f"passed={'true' if passed else 'false'}\nreason={reason}\n")
    except OSError as exc:
        print(f"same-tree check: could not write {target}: {exc}", file=sys.stderr)


def main() -> int:
    try:
        passed, reason = decide(dict(os.environ))
    except Undecided as exc:
        passed, reason = False, str(exc)
    except Exception as exc:  # fail closed on anything unexpected: the full CI runs
        passed, reason = False, f"unexpected {type(exc).__name__}: {exc}"
    emit(passed, reason)
    return 0


if __name__ == "__main__":
    sys.exit(main())
