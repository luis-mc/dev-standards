#!/usr/bin/env python3
"""secret_scan_range.py: the commit range the per-push and per-pull-request secret scan reads (STACKSPEC §12, DL592).

The CI scan of one push or pull request reads only the commits it added, not all history. Full history runs every
night and whenever `.gitleaks.toml` changes (the `secret-scan-full.yml` workflow). This script prints the value for
`gitleaks git --log-opts=`: `<base>..<head>` for a range, or `<head>` for full history.

  secret_scan_range.py --event EVENT [--before SHA] [--base SHA] [--head REF] [--config PATH] [--repo DIR]

EVENT `push` takes its base from --before (`github.event.before`). EVENT `pull_request` or `pull_request_target` takes
it from --base (`github.event.pull_request.base.sha`). Any other event has no base.

The range fails closed. Every doubt prints full history, never an empty scan, and the reason goes to stderr:
  - no base, an empty base, a base of only zeros (a new branch), or an event with no base;
  - a shallow clone;
  - a base or head commit this clone does not have;
  - a base that is not an ancestor of the head (a force push or a rewritten branch);
  - a range with no commits;
  - a change to the gitleaks config inside the range, or a git command that fails.
The exit code is 0 in every case: an unexpected error prints full history too. A scan that reads more is slow, never blind.
Standard library only.
"""
from __future__ import annotations

import argparse
import subprocess
import sys

CONFIG = ".gitleaks.toml"
RANGE_EVENTS = {"push": "before", "pull_request": "base", "pull_request_target": "base"}


def _git(repo: str, *args: str):
    """(exit code, stdout) of one git command; a missing git or a timeout is a failure (code 127)."""
    try:
        r = subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.SubprocessError):
        return 127, ""
    return r.returncode, r.stdout


def plan(event: str, before: str, base: str, head: str, config: str, repo: str):
    """(log-opts value, reason). A range is `base..head`; anything else is `head`, full history."""
    kind = RANGE_EVENTS.get(event or "")
    if kind is None:
        return head, "event %r has no base commit" % event
    sha = (before if kind == "before" else base or "").strip()
    if not sha or set(sha) <= {"0"}:
        return head, "no base commit (a new branch, or none given)"
    code, out = _git(repo, "rev-parse", "--is-shallow-repository")
    if code != 0 or out.strip() != "false":
        return head, "shallow clone, or the clone could not be read"
    for ref in (sha, head):
        if _git(repo, "cat-file", "-e", ref + "^{commit}")[0] != 0:
            return head, "commit %s is not in this clone" % ref
    if _git(repo, "merge-base", "--is-ancestor", sha, head)[0] != 0:
        return head, "base %s is not an ancestor of the head (force push or rewritten branch)" % sha[:12]
    code, out = _git(repo, "rev-list", "--count", "%s..%s" % (sha, head))
    count = out.strip()
    if code != 0 or not count.isdigit() or int(count) == 0:
        return head, "the range %s..%s has no commits" % (sha[:12], head)
    code, out = _git(repo, "diff", "--name-only", sha, head, "--", config)
    if code != 0 or out.strip():
        return head, "%s changed in the range, or the diff failed" % config
    return "%s..%s" % (sha, head), "%s commit(s) added" % count


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Print the --log-opts value for the CI secret scan.")
    ap.add_argument("--event", default="")
    ap.add_argument("--before", default="")
    ap.add_argument("--base", default="")
    ap.add_argument("--head", default="HEAD")
    ap.add_argument("--config", default=CONFIG)
    ap.add_argument("--repo", default=".")
    try:
        a = ap.parse_args(argv)
    except SystemExit:
        print("HEAD")
        print("secret_scan_range: bad arguments, so full history", file=sys.stderr)
        return 0
    try:
        opts, why = plan(a.event, a.before, a.base, a.head, a.config, a.repo)
    except Exception as e:  # fail closed: any surprise reads full history
        opts, why = a.head, "error %s" % type(e).__name__
    print(opts)
    print("secret_scan_range: %s (%s)" % ("range" if ".." in opts else "full history", why), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
