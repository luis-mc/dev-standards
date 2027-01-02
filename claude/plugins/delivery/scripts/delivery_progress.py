#!/usr/bin/env python3
"""Task statuses from facts, no model (DELIVERYSPEC DL-136, DL-138).

The project record says Built or Live only when a session remembers to say it. The ledger and git already know
when a train merged, when its smoke passed and when its package was installed. This module turns those facts into
the statuses the record should show, and the record script writes them in one locked call.

    delivery_progress.py drift [--root DIR] [--json]   rows that disagree with the ledger and git; exit 1 when any
    delivery_progress.py sync  [--root DIR] [--dry-run]  write the statuses the facts give (set-task-statuses)

Only local files and local git are read: no host call, no fetch. Rows only move forward (Built, then Live);
a Dropped row and a row already at or past the status are left alone. A merge whose release is not out is Built;
it is Live when deploy (smoke), install and the manifest's `merged_status` leave nothing pending.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import delivery_config as C  # noqa: E402
import delivery_ledger as L  # noqa: E402

RANK = {"Built": 1, "Live": 2}
LOCK_FAIL_REL = os.path.join(".claude", "artifacts-record.lock-failed")
MERGED_TRAIN = ("merged", "live", "cleaned")
TASK_BRANCH_RE = re.compile(r"^origin/([A-Z]{2,5}[0-9]+)-")
FIX_HINT = 'python3 "%s" sync'


def record_files(root):
    """(tasks, manifest) of the project record, ([], {}) when there is none. Reads files only."""
    rel = "docs/project"
    try:
        cfg = json.loads((Path(root) / "docs" / "docs.json").read_text(encoding="utf-8"))
        if isinstance(cfg, dict) and isinstance(cfg.get("record_dir"), str) and cfg["record_dir"]:
            rel = cfg["record_dir"]
    except (OSError, ValueError, TypeError):
        pass
    out = []
    for name in ("registry.json", "manifest.json"):
        try:
            data = json.loads((Path(root) / rel / name).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        out.append(data if isinstance(data, dict) else {})
    tasks = out[0].get("tasks")
    return ([t for t in tasks if isinstance(t, dict) and t.get("id")] if isinstance(tasks, list) else []), out[1]


def _git(root, *args):
    try:
        r = subprocess.run(["git", *args], cwd=str(root), capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout if r.returncode == 0 else None


def git_facts(root):
    """Local git only: ({task id: origin branch merged into the default branch}, set of tags)."""
    head = _git(root, "symbolic-ref", "--short", "refs/remotes/origin/HEAD")
    base = (head or "").strip() or "origin/main"
    tip = (_git(root, "rev-parse", base) or "").strip()
    merged = {}
    for ref in (_git(root, "for-each-ref", "--format=%(refname:short)", "refs/remotes/origin") or "").split():
        m = TASK_BRANCH_RE.match(ref)
        if not m or not tip:
            continue
        sha = (_git(root, "rev-parse", ref) or "").strip()
        if sha and sha != tip and _git(root, "merge-base", "--is-ancestor", sha, base) is not None:
            merged.setdefault(m.group(1), ref)
    tags = set((_git(root, "tag", "--list") or "").split())
    return merged, tags


def installed(led, train):
    """True when an install of the product finished after the merge (and reached train['version'] when it names one)."""
    merged = L.parse_iso(train.get("merged_at"))
    want = train.get("version")
    for row in led.get("installs") or []:
        if not isinstance(row, dict) or row.get("state") != "done":
            continue
        ended = L.parse_iso(row.get("ended"))
        if merged and ended and ended < merged:
            continue
        if want and L.version_key(row.get("version")) < L.version_key(want):
            continue
        return True
    return False


def decide(train, led, cfg, manifest, tagged=False):
    """(status, why) for the tasks of a merged train: Built while deploy, smoke or install is pending, else Live."""
    smoke_ok = (train.get("smoke") or {}).get("state") == "pass"
    out = bool(train.get("live_at")) or train.get("state") in ("live", "cleaned") or smoke_ok or tagged
    deploy_pending = C.smoke_required(cfg) and not out
    installs = bool(cfg.get("install_state_files"))
    install_pending = installs and not installed(led, train)
    if deploy_pending:
        return "Built", "merged; smoke or deploy is pending"
    if install_pending:
        return "Built", "merged; the install is pending"
    if manifest.get("merged_status") in ("Built", "Done") and not (out or installs):
        return "Built", "merged; the manifest says merged_status Built and nothing confirms it is out"
    return "Live", "merged, and deploy, smoke and install leave nothing pending"


def wants(root, led=None, tasks=None, manifest=None, cfg=None, git=None):
    """Rows whose status is behind the facts: [{task, have, want, why}]. Never a backward move, never a Dropped row."""
    led = led if led is not None else L.load(root)
    if tasks is None:
        tasks, manifest = record_files(root)
    manifest = manifest or {}
    cfg = cfg if cfg is not None else L.load_config(root)
    by_id = {str(t["id"]): t for t in tasks}
    target = {}

    def want(tid, status, why):
        t = by_id.get(str(tid))
        if t is None or t.get("status") == "Dropped" or RANK.get(t.get("status"), 0) >= RANK[status]:
            return
        if tid not in target or RANK[status] > RANK[target[tid][0]]:
            target[tid] = (status, why)

    def family(release_task, cargo):
        ids = set(str(c) for c in cargo)
        if release_task is not None:
            ids.add(str(release_task["id"]))
            ids.update(str(t["id"]) for t in tasks if str(t.get("rides") or "") == str(release_task["id"]))
        return ids

    releases = {t["release"]: t for t in tasks
                if isinstance(t.get("release"), int) and not isinstance(t.get("release"), bool)}
    seen_release = set()
    for train in led.get("trains") or []:
        if not (train.get("merged_at") or train.get("state") in MERGED_TRAIN):
            continue
        rel = releases.get(train.get("release_no"))
        cargo = [c.get("task") for c in train.get("cargo") or [] if isinstance(c, dict) and c.get("task")]
        status, why = decide(train, led, cfg, manifest)
        for tid in family(rel, cargo):
            want(tid, status, "%s %s" % (train.get("id"), why))
        if rel is not None:
            seen_release.add(str(rel["id"]))
    merged, tags = git if git is not None else git_facts(root)
    for t in tasks:                                       # a release tagged by hand, no train row
        tag = str(t.get("tag") or t.get("version_tag") or "")
        if tag and tag in tags and isinstance(t.get("release"), int) and str(t["id"]) not in seen_release:
            status, why = decide({}, led, cfg, manifest, tagged=True)
            for tid in family(t, []):
                want(tid, status, "tag %s: %s" % (tag, why))
    for tid, ref in merged.items():                       # a task branch merged by hand
        t = by_id.get(tid)
        if t is None or tid in target:
            continue
        builtish = manifest.get("merged_status") in ("Built", "Done") or t.get("rides") or t.get("release")
        want(tid, "Built" if builtish else "Live", "%s is merged into the default branch" % ref)
    return [{"task": tid, "have": by_id[tid].get("status"), "want": s, "why": w} for tid, (s, w) in sorted(target.items())]


def lock_failure(root):
    """R4.42: the last record write the lock refused, or None."""
    try:
        data = json.loads((Path(root) / LOCK_FAIL_REL).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) and data.get("message") else None


def drift(root, **kw):
    """Lines that say what disagrees, and the one command that fixes it; [] when nothing does."""
    try:
        rows = wants(root, **kw)
    except Exception:  # noqa: BLE001 - a drift check never breaks a turn
        rows = []
    lines = ["%s is %s; the ledger and git say %s (%s)" % (r["task"], r["have"], r["want"], r["why"]) for r in rows]
    fail = lock_failure(root)
    if fail:
        lines.append("a record write failed at %s: %s" % (fail.get("at"), str(fail["message"])[:160]))
    if lines:
        lines.append("fix: " + FIX_HINT % os.path.abspath(__file__))
    return lines


def apply(root, rows, run=subprocess.run):
    """Write `rows` with the record script in one locked call. (rc, text); rc 0 when nothing was left undone."""
    script = L._record_script(root)
    if script is None:
        return 2, "no record script found"
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
        json.dump([{"id": r["task"], "status": r["want"]} for r in rows], f)
    try:
        res = run([sys.executable, str(script), "set-task-statuses", "--file", f.name], cwd=str(root),
                  capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.SubprocessError) as exc:
        return 2, "the record script did not run: %s" % exc
    finally:
        try:
            os.unlink(f.name)
        except OSError:
            pass
    return res.returncode, ((res.stderr or "") + (res.stdout or "")).strip()[:300]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("command", choices=("drift", "sync"))
    ap.add_argument("--root")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    root = L.find_root(args.root)
    if root is None:
        print("delivery_progress: no project here", file=sys.stderr)
        return 2
    rows = wants(root)
    if args.command == "drift":
        lines = drift(root)
        print(json.dumps({"rows": rows, "lines": lines}, indent=2) if args.json else "\n".join(lines) or "no drift")
        return 1 if lines else 0
    if not rows or args.dry_run:
        print("\n".join("%s %s -> %s (%s)" % (r["task"], r["have"], r["want"], r["why"]) for r in rows) or "nothing to write")
        return 0
    rc, text = apply(root, rows)
    print(text or ("wrote %d task statuses" % len(rows)))
    return rc


if __name__ == "__main__":
    sys.exit(main())
