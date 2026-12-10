#!/usr/bin/env python3
"""Refuse a push after a failed or stale gate result (DL546).

    gate_push_check.py --commit SHA --branch NAME [--local-ref REF]

Called by the pre-push hook once per pushed branch, before the guards. It reads the
last gate result (.delivery/gate-result.json of this checkout, or the newest one in
another worktree of the repository whose head is SHA, DL426) and refuses the push when:

- there is no result for this branch (its "branch" is neither NAME nor the pushed local
  branch), unless gate.json has "ci_gate": true (DL-83: the branch CI run is the gate);
- the result failed ("pass" is not true);
- the result is for a different head and the diff from that head to SHA changes a file
  outside gate.json "inert_paths" (or that head is not in this repository).

A result for a different head whose diff to SHA touches only inert paths is accepted.
Not checked: a push to the default branch or to a gate.json "release_branches" branch
(the watcher's pushes; their gate is the join and the ready pull request's CI), and a push
whose source is a bare commit rather than a branch or HEAD (the marker and record commits
that delivery scripts push to helper branches).
A repository without scripts/delivery/gate.json is not checked (the hook skips this
script when it is absent, so older installs are unchanged). There is no bypass flag;
`git push --no-verify` stays the one documented bypass of the whole hook.

Exit: 0 allowed, 1 refused (one line saying why and the command that runs the gate),
2 usage/configuration error.
"""
from __future__ import annotations

import argparse
import fnmatch
import sys

sys.dont_write_bytecode = True  # keep scripts/delivery/ free of __pycache__ (a clean tree is required)

import delivery_common as dc

GATE_COMMAND = "python3 scripts/delivery/branch_gate.py"


def problem(root, head: str, branches: set[str], result, inert_paths: list[str]) -> str | None:
    """Why the push of `head` is refused, or None when the gate result allows it."""
    if not isinstance(result, dict) or result.get("branch") not in branches:
        return "no gate result for this branch (%s)" % dc.GATE_RESULT_PATH
    r_head = str(result.get("head") or "")
    if result.get("pass") is not True:
        return "the last gate result is FAIL (head %s)" % (r_head[:12] or "?")
    if r_head == head:
        return None
    if not r_head or dc.rev(r_head, root) is None:
        return "the last gate result is for %s, which is not in this repository" % (r_head[:12] or "no head")
    out = dc.run_git(["diff", "--name-only", "--no-renames", "-z", r_head, head], cwd=root, check=False)
    if out.returncode != 0:
        return "the last gate result is for %s and the diff to %s failed" % (r_head[:12], head[:12])
    files = sorted(f for f in out.stdout.split("\0") if f)
    bad = [f for f in files if not any(dc.widen_match(f, e) for e in inert_paths)]
    if bad:
        more = " and %d more" % (len(bad) - 1) if len(bad) > 1 else ""
        return "the last gate result is for %s, and %s changed since (%s%s)" % (
            r_head[:12], head[:12], bad[0], more)
    return None


def local_branch(root, local_ref: str) -> str | None:
    """The local branch a pushed source names: '' for HEAD on a detached checkout, None for a bare commit."""
    if local_ref.startswith("refs/heads/"):
        return local_ref[len("refs/heads/"):]
    if local_ref == "HEAD":
        return dc.current_branch(root)
    return None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="gate_push_check.py", description=__doc__.split("\n\n")[0])
    ap.add_argument("--commit", required=True)
    ap.add_argument("--branch", required=True, help="the pushed branch (remote name)")
    ap.add_argument("--local-ref", default="HEAD", help="the pushed source as git names it (refs/heads/X, HEAD or a sha)")
    args = ap.parse_args(argv)
    root = dc.repo_root()
    if not (root / dc.GATE_JSON_PATH).is_file():
        return dc.EXIT_OK  # no gate configured: nothing to check
    cfg = dc.load_gate(root)
    if args.branch == cfg["default_branch"] or any(fnmatch.fnmatchcase(args.branch, g) for g in cfg["release_branches"]):
        return dc.EXIT_OK
    local = local_branch(root, args.local_ref)
    if local is None:
        return dc.EXIT_OK  # a bare commit pushed to a helper branch, not a task branch
    head = dc.rev(args.commit, root)
    if head is None:
        raise dc.DeliveryError("commit '%s' does not resolve" % args.commit)
    result = dc.find_gate_result(root, head)
    branches = {b for b in (args.branch, local) if b}
    if cfg.get("ci_gate") is True and (not isinstance(result, dict) or result.get("branch") not in branches):
        return dc.EXIT_OK  # DL-83: no local gate on the CI-gate path; a stored result still counts
    why = problem(root, head, branches, result, list(cfg.get("inert_paths") or []))
    if why is None:
        return dc.EXIT_OK
    dc.eprint("pre-push: blocked: %s. Run the gate on %s, then push again: %s" % (why, head[:12], GATE_COMMAND))
    return dc.EXIT_FAIL

if __name__ == "__main__":
    dc.main_guard(main)
