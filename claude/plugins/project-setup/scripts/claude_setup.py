#!/usr/bin/env python3
"""claude-setup as a script: plan, apply, verify.

    claude_setup.py plan   [options]   print the change list as JSON; write nothing
    claude_setup.py apply  [options]   make the changes of the plan
    claude_setup.py verify [options]   check the result; exit 1 when a check fails

Options:
    --root DIR             the project (default: current directory)
    --home DIR             the user folder that holds settings.json (default: CLAUDE_CONFIG_DIR or ~/.claude)
    --target project|user|both        default project
    --split-user           also put the model split in the user settings (target project only)
    --effort-opus / --effort-sonnet / --effort-subagent   medium (default) or high
    --replace KEYS         comma list of conflicts to replace: model, subagent_model, keybindings, rules, guide
    --marketplace NAME     marketplace name when it cannot be read from the user settings
    --opus-id / --sonnet-id   canonical model IDs for modelSettings
    --no-statusline        leave the status line alone (used by profiles)
    --no-plugins           do not enable the marketplace plugins (profile solo)

Never overwritten: CLAUDE.md, and any settings key that already has a value (except the effort keys,
which come from the answer, and the model keys, which are policy and show as a conflict).
Plugin installs, docs init and the delivery config are not done here: the plan lists them as `followups`.
Exit codes: 0 done, 1 verify failed, 2 bad arguments. Standard library only.
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import re
import stat
import sys
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent
ASSETS = PLUGIN / "skills/claude-setup/assets"
EFFORTS = ("medium", "high")
DEFAULT_PLUGINS = ["luismc-agents", "luismc-audits", "luismc-delivery", "luismc-docs",
                   "luismc-project-setup", "luismc-transcript-folds"]
OLD_PLUGINS = ("luismc-artifacts", "luismc-specs")
GITATTR = ".claude/*.sh text eol=lf"
FALLBACK_SOURCE = {"source": "github", "repo": "luis-mc/dev-standards"}
HOOK_CMD = ('if command -v python3 2>/dev/null | grep -qv WindowsApps; then python3 "{p}"; '
            'else python "{p}"; fi')


def read_json(p: Path):
    try:
        return json.loads(p.read_text("utf-8"))
    except (OSError, ValueError):
        return None


def dump(d) -> str:
    return json.dumps(d, indent=2, ensure_ascii=False) + "\n"


def read(p: Path) -> str | None:
    try:
        return p.read_text("utf-8")
    except OSError:
        return None


def render_rules(effort: str) -> str:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import render_rules
    return render_rules.render((ASSETS / ".claude/rules/agents-and-integration.md").read_text("utf-8"), effort)


class Ctx:
    def __init__(self, a: argparse.Namespace):
        self.root = Path(a.root).resolve()
        self.home = Path(a.home or os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
        self.target = a.target
        self.a = a
        self.replace = {x for x in (a.replace or "").split(",") if x}
        self.project = a.target in ("project", "both")
        self.user = a.target in ("user", "both")
        self.user_split = self.user or a.split_user
        self.is_repo = (self.root / ".git").exists()
        self.marketplace, self.mkt_note = self.find_marketplace()
        self.plugins = self.find_plugins()

    def find_marketplace(self) -> tuple[str, str]:
        us = read_json(self.home / "settings.json") or {}
        for k in (us.get("enabledPlugins") or {}):
            if k.startswith("luismc-project-setup@"):
                return k.split("@", 1)[1], "user settings"
        if self.a.marketplace:
            return self.a.marketplace, "--marketplace"
        mj = read_json(PLUGIN.parent.parent.parent / ".claude-plugin/marketplace.json")
        if mj and mj.get("name"):
            return mj["name"], "marketplace file"
        return "dev-standards", "fallback"

    def find_plugins(self) -> list[str]:
        mj = read_json(PLUGIN.parent.parent.parent / ".claude-plugin/marketplace.json")
        names = [p["name"] for p in (mj or {}).get("plugins", []) if isinstance(p, dict) and p.get("name")]
        return names or list(DEFAULT_PLUGINS)

    def marketplace_source(self) -> tuple[dict, str]:
        known = read_json(self.home / "plugins/known_marketplaces.json") or {}
        e = known.get(self.marketplace)
        if isinstance(e, dict) and isinstance(e.get("source"), dict):
            return e["source"], "known_marketplaces.json"
        return dict(FALLBACK_SOURCE), "fallback"

    def settings_path(self, which: str) -> Path:
        return (self.root / ".claude" if which == "project" else self.home) / "settings.json"


class Plan:
    def __init__(self):
        self.items: list[dict] = []
        self.writes: dict[Path, tuple[str | bytes, bool]] = {}  # path -> (content, executable)
        self.removes: list[Path] = []
        self.followups: list[str] = []

    def add(self, target, path, op, detail="", **kw):
        self.items.append({"target": target, "path": str(path), "op": op, "detail": detail, **kw})

    def write(self, target, path: Path, content: str, label: str, exe=False, overwrite_note="") -> None:
        old = read(path)
        if old == content:
            self.add(target, path, "ok", label + " already set")
            return
        self.writes[path] = (content, exe)
        self.add(target, path, "add" if old is None else "overwrite", label + overwrite_note)

    def add_only(self, target, path: Path, content: str, label: str) -> None:
        if path.exists():
            self.add(target, path, "ok", label + " already there, left alone")
        else:
            self.writes[path] = (content, False)
            self.add(target, path, "add", label)


def hook_cmd(path: str) -> str:
    return HOOK_CMD.format(p=path)


def desired_settings(c: Ctx, which: str, pieces: set[str]) -> dict:
    tpl = json.loads((ASSETS / ".claude/settings.json").read_text("utf-8").replace("{{MARKETPLACE}}", c.marketplace))
    base = "$CLAUDE_PROJECT_DIR" if which == "project" else "$HOME"
    want: dict = {}
    if "split" in pieces:
        want["model"] = "sonnet"
        want["effortLevel"] = tpl["effortLevel"]
        want["env"] = {"CLAUDE_CODE_SUBAGENT_MODEL": "sonnet"}
        cmd = hook_cmd(f"{base}/.claude/hooks/effort_drift.py")
        if which == "user":
            cmd = hook_cmd("$HOME/.claude/hooks/effort_drift.py")
        want["hooks"] = {"SessionStart": [{"matcher": "startup|resume|clear", "hooks": [{"type": "command", "command": cmd}]}]}
    if "base" in pieces:
        want["outputStyle"] = tpl["outputStyle"]
        want.setdefault("env", {})["CLAUDE_CODE_AUTO_COMPACT_WINDOW"] = tpl["env"]["CLAUDE_CODE_AUTO_COMPACT_WINDOW"]
    if "statusline" in pieces:
        want["statusLine"] = {"type": "command", "command": f'bash "{base}/.claude/statusline.sh"'}
    if "plugins" in pieces:
        want["permissions"] = tpl["permissions"]
        want["enabledPlugins"] = {f"{p}@{c.marketplace}": True for p in c.plugins}
        src, _ = c.marketplace_source()
        want["extraKnownMarketplaces"] = {c.marketplace: {"source": src}}
    if "questions" in pieces:
        want.setdefault("hooks", {})["Stop"] = tpl["hooks"]["Stop"]
    return want


def merge_settings(c: Ctx, which: str, want: dict, cur: dict, notes: list, conflicts: list) -> dict:
    """Add what is missing. Never change a value, except the effort keys (answer) and the model keys (conflict)."""
    out = copy.deepcopy(cur)

    def fill(dst: dict, src: dict, path: str):
        for k, v in src.items():
            here = f"{path}.{k}" if path else k
            if path == "hooks":
                lst = dst.setdefault(k, [])
                have = {h.get("command") for e in lst if isinstance(e, dict) for h in e.get("hooks", []) if isinstance(h, dict)}
                for entry in v:
                    cmds = [h["command"] for h in entry["hooks"]]
                    if not all(x in have for x in cmds):
                        lst.append(entry)
                        notes.append(f"{here}: add hook")
                continue
            if here == "permissions.allow":
                lst = dst.setdefault(k, [])
                for x in v:
                    if x not in lst:
                        lst.append(x)
                        notes.append(f"{here}: add {x}")
                continue
            if isinstance(v, dict):
                if not isinstance(dst.get(k), dict):
                    if k in dst:
                        continue
                    dst[k] = {}
                fill(dst[k], v, here)
            elif k not in dst:
                dst[k] = v
                notes.append(f"{here}: none -> {v!r}")
            elif here in ("model", "env.CLAUDE_CODE_SUBAGENT_MODEL") and "sonnet" not in str(dst[k]).lower():
                name = "model" if here == "model" else "subagent_model"
                if name in c.replace:
                    notes.append(f"{here}: {dst[k]!r} -> {v!r}")
                    dst[k] = v
                else:
                    conflicts.append({"key": here, "current": dst[k], "policy": v, "replace_with": name})

    # the old `||` form of the drift hook runs twice on exit 2: replace it
    for ev in (out.get("hooks") or {}).values():
        for e in ev if isinstance(ev, list) else []:
            for h in e.get("hooks", []) if isinstance(e, dict) else []:
                cmd = h.get("command", "") if isinstance(h, dict) else ""
                m = re.match(r'^python3 "([^"]*effort_drift\.py)" \|\| python ', cmd)
                if m:
                    notes.append("hooks: stale `||` drift hook replaced")
                    h["command"] = hook_cmd(m.group(1))
    fill(out, want, "")
    if which == "project":
        ep = out.get("enabledPlugins")
        if isinstance(ep, dict):
            for k in list(ep):
                if k.split("@")[0] in OLD_PLUGINS:
                    del ep[k]
                    notes.append(f"enabledPlugins.{k}: removed (old name)")
    return out


def effort_keys(c: Ctx, out: dict, notes: list):
    ms = out.setdefault("modelSettings", {})
    if not isinstance(ms, dict):
        return
    for mid, eff in ((c.a.opus_id, c.a.effort_opus), (c.a.sonnet_id, c.a.effort_sonnet)):
        ent = ms.setdefault(mid, {})
        if ent.get("effortLevel") != eff:
            notes.append(f"modelSettings.{mid}.effortLevel: {ent.get('effortLevel', 'none')} -> {eff}")
            ent["effortLevel"] = eff
    env = out.get("env")
    if isinstance(env, dict) and "CLAUDE_CODE_EFFORT_LEVEL" in env:
        notes.append("CLAUDE_CODE_EFFORT_LEVEL is set in env: it overrides the saved efforts (kept)")


def plan_settings(c: Ctx, p: Plan, which: str, pieces: set[str]):
    path = c.settings_path(which)
    cur = read_json(path) if path.exists() else {}
    if cur is None:
        p.add(which, path, "error", "settings.json does not parse; left untouched")
        return
    notes: list = []
    conflicts: list = []
    want = desired_settings(c, which, pieces)
    out = merge_settings(c, which, want, cur, notes, conflicts)
    if "split" in pieces:
        effort_keys(c, out, notes)
    for cf in conflicts:
        p.add(which, path, "conflict", f"{cf['key']}: {cf['current']!r}, policy {cf['policy']!r}", **{"replace_with": cf["replace_with"]})
    if out != cur or not path.exists():
        p.writes[path] = (dump(out), False)
        p.add(which, path, "add" if not path.exists() else "merge", "settings.json", changes=notes)
    else:
        p.add(which, path, "ok", "settings.json already set")


def plan_keybindings(c: Ctx, p: Plan):
    path = c.home / "keybindings.json"
    asset = json.loads((ASSETS / "keybindings.json").read_text("utf-8"))
    want = asset["bindings"][0]["bindings"]
    if not path.exists():
        p.writes[path] = (dump(asset), False)
        p.add("user", path, "add", "keybindings.json with the transcript-folds chords")
        return
    cur = read_json(path)
    if not isinstance(cur, dict) or not isinstance(cur.get("bindings"), list):
        p.add("user", path, "error", "keybindings.json does not parse or has no bindings list; left untouched")
        return
    blk = next((b for b in cur["bindings"] if isinstance(b, dict) and b.get("context") == "Global"), None)
    if blk is None:
        blk = {"context": "Global", "bindings": {}}
        cur["bindings"].append(blk)
    bd = blk.setdefault("bindings", {})
    notes = []
    for chord, act in want.items():
        if chord not in bd:
            bd[chord] = act
            notes.append(f"{chord}: add {act}")
        elif bd[chord] != act:
            if "keybindings" in c.replace:
                notes.append(f"{chord}: {bd[chord]} -> {act}")
                bd[chord] = act
            else:
                p.add("user", path, "conflict", f"{chord}: {bd[chord]} -> {act}", replace_with="keybindings")
    if notes:
        p.writes[path] = (dump(cur), False)
        p.add("user", path, "merge", "keybindings.json", changes=notes)
    else:
        p.add("user", path, "ok", "keybindings chords already set")


def plan_gitattributes(c: Ctx, p: Plan):
    path = c.root / ".gitattributes"
    cur = read(path)
    if cur is not None and any(ln.strip() == GITATTR or ln.startswith(".claude/*.sh") for ln in cur.splitlines()):
        p.add("project", path, "ok", ".claude/*.sh rule already there")
        return
    new = (cur or "") + ("" if not cur or cur.endswith("\n") else "\n") + GITATTR + "\n"
    p.writes[path] = (new, False)
    p.add("project", path, "merge" if cur is not None else "add", "keep .claude/*.sh in LF")


def rules_file(c: Ctx, p: Plan, target: str, dest: Path, content: str, key: str, label: str):
    cur = read(dest)
    if cur is None:
        p.writes[dest] = (content, False)
        p.add(target, dest, "add", label)
    elif cur == content:
        p.add(target, dest, "ok", label + " already set")
    elif cur in shipped_variants(dest):
        p.writes[dest] = (content, False)
        p.add(target, dest, "overwrite", label + " (shipped file, other effort)")
    elif key in c.replace:
        p.writes[dest] = (content, False)
        p.add(target, dest, "overwrite", label + " (owner chose overwrite)")
    else:
        p.add(target, dest, "conflict", label + " differs from the shipped file", replace_with=key)


def shipped_variants(dest: Path) -> set[str]:
    if dest.name != "agents-and-integration.md":
        return set()
    return {render_rules(e) for e in EFFORTS}


def installed_plugin_root(c: Ctx, name: str) -> Path | None:
    d = read_json(c.home / "plugins/installed_plugins.json") or {}
    for key, ents in (d.get("plugins") or {}).items():
        if key.split("@")[0] == name and isinstance(ents, list):
            for e in ents:
                ip = e.get("installPath") if isinstance(e, dict) else None
                if ip and Path(ip).is_dir():
                    return Path(ip)
    return None


def build(c: Ctx, pieces_project: set[str] | None = None) -> Plan:
    a = c.a
    p = Plan()
    for e in (a.effort_opus, a.effort_sonnet, a.effort_subagent):
        if e not in EFFORTS:
            raise SystemExit("effort must be one of %s" % ", ".join(EFFORTS))
    rules = render_rules(a.effort_subagent)
    timing = (ASSETS / ".claude/rules/delivery-timing.md").read_text("utf-8")
    guide = (ASSETS / "docs/guides/agent-delivery-details.md").read_text("utf-8")
    if c.project:
        pr = c.root
        pieces = {"split", "base"}
        if not a.no_statusline:
            pieces.add("statusline")
        if not a.no_plugins:
            pieces.add("plugins")
        plan_settings(c, p, "project", pieces)
        if not a.no_statusline:
            p.write("project", pr / ".claude/statusline.sh", (ASSETS / ".claude/statusline.sh").read_text("utf-8"),
                    "statusline.sh", exe=True, overwrite_note=" (plugin-owned)")
            plan_gitattributes(c, p)
        p.write("project", pr / ".claude/hooks/effort_drift.py", (ASSETS / ".claude/hooks/effort_drift.py").read_text("utf-8"), "effort_drift.py")
        p.add_only("project", pr / ".claude/output-styles/caveman.md", (ASSETS / ".claude/output-styles/caveman.md").read_text("utf-8"), "caveman output style")
        p.write("project", pr / ".claude/agents/Explore.md", (ASSETS / ".claude/agents/Explore.md").read_text("utf-8"), "Explore agent")
        rules_file(c, p, "project", pr / ".claude/rules/agents-and-integration.md", rules, "rules", "rules/agents-and-integration.md")
        rules_file(c, p, "project", pr / ".claude/rules/delivery-timing.md", timing, "rules", "rules/delivery-timing.md")
        rules_file(c, p, "project", pr / "docs/guides/agent-delivery-details.md", guide, "guide", "docs/guides/agent-delivery-details.md")
        p.add_only("project", pr / "CLAUDE.md", (ASSETS / "CLAUDE.md").read_text("utf-8"), "CLAUDE.md")
        old = pr / ".claude/rules/model-delegation.md"
        if old.exists():
            p.removes.append(old)
            p.add("project", old, "remove", "old rule file, replaced by agents-and-integration.md")
        if (pr / ".claude/rules/clarifying-questions.md").exists():
            p.add("project", pr / ".claude/rules/clarifying-questions.md", "note", "kept: the delivery plugin injects this rule in a project")
    if c.user:
        ud = c.home
        pieces = {"split", "questions"}
        if c.target in ("user", "both"):
            pieces |= {"base"} | (set() if a.no_statusline else {"statusline"})
        plan_settings(c, p, "user", pieces)
        p.write("user", ud / "hooks/effort_drift.py", (ASSETS / ".claude/hooks/effort_drift.py").read_text("utf-8"), "effort_drift.py")
        p.write("user", ud / "hooks/questions_stop.py", (ASSETS / ".claude/hooks/questions_stop.py").read_text("utf-8"), "questions_stop.py")
        if not a.no_statusline:
            p.write("user", ud / "statusline.sh", (ASSETS / ".claude/statusline.sh").read_text("utf-8"), "statusline.sh", exe=True)
        p.add_only("user", ud / "output-styles/caveman.md", (ASSETS / ".claude/output-styles/caveman.md").read_text("utf-8"), "caveman output style")
        p.add_only("user", ud / "CLAUDE.md", (ASSETS / "CLAUDE.md").read_text("utf-8"), "CLAUDE.md")
        if not c.is_repo:
            rules_file(c, p, "user", ud / "rules/agents-and-integration.md", rules, "rules", "rules/agents-and-integration.md")
            rules_file(c, p, "user", ud / "rules/delivery-timing.md", timing, "rules", "rules/delivery-timing.md")
            dl = installed_plugin_root(c, "luismc-delivery")
            src = dl / "rules/clarifying-questions.md" if dl else None
            if src and src.is_file():
                p.write("user", ud / "rules/clarifying-questions.md", src.read_text("utf-8"), "rules/clarifying-questions.md")
            else:
                p.add("user", ud / "rules/clarifying-questions.md", "skip", "luismc-delivery is not installed")
        else:
            for n in ("agents-and-integration.md", "delivery-timing.md"):
                if (ud / "rules" / n).exists():
                    p.add("user", ud / "rules" / n, "conflict", "same rule file also at project level: it loads twice", replace_with="remove-user-rule")
    if c.user_split and not c.user:
        plan_settings(c, p, "user", {"split"})
        p.write("user", c.home / "hooks/effort_drift.py", (ASSETS / ".claude/hooks/effort_drift.py").read_text("utf-8"), "effort_drift.py")
    plan_keybindings(c, p)
    followups(c, p)
    return p


def followups(c: Ctx, p: Plan):
    if not c.project:
        return
    have = read_json(c.home / "plugins/installed_plugins.json") or {}
    have_names = {k.split("@")[0] for k in (have.get("plugins") or {})}
    if not c.a.no_plugins:
        for n in c.plugins:
            if n not in have_names:
                p.followups.append(f"claude plugin install {n}@{c.marketplace} --scope project")
    if not (c.root / ".delivery/config.json").exists():
        dl = installed_plugin_root(c, "luismc-delivery")
        if dl:
            p.followups.append(f'python3 "{dl}/scripts/delivery_ci_install.py" install --only config,settings --root .')
        else:
            p.followups.append("install luismc-delivery, then run its delivery_ci_install.py install --only config,settings --root .")
    if not (c.root / "docs/docs.json").exists():
        p.followups.append("python3 <luismc-docs>/scripts/docs_setup.py init --apply")
    p.followups.append("run /reload-plugins after the installs")


def cmd_plan(c: Ctx, p: Plan) -> int:
    counts: dict = {}
    for i in p.items:
        counts[i["op"]] = counts.get(i["op"], 0) + 1
    print(json.dumps({"marketplace": c.marketplace, "marketplace_from": c.mkt_note, "counts": counts,
                      "items": p.items, "followups": p.followups}, indent=2))
    return 0


def cmd_apply(c: Ctx, p: Plan) -> int:
    for path, (content, exe) in p.writes.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, "utf-8", newline="\n")
        if exe:
            path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        print("wrote %s" % path)
    for path in p.removes:
        path.unlink(missing_ok=True)
        print("removed %s" % path)
    left = [i for i in p.items if i["op"] in ("conflict", "error")]
    for i in left:
        print("%s: %s (%s)" % (i["op"], i["path"], i["detail"]), file=sys.stderr)
    for f in p.followups:
        print("next: %s" % f)
    return 0


def verify(c: Ctx) -> list[tuple[str, bool, str]]:
    a = c.a
    res: list[tuple[str, bool, str]] = []

    def chk(name, ok, detail=""):
        res.append((name, bool(ok), detail))

    targets = (["project"] if c.project else []) + (["user"] if c.user else [])
    for t in targets:
        sp = c.settings_path(t)
        s = read_json(sp)
        chk(f"{t}: settings.json parses", isinstance(s, dict), str(sp))
        if not isinstance(s, dict):
            continue
        base = c.root / ".claude" if t == "project" else c.home
        chk(f"{t}: model is Sonnet", "sonnet" in str(s.get("model", "")).lower(), str(s.get("model")))
        chk(f"{t}: subagent model is Sonnet", "sonnet" in str((s.get("env") or {}).get("CLAUDE_CODE_SUBAGENT_MODEL", "")).lower())
        ms = s.get("modelSettings") or {}
        for mid in (a.opus_id, a.sonnet_id):
            chk(f"{t}: modelSettings.{mid} effort", (ms.get(mid) or {}).get("effortLevel") in EFFORTS, str((ms.get(mid) or {}).get("effortLevel")))
        chk(f"{t}: top-level effortLevel", "effortLevel" in s)
        chk(f"{t}: no CLAUDE_CODE_EFFORT_LEVEL in env", "CLAUDE_CODE_EFFORT_LEVEL" not in (s.get("env") or {}))
        chk(f"{t}: effort_drift.py present", (base / "hooks/effort_drift.py").is_file())
        ss = [h.get("command", "") for e in (s.get("hooks") or {}).get("SessionStart", []) for h in e.get("hooks", [])]
        chk(f"{t}: drift hook registered once", sum("effort_drift.py" in x for x in ss) == 1, str(len(ss)))
        chk(f"{t}: no `||` drift hook", not any(" || python" in x for x in ss))
        stops = [h.get("command", "") for e in (s.get("hooks") or {}).get("Stop", []) for h in e.get("hooks", [])]
        if t == "user":
            chk("user: questions_stop.py matches the asset", read(base / "hooks/questions_stop.py") == (ASSETS / ".claude/hooks/questions_stop.py").read_text("utf-8"))
            chk("user: Stop hook runs questions_stop.py once", sum("questions_stop.py" in x for x in stops) == 1)
        else:
            chk("project: no questions_stop.py entry", not any("questions_stop.py" in x for x in stops))
        if c.a.no_statusline is False and (t == "project" or c.target != "project"):
            sl = base / "statusline.sh"
            chk(f"{t}: statusline.sh executable", sl.is_file() and os.access(sl, os.X_OK))
            cmd = (s.get("statusLine") or {}).get("command", "")
            chk(f"{t}: statusLine command names the right path", ("$CLAUDE_PROJECT_DIR" if t == "project" else "$HOME") in cmd, cmd)
        rules_dir = base / "rules"
        if t == "project" or not c.is_repo:
            r = read(rules_dir / "agents-and-integration.md")
            chk(f"{t}: rules/agents-and-integration.md has no placeholder", r is not None and "{{" not in r)
            chk(f"{t}: rules/delivery-timing.md matches", read(rules_dir / "delivery-timing.md") == (ASSETS / ".claude/rules/delivery-timing.md").read_text("utf-8"))
        chk(f"{t}: no rules/model-delegation.md", not (rules_dir / "model-delegation.md").exists())
        if t == "project":
            if not a.no_plugins:
                ep = s.get("enabledPlugins") or {}
                for n in c.plugins:
                    chk(f"project: {n} enabled", f"{n}@{c.marketplace}" in ep)
                chk("project: no {{MARKETPLACE}} left", "{{" not in json.dumps(s))
                chk("project: extraKnownMarketplaces entry", c.marketplace in (s.get("extraKnownMarketplaces") or {}))
                chk("project: gh pr merge not allowed", not any("gh pr merge" in x for x in (s.get("permissions") or {}).get("allow", [])))
            chk("project: CLAUDE.md present", (c.root / "CLAUDE.md").is_file())
            ga = read(c.root / ".gitattributes") or ""
            if not a.no_statusline:
                chk("project: .gitattributes keeps .claude/*.sh in LF", ".claude/*.sh" in ga)
    kb = read_json(c.home / "keybindings.json")
    ok = False
    if isinstance(kb, dict):
        for b in kb.get("bindings", []):
            if isinstance(b, dict) and b.get("context") == "Global":
                bd = b.get("bindings", {})
                ok = bd.get("ctrl+x d") == "theme:toggleSyntaxHighlighting" and bd.get("ctrl+x f") == "theme:editCustom"
    chk("user: keybindings chords", ok, str(c.home / "keybindings.json"))
    return res


def cmd_verify(c: Ctx) -> int:
    res = verify(c)
    for name, ok, detail in res:
        print("%s  %s%s" % ("ok  " if ok else "FAIL", name, "" if ok or not detail else "  (%s)" % detail))
    bad = [r for r in res if not r[1]]
    print("%d checks, %d failed" % (len(res), len(bad)))
    return 1 if bad else 0


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="claude_setup.py", description=__doc__.splitlines()[0])
    ap.add_argument("action", choices=["plan", "apply", "verify"])
    ap.add_argument("--root", default=".")
    ap.add_argument("--home")
    ap.add_argument("--target", choices=["project", "user", "both"], default="project")
    ap.add_argument("--split-user", action="store_true")
    ap.add_argument("--effort-opus", default="medium")
    ap.add_argument("--effort-sonnet", default="medium")
    ap.add_argument("--effort-subagent", default="medium")
    ap.add_argument("--replace", default="")
    ap.add_argument("--marketplace")
    ap.add_argument("--opus-id", default="claude-opus-5-5")
    ap.add_argument("--sonnet-id", default="claude-sonnet-5-5")
    ap.add_argument("--no-statusline", action="store_true")
    ap.add_argument("--no-plugins", action="store_true")
    return ap


def main(argv: list[str] | None = None) -> int:
    a = parser().parse_args(argv)
    c = Ctx(a)
    if a.action == "verify":
        return cmd_verify(c)
    p = build(c)
    return cmd_plan(c, p) if a.action == "plan" else cmd_apply(c, p)


if __name__ == "__main__":
    sys.exit(main())
