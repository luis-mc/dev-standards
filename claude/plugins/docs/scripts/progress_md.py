"""Full Progress as GitHub Markdown, from the project's registry. No model, no network.

`build(registry, repo, now)` returns the text of full-progress.md. `repo` is "owner/name" (for the pull request
links) or None. Standard library only. Written to the orphan progress branch by progress_branch.py.
"""
import datetime as dt
import json
import os
import re
import sys
from collections import Counter, defaultdict
from urllib.parse import quote

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import progress_groups as PG  # noqa: E402
import ci_live as CL  # noqa: E402  (R5.71, R5.72: the same stale rule and run times as the HTML page)

# One colour per status, as small flat badges (GitHub serves them through its image proxy).
COLOR = {"Needs you": "cf222e", "Running": "bf8700", "Waiting": "8250df", "On hold": "6e7781",
         "To do": "57606a", "Built": "0969da", "Live": "1a7f37", "Dropped": "6e7781"}
ORDER = ["Needs you", "Running", "Waiting", "On hold", "To do", "Built", "Live", "Dropped"]
CI_COLOR = {"passed": "Live", "failed": "Needs you", "running": "Running", "queued": "Waiting",
            "cancelled": "Dropped", "skipped": "Dropped"}


def badge(status, text=None):
    label = quote((text or status).replace("-", "--").replace("_", "__"))
    return f"![{status}](https://img.shields.io/badge/{label}-{COLOR.get(status, '6e7781')}?style=flat-square)"


def cell(s):
    return str(s or "—").replace("|", "\\|").replace("\n", " ")


def when(s):
    """'2026-12-08T18:16+00:00' -> '08 Dec 18:16'."""
    try:
        return dt.datetime.fromisoformat(s).strftime("%d %b %H:%M")
    except (TypeError, ValueError):
        return s or "—"


def _parse(s):
    d = dt.datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    return d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)


def latest_runs(x):
    """The newest run of each CI workflow on the task's head, as the record fetched them (ci_runs)."""
    newest = {}
    for u in (x.get("ci_runs") or {}).get("runs", []):
        if u["name"] not in newest or u.get("created", "") > newest[u["name"]].get("created", ""):
            newest[u["name"]] = u
    return sorted(newest.values(), key=lambda u: u["name"].lower())


def ci_summary(runs):
    if not runs:
        return ""
    n = Counter(u["state"] for u in runs)
    parts = [f"{n[k]} {k}" for k in ("failed", "running", "queued", "passed", "cancelled") if n[k]]
    return f"CI {len(runs)} workflows: " + ", ".join(parts)


ON_HOLD = "on hold"     # R5.73: what an On hold task or release shows in place of an Expected time


def expected_of(x):
    """R5.73: `on hold` for an On hold task or release, else its Expected."""
    return ON_HOLD if x.get("status") == "On hold" else x.get("expected")


def title_of(x):
    return re.sub(r"^RELEASE-\d+:\s*", "", x.get("item", ""))


def plugin_stamp():
    """The plugin that wrote the page, like luismc-docs 2.41.2, read from its own plugin.json; or empty."""
    try:
        here = os.path.dirname(os.path.abspath(__file__))
        with open(os.path.join(here, os.pardir, ".claude-plugin", "plugin.json"), encoding="utf-8") as f:
            d = json.load(f)
        return "%s %s" % (d["name"], d["version"])
    except (OSError, ValueError, KeyError):
        return ""


