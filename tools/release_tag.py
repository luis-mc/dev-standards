#!/usr/bin/env python3
"""Write release tags for a release fold commit.

The watcher's release fold (DL-133) pushes one commit named `Release RELEASE-<n>: ...` to the default
branch. For that commit this tool writes:
  - `release-<n>`: one tag for the whole marketplace, so `/plugin marketplace add luis-mc/dev-standards#release-<n>` pins it;
  - `<plugin>-v<version>`: one tag for each plugin whose "version" in its plugin.json changed in that commit.
A commit that is not a release fold gets no tag. A tag that exists is never moved or forced; one that
points elsewhere is reported and skipped. Standard library only.

Usage: python tools/release_tag.py [--rev HEAD] [--push] [--dry-run]
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

RELEASE_RE = re.compile(r"^Release RELEASE-(\d+)\b")
MANIFEST_GLOB = "claude/plugins/*/.claude-plugin/plugin.json"


def git(*args: str, cwd: str | None = None) -> tuple[int, str]:
    p = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.returncode, p.stdout.strip() if p.returncode == 0 else (p.stderr.strip() or p.stdout.strip())


def manifest_versions(rev: str, cwd: str | None) -> dict[str, tuple[str, str]]:
    """{manifest path: (plugin name, version)} at a revision. Unreadable files are left out."""
    rc, out = git("ls-tree", "-r", "--name-only", rev, "--", "claude/plugins", cwd=cwd)
    found = {}
    if rc != 0:
        return found
    for path in out.splitlines():
        if not re.fullmatch(r"claude/plugins/[^/]+/\.claude-plugin/plugin\.json", path):
            continue
        rc, text = git("show", "%s:%s" % (rev, path), cwd=cwd)
        try:
            data = json.loads(text) if rc == 0 else {}
        except ValueError:
            continue
        if isinstance(data, dict) and data.get("name") and data.get("version"):
            found[path] = (str(data["name"]), str(data["version"]))
    return found


def plan(rev: str, cwd: str | None = None) -> list[tuple[str, str]]:
    """(tag, commit sha) pairs to write for `rev`. Empty when `rev` is not a release fold commit."""
    rc, sha = git("rev-parse", "--verify", rev + "^{commit}", cwd=cwd)
    if rc != 0:
        raise SystemExit("release_tag: unknown revision %s" % rev)
    rc, subject = git("log", "-1", "--format=%s", sha, cwd=cwd)
    m = RELEASE_RE.match(subject)
    if not m:
        return []
    tags = ["release-%s" % m.group(1)]
    now = manifest_versions(sha, cwd)
    rc, _ = git("rev-parse", "--verify", sha + "~1", cwd=cwd)
    before = manifest_versions(sha + "~1", cwd) if rc == 0 else {}
    for path, (name, version) in sorted(now.items()):
        if before.get(path) != (name, version):
            tags.append("%s-v%s" % (name, version))
    return [(t, sha) for t in tags]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--rev", default="HEAD", help="the fold commit (default HEAD)")
    ap.add_argument("--push", action="store_true", help="push each new tag to origin (never forced)")
    ap.add_argument("--dry-run", action="store_true", help="print the tags and write nothing")
    ap.add_argument("--repo", default=None, help="repository folder (default: the current one)")
    args = ap.parse_args(argv)
    wanted = plan(args.rev, args.repo)
    if not wanted:
        print("release_tag: %s is not a release fold commit, no tag" % args.rev)
        return 0
    status = 0
    fresh = []
    for tag, sha in wanted:
        rc, at = git("rev-parse", "--verify", "-q", "refs/tags/%s^{commit}" % tag, cwd=args.repo)
        if rc == 0:
            same = at == sha
            print("release_tag: %s exists%s" % (tag, "" if same else " at another commit %s, left alone" % at[:12]))
            status = status or (0 if same else 1)
            continue
        print("release_tag: %s -> %s" % (tag, sha[:12]))
        if args.dry_run:
            continue
        ident = []
        for key, fallback in (("user.name", "release-tag"), ("user.email", "release-tag@users.noreply.github.com")):
            if git("config", "--get", key, cwd=args.repo)[0] != 0:
                ident += ["-c", "%s=%s" % (key, fallback)]  # a runner has no git identity
        rc, err = git(*ident, "tag", "-a", tag, sha, "-m", "Release tag %s" % tag, cwd=args.repo)
        if rc != 0:
            print("release_tag: could not tag %s: %s" % (tag, err), file=sys.stderr)
            status = 1
            continue
        fresh.append(tag)
    if args.push and fresh and not args.dry_run:
        rc, err = git("push", "origin", *["refs/tags/%s" % t for t in fresh], cwd=args.repo)
        if rc != 0:
            print("release_tag: push failed: %s" % err, file=sys.stderr)
            status = 1
    return status


if __name__ == "__main__":
    sys.exit(main())
