#!/usr/bin/env python3
"""DL618: tokens per task and per release, read from the session logs, with a list-price estimate.

    delivery_cost.py [--root DIR] [--logs DIR ...] [--prices FILE] [--write] [--json]

Reads the Claude Code session logs (`~/.claude/projects/<folder of the root>/**/*.jsonl`, or `--logs`). Each
assistant message counts once (a log repeats one message for each of its content blocks). A message belongs to
  1. the task of the ledger agent row whose `session` or `id` is the log's session id, else
  2. the task in the name of the git branch the message was written on (`<TASK>-<slug>`), else
  3. "unattributed" (the orchestrator's own work on main).
A release adds the tasks of its train's cargo. The dollar figure is the tokens times the list prices in
references/list-prices.json: an estimate, not a bill. It is a report only: no hook, gate or watcher reads it.
`--write` stores the result in the ledger under `costs`. Without it nothing is written. The Full Progress page
is not touched. Exit 0 always. Standard library only.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import delivery_ledger as L  # noqa: E402

PRICES_PATH = os.path.join(os.path.dirname(HERE), "references", "list-prices.json")
TASK_RE = re.compile(r"^([A-Z][A-Z0-9]*?\d+)(?:-|$)")
FIELDS = ("input", "output", "cache_write", "cache_read")
UNATTRIBUTED = "unattributed"


def load_prices(path=None) -> dict:
    try:
        with open(path or PRICES_PATH, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        data = {}
    return data if isinstance(data, dict) else {}


def default_log_dirs(root) -> list:
    base = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")
    slug = re.sub(r"[^A-Za-z0-9]", "-", str(Path(root).resolve()))
    return [os.path.join(base, "projects", slug)]


def log_files(dirs) -> list:
    out = []
    for d in dirs:
        p = Path(d)
        if p.is_file():
            out.append(p)
        elif p.is_dir():
            out += sorted(p.rglob("*.jsonl"))
    return out


def blank() -> dict:
    return {"input": 0, "output": 0, "cache_write_5m": 0, "cache_write_1h": 0, "cache_read": 0, "messages": 0, "usd": 0.0}


def family_of(model, prices) -> dict:
    fam = prices.get("families") if isinstance(prices.get("families"), dict) else {}
    name = str(model or "").lower()
    for key, row in fam.items():
        if key.lower() in name and isinstance(row, dict):
            return row
    return fam.get(prices.get("default")) or {"input": 0.0, "output": 0.0}


def usd(use: dict, model, prices) -> float:
    """List-price dollars of one message's token counts."""
    row = family_of(model, prices)
    i, o = float(row.get("input") or 0), float(row.get("output") or 0)
    w5 = float(prices.get("cache_write_5m_x") or 1.25)
    w1 = float(prices.get("cache_write_1h_x") or 2.0)
    rd = float(prices.get("cache_read_x") or 0.1)
    total = (use["input"] * i + use["output"] * o + use["cache_write_5m"] * i * w5
             + use["cache_write_1h"] * i * w1 + use["cache_read"] * i * rd)
    return total / 1_000_000.0


def read_messages(path) -> dict:
    """{message id: {session, branch, model, use}} of one log; the last line of a message id wins."""
    out = {}
    try:
        f = open(path, encoding="utf-8", errors="replace")
    except OSError:
        return out
    with f:
        for line in f:
            if '"usage"' not in line:
                continue
            try:
                d = json.loads(line)
            except ValueError:
                continue
            msg = d.get("message") if isinstance(d, dict) else None
            if not isinstance(msg, dict) or not isinstance(msg.get("usage"), dict):
                continue
            u = msg["usage"]
            cc = u.get("cache_creation") if isinstance(u.get("cache_creation"), dict) else None
            total_w = int(u.get("cache_creation_input_tokens") or 0)
            w1 = int(cc.get("ephemeral_1h_input_tokens") or 0) if cc else 0
            w5 = int(cc.get("ephemeral_5m_input_tokens") or 0) if cc else total_w
            key = msg.get("id") or d.get("uuid") or "%s:%d" % (path, len(out))
            out[key] = {"session": d.get("sessionId") or Path(path).stem, "branch": d.get("gitBranch") or "",
                        "model": msg.get("model"),
                        "use": {"input": int(u.get("input_tokens") or 0), "output": int(u.get("output_tokens") or 0),
                                "cache_write_5m": w5, "cache_write_1h": w1,
                                "cache_read": int(u.get("cache_read_input_tokens") or 0)}}
    return out