def build(reg, repo=None, now=None, name=None, open_decisions=0):
    tasks = [t for t in reg.get("tasks", []) if isinstance(t, dict)]
    now = now or dt.datetime.now(dt.timezone.utc)
    out = []

    def pr_link(x):
        if not x.get("pr"):
            return ""
        return f"[PR #{x['pr']}](https://github.com/{repo}/pull/{x['pr']})" if repo else f"PR #{x['pr']}"

    def run_link(u):
        rid = u["url"].rstrip("/").split("/")[-1]
        what = f"{u['name']} run {rid} · {u.get('event', '').replace('_', ' ')} on {u.get('branch', '')}"
        return f"[{what}]({u['url']} \"{what}\")"

    def duration(u, fetched):
        # R5.72: a running run's elapsed ends at the fetch, never at the render; a stale one says `running at HH:MM UTC`
        return CL.run_time(u, fetched, now) or "—"

    def stale_note(x):
        # R5.71: a task's CI summary says when its snapshot is stale
        fetched = (x.get("ci_runs") or {}).get("fetched_at")
        return CL.snapshot_note(fetched, now) if latest_runs(x) and CL.is_stale(fetched, now) else ""

    def table(head, rows, align=None):
        out.append("| " + " | ".join(head) + " |")
        out.append("|" + "|".join(align or [":--"] * len(head)) + "|")
        for r in rows:
            # <sub>: GitHub Markdown has no font size; sub text is the one smaller size it keeps.
            out.append("| " + " | ".join(f"<sub>{v}</sub>" for v in r) + " |")
        out.append("")

    def open_section(title, is_open=True, level=2):
        # A Markdown heading, so GitHub lists it in the file's Outline menu, then the folding body.
        out.append(f"{'#' * level} {title}\n")
        out.append(f"<details{' open' if is_open else ''}>")
        out.append("<summary><sub>Show / hide</sub></summary>\n")

    def close_section():
        out.append("</details>\n")

    groups, rest = PG.group_by_release(tasks)     # R5.52: the grouping the HTML page uses
    riders = {rel["id"]: rs for rel, rs in groups}
    c = Counter(x.get("status") for x in tasks)
    label = name or (repo.split("/")[-1] if repo else reg.get("project") or "project")

    out.append("# Full Progress")
    changed = PG.last_change(reg, now)      # DS354: the one clock of both pages, the last record change
    out.append(f"**{label}** · last update {changed:%d %b %Y, %H:%M} UTC · generated from `docs/project/registry.json`" + (" by " + plugin_stamp() if plugin_stamp() else "") + "\n")
    shown = PG.counters(tasks, now, open_decisions)      # DS354: the same list the HTML header calls
    if shown:
        table([lab for _k, lab, _n in shown], [[f"**{n}**" for _k, _l, n in shown]], [":-:"] * len(shown))
    needs = [x for x in tasks if x.get("status") == "Needs you"]
    if needs:
        out.append(f"{badge('Needs you', f'{len(needs)} need you')} "
                   + "; ".join(f"`{x['id']}` {x['item']}" for x in needs))
    else:
        out.append(badge("Live", "nothing needs you"))
    out.append("")

    open_rel = [rel for rel, _ in groups]
    if open_rel:
        open_section(f"Releases in flight ({len(open_rel)})")
        theme = {"doneTaskBkgColor": "#DCEFE4", "doneTaskBorderColor": "#17784A",
                 "activeTaskBkgColor": "#FBEBC8", "activeTaskBorderColor": "#B26A00",
                 "taskBkgColor": "#DDE6FA", "taskBorderColor": "#2D46C8",
                 "taskTextColor": "#141A23", "taskTextDarkColor": "#141A23", "taskTextOutsideColor": "#141A23",
                 "taskTextLightColor": "#141A23", "todayLineColor": "#C0352B", "gridColor": "#D5DAE1",
                 "sectionBkgColor": "#3D63DD", "altSectionBkgColor": "#9A6BE8", "sectionBkgColor2": "#3D63DD",
                 "fontSize": "12px"}
        if any(r.get("phases") for r in open_rel):
            out.append("```mermaid")
            out.append("%%{init: " + json.dumps({"theme": "base", "themeVariables": theme,
                                                  "gantt": {"barHeight": 18, "fontSize": 12, "sectionFontSize": 12}})
                       .replace('"', "'") + "}%%")
            out.append("gantt\n  dateFormat YYYY-MM-DDTHH:mm\n  axisFormat %H:%M")
            for r in open_rel:
                if r.get("phases"):
                    out.append(f"  section RELEASE-{r['release']}")
                    for i, p in enumerate(r["phases"]):
                        s, e = _parse(p["start"]), _parse(p["end"])
                        tag = "done, " if e <= now else ("active, " if s <= now else "")
                        out.append(f"  R{r['release']} {p['name']} :{tag}r{r['release']}p{i}, "
                                   f"{p['start'][:16]}, {p['end'][:16]}")
                    out.append(f"  R{r['release']} Live :milestone, r{r['release']}m, {r['phases'][-1]['end'][:16]}, 0m")
            out.append("```\n")
        for r in open_rel:
            open_section(f"RELEASE-{r['release']} — {cell(title_of(r))}", True, 3)
            table(["Status", "Expected live", "Pull request", "Basis"],
                  [[badge(r["status"]), f"**{cell(expected_of(r))}**", pr_link(r) or "own run (not opened yet)",
                    cell(r.get("expected_basis"))]])
            runs = latest_runs(r)
            if runs:
                fetched = (r.get("ci_runs") or {}).get("fetched_at")
                # R5.74: the table's heading names its release and sits inside the release's own Show / hide block
                out.append(f"**{CL.snapshot_note(fetched, now, 'RELEASE-%s' % r['release'])}** · {ci_summary(runs)}\n")
                table(["CI workflow", "State", "Started", "Time", "Run"],
                      [[cell(u["name"]), badge(CI_COLOR.get(u["state"], "Dropped"), u["state"]),
                        when(u.get("created"))[-5:] + " UTC", duration(u, fetched), run_link(u)] for u in runs],
                      [":--", ":--", ":-:", "--:", ":-:"])
            if r.get("phases"):
                rows = []
                for p in r["phases"]:
                    s, e = _parse(p["start"]), _parse(p["end"])
                    st = badge("Live", "done") if e <= now else (
                        badge("Running", "in progress") if s <= now else badge("To do", "next"))
                    rows.append([p["name"].capitalize(), s.strftime("%H:%M"), e.strftime("%H:%M"), st])
                table(["Phase", "Start", "End", "State"], rows, [":--", ":-:", ":-:", ":--"])
            rs = riders.get(r["id"], [])
            if rs:
                table(["Task", "Status", "Work", "Expected", "PR / CI"],
                      [[f"`{x['id']}`", badge(x["status"]), cell(x["item"]), cell(expected_of(x)),
                        " · ".join(v for v in (pr_link(x), ci_summary(latest_runs(x)), stale_note(x)) if v) or "—"] for x in rs])
            close_section()
        close_section()

    std_head = ["Task", "Work", "Expected", "Waiting on"]
    sections = [
        ("Needs you", [x for x in rest if x.get("status") == "Needs you"]),
        ("Running outside a release", [x for x in rest if x.get("status") == "Running"]),
        ("Waiting and on hold", [x for x in rest if x.get("status") in ("Waiting", "On hold")]),
        ("To do", [x for x in rest if x.get("status") == "To do"]),
        ("Built, not released", [x for x in rest if x.get("status") == "Built"]),
    ]
    for title, rows in sections:
        if rows:
            open_section(f"{title} ({len(rows)})", title in ("Needs you", "Running outside a release"))
            table(std_head, [[f"`{x['id']}`", cell(x["item"]), cell(expected_of(x)),
                              cell(x.get("needs_reason") if title == "Needs you" and x.get("needs_reason")
                                   else x.get("expected_basis"))] for x in rows])
            close_section()

    cut = (now - dt.timedelta(days=2)).strftime("%Y-%m-%dT%H:%M")
    live = sorted((x for x in tasks if x.get("status") == "Live" and (x.get("changed") or "") >= cut),
                  key=lambda x: x.get("changed", ""), reverse=True)
    if live:
        open_section(f"Shipped in the last 48 hours ({len(live)})", False)
        table(["Task", "Work", "Release", "Live since"],
              [[f"`{x['id']}`", cell(x["item"]),
                f"RELEASE-{x['release']}" if x.get("release") else cell(x.get("rides")),
                when(x.get("changed"))] for x in live])
        close_section()

    if tasks:
        open_section(f"All tasks by feature ({len(tasks)})", False)
        feat = defaultdict(Counter)
        for x in tasks:
            feat[x.get("owner") or "project"][x.get("status")] += 1
        rows = []
        for f, cc in sorted(feat.items(), key=lambda kv: (-sum(kv[1].values()), kv[0])):
            total = sum(cc.values())
            done = cc["Live"] + cc["Dropped"]
            rows.append([f, str(cc["Running"] + cc["Waiting"] + cc["On hold"] + cc["To do"] + cc["Needs you"]),
                         str(cc["Built"]), str(cc["Live"]), str(total), f"{100 * done // total}%"])
        table(["Feature", "Open", "Built", "Live", "Total", "Done"], rows, [":--", "--:", "--:", "--:", "--:", "--:"])
        close_section()
    out.append("---")
    out.append("<sub>Written by script on every task change; no model, no tokens. "
               "The record is the source; edit it with <code>project_artifacts.py</code>, never this file.</sub>")
    return "\n".join(out) + "\n"
