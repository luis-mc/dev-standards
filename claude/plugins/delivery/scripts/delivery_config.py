#!/usr/bin/env python3
"""Config of a delivery project: schema validation and the typed accessors the watcher and hooks use.

    delivery_config.py validate [--root DIR | --config FILE] [--json] [--strict]

Checks `.delivery/config.json` against references/config-schema.json (the JSON Schema subset that file
uses: type, enum, properties, items, minimum, minItems, pattern, oneOf, required, additionalProperties) and
a few things a schema cannot say: regexes compile, the `tz` loads through zoneinfo, no merge flag is --auto.
Exit 0 valid (warnings allowed), 1 errors (or warnings with --strict), 2 the file is missing or not JSON.
Unknown keys are warnings, never errors; keys starting with _ are comments. A missing config is valid
(the defaults apply). Standard library only.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SCHEMA_PATH = os.path.join(os.path.dirname(HERE), "references", "config-schema.json")

ENFORCEMENT_DEFAULTS = {"mode": "block", "block_ceiling": 3, "log_every_block": False}
WATCHER_DEFAULTS = {"push_trains": True, "open_prs": True, "merge_on_green": True}
RUNNER_PLAN_DEFAULTS = {"cancel_replaced_runs": True, "hold_dependabot_during_train": True}


# --- accessors (never raise; a bad value falls back to the 0.1.0 behaviour) -------------------------

def _section(cfg, key):
    v = cfg.get(key) if isinstance(cfg, dict) else None
    return v if isinstance(v, dict) else {}


def enforcement(cfg) -> dict:
    e, out = _section(cfg, "enforcement"), dict(ENFORCEMENT_DEFAULTS)
    if e.get("mode") in ("block", "warn"):
        out["mode"] = e["mode"]
    c = e.get("block_ceiling")
    if isinstance(c, int) and not isinstance(c, bool) and c >= 1:
        out["block_ceiling"] = c
    if isinstance(e.get("log_every_block"), bool):
        out["log_every_block"] = e["log_every_block"]
    return out


def _flag(section, names, default):
    for n in names:
        if isinstance(section.get(n), bool):
            return section[n]
    return default


def merge_mode(cfg) -> str:
    """`auto` (merge on green, the default) or `manual` (the owner merges). Any other value is `auto`."""
    return "manual" if _section(cfg, "watcher").get("merge_mode") == "manual" else "auto"


def watcher_flags(cfg) -> dict:
    w = _section(cfg, "watcher")
    out = {k: _flag(w, (k,), d) for k, d in WATCHER_DEFAULTS.items()}
    if merge_mode(cfg) == "manual":
        out["merge_on_green"] = False
    return out


# --- DL618: merge mode by risk (.delivery/risk.json), OFF by default ---------------------------------

RISK_FILE = "risk.json"


def _glob_re(pat: str):
    """A path glob: `**` crosses folders, `*` and `?` stay inside one."""
    out, i = "", 0
    while i < len(pat):
        c = pat[i]
        if pat.startswith("**/", i):
            out += "(?:.*/)?"
            i += 3
            continue
        if pat.startswith("**", i):
            out += ".*"
            i += 2
            continue
        out += "[^/]*" if c == "*" else "[^/]" if c == "?" else re.escape(c)
        i += 1
    return re.compile(out + r"\Z")


def _any_glob(path: str, pats) -> bool:
    return any(isinstance(p, str) and _glob_re(p).match(path) for p in pats or [])


def load_risk(root) -> dict:
    """`.delivery/risk.json`, or {} when absent, unreadable or not `"enabled": true`. Off by default."""
    try:
        with open(os.path.join(str(root), ".delivery", RISK_FILE), encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) and data.get("enabled") is True else {}


def risk_level(risk: dict, files, lines: int = 0) -> str:
    """`high`, `low` or `normal` for one change. `high`: a changed path matches `high.paths`, or the change has more
    than `high.files_over` files or `high.lines_over` changed lines. `low`: every changed path matches
    `low.paths`. Anything else, and any change when the risk file is off, is `normal`."""
    if not risk:
        return "normal"
    files = [str(f).replace("\\", "/") for f in files or []]
    hi = risk.get("high") if isinstance(risk.get("high"), dict) else {}
    lo = risk.get("low") if isinstance(risk.get("low"), dict) else {}
    fo, lo_n = hi.get("files_over"), hi.get("lines_over")
    if any(_any_glob(f, hi.get("paths")) for f in files):
        return "high"
    if isinstance(fo, int) and not isinstance(fo, bool) and len(files) > fo:
        return "high"
    if isinstance(lo_n, int) and not isinstance(lo_n, bool) and lines > lo_n:
        return "high"
    if files and lo.get("paths") and all(_any_glob(f, lo.get("paths")) for f in files):
        return "low"
    return "normal"


def risk_merge_mode(cfg, risk: dict, files, lines: int = 0) -> str:
    """The merge mode for one pull request: `watcher.merge_mode` unless the risk file is on. Then a `high` change
    takes `high.merge_mode` (default manual) and a `low` one `low.merge_mode` (default auto). An explicit
    `watcher.merge_on_green: false` still stops every merge (the caller checks the flag)."""
    base = merge_mode(cfg)
    level = risk_level(risk, files, lines)
    if level == "normal":
        return base
    got = (risk.get(level) or {}).get("merge_mode")
    return got if got in ("auto", "manual") else ("manual" if level == "high" else "auto")


DEPLOY_DEFAULTS = {"serial": False}


def deploy(cfg) -> dict:
    """deploy.serial (default false): releases deploy one after another."""
    d, out = _section(cfg, "deploy"), dict(DEPLOY_DEFAULTS)
    if isinstance(d.get("serial"), bool):
        out["serial"] = d["serial"]
    return out


def ci_workflows(cfg) -> list:
    """watcher.ci_workflows: the workflow files that must all succeed on the PR head before a train is green."""
    v = _section(cfg, "watcher").get("ci_workflows")
    if isinstance(v, list) and v and all(isinstance(x, str) and x.strip() for x in v):
        return [x.strip() for x in v]
    return ["ci.yml"]


def ignore_workflows(cfg) -> list:
    """watcher.ignore_workflows: names or files of pull_request workflows that are not CI gates (DL298). Default empty."""
    v = _section(cfg, "watcher").get("ignore_workflows")
    return [x.strip() for x in v if isinstance(x, str) and x.strip()] if isinstance(v, list) else []


WORKFLOW_GUARD_DEFAULTS = {"same_tree_allow": ["package.yml", "release.yml"], "draft_guard_allow": []}


def _name_list(cfg, key):
    v = _section(cfg, "ci").get(key)
    if v is None:
        return list(WORKFLOW_GUARD_DEFAULTS[key])
    return [x.strip() for x in v if isinstance(x, str) and x.strip()] if isinstance(v, list) else list(WORKFLOW_GUARD_DEFAULTS[key])


def same_tree_allow(cfg) -> list:
    """DL455 (D409) ci.same_tree_allow: workflow file names that run on a push to the default branch without the
    same-tree gate (publish workflows: release, image build). Default ["package.yml", "release.yml"]."""
    return _name_list(cfg, "same_tree_allow")


def draft_guard_allow(cfg) -> list:
    """DL455 (D409) ci.draft_guard_allow: workflow file names with a pull_request trigger that may run on drafts.
    Default empty."""
    return _name_list(cfg, "draft_guard_allow")


def release_fold(cfg) -> dict:
    """DL-133 (D362): `watcher.release_fold` (default false) turns on the release fold after a merge.
    `watcher.release_fold_commands` (list of strings) are the fold commands; unset, the default is
    `python3 scripts/delivery/change_notes.py fold` (with `--config` from `watcher.release_fold_config`) when
    that script exists in the checkout. `{release}` and `{pr}` are filled in. A bad value reads as unset."""
    w = _section(cfg, "watcher")
    cmds = w.get("release_fold_commands")
    cmds = [c.strip() for c in cmds if isinstance(c, str) and c.strip()] if isinstance(cmds, list) else None
    conf = w.get("release_fold_config")
    return {"on": w.get("release_fold") is True, "commands": cmds or None,
            "config": conf.strip() if isinstance(conf, str) and conf.strip() else None}


MERGE_RESULT_MODES = ("warn", "update")
INFRA_RETRY_PATTERNS = ("Hash Sum mismatch", "Could not resolve host", "TLS handshake timeout", "502 Bad Gateway",
                        "The operation was canceled")


def smoke_problem(cfg):
    """DL-18: text of what is wrong with the `smoke` section, or '' when it is fine (or unset)."""
    sm = cfg.get("smoke") if isinstance(cfg, dict) else None
    if sm is None:
        return ""
    if not isinstance(sm, dict):
        return "smoke: expected an object, for example {\"required\": false, \"reason\": \"...\"}"
    if "required" in sm and not isinstance(sm["required"], bool):
        return "smoke.required: expected true or false"
    if sm.get("required") is False and not (isinstance(sm.get("reason"), str) and sm["reason"].strip()):
        return "smoke.reason: required and non-empty when smoke.required is false (say why there is no production smoke)"
    return ""


def smoke_required(cfg) -> bool:
    """DL-18: False only when `smoke.required` is false WITH a reason. Unset or invalid: True (DL-18 applies)."""
    if smoke_problem(cfg):
        return True
    return not (isinstance(cfg, dict) and isinstance(cfg.get("smoke"), dict) and cfg["smoke"].get("required") is False)


def smoke_reason(cfg) -> str:
    """DL-18: the stated reason when DL-18 is not applicable, else ''."""
    return "" if smoke_required(cfg) else cfg["smoke"]["reason"].strip()


def merge_result(cfg) -> str:
    """DS259: `watcher.merge_result`. `warn` (default) prints one line when a PR head is behind its base and
    merges as before; `update` updates the branch (`gh pr update-branch`) and waits for the new run. Any other value is warn."""
    v = _section(cfg, "watcher").get("merge_result")
    return v if v in MERGE_RESULT_MODES else "warn"


def infra_retry(cfg) -> bool:
    """DS260: `watcher.infra_retry` (default false): re-run the failed jobs once after an infrastructure failure."""
    return _section(cfg, "watcher").get("infra_retry") is True


def infra_retry_patterns(cfg) -> list:
    """DS260: `watcher.infra_retry_patterns`: log texts that mark a failed step as infrastructure (default list above)."""
    v = _section(cfg, "watcher").get("infra_retry_patterns")
    if isinstance(v, list) and v and all(isinstance(x, str) and x.strip() for x in v):
        return [x.strip() for x in v]
    return list(INFRA_RETRY_PATTERNS)


def pr_proven_jobs(cfg) -> list:
    """pr_proven_jobs: job names a release PR proves, which must not re-run on the default branch after the merge."""
    v = cfg.get("pr_proven_jobs") if isinstance(cfg, dict) else None
    return [x.strip() for x in v if isinstance(x, str) and x.strip()] if isinstance(v, list) else []


def runner_plan_flags(cfg) -> dict:
    r = _section(cfg, "runner_plan")
    return {"cancel_replaced_runs": _flag(r, ("cancel_replaced_runs",), True),
            "hold_dependabot_during_train": _flag(r, ("hold_dependabot_during_train",), True)}


# --- CI options (DL15) -----------------------------------------------------------------------------

CI_OS = ("linux", "windows", "macos")
CI_OPTIONS = ("self-hosted", "github-hosted", "cloud")
CI_OPTION_LETTER = {"self-hosted": "a", "github-hosted": "b", "cloud": "c"}
# The owner's names (CIR10): Option 1 to 3 are the three config values. Option 4 (own runners first, a fallback
# after a wait) is the `ci.fallback` block; it is built in a later step, so it is not a config value yet.
CI_OPTION_NUMBER = {"self-hosted": 1, "github-hosted": 2, "cloud": 3}
CI_OPTION_TEXT = {
    "self-hosted": "own self-hosted runners on any machines you run",
    "github-hosted": "GitHub-hosted runners",
    "cloud": "Claude cloud sessions (no Actions, no webhooks)",
}
RUNNER_WAIT_EXAMPLE_MIN = 10


def option_name(option) -> str:
    """'Option 1 (self-hosted)' for a config value; '' for anything else."""
    n = CI_OPTION_NUMBER.get(option)
    return "Option %d (%s)" % (n, option) if n else ""


def runner_steps(os_name: str, labels=None, wait_min: int = RUNNER_WAIT_EXAMPLE_MIN) -> list:
    """The by-hand steps to add one self-hosted runner on another machine, for that machine's OS. A plugin cannot do
    them: each needs a person on that machine and a registration token from GitHub."""
    labels = [x for x in (labels or []) if isinstance(x, str) and x] or ["self-hosted", os_name]
    lab = ",".join(labels)
    if os_name == "windows":
        install = ["download the Windows x64 runner from the first step's page and unpack it, for example to C:\\actions-runner",
                   "in PowerShell there: .\\config.cmd --runasservice --url https://github.com/OWNER/REPO --token TOKEN --labels %s" % lab,
                   "if you did not ask for a service, start .\\run.cmd by hand while you need the runner"]
    elif os_name == "macos":
        install = ["download the macOS runner from that page and unpack it",
                   "./config.sh --url https://github.com/OWNER/REPO --token TOKEN --labels %s" % lab,
                   "./svc.sh install && ./svc.sh start"]
    else:
        install = ["download the Linux runner from that page and unpack it",
                   "./config.sh --url https://github.com/OWNER/REPO --token TOKEN --labels %s" % lab,
                   "sudo ./svc.sh install && sudo ./svc.sh start"]
    return (["open the repository's Settings > Actions > Runners > New self-hosted runner and pick %s (it shows the token)" % os_name]
            + install
            + ["add the machine to `runners` in .delivery/config.json (name, os, labels as above)",
               "run delivery_doctor.py: it checks the runner list again"])


def add_runner_advice(wait_min: int = RUNNER_WAIT_EXAMPLE_MIN) -> str:
    return ("a job that waits more than %d min for a runner means: add a runner with the same label on another machine"
            % wait_min)
DEFAULT_SHARD_TABLE = "scripts/delivery/ci-shards.json"
DEFAULT_RESULTS_PREFIX = "ci-result"


def ci_options(cfg) -> dict:
    """ci.options as {os: option} for the OS names that hold a valid option. There is no default: an OS that is
    not chosen is simply absent."""
    o = _section(_section(cfg, "ci"), "options")
    return {k: v for k, v in o.items() if k in CI_OS and v in CI_OPTIONS}


LIMIT_KEYS = ("browser_workers", "integration_workers", "memory_gib")
# Measured defaults (CIR10 L8): the browser suite ran 7 workers in 14.3 min and 2 workers in 23.7 min, and the
# owner chose 2, in CI as well. A cloud session has 8.5 GiB. integration_workers has no measured default.
LIMIT_DEFAULTS = {"browser_workers": 2, "memory_gib": 8.5}


def ci_limits(cfg) -> dict:
    """ci.limits as {option: {browser_workers, integration_workers, memory_gib}}. Only valid positive numbers
    are kept; a key that is not set falls back to LIMIT_DEFAULTS, else it is absent (no limit)."""
    raw = _section(_section(cfg, "ci"), "limits")
    out = {}
    for opt in CI_OPTIONS:
        sec = _section(raw, opt)
        lim = dict(LIMIT_DEFAULTS)
        for k in LIMIT_KEYS:
            v = sec.get(k)
            if isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0:
                lim[k] = v
        out[opt] = lim
    return out


def ci_cloud(cfg) -> dict:
    c = _section(_section(cfg, "ci"), "cloud")
    return {"repo": c.get("repo") if isinstance(c.get("repo"), str) else "",
            "status_token_env": c.get("status_token_env") if isinstance(c.get("status_token_env"), str) else "",
            "branches": [x for x in c.get("branches", []) if isinstance(x, str)] if isinstance(c.get("branches"), list) else [],
            "results_prefix": c.get("results_prefix") if isinstance(c.get("results_prefix"), str) and c.get("results_prefix")
            else DEFAULT_RESULTS_PREFIX,
            "shard_timeout_min": c.get("shard_timeout_min") if isinstance(c.get("shard_timeout_min"), (int, float))
            and not isinstance(c.get("shard_timeout_min"), bool) and c.get("shard_timeout_min") >= 1 else 60}


def shard_table_path(root, cfg) -> str:
    v = _section(cfg, "ci").get("shard_table")
    rel = v if isinstance(v, str) and v.strip() else DEFAULT_SHARD_TABLE
    return os.path.join(root, *rel.split("/"))


def load_shards(root, cfg):
    """(shards, error). A shard is {id, os, commands, context}; context falls back to the id. error is None for a
    good table, a message for a missing or bad one (shards is [] then)."""
    path = shard_table_path(root, cfg)
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        return [], "no shard table at %s" % os.path.relpath(path, root).replace(os.sep, "/")
    except (OSError, ValueError) as exc:
        return [], "shard table is not readable JSON (%s)" % exc
    raw = data.get("shards") if isinstance(data, dict) else None
    if not isinstance(raw, list) or not raw:
        return [], "shard table has no shards"
    out, seen = [], set()
    for i, sh in enumerate(raw):
        if not isinstance(sh, dict) or not isinstance(sh.get("id"), str) or not sh["id"].strip():
            return [], "shard %d has no id" % i
        if sh["id"] in seen:
            return [], "shard id %r is used twice" % sh["id"]
        seen.add(sh["id"])
        osn = sh.get("os")
        if osn not in CI_OS:
            return [], "shard %r: os must be one of %s" % (sh["id"], ", ".join(CI_OS))
        cmds = sh.get("commands")
        if not isinstance(cmds, list) or not cmds or not all(isinstance(c, str) and c.strip() for c in cmds):
            return [], "shard %r: commands must be a non-empty list of strings" % sh["id"]
        ctx = sh.get("context") if isinstance(sh.get("context"), str) and sh.get("context").strip() else sh["id"]
        out.append({"id": sh["id"], "os": osn, "commands": cmds, "context": ctx})
    return out, None


def cloud_contexts(root, cfg) -> list:
    """The status contexts the watcher needs for option c: the context of every shard whose OS is cloud."""
    opts = ci_options(cfg)
    shards, _ = load_shards(root, cfg)
    seen, out = set(), []
    for sh in shards:
        if opts.get(sh["os"]) == "cloud" and sh["context"] not in seen:
            seen.add(sh["context"])
            out.append(sh["context"])
    return out


def load_tz(name):
    """The zone `name` as a tzinfo; raises ValueError with the cause and the fix when it cannot be loaded."""
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo(name)
    except Exception as exc:  # noqa: BLE001 - ZoneInfoNotFoundError, ValueError, ImportError
        if name in ("UTC", "Etc/UTC"):       # UTC needs no database
            from datetime import timezone
            return timezone.utc
        raise ValueError("time zone %r cannot be loaded (%s: %s). Install tzdata (`pip install tzdata`; on Windows "
                         "it is not bundled) or fix the `tz` key; without it times would silently be UTC."
                         % (name, type(exc).__name__, exc)) from exc


# --- the validator ---------------------------------------------------------------------------------

_TYPES = {"object": dict, "array": list, "string": str, "boolean": bool, "number": (int, float), "integer": int}


def _is(value, typ):
    if typ in ("number", "integer") and isinstance(value, bool):
        return False
    return isinstance(value, _TYPES[typ])


def _check(value, schema, path, errors, warnings):
    typ = schema.get("type")
    if "oneOf" in schema:
        trials = []
        for sub in schema["oneOf"]:
            e, w = [], []
            _check(value, sub, path, e, w)
            trials.append((e, w))
        ok = [t for t in trials if not t[0]]
        if len(ok) != 1:
            errors.append("%s: does not match exactly one allowed form (%s)" % (path, "; ".join(
                x for e, _ in trials for x in e[:1])))
        else:
            warnings.extend(ok[0][1])
        return
    if typ and not _is(value, typ):
        errors.append("%s: expected %s, got %s" % (path, typ, type(value).__name__))
        return
    if "enum" in schema and value not in schema["enum"]:
        errors.append("%s: %r is not one of %s" % (path, value, schema["enum"]))
    if isinstance(value, (int, float)) and not isinstance(value, bool) and "minimum" in schema and value < schema["minimum"]:
        errors.append("%s: %r is below the minimum %s" % (path, value, schema["minimum"]))
    if isinstance(value, str):
        if "pattern" in schema and not re.search(schema["pattern"], value):
            errors.append("%s: %r does not match %s" % (path, value, schema["pattern"]))
        if schema.get("format") == "regex":
            try:
                re.compile(value)
            except re.error as exc:
                errors.append("%s: not a valid regular expression (%s)" % (path, exc))
    if isinstance(value, list):
        if "minItems" in schema and len(value) < schema["minItems"]:
            errors.append("%s: needs at least %d item(s)" % (path, schema["minItems"]))
        if "items" in schema:
            for i, item in enumerate(value):
                _check(item, schema["items"], "%s[%d]" % (path, i), errors, warnings)
    if isinstance(value, dict):
        props = schema.get("properties", {})
        for req in schema.get("required", []):
            if req not in value:
                errors.append("%s: missing required key %r" % (path, req))
        extra = schema.get("additionalProperties")
        for k, v in value.items():
            if k in props:
                _check(v, props[k], "%s.%s" % (path, k) if path else k, errors, warnings)
            elif isinstance(extra, dict):
                _check(v, extra, "%s.%s" % (path, k) if path else k, errors, warnings)
            elif not k.startswith("_") and props:
                warnings.append("%s: unknown key (ignored)" % (("%s.%s" % (path, k)) if path else k))


def load_schema(path=SCHEMA_PATH):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def validate_config(cfg, schema=None):
    """(errors, warnings) for a parsed config."""
    errors, warnings = [], []
    if not isinstance(cfg, dict):
        return ["config: expected an object"], []
    _check(cfg, schema or load_schema(), "", errors, warnings)
    if isinstance(cfg.get("tz"), str) and cfg["tz"]:
        try:
            load_tz(cfg["tz"])
        except ValueError as exc:
            errors.append("tz: %s" % exc)
    problem = smoke_problem(cfg)
    if problem:
        errors.append(problem)
    ci = _section(cfg, "ci")
    for key in WORKFLOW_GUARD_DEFAULTS:
        if key in ci and not (isinstance(ci[key], list) and all(isinstance(x, str) and x.strip() for x in ci[key])):
            errors.append("ci.%s: expected a list of workflow file names, for example [\"release.yml\"]" % key)
    for sect in ("watcher",):
        w = _section(cfg, sect)
        if any(isinstance(w.get(k), str) and "--auto" in w[k] for k in ("merge_method", "merge_flag")):
            errors.append("watcher: --auto is never used (D5); merges are `gh pr merge --merge`")
    return errors, warnings


def config_file(root=None, config=None):
    return config or os.path.join(root or ".", ".delivery", "config.json")


def validate_file(path):
    """(errors, warnings, status): status 'ok', 'missing' or 'unreadable'."""
    if not os.path.isfile(path):
        return [], [], "missing"
    try:
        with open(path, encoding="utf-8") as f:
            cfg = json.load(f)
    except (OSError, ValueError) as exc:
        return ["%s: not readable JSON (%s)" % (path, exc)], [], "unreadable"
    e, w = validate_config(cfg)
    return e, w, "ok"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="delivery_config.py", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="action", required=True)
    v = sub.add_parser("validate", help="validate .delivery/config.json against the schema")
    v.add_argument("--root", default=".", help="repository root (holds .delivery/)")
    v.add_argument("--config", help="config file instead of <root>/.delivery/config.json")
    v.add_argument("--json", action="store_true", help="machine-readable result")
    v.add_argument("--strict", action="store_true", help="warnings (unknown keys) fail too")
    args = ap.parse_args(argv)
    path = config_file(args.root, args.config)
    errors, warnings, status = validate_file(path)
    if args.json:
        print(json.dumps({"file": path, "status": status, "errors": errors, "warnings": warnings}))
    else:
        if status == "missing":
            print("%s: no config file; defaults apply" % path)
        for e in errors:
            print("error: " + e)
        for w in warnings:
            print("warning: " + w)
        if not errors and status == "ok":
            print("%s: valid (%d warning(s))" % (path, len(warnings)))
    if status == "unreadable":
        return 2
    return 1 if errors or (args.strict and warnings) else 0


if __name__ == "__main__":
    sys.exit(main())