def task_of(m, by_session) -> str:
    t = by_session.get(m["session"])
    if t:
        return t
    hit = TASK_RE.match(m["branch"].split("/")[-1]) if m["branch"] else None
    return hit.group(1) if hit else UNATTRIBUTED


def add(row, use, cost):
    for k in ("input", "output", "cache_write_5m", "cache_write_1h", "cache_read"):
        row[k] += use[k]
    row["messages"] += 1
    row["usd"] += cost


def summarize(led, messages, prices) -> dict:
    """{'tasks': {id: row}, 'releases': {name: row}} from the ledger and a {id: message} dict."""
    by_session = {}
    for a in led.get("agents") or []:
        if isinstance(a, dict) and a.get("task"):
            for k in ("session", "id"):
                if a.get(k):
                    by_session[str(a[k])] = str(a["task"])
    tasks = {}
    for m in messages.values():
        t = task_of(m, by_session)
        row = tasks.setdefault(t, blank())
        add(row, m["use"], usd(m["use"], m["model"], prices))
    releases = {}
    for tr in led.get("trains") or []:
        if not isinstance(tr, dict):
            continue
        ids = [str(c.get("task")) for c in tr.get("cargo") or [] if isinstance(c, dict) and c.get("task")]
        rows = [tasks[i] for i in ids if i in tasks]
        if not rows:
            continue
        name = "RELEASE-%s" % tr["release_no"] if tr.get("release_no") is not None else str(tr.get("id") or tr.get("branch"))
        agg = releases.setdefault(name, dict(blank(), tasks=[]))
        for r in rows:
            for k in ("input", "output", "cache_write_5m", "cache_write_1h", "cache_read", "messages", "usd"):
                agg[k] += r[k]
        agg["tasks"] += [i for i in ids if i in tasks]
    for group in (tasks, releases):
        for row in group.values():
            row["usd"] = round(row["usd"], 4)
    return {"tasks": tasks, "releases": releases}


def collect(root, dirs=None, prices=None, led=None) -> dict:
    prices = prices if prices is not None else load_prices()
    led = led if led is not None else L.load(root)
    messages = {}
    for f in log_files(dirs or default_log_dirs(root)):
        for k, v in read_messages(f).items():
            messages["%s|%s" % (v["session"], k)] = v
    res = summarize(led, messages, prices)
    res.update({"estimate": "list price, not a bill", "unit": "usd", "logs": len(messages)})
    return res


def fmt_tokens(n) -> str:
    return "%.1fM" % (n / 1e6) if n >= 1e6 else "%.0fk" % (n / 1e3) if n >= 1e3 else str(n)


def render(res) -> str:
    lines = ["Tokens and list-price estimate (an estimate, not a bill; %d messages read)" % res.get("logs", 0), ""]
    for title, group in (("Per task", res["tasks"]), ("Per release", res["releases"])):
        if not group:
            continue
        lines.append(title)
        lines.append("%-16s %9s %9s %9s %9s %9s" % ("", "in", "out", "cache wr", "cache rd", "usd"))
        for name, r in sorted(group.items(), key=lambda kv: -kv[1]["usd"]):
            lines.append("%-16s %9s %9s %9s %9s %9.2f" % (
                name[:16], fmt_tokens(r["input"]), fmt_tokens(r["output"]),
                fmt_tokens(r["cache_write_5m"] + r["cache_write_1h"]), fmt_tokens(r["cache_read"]), r["usd"]))
        lines.append("")
    if len(lines) == 2:
        lines.append("no session log with usage found")
    return "\n".join(lines).rstrip()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", default=None)
    ap.add_argument("--logs", action="append", help="a log folder or file (repeatable); default: the Claude Code folder of the root")
    ap.add_argument("--prices", default=None)
    ap.add_argument("--write", action="store_true", help="store the result in the ledger under `costs`")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    root = L.find_root(args.root) if args.root is None else Path(args.root)
    if root is None:
        print("delivery_cost: no .delivery/ folder found", file=sys.stderr)
        return 0
    res = collect(root, args.logs, load_prices(args.prices))
    if args.write:
        def fn(led):
            led["costs"] = dict(res, updated_at=L.iso())
        L.update(root, fn)
    print(json.dumps(res, indent=2) if args.json else render(res))
    return 0


if __name__ == "__main__":
    sys.exit(main())
