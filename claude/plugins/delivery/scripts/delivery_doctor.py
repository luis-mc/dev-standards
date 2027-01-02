#!/usr/bin/env python3
"""Self-check of a delivery project: is everything the plugin needs in place?

    delivery_doctor.py [self-check] [--root DIR] [--json]

Seven checks (an eighth, `rust`, appears only on the rust track: see below), each `ok` or `FAIL` with the fix:
  config   .delivery/config.json passes delivery_config.py validate (no errors; a missing file is fine)
  gh       `gh auth status` succeeds (the watcher and the hooks need a signed-in gh; DELIVERY_GH replaces gh in tests)
  tz       the configured `tz` loads through zoneinfo; if tzdata is missing this FAILS instead of quietly using UTC
  tz-match (DL-66) WARNS (never fails) when `tz` and the artifacts manifest `timezone` name different zones.
  hooks    the plugin's hooks.json names the five hook scripts and they exist, and luismc-delivery is enabled in
           .claude/settings.json, .claude/settings.local.json or ~/.claude/settings.json (enabledPlugins)
  ledger   .delivery/ is writable and ledger.json, when present, is valid JSON
  ci       (DL15) the CI option chosen per OS (Option 1 self-hosted, Option 2 github-hosted, Option 3 cloud) and what each one needs:
           a: an entry in `runners` for that OS; b: workflow files in .github/workflows; c: ci.cloud.repo,
           status_token_env and branches, a shard for the OS, and one context per shard. FAILS when the shard table
           has a shard for an OS that was not chosen (there is no default). Nothing chosen and no shard table: ok.
           (CIR10 S6) When `/delivery-ci-setup` wrote the config (`ci.guided`), it also checks every item of the by-hand
           list that the setup printed (delivery_ci_setup.py `by_hand_items`): runner online with its labels, repository
           variables, larger runner, token variable, ruleset 'Any source'. An item it cannot read (billing, a remote
           machine, the cloud environment) FAILS until `delivery_ci_setup.py confirm ITEM`.
  rust     (DS202) only when gate.json says track rust or scripts/delivery/rust_ci.py exists; other tracks see no row.
           FAILS on: no host linker ("linker cc not found" and the fix command); clang-cl or lld-link missing when
           rust-toolchain.toml targets include Windows; rust-toolchain.toml missing or not an exact version (not
           stable); tools.json without a sha256 for rustup-init, llvm, zig or cargo-deny (missing keys are findings).
           DL-98 (D104): WARNS when a pull-request workflow has a matrix without `fail-fast: false` or a stop-at-first-failure
           flag on a suite step, unless ci.jobs.<id>.fail_fast is "on".
           WARNS (never fails) on: advisory DB cache older than 7 days or absent; under 10 GB free for target/.
           It changes nothing; each finding prints the command.
  scripts  (DL188) `ci.scripts-current`: scripts/delivery files that are older than, or missing from, the plugin's templates
           (the same plan `delivery_ci_install.py update` makes; a file in ci-install.json "keep" is ok). WARNS, never fails.
           With `ci.wait_min` set, the CI line shows that wait (10 when unset). Cached tools are found in the ci_tool cache.
  same-tree (DL453, D408) when a workflow in .github/workflows runs scripts/delivery/ci_skip_check.py (the decide job):
           FAILS unless that workflow also runs scripts/delivery/same_tree_pass.py and the script exists. No such
           workflow: no row.
  secret-scan (DL592) when a workflow runs scripts/delivery/secret_scan_range.py (the secret scan reads only the added
           commits): FAILS unless a workflow with a `schedule` trigger also runs gitleaks over full history
           (`--log-opts="HEAD"`, secret-scan-full.yml) and the script exists. No such workflow: no row.
  workflow-guards (DL455, D409) scans .github/workflows/*.yml|yaml with a small text parser. FAILS, one line per
           workflow with the fix, when a `pull_request` trigger reaches a job with no draft guard (a job-level `if` with
           `!github.event.pull_request.draft` or `... == false`, an `if` that admits only other events, or a `needs` on a
           guarded job without always()/cancelled()/failure() in its `if`, or an `if` that compares a guarded
           job's output to a non-empty value), or when a `push` that reaches the default
           branch has no step that runs same_tree_pass.py or ci_skip_check.py. ci.draft_guard_allow and
           ci.same_tree_allow (default package.yml, release.yml) list exempt files. A pull_request trigger with only
           `types: [closed]` is exempt. No .github/workflows: ok, skipped with the reason.
  shard-names (DL532) WARNS (never fails) per matrix job with a shard-like axis (shard, index, part) whose name has no K/N,
           unless ci_report.sharded_jobs matches it: the shard ratio check cannot see such a job.
  run-times-shape (DL532) WARNS (never fails) when an artifact named ci-run-times (a local ci-run-times.json, else the
           newest one found with gh) lacks wallSeconds, jobs or shards with numeric ratios. Nothing found: no row.
  ci-filters (DL-116) WARNS (never fails) when a workflow in watcher.ci_workflows has a pull-request `paths` or `paths-ignore` filter (ci_areas_check.py).
  affected-targets (DL-125) WARNS (never fails) for each tracked path that maps to no lifecycle target and is not in `no_target` (affected_targets.py).
  plugins  (DL173) `plugins.compat`: the highest installed version of each luismc-* plugin, read from the Claude plugin cache
           (~/.claude/plugins/cache/<marketplace>/<plugin>/<version>/; DELIVERY_PLUGIN_CACHE replaces the root in tests),
           against references/plugin-compat.json. WARNS (never fails) per pair that does not fit, with
           `claude plugin update <plugin>@dev-standards`. A plugin that is not installed is skipped; with nothing to warn about there is no row. No network.
  agent-setup-pins (DL446) when scripts/delivery/agent_setup.sh exists: each tool version it pins (Node, pnpm, Go,
           golangci-lint, gitleaks; shell `<TOOL>_VERSION=` lines, and gitleaks from tools.json next to it) against the
           pin in .github/workflows/*.yml (`node-version:`, `go-version:`, `version:` under pnpm/action-setup or
           golangci-lint-action, or a `<TOOL>_VERSION:` env line). A different version FAILS, naming the tool, both
           versions and both files ("1.23" and "1.23.4" agree). A tool pinned on one side only WARNS. No script: no
           row. No workflow: an ok row that says it was skipped and why.
  stale-prs-branches (DL450, D406) counts open PRs and remote branches whose task (the leading letters and digits of
           the branch name) is Live or Dropped in docs/project/registry.json, skipping the default branch,
           ci-pass-records and cleanup.keep_branches (exact or * glob). WARNS with the counts and
           `python3 scripts/delivery/cleanup.py --sweep`; never fails. No gh or no registry: ok, skipped with the reason.
           It writes the counts to .delivery/stale-cache.json for the SessionStart hook.
Exit 0 all ok, 1 at least one FAIL, 2 no .delivery/ folder. Standard library only.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import delivery_ci_setup as SETUP  # noqa: E402
import delivery_config as C  # noqa: E402
import hooklib as H  # noqa: E402

PLUGIN = os.path.dirname(HERE)
HOOK_SCRIPTS = ("hook_dispatch.py", "hook_wake.py")     # what hooks.json starts (DL-145); the dispatcher runs the parts
HOOK_PARTS = ("hook_pre_tool.py", "hook_post_tool.py", "hook_stop.py", "hook_session_start.py", "hook_prompt_notes.py",
              "hook_design_edit.py", "hook_test_cost.py", "hook_cloud_setup.py")
SETTINGS = (os.path.join(".claude", "settings.json"), os.path.join(".claude", "settings.local.json"))


def check_config(root, cfg):
    path = C.config_file(root)
    errors, warnings, status = C.validate_file(path)
    if errors:
        return False, "; ".join(errors[:5]) + " (run delivery_config.py validate)"
    return True, ("no config file, defaults apply" if status == "missing"
                  else "valid, %d warning(s)" % len(warnings))


def check_smoke(root, cfg):
    """DL-18: a row only when the repository opted out (smoke.required false): prints the reason."""
    if C.smoke_required(cfg):
        return None
    return True, "DL-18 not applicable: %s" % C.smoke_reason(cfg)


def check_gh(root, cfg):
    r = H.gh(root, ["auth", "status"])
    if r is None:
        return False, "gh cannot run. Install the GitHub CLI and put it on PATH."
    if r[0] != 0:
        return False, "gh is not signed in. Run `gh auth login`."
    return True, "signed in"


def check_tz(root, cfg):
    name = cfg.get("tz") or "UTC"
    try:
        C.load_tz(name)
    except ValueError as exc:
        return False, str(exc)
    return True, name


def check_tz_match(root, cfg):
    """DL-66 (DS320, RD-E9): WARN, never fail, when `tz` and the artifacts manifest `timezone` name different zones.
    No `tz`, no manifest or no `timezone` in it: no row."""
    name = cfg.get("tz")
    if not name:
        return None
    for rel in (H.record_dir(root), os.path.join("docs", "artifacts")):
        manifest = H.read_json(os.path.join(root, rel, "manifest.json"))
        if isinstance(manifest, dict):
            break
    else:
        return None
    zone = manifest.get("timezone")
    if not isinstance(zone, str) or not zone or zone == name:
        return None
    return True, ("WARN DL-66 `tz` is %s but the artifacts manifest `timezone` is %s. Set both to the same zone."
                  % (name, zone)), [_item("tz.match", "warn", "%s vs %s" % (name, zone))]


def _enabled(path):
    data = H.read_json(path)
    plugins = data.get("enabledPlugins") if isinstance(data, dict) else None
    if not isinstance(plugins, dict):
        return False
    return any(k.split("@")[0] == "luismc-delivery" and v is True for k, v in plugins.items())


def check_hooks(root, cfg):
    hooks = H.read_json(os.path.join(PLUGIN, "hooks", "hooks.json"))
    if not isinstance(hooks, dict) or not isinstance(hooks.get("hooks"), dict):
        return False, "the plugin's hooks/hooks.json is missing or unreadable. Reinstall luismc-delivery."
    text = json.dumps(hooks)
    missing = [s for s in HOOK_SCRIPTS if s not in text or not os.path.isfile(os.path.join(HERE, s))]
    missing += [s for s in HOOK_PARTS if not os.path.isfile(os.path.join(HERE, s))]
    if missing:
        return False, "hooks.json or scripts/ lack %s. Reinstall luismc-delivery." % ", ".join(missing)
    places = [os.path.join(root, p) for p in SETTINGS] + [os.path.join(os.path.expanduser("~"), ".claude", "settings.json")]
    if not any(_enabled(p) for p in places):
        return False, ("luismc-delivery is not enabled for this project. Add \"luismc-delivery@dev-standards\": true to "
                       "enabledPlugins in .claude/settings.json (claude-setup does this).")
    detail = "%d events registered, plugin enabled" % len(hooks["hooks"])
    if cfg.get("no_attribution") is True:
        detail += ("; note: no_attribution is on. No luismc-delivery hook advises AI attribution or re-authoring commits. "
                   "If a hosting-platform hook says to, the project rule wins: commit as the owner, add no AI "
                   "Co-Authored-By line, and do not amend commits to change the author")
    return True, detail


def check_ledger(root, cfg):
    d = os.path.join(root, ".delivery")
    try:
        fd, tmp = tempfile.mkstemp(prefix=".doctor-", dir=d)
        os.close(fd)
        os.remove(tmp)
    except OSError as exc:
        return False, ".delivery/ is not writable (%s). Fix the folder's permissions." % exc
    path = os.path.join(d, "ledger.json")
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as f:
                json.load(f)
        except (OSError, ValueError) as exc:
            return False, "ledger.json is not valid JSON (%s). Restore it from a backup or move it aside." % exc
        if not os.access(path, os.W_OK):
            return False, "ledger.json is read-only."
    return True, "writable"


def _runner_oses(cfg):
    """The OS names (linux, windows, macos) that the `runners` entries name in their os or labels."""
    words = {"linux": {"linux"}, "windows": {"windows", "win"}, "macos": {"macos", "mac", "darwin", "osx"}}
    out = set()
    for r in cfg.get("runners") or []:
        if isinstance(r, dict):
            text = " ".join([str(r.get("os", ""))] + [x for x in r.get("labels") or [] if isinstance(x, str)]).lower()
            tokens = set(re.split(r"[^a-z0-9]+", text))
            out.update(name for name, w in words.items() if tokens & w)
    return out


def _wait_min(cfg):
    """Minutes a job may wait for a runner: ci.wait_min, 10 when unset or bad (DL188)."""
    ci = cfg.get("ci") if isinstance(cfg.get("ci"), dict) else {}
    w = ci.get("wait_min")
    return w if isinstance(w, (int, float)) and not isinstance(w, bool) and w > 0 else C.RUNNER_WAIT_EXAMPLE_MIN


def _second_machine_note(cfg, os_name):
    """Option 1 is own runners on ANY machines. Name the machines found for the OS, and the by-hand steps to add one
    more on another machine (a note, never a failure: one runner works, it is only the first bottleneck)."""
    mine = [r for r in cfg.get("runners") or [] if isinstance(r, dict) and os_name in _runner_oses({"runners": [r]})]
    names = ", ".join(str(r.get("name")) for r in mine)
    labels = next((r.get("labels") for r in mine if r.get("labels")), None)
    steps = "; ".join("(%d) %s" % (i, t) for i, t in enumerate(C.runner_steps(os_name, labels, _wait_min(cfg)), 1))
    return "%s: %d runner(s) (%s). %s. To add a runner on another machine, by hand: %s" % (
        os_name, len(mine), names, C.add_runner_advice(_wait_min(cfg)), steps)


def check_ci(root, cfg):
    opts = C.ci_options(cfg)
    shards, err = C.load_shards(root, cfg)
    table_exists = os.path.exists(C.shard_table_path(root, cfg))
    if not opts and not table_exists:
        return True, "no CI option chosen and no shard table (run `delivery_ci.py set --os <os> --option 1|2|3`, ask the owner per OS)"
    problems, notes = [], []
    if table_exists and err:
        problems.append(err)
    if "cloud" in opts.values() and not table_exists:
        problems.append("an OS is Option 3 (cloud) but there is no shard table (%s)" % (err or "missing"))
    used = sorted({sh["os"] for sh in shards})
    for o in used:
        if o not in opts:
            problems.append("the shard table has a shard for %s but no CI option is chosen for it. Ask the owner, then run "
                            "`delivery_ci.py set --os %s --option 1|2|3`" % (o, o))
    chosen = {o: v for o, v in opts.items() if o in used or not shards}
    for o, v in sorted(chosen.items()):
        if v == "self-hosted":
            if o not in _runner_oses(cfg):
                problems.append("%s is Option 1 (self-hosted) but `runners` lists no %s runner. Install a runner on a machine you "
                                "run, by hand: %s" % (o, o, "; ".join("(%d) %s" % (i, t) for i, t in enumerate(C.runner_steps(o), 1))))
            else:
                notes.append(_second_machine_note(cfg, o))
        elif v == "github-hosted":
            wf = os.path.join(root, ".github", "workflows")
            if not os.path.isdir(wf) or not [n for n in os.listdir(wf) if n.endswith((".yml", ".yaml"))]:
                problems.append("%s is Option 2 (github-hosted) but .github/workflows has no workflow file" % o)
        elif v == "cloud":
            cl = C.ci_cloud(cfg)
            if not cl["repo"]:
                problems.append("%s is Option 3 (cloud) but ci.cloud.repo is not set" % o)
            if not cl["status_token_env"]:
                problems.append("%s is Option 3 (cloud) but ci.cloud.status_token_env is not set" % o)
            elif not os.environ.get(cl["status_token_env"]):
                notes.append("token variable %s is not set here (set it in the cloud environment)" % cl["status_token_env"])
            if not cl["branches"]:
                problems.append("%s is Option 3 (cloud) but ci.cloud.branches is empty" % o)
            if shards and not any(sh["os"] == o for sh in shards):
                problems.append("%s is Option 3 (cloud) but the shard table has no shard for it" % o)
    cloud_shards = [sh for sh in shards if opts.get(sh["os"]) == "cloud"]
    ctxs = [sh["context"] for sh in cloud_shards]
    for c in sorted({c for c in ctxs if ctxs.count(c) > 1}):
        problems.append("two cloud shards share the status context %r" % c)
    hand_problems, hand_notes = SETUP.check_by_hand(root, cfg)
    problems += hand_problems
    notes += hand_notes
    if problems:
        return False, "; ".join(problems)
    summary = ", ".join("%s=Option %d" % (o, C.CI_OPTION_NUMBER[v]) for o, v in sorted(opts.items())) or "no OS chosen"
    return True, "; ".join([summary, *notes])


def _item(id_, status, detail):
    return {"id": id_, "status": status, "detail": detail}


# --- workflow labels (DL317, DL318) -----------------------------------------------------------------

# D394: the neutral runner variables a workflow reads first, per OS. A sized Windows job reads RUNNER_WINDOWS_<SIZE> first.
RUNNER_VARS = (("linux", "RUNNER_LINUX"), ("windows", "RUNNER_WINDOWS"), ("macos", "RUNNER_MACOS"))
JOB_VAR_PREFIX = "RUNNER_JOB_"
# D394: the older names the workflows still read after the new ones, as the way back. This is the one list of them.
OLD_RUNNER_VARS = {"linux": ("CRSP_RUNS_ON_LINUX", "CI_RUNS_ON"), "windows": ("CRSP_RUNS_ON_WINDOWS", "CI_RUNS_ON_WINDOWS"),
                   "macos": ("CRSP_RUNS_ON_MACOS",), "job_prefix": "CRSP_", "os_prefix": "CRSP_RUNS_ON_"}
# Per OS, the variables a workflow reads, first match wins: the new variable, then the old ones.
RUNS_ON_ORDER = tuple((o, (n,) + OLD_RUNNER_VARS[o]) for o, n in RUNNER_VARS)


def os_var(os_name):
    """The new runner variable of one OS (linux, windows, macos)."""
    return dict(RUNNER_VARS)[os_name]


def os_vars(os_name):
    """Every runner variable of one OS, in the order a workflow reads them (new first)."""
    return dict(RUNS_ON_ORDER)[os_name]


def _same_labels(a, b):
    """True when two variable values name the same labels (JSON compared, case ignored)."""
    def norm(v):
        try:
            v = json.loads(v)
        except (TypeError, ValueError):
            pass
        return json.dumps(v, sort_keys=True).lower()
    return norm(a) == norm(b)


def _first_and_clash(variables, names):
    """(name, value, other) for the first set variable of `names`; `other` is a later one set to different labels."""
    set_ = [(n, str((variables or {}).get(n) or "").strip()) for n in names]
    set_ = [(n, v) for n, v in set_ if v]
    if not set_:
        return None, None, None
    other = next((n for n, v in set_[1:] if not _same_labels(set_[0][1], v)), None)
    return set_[0][0], set_[0][1], other


def resolve_runs_on(variables):
    """D394: [(os, variable name or None, value or None, other)] for each OS. `variable` is the first one set (new names
    first); `other` is a later variable set to different labels (the first one wins), else None."""
    return [(o,) + _first_and_clash(variables, names) for o, names in RUNS_ON_ORDER]


def job_var_name(job):
    """D394: the per-job runner variable of a workflow job key: RUNNER_JOB_ + the key uppercased, every non-alphanumeric as `_`."""
    return JOB_VAR_PREFIX + re.sub(r"[^A-Za-z0-9]", "_", str(job)).upper()


def old_job_var_name(job):
    """DL399: the older per-job name a workflow reads after the new one (the way back)."""
    return OLD_RUNNER_VARS["job_prefix"] + re.sub(r"[^A-Za-z0-9]", "_", str(job)).upper()


def per_job_overrides(variables):
    """D394, DL399: sorted [(name, value)] of the set per-job variables: RUNNER_JOB_<JOB>, and the older per-job names."""
    out = []
    old_job, old_os = OLD_RUNNER_VARS["job_prefix"], OLD_RUNNER_VARS["os_prefix"]
    for n, v in (variables or {}).items():
        n = str(n)
        if not str(v or "").strip():
            continue
        if n.startswith(JOB_VAR_PREFIX) or (n.startswith(old_job) and not n.startswith(old_os)):
            out.append((n, str(v).strip()))
    return sorted(out)


def _job_clashes(variables):
    """D394: ["RUNNER_JOB_X wins over <old>"] where the new and the old per-job variable of a job hold different labels."""
    out = []
    old_job = OLD_RUNNER_VARS["job_prefix"]
    for n, v in per_job_overrides(variables):
        if not n.startswith(JOB_VAR_PREFIX):
            continue
        old = old_job + n[len(JOB_VAR_PREFIX):]
        ov = str((variables or {}).get(old) or "").strip()
        if ov and not _same_labels(v, ov):
            out.append("%s wins over %s" % (n, old))
    return out


def runs_on_items(variables, tag):
    """D394: one item that says which variable each OS resolves to (new names first), and a warn when a new and an old
    variable are both set with different values (the new one wins; delete it or set it to the old labels to go back)."""
    if variables is None:
        return []
    res = resolve_runs_on(variables)
    parts = ["%s -> %s" % (o, "%s (%s)" % (n, v) if n else "GitHub-hosted default") for o, n, v, _ in res]
    detail = "runs-on of %s resolves: %s" % (tag, "; ".join(parts))
    jobs = per_job_overrides(variables)
    if jobs:
        detail += ". Per-job overrides (win over the OS variable): %s. To go back, delete %s<JOB>" % (
            "; ".join("%s (%s)" % nv for nv in jobs), JOB_VAR_PREFIX)
    items = [_item("workflows.runs_on:" + tag, "ok", detail)]
    clash = ["%s: %s wins over %s" % (o, n, other) for o, n, _, other in res if other] + _job_clashes(variables)
    if clash:
        items.append(_item("workflows.runs_on_both:" + tag, "warn",
                           "%s sets a new and an old runner variable to different values (%s). The new variable wins. To go "
                           "back to the old one, delete the new variable or set it to the old labels." % (tag, "; ".join(clash))))
    return items


HOSTED_PREFIXES = ("ubuntu-", "windows-", "macos-")


def workflow_jobs(text):
    """[(line number, [literal labels], expression text or None)] for every `runs-on:` of a workflow file."""
    lines = text.splitlines()
    out = []
    for i, line in enumerate(lines):
        m = re.match(r"^\s*runs-on\s*:\s*(.*?)\s*(#.*)?$", line)
        if not m:
            continue
        val = m.group(1).strip()
        if not val:
            indent = len(line) - len(line.lstrip())
            labels = []
            for nxt in lines[i + 1:]:
                lm = re.match(r"^(\s*)-\s*(.+?)\s*(#.*)?$", nxt)
                if not lm or len(lm.group(1)) < indent:
                    break
                labels.append(lm.group(2).strip("\"'"))
            val = "[" + ", ".join(labels) + "]"
        if "${{" in val:
            out.append((i + 1, [], val))
            continue
        val = val.strip()
        if val.startswith("[") and val.endswith("]"):
            val = val[1:-1]
        out.append((i + 1, [x.strip().strip("\"'") for x in val.split(",") if x.strip().strip("\"'")], None))
    return out


def _config_repos(root, cfg):
    """[(OWNER/NAME or None, folder)]: the config `repos` entries (a string OWNER/NAME, or {repo, path}), else this repository."""
    out = []
    for r in cfg.get("repos") or []:
        if isinstance(r, str):
            out.append((r, None))
        elif isinstance(r, dict) and isinstance(r.get("repo"), str):
            out.append((r["repo"], r.get("path") if isinstance(r.get("path"), str) else None))
    if not out:
        res = H.gh(root, ["repo", "view", "--json", "nameWithOwner", "-q", ".nameWithOwner"])
        name = res[1].strip() if res and res[0] == 0 and res[1].strip() else None
        out.append((name, root))
    return out


def _online_runners(root, repo):
    """[{'labels': set of lower-case names, 'os': str}] of the online runners of the repo, or None when unreadable."""
    res = H.gh(root, ["api", "repos/%s/actions/runners?per_page=100" % repo] if repo else
               ["api", "repos/{owner}/{repo}/actions/runners?per_page=100"])
    if res is None or res[0] != 0:
        return None
    try:
        data = json.loads(res[1] or "{}")
    except ValueError:
        return None
    return [{"labels": {str(l.get("name", "")).lower() for l in r.get("labels") or [] if isinstance(l, dict)},
             "os": str(r.get("os") or "").lower(), "online": r.get("status") == "online"}
            for r in data.get("runners") or [] if isinstance(r, dict)]


def _repo_variables(root, repo):
    res = H.gh(root, ["variable", "list", "--json", "name,value"] + (["-R", repo] if repo else []))
    if res is None or res[0] != 0:
        return None
    try:
        return {v["name"]: str(v.get("value") or "").strip() for v in json.loads(res[1] or "[]") if isinstance(v, dict) and "name" in v}
    except ValueError:
        return None


def workflow_items(root, cfg):
    """DL317 (doctor part) and DL318: for each repository, each literal runs-on label is carried by an online runner of it
    (fail, with file and line), a self-hosted job names fromJSON(vars.RUNNER_LINUX) or fromJSON(vars.RUNNER_WINDOWS) rather
    than a literal label (warn), and a Windows runner variable is set when the repository has a Windows self-hosted runner
    (warn). GitHub-hosted labels are skipped."""
    items = []
    for repo, folder in _config_repos(root, cfg):
        tag = repo or "this repository"
        runners = _online_runners(root, repo)
        variables = _repo_variables(root, repo)
        wdir = os.path.join(folder, ".github", "workflows") if folder else None
        jobs = []
        if wdir and os.path.isdir(wdir):
            for n in sorted(os.listdir(wdir)):
                if n.endswith((".yml", ".yaml")):
                    try:
                        with open(os.path.join(wdir, n), encoding="utf-8", errors="replace") as f:
                            jobs += [(n,) + j for j in workflow_jobs(f.read())]
                    except OSError:
                        continue
        if runners is None:
            items.append(_item("workflows.runners:" + tag, "warn", "cannot read the runners of %s (gh not signed in or no rights): "
                                                                   "check the runs-on labels by hand" % tag))
        online = [r for r in runners or [] if r["online"]]
        bad, loose = [], []
        for name, line, labels, expr in jobs:
            low = [l.lower() for l in labels]
            if expr is not None or not low or (len(low) == 1 and low[0].startswith(HOSTED_PREFIXES)):
                continue
            if "self-hosted" in low:
                loose.append("%s:%d (%s)" % (name, line, ", ".join(labels)))
            if runners is not None and not any(set(low) <= r["labels"] for r in online):
                bad.append("%s:%d needs [%s]" % (name, line, ", ".join(labels)))
        if runners is not None:
            items.append(_item("workflows.labels:" + tag, "fail" if bad else "ok",
                               ("no online runner of %s carries the label(s) of: %s" % (tag, "; ".join(bad))) if bad else
                               "every literal runs-on label of %d job(s) in %s is carried by an online runner" % (len(jobs), tag)))
        if loose:
            items.append(_item("workflows.generic:" + tag, "warn", "self-hosted job(s) use a literal label: %s. Use "
                               "${{ fromJSON(vars.RUNNER_LINUX) }} (Linux) or ${{ fromJSON(vars.RUNNER_WINDOWS) }} (Windows), "
                               "followed by the older names as the fallback." % "; ".join(loose)))
        items += runs_on_items(variables, tag)
        has_win = any(r["os"] == "windows" or "windows" in r["labels"] for r in runners or [])
        win_new, win_old = os_var("windows"), OLD_RUNNER_VARS["windows"]
        if has_win and variables is not None and not any(variables.get(n) for n in os_vars("windows")):
            items.append(_item("workflows.windows_var:" + tag, "warn", "%s has a Windows self-hosted runner but RUNNER_WINDOWS is "
                               "unset: Windows jobs cannot target the pool. Set it, for example `gh variable set RUNNER_WINDOWS "
                               "--body '[\"self-hosted\", \"windows\"]'`." % tag))
        elif (has_win and variables is not None and not any(variables.get(n) for n in (win_new,) + win_old[:-1])
              and "pool-" not in str(variables.get(win_old[-1]) or "").lower()):
            # DL341: the old 3 label value still works; it does not route by pool or repository
            items.append(_item("workflows.windows_pool_labels:" + tag, "warn", "%s of %s has no pool labels. It still "
                               "matches, but the pool cannot route the job. Set RUNNER_WINDOWS to the runner's labels, for example "
                               "[\"self-hosted\",\"Windows\",\"pool-<pool>\",\"repo-<route>\"]." % (win_old[-1], tag)))
    return items


# ---- rust (DS202): only for the rust track ----------------------------------------------------------------------

RUST_TOOLS = ("rustup-init", "llvm", "zig", "cargo-deny")
ADVISORY_MAX_DAYS = 7
DISK_WARN_GB = 10


def _read_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _gate_tracks(root):
    """The tracks gate.json names (DL245): a string for one track, a list for several. [] when it says none."""
    val = _read_json(os.path.join(root, "scripts", "delivery", "gate.json")).get("track")
    names = val.split(",") if isinstance(val, str) else val if isinstance(val, list) else []
    return [n.strip() for n in names if isinstance(n, str) and n.strip() in ("ts", "go", "rust", "dotnet")]


def _rust_track(root):
    """True when the project is on the rust track: gate.json says so, or rust_ci.py exists."""
    d = os.path.join(root, "scripts", "delivery")
    return "rust" in _gate_tracks(root) or os.path.exists(os.path.join(d, "rust_ci.py"))


def _toolchain(root):
    """(channel, targets) from rust-toolchain.toml, or None when the file is missing. No tomllib: Python 3.10."""
    try:
        with open(os.path.join(root, "rust-toolchain.toml"), encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return None
    m = re.search(r'^\s*channel\s*=\s*["\']([^"\']*)["\']', text, re.M)
    t = re.search(r"^\s*targets\s*=\s*\[(.*?)\]", text, re.M | re.S)
    return (m.group(1) if m else ""), re.findall(r'["\']([^"\']+)["\']', t.group(1) if t else "")


def _tools_dir():
    env = os.environ.get("CI_TOOLS_DIR")
    return env or (os.path.join("C:/ci-tools") if os.name == "nt" else os.path.join(os.path.expanduser("~"), ".cache", "ci-tools"))


def _ci_tool_module():
    """The plugin's own ci_tool.py (the one that fills the cache), so the doctor looks where it puts files (DL188)."""
    import importlib.util
    path = os.path.join(HERE, os.pardir, "templates", "shared", "scripts", "delivery", "ci_tool.py")
    spec = importlib.util.spec_from_file_location("ci_tool_for_doctor", os.path.normpath(path))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


# tool name on PATH -> (pinned tool in tools.json, exe inside it)
_PINNED = {"zig": ("zig", None), "clang-cl": ("llvm", "clang-cl"), "lld-link": ("llvm", "lld-link")}


def _have(name):
    import shutil
    return bool(shutil.which(name))


def _cached(name, root):
    """True when ci_tool.py's cache holds the tool (DL188)."""
    if name in _PINNED and root:
        pinned, exe = _PINNED[name]
        try:
            ct = _ci_tool_module()
            if ct.cached_tool(pinned, ct.current_platform(), exe, os.path.join(root, "scripts", "delivery", "tools.json")):
                return True
        except Exception:  # noqa: BLE001 - an unreadable cache is "not found"
            pass
    return False


def _cc_fix():
    if os.name == "nt":
        return "python scripts/delivery/ci_tool.py tool zig"
    return "sudo apt-get install -y build-essential   (or: python3 scripts/delivery/ci_tool.py tool zig)"


def _advisory_age_days():
    """Age in days of the newest advisory DB cache folder in the tool cache, or None when there is none."""
    import glob
    paths = glob.glob(os.path.join(glob.escape(_tools_dir()), "advisory-db*")) + \
        glob.glob(os.path.join(glob.escape(_tools_dir()), "*", "advisory-db*"))
    if not paths:
        return None
    import time
    return (time.time() - max(os.path.getmtime(p) for p in paths)) / 86400


SHA_RE = re.compile(r"[0-9a-fA-F]{64}")


def _needed_platforms(targets):
    """The tools.json platforms this project uses: this host, plus Windows and Linux when the targets name them."""
    need = {_ci_tool_module().current_platform()}
    if any("windows" in t for t in targets):
        need.add("windows_x64")
    if any("linux" in t for t in targets):
        need.add("linux_x64")
    return sorted(need)


def _pin_problem(entry, need):
    """"" when the tool is pinned, else text for the finding. Flat sha256 (string or map) or `platforms` (DL188)."""
    if not isinstance(entry, dict):
        return " (no entry)"
    ok = lambda h: isinstance(h, str) and bool(SHA_RE.fullmatch(h))  # noqa: E731
    sha = entry.get("sha256")
    if isinstance(sha, str) and ok(sha):
        return ""
    if isinstance(sha, dict) and sha and all(ok(h) for h in sha.values()):
        return ""
    plats = entry.get("platforms")
    if isinstance(plats, dict):
        missing = [p for p in need if not (isinstance(plats.get(p), dict) and ok(plats[p].get("sha256")))]
        return (" (platform %s)" % ", ".join(missing)) if missing else ""
    return " (no sha256)"


def rust_items(root):
    items = []
    tc = _toolchain(root)
    if tc is None:
        items.append(_item("rust.toolchain", "fail", "rust-toolchain.toml is missing. Add it with an exact version, "
                                                     "for example: [toolchain] channel = \"1.90.0\""))
        targets = []
    else:
        channel, targets = tc
        if re.fullmatch(r"\d+\.\d+\.\d+", channel):
            items.append(_item("rust.toolchain", "ok", "rust-toolchain.toml pins %s" % channel))
        else:
            items.append(_item("rust.toolchain", "fail", "rust-toolchain.toml channel is %s, not an exact version. "
                                                         "Set channel = \"1.90.0\" (the version you build with)"
                               % (repr(channel) if channel else "missing")))
    if _have("cc") or _have("zig") or _cached("zig", root):
        items.append(_item("rust.linker", "ok", "host linker found"))
    else:
        items.append(_item("rust.linker", "fail", "linker cc not found. Fix: " + _cc_fix()))
    if any("windows" in t for t in targets):
        missing = [n for n in ("clang-cl", "lld-link") if not (_cached(n, root) or _have(n))]
        if missing:
            items.append(_item("rust.windows", "fail", "%s not found for the Windows target. Fix: "
                               "python scripts/delivery/ci_tool.py tool llvm" % " and ".join(missing)))
        else:
            items.append(_item("rust.windows", "ok", "clang-cl and lld-link found"))
    pins = _read_json(os.path.join(root, "scripts", "delivery", "tools.json"))
    need = _needed_platforms(targets)
    bad = []
    for name in RUST_TOOLS:
        problem = _pin_problem(pins.get(name), need)
        if problem:
            bad.append("%s%s" % (name, problem))
    if bad:
        items.append(_item("rust.pins", "fail", "tools.json has no sha256 pin for: %s. Fix: add each tool with "
                           "`python scripts/delivery/tools_pin.py` and commit scripts/delivery/tools.json" % ", ".join(bad)))
    else:
        items.append(_item("rust.pins", "ok", "tools.json pins %s" % ", ".join(RUST_TOOLS)))
    age = _advisory_age_days()
    if age is None:
        items.append(_item("rust.advisory", "warn", "no advisory database cache yet. It is fetched on the first "
                                                    "CI run: python scripts/delivery/rust_ci.py deny"))
    elif age > ADVISORY_MAX_DAYS:
        items.append(_item("rust.advisory", "warn", "advisory database cache is %d days old (limit %d). Refresh: "
                           "python scripts/delivery/rust_ci.py deny" % (age, ADVISORY_MAX_DAYS)))
    else:
        items.append(_item("rust.advisory", "ok", "advisory database cache is %d days old" % age))
    try:
        import shutil
        free = shutil.disk_usage(root).free / 1e9
        if free < DISK_WARN_GB:
            items.append(_item("rust.disk", "warn", "%.1f GB free; target/ and the cache need about %d GB. Fix: "
                               "cargo clean, or empty the runner _work folder" % (free, DISK_WARN_GB)))
        else:
            items.append(_item("rust.disk", "ok", "%.0f GB free" % free))
    except OSError:
        pass
    return items


def check_rust(root, cfg):
    """None (no row) unless the project is on the rust track. Warnings never fail the check."""
    if not _rust_track(root):
        return None
    items = rust_items(root)
    ok = not any(i["status"] == "fail" for i in items)
    bad = ["%s %s: %s" % (i["status"], i["id"], i["detail"]) for i in items if i["status"] != "ok"]
    return ok, "; ".join(bad) or "; ".join(i["detail"] for i in items), items


def _vtuple(text):
    parts = re.findall(r"\d+", str(text))[:3]
    return tuple(int(p) for p in parts) + (0,) * (3 - len(parts))


def installed_versions(cache=None):
    """{plugin name: highest installed version string} from <cache>/<marketplace>/<plugin>/<version>/."""
    cache = cache or os.environ.get("DELIVERY_PLUGIN_CACHE") or os.path.join(os.path.expanduser("~"), ".claude", "plugins", "cache")
    out = {}
    try:
        markets = [os.path.join(cache, m) for m in os.listdir(cache)]
    except OSError:
        return out
    for market in markets:
        try:
            plugins = os.listdir(market)
        except OSError:
            continue
        for plugin in plugins:
            try:
                versions = [v for v in os.listdir(os.path.join(market, plugin)) if re.match(r"\d+(\.\d+)*", v)]
            except OSError:
                continue
            for v in versions:
                if plugin not in out or _vtuple(v) > _vtuple(out[plugin]):
                    out[plugin] = v
    return out


def compat_items(installed=None, compat_path=None):
    """One warn item per installed plugin pair that does not meet plugin-compat.json."""
    compat = _read_json(compat_path or os.path.join(PLUGIN, "references", "plugin-compat.json")) or {}
    installed = installed_versions() if installed is None else installed
    items = []
    for plugin, needs in (compat.get("requires") or {}).items():
        if plugin not in installed:
            continue
        for other, rule in needs.items():
            if other not in installed:
                continue
            want = str(rule.get("version", "")).lstrip(">= ")
            if _vtuple(installed[other]) < _vtuple(want):
                items.append(_item("%s>%s" % (plugin, other), "warn",
                                   "%s %s needs %s >=%s, installed %s (%s). Run: claude plugin update %s@dev-standards"
                                   % (plugin, installed[plugin], other, want, installed[other], rule.get("why", ""), other)))
    return items


def scripts_items(root):
    """`ci.scripts-current`: the project's scripts/delivery files against the plugin's templates (DL188). Never fails."""
    import delivery_ci_install as INST
    tracks = _gate_tracks(root)
    if not tracks:
        tracks = ["rust"] if os.path.exists(os.path.join(root, "scripts", "delivery", "rust_ci.py")) else []
    track = ",".join(tracks) if tracks else "shared"
    keep, skip = INST.load_config(root)
    omit = set()
    if any(t in INST.PACKAGE_TRACKS for t in tracks) and not INST.has_packaged_program(root):
        # DL236: the installer skips these too (DL229), so they are not missing. DL245: with another track that
        # ships them, only the ts copy is left out and the other track's copy is checked.
        if len(tracks) > 1:
            omit = {(t, f) for t in tracks if t in INST.PACKAGE_TRACKS for f in INST.PACKAGE_FILES}
        if not any(os.path.isfile(INST.template_path(t, f))
                   for t in tracks if t not in INST.PACKAGE_TRACKS for f in INST.PACKAGE_FILES):
            skip = set(skip) | set(INST.PACKAGE_FILES)
    stale, missing, kept, changed = [], [], [], []
    plan_items = INST.plan(tracks or ["shared"], root, "update", keep, skip, omit)
    for rel, _src, action in plan_items:
        if not rel.startswith("scripts/delivery/"):
            continue
        if action == "overwritten":
            stale.append(rel)
        elif action == "written":
            missing.append(rel)
        elif action == INST.KEPT:
            kept.append(rel)
        elif action == INST.CHANGED:
            changed.append(rel)
    for rel, _src, _a in plan_items:
        if _a == "same":
            continue   # DL212: identical to the template is ok, whatever the record or a stale .new says
        if rel.startswith("scripts/delivery/") and rel not in changed and os.path.exists(os.path.join(root, rel.replace("/", os.sep) + ".new")):
            changed.append(rel)   # DL201: a conflict or a kept file waits for a hand merge
    if not stale and not missing and not changed:
        return [_item("ci.scripts-current", "ok", "scripts/delivery matches the plugin templates%s%s"
                      % (" for tracks %s" % ", ".join(tracks) if len(tracks) > 1 else "",
                         " (kept on purpose: %s)" % ", ".join(kept) if kept else ""))]
    parts = []
    if stale:
        parts.append("older than the plugin templates: %s" % ", ".join(stale))
    if changed:
        parts.append("changed by the project, or a pending <file>.new (an update merges them; resolve a conflict in <file>.new, copy it over the file, rerun update): %s"
                     % ", ".join(changed))
    if missing:
        parts.append("missing: %s" % ", ".join(missing))
    return [_item("ci.scripts-current", "warn", "%s. Refresh: python3 <plugin>/scripts/delivery_ci_install.py update "
                  "--track %s (add --dry-run first). To keep a file you edited on purpose, list it under \"keep\" in "
                  "scripts/delivery/ci-install.json" % ("; ".join(parts), track if track != "shared" else "ts|go|rust|dotnet"))]


def check_scripts(root, cfg):
    """None when the project has no scripts/delivery. A warning never fails the check."""
    if not os.path.isdir(os.path.join(root, "scripts", "delivery")):
        return None
    items = scripts_items(root)
    bad = ["%s %s: %s" % (i["status"], i["id"], i["detail"]) for i in items if i["status"] != "ok"]
    return True, "; ".join(bad) or items[0]["detail"], items


STOP_FLAG_RE = re.compile(r"(?<![\w-])(--fail-fast|--exitfirst|--bail|-x)(?![\w-])|maxFailures")


def fail_fast_findings(text, name, cfg):
    """DL-98 (D104): lines of one workflow that stop a release PR run at its first failing suite."""
    if not re.search(r"^\s*pull_request\s*:|^\s*on\s*:.*\bpull_request\b", text, re.M):
        return []
    ci = cfg.get("ci") if isinstance(cfg.get("ci"), dict) else {}
    jobs_cfg = ci.get("jobs") if isinstance(ci.get("jobs"), dict) else {}

    def on(job):
        j = jobs_cfg.get(job)
        return isinstance(j, dict) and j.get("fail_fast") == "on"

    lines = text.splitlines()
    out, job = [], None
    in_jobs = False
    for i, line in enumerate(lines):
        if re.match(r"^jobs\s*:", line):
            in_jobs = True
            continue
        m = re.match(r"^  ([A-Za-z0-9_-]+)\s*:\s*$", line)
        if in_jobs and m:
            job = m.group(1)
        if on(job):
            continue
        m = re.match(r"^(\s*)strategy\s*:", line)
        if m:
            indent = len(m.group(1))
            block = []
            for nxt in lines[i + 1:]:
                if nxt.strip() and len(nxt) - len(nxt.lstrip()) <= indent:
                    break
                block.append(nxt)
            body = "\n".join(block)
            if re.search(r"^\s*matrix\s*:", body, re.M) and not re.search(r"^\s*fail-fast\s*:\s*false\b", body, re.M):
                out.append("%s job %s: matrix without fail-fast: false" % (name, job or "?"))
        code = line.split("#", 1)[0]
        if re.match(r"^\s*(-\s*)?(run|args)\s*:|^\s+\S", code) and STOP_FLAG_RE.search(code) and "echo" not in code:
            out.append("%s job %s line %d: stop-at-first-failure flag %s" % (
                name, job or "?", i + 1, STOP_FLAG_RE.search(code).group(0)))
    return out


def check_fail_fast(root, cfg):
    """DL-98 (D104): WARN, never fail, when a pull-request workflow can stop at the first failing suite."""
    wf = os.path.join(root, ".github", "workflows")
    if not os.path.isdir(wf):
        return None
    found = []
    for n in sorted(os.listdir(wf)):
        if not n.endswith((".yml", ".yaml")):
            continue
        try:
            with open(os.path.join(wf, n), encoding="utf-8") as f:
                found += fail_fast_findings(f.read(), n, cfg)
        except OSError:
            continue
    if not found:
        return None
    return True, "WARN DL-98 a release PR run must run every suite to the end (D104): " + "; ".join(found) + \
        ". Set `fail-fast: false`, drop the flag, or set ci.jobs.<id>.fail_fast to \"on\".", \
        [_item("ci.fail_fast", "warn", "; ".join(found))]


def check_same_tree(root, cfg):
    """DL453 (D408): an installed delivery CI workflow (one whose decide job runs ci_skip_check.py) must also run
    same_tree_pass.py, and scripts/delivery/same_tree_pass.py must exist. No such workflow: no row."""
    wf = os.path.join(root, ".github", "workflows")
    if not os.path.isdir(wf):
        return None
    problems, seen = [], []
    for n in sorted(os.listdir(wf)):
        if not n.endswith((".yml", ".yaml")):
            continue
        try:
            with open(os.path.join(wf, n), encoding="utf-8") as f:
                text = f.read()
        except OSError:
            continue
        if "scripts/delivery/ci_skip_check.py" not in text:
            continue
        seen.append(n)
        if "python3 scripts/delivery/same_tree_pass.py" not in text:
            problems.append("%s: the decide job does not run scripts/delivery/same_tree_pass.py" % n)
    if not seen:
        return None
    if not os.path.isfile(os.path.join(root, "scripts", "delivery", "same_tree_pass.py")):
        problems.append("scripts/delivery/same_tree_pass.py is missing")
    if problems:
        detail = "; ".join(problems) + ". Fix: python3 <plugin>/scripts/delivery_ci_install.py update --track <track>"
        return False, detail, [_item("ci.same-tree", "fail", detail)]
    detail = "%s run same_tree_pass.py first in decide" % ", ".join(seen)
    return True, detail, [_item("ci.same-tree", "ok", detail)]


def check_secret_scan(root, cfg):
    """DL592: a workflow that scans only the added commits (it runs secret_scan_range.py) needs a full-history scan on a
    schedule in some workflow, and the script in the project. No such workflow: no row."""
    wf = os.path.join(root, ".github", "workflows")
    if not os.path.isdir(wf):
        return None
    ranged, full, paths = [], [], set()
    for n in sorted(os.listdir(wf)):
        if not n.endswith((".yml", ".yaml")):
            continue
        try:
            with open(os.path.join(wf, n), encoding="utf-8") as f:
                text = "\n".join(l for l in f.read().splitlines() if not l.lstrip().startswith("#"))
        except OSError:
            continue
        found = re.findall(r"python3?\s+(\S*secret_scan_range\.py)", text)
        if found:
            ranged.append(n)
            paths.update(found)
        if re.search(r"^\s*schedule:", text, re.M) and re.search(r'gitleaks"? git\b[^\n]*--log-opts="?(HEAD|\$\{LOG_OPTS:-HEAD\})"?', text):
            full.append(n)
    if not ranged:
        return None
    problems = []
    if not full:
        problems.append("%s scan only the added commits, but no workflow runs a full-history gitleaks scan on a schedule "
                        "(secret-scan-full.yml)" % ", ".join(ranged))
    if not any(os.path.isfile(os.path.join(root, p)) for p in paths):
        problems.append("%s is missing" % (sorted(paths)[0] if paths else "scripts/delivery/secret_scan_range.py"))
    if problems:
        detail = "; ".join(problems) + ". Fix: python3 <plugin>/scripts/delivery_ci_install.py update --track <track>"
        return False, detail, [_item("ci.secret-scan", "fail", detail)]
    detail = "%s scan the added commits; the full history runs in %s" % (", ".join(ranged), ", ".join(full))
    return True, detail, [_item("ci.secret-scan", "ok", detail)]


# --- DL455 (D409): workflow guards ---------------------------------------------------------------------

DRAFT_GUARD_RE = re.compile(r"!\s*github\.event\.pull_request\.draft\b|github\.event\.pull_request\.draft\s*==\s*false\b"
                            r"|\bfalse\s*==\s*github\.event\.pull_request\.draft\b")
EVENT_ONLY_RE = re.compile(r"github\.event_name\s*==\s*['\"]([A-Za-z_]+)['\"]")
STATUS_FN_RE = re.compile(r"\b(always|cancelled|failure)\s*\(")
NEEDS_OUTPUT_EQ_RE = re.compile(r"needs\.([A-Za-z0-9_-]+)\.outputs\.[A-Za-z0-9_-]+\s*==\s*'[^']+'")
GATE_RE = re.compile(r"\b(same_tree_pass|ci_skip_check)\.py\b")


def _code(line):
    return line.split("#", 1)[0].rstrip() if not line.lstrip().startswith("#") else ""


def _indent(line):
    return len(line) - len(line.lstrip())


def _block(lines, i, indent):
    """The lines after lines[i] that are indented deeper than `indent` (blank and comment lines kept)."""
    out = []
    for nxt in lines[i + 1:]:
        if _code(nxt).strip() and _indent(nxt) <= indent:
            break
        out.append(nxt)
    return out


def _flow_list(value):
    v = value.strip().strip("'\"")
    if v.startswith("[") and v.endswith("]"):
        return [x.strip().strip("'\"") for x in v[1:-1].split(",") if x.strip()]
    return [v] if v else []


def _key_list(body, key):
    """The values of `key:` in a block (flow list, scalar or block list); None when the key is absent."""
    for i, line in enumerate(body):
        m = re.match(r"^(\s*)%s\s*:(.*)$" % re.escape(key), _code(line))
        if not m:
            continue
        if m.group(2).strip():
            return _flow_list(m.group(2))
        return [re.sub(r"^\s*-\s*", "", _code(x)).strip().strip("'\"") for x in _block(body, i, len(m.group(1)))
                if _code(x).strip().startswith("-")]
    return None


def workflow_triggers(text):
    """{trigger: body lines} of the top-level `on:` key (a scalar or list form gives empty bodies)."""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        m = re.match(r"^[\"']?on[\"']?\s*:(.*)$", _code(line))
        if not m:
            continue
        if m.group(1).strip():
            return {t: [] for t in _flow_list(m.group(1).strip().strip("{}").replace(":", ""))}
        out, cur = {}, None
        body = _block(lines, i, 0)
        top = min((_indent(x) for x in body if _code(x).strip()), default=0)
        for j, b in enumerate(body):
            c = _code(b)
            if not c.strip():
                continue
            if _indent(b) == top:
                k = re.match(r"^\s*-?\s*([A-Za-z_]+)\s*:?", c)
                cur = k.group(1) if k else None
                if cur:
                    out[cur] = []
            elif cur:
                out[cur].append(b)
        return out
    return {}


def workflow_job_map(text):
    """{job id: {"if": text, "needs": [ids]}} of the top-level `jobs:` key."""
    lines = text.splitlines()
    start = next((i for i, l in enumerate(lines) if re.match(r"^jobs\s*:", _code(l))), None)
    if start is None:
        return {}
    body = _block(lines, start, 0)
    top = min((_indent(x) for x in body if _code(x).strip()), default=2)
    jobs, cur, cur_body = {}, None, []

    def close():
        if cur is None:
            return
        child = min((_indent(x) for x in cur_body if _code(x).strip()), default=top + 2)
        cond = ""
        for k, ln in enumerate(cur_body):
            m = re.match(r"^\s*if\s*:(.*)$", _code(ln))
            if m and _indent(ln) == child:
                cond = m.group(1).strip()
                if cond in ("", ">", ">-", "|", "|-"):
                    cond = " ".join(_code(x).strip() for x in _block(cur_body, k, child))
                break
        own = [x for x in cur_body if _indent(x) == child or not _code(x).strip() or _indent(x) > child]
        needs = _key_list([x for x in own if _indent(x) >= child], "needs") or []
        jobs[cur] = {"if": cond, "needs": needs}

    for ln in body:
        c = _code(ln)
        if c.strip() and _indent(ln) == top:
            close()
            m = re.match(r"^\s*([A-Za-z0-9_-]+)\s*:", c)
            cur, cur_body = (m.group(1) if m else None), []
        elif cur is not None:
            cur_body.append(ln)
    close()
    return jobs


def _job_skips_drafts(jobs, name, seen=None):
    seen = set() if seen is None else seen
    if name in seen or name not in jobs:
        return False
    seen.add(name)
    cond = jobs[name]["if"]
    if DRAFT_GUARD_RE.search(cond):
        return True
    ev = EVENT_ONLY_RE.findall(cond)
    if ev and "||" not in cond and all(e != "pull_request" for e in ev):
        return True
    if "||" not in cond:
        for dep in NEEDS_OUTPUT_EQ_RE.findall(cond):
            if dep in jobs[name]["needs"] and _job_skips_drafts(jobs, dep, set(seen)):
                return True    # a skipped job has empty outputs, so `== 'value'` is false on a draft
    if STATUS_FN_RE.search(cond):
        return False
    return any(_job_skips_drafts(jobs, n, set(seen)) for n in jobs[name]["needs"])


def _default_branches(cfg):
    b = cfg.get("default_branch") if isinstance(cfg, dict) else None
    return [b] if isinstance(b, str) and b.strip() else ["main", "master"]


def _push_hits(body, defaults):
    import fnmatch
    branches, ignore, tags = _key_list(body, "branches"), _key_list(body, "branches-ignore"), _key_list(body, "tags")
    if branches is not None:
        return any(fnmatch.fnmatchcase(d, p) for d in defaults for p in branches if not p.startswith("!"))
    if ignore is not None:
        return not all(any(fnmatch.fnmatchcase(d, p) for p in ignore) for d in defaults)
    return tags is None


def workflow_guard_findings(text, name, cfg):
    """DL455 (D409): one line per broken rule of one workflow file, each with its fix."""
    out = []
    trig = workflow_triggers(text)
    if "pull_request" in trig and name not in C.draft_guard_allow(cfg):
        types = _key_list(trig["pull_request"], "types")
        if not (types and set(types) <= {"closed"}):
            jobs = workflow_job_map(text)
            bad = [j for j in jobs if not _job_skips_drafts(jobs, j)]
            if bad:
                out.append("%s: pull_request trigger runs on drafts (jobs without a draft guard: %s). Fix: add "
                           "`if: ${{ !github.event.pull_request.draft }}` to each job, or make them need a guarded "
                           "gate job, or list %s in ci.draft_guard_allow" % (name, ", ".join(bad), name))
    defaults = _default_branches(cfg)
    if "push" in trig and _push_hits(trig["push"], defaults) and name not in C.same_tree_allow(cfg):
        if not any(GATE_RE.search(_code(l)) for l in text.splitlines()):
            out.append("%s: push to %s runs without the same-tree gate. Fix: add a decide job that runs "
                       "python3 scripts/delivery/same_tree_pass.py (see the ci.yml template), or list %s in "
                       "ci.same_tree_allow if it publishes" % (name, defaults[0], name))
    return out


def check_workflow_guards(root, cfg):
    """DL455 (D409): FAIL when a pull_request workflow runs on drafts, or a push to the default branch runs without
    the same-tree gate and the file is not in ci.same_tree_allow. No .github/workflows: ok, skipped with the reason."""
    wf = os.path.join(root, ".github", "workflows")
    if not os.path.isdir(wf):
        detail = "skipped: no .github/workflows folder"
        return True, detail, [_item("ci.workflow-guards", "ok", detail)]
    found, seen = [], 0
    for n in sorted(os.listdir(wf)):
        if not n.endswith((".yml", ".yaml")):
            continue
        try:
            with open(os.path.join(wf, n), encoding="utf-8") as f:
                text = f.read()
        except OSError:
            continue
        seen += 1
        found += workflow_guard_findings(text, n, cfg)
    if found:
        return False, "; ".join(found), [_item("ci.workflow-guards", "fail", f) for f in found]
    detail = "%d workflow(s): drafts skipped, pushes to the default branch gated" % seen
    return True, detail, [_item("ci.workflow-guards", "ok", detail)]


def _job_blocks(text):
    """(job id, lines) for each job at two spaces of indent under `jobs:` (a small text reader)."""
    out, in_jobs, cur = [], False, None
    for line in text.replace("\r\n", "\n").split("\n"):
        if re.match(r"^jobs:\s*$", line):
            in_jobs = True
            continue
        if not in_jobs:
            continue
        if line and not line.startswith((" ", "#")):
            break
        m = re.match(r"^  ([\w-]+):\s*$", line)
        if m:
            cur = (m.group(1), [])
            out.append(cur)
        elif cur is not None:
            cur[1].append(line)
    return out


SHARD_AXIS_RE = re.compile(r"^\s+(shards?|index|part|partition)\s*:", re.M)
KN_NAME_RE = re.compile(r"\d+\s*/\s*\d+|\}\}\s*/\s*\$\{\{|/\s*\$\{\{\s*strategy\.job-total")


def shard_name_findings(text, fname, patterns):
    """DL532: a matrix job with a shard-like axis (shard, index, part) whose name has no K/N is invisible to the shard
    ratio check. A job a `ci_report.sharded_jobs` pattern matches is fine."""
    out = []
    for job, body in _job_blocks(text):
        joined = "\n".join(body)
        m = re.search(r"^\s+matrix\s*:\s*$", joined, re.M)
        if not m or not SHARD_AXIS_RE.search(joined[m.end():]):
            continue
        nm = re.search(r"^    name:\s*(.+?)\s*$", joined, re.M)
        name = nm.group(1).strip("'\"") if nm else job
        if KN_NAME_RE.search(name):
            continue
        probe = re.sub(r"\$\{\{.*?\}\}", "*", name).lower()
        if any(fnmatch.fnmatchcase(probe, p.lower()) or fnmatch.fnmatchcase(job.lower(), p.lower()) for p in patterns):
            continue
        out.append("%s job %s: a shard matrix with no K/N in the job name, so its shard ratio is never checked. Fix: "
                   "name it `%s ${{ matrix.shard }}/${{ strategy.job-total }}`, or list it in ci_report.sharded_jobs"
                   % (fname, job, job))
    return out


def check_shard_names(root, cfg):
    """DL532: WARN (never fail) per matrix job with a shard-like axis and no K/N in its name."""
    wf = os.path.join(root, ".github", "workflows")
    if not os.path.isdir(wf):
        return None
    patterns = list(((cfg.get("ci_report") or {}).get("sharded_jobs")) or []) if isinstance(cfg, dict) else []
    found = []
    for n in sorted(os.listdir(wf)):
        if n.endswith((".yml", ".yaml")):
            try:
                with open(os.path.join(wf, n), encoding="utf-8") as f:
                    found += shard_name_findings(f.read(), n, patterns)
            except OSError:
                continue
    if not found:
        return None
    return True, "WARN DL532 " + "; ".join(found), [_item("ci.shard-names", "warn", f) for f in found]


def run_times_shape_problem(data):
    """None when `data` has the shape of the ci_run_times.py summary the shard check reads, else what is wrong."""
    if not isinstance(data, dict):
        return "not a JSON object"
    miss = [k for k in ("wallSeconds", "jobs", "shards") if k not in data]
    if miss:
        return "missing key(s) " + ", ".join(miss)
    if not isinstance(data["jobs"], list) or not isinstance(data["shards"], dict):
        return "`jobs` must be a list and `shards` an object"
    if any(not isinstance(v, dict) or not isinstance(v.get("ratio"), (int, float)) for v in data["shards"].values()):
        return "a `shards` entry has no numeric `ratio`"
    return None


def _fetch_run_times(root):
    """The newest `ci-run-times` artifact as a dict, a local ci-run-times.json first; None when there is none."""
    local = os.path.join(root, "ci-run-times.json")
    if os.path.isfile(local):
        with open(local, encoding="utf-8") as f:
            return json.load(f)
    r = H.gh(root, ["api", "repos/{owner}/{repo}/actions/artifacts?name=ci-run-times&per_page=1"])
    if not r or r[0] != 0:
        return None
    arts = (json.loads(r[1] or "{}").get("artifacts") or [])
    run_id = ((arts[0].get("workflow_run") or {}).get("id")) if arts else None
    if not run_id:
        return None
    with tempfile.TemporaryDirectory() as d:
        r = H.gh(root, ["run", "download", str(run_id), "-n", "ci-run-times", "-D", d], timeout=60)
        path = os.path.join(d, "ci-run-times.json")
        if not r or r[0] != 0 or not os.path.isfile(path):
            return None
        with open(path, encoding="utf-8") as f:
            return json.load(f)


def check_run_times_shape(root, cfg):
    """DL532: WARN (never fail) when an artifact named ci-run-times has another shape than the ci_run_times.py summary."""
    try:
        data = _fetch_run_times(root)
    except (OSError, ValueError):
        data = ["unreadable"]
    if data is None:
        return None
    problem = run_times_shape_problem(data)
    if problem is None:
        return None
    detail = ("the `ci-run-times` artifact is not the summary scripts/delivery/ci_run_times.py writes (%s), so "
              "`shard_balance.py check` cannot read it. Fix: upload ci-run-times.json from ci_run_times.py under that "
              "name, or give the other file another name" % problem)
    return True, "WARN DL532 " + detail, [_item("ci.run-times-shape", "warn", detail)]


def check_ci_filters(root, cfg):
    """DL-116 (DS261): WARN, never fail, when a workflow the watcher requires has a pull-request path filter."""
    import importlib.util
    src = os.path.join(PLUGIN, "templates", "shared", "scripts", "delivery", "ci_areas_check.py")
    try:
        spec = importlib.util.spec_from_file_location("ci_areas_check", src)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        names = [str(n) for n in C.ci_workflows(cfg)]
        found = [f for f in mod.check(__import__("pathlib").Path(root), names) if "not found" not in f] if names else []
    except Exception:
        return None
    if not found:
        return None
    return True, "WARN DL-116 a required workflow has a pull-request path filter, so a filtered change leaves the watcher "         "without a run: " + "; ".join(found) + ". Skip by job-level `if` plus an always-run aggregate job "         "(adapters/github-actions/snippets/ci-areas-pattern.yml).", [_item("ci.path_filter", "warn", "; ".join(found))]


def check_unmapped(root, cfg):
    """DS287 (R5.94): WARN, never fail, when tracked files match no area, no docs glob and no run-everything entry."""
    import importlib.util
    import subprocess
    d = os.path.join(PLUGIN, "templates", "shared", "scripts", "delivery")
    for rel, mod_name in ((".delivery/ci-areas.json", "changed_areas"), ("scripts/delivery/ci-areas.json", "area_select")):
        path = os.path.join(root, *rel.split("/"))
        if os.path.isfile(path):
            break
    else:
        return None
    try:
        sys.path.insert(0, d)
        try:
            spec = importlib.util.spec_from_file_location(mod_name, os.path.join(d, mod_name + ".py"))
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
        finally:
            sys.path.remove(d)
        r = subprocess.run(["git", "ls-files", "-z"], cwd=root, capture_output=True, check=True)
        files = [x for x in r.stdout.decode("utf-8", "replace").split("\0") if x]
        cmap = mod.load_map(path) if mod_name == "changed_areas" else mod.load_map(__import__("pathlib").Path(path))
        bad = mod.unmapped(files, cmap)
    except Exception:
        return None
    if not bad:
        return True, "DS287 every tracked file is mapped (%s): 0 unmapped" % rel, [_item("ci.unmapped", "ok", "0")]
    shown = ", ".join(bad[:10]) + (" ..." if len(bad) > 10 else "")
    return True, "WARN DS287 %d tracked file(s) match no area, no docs glob and no run-everything entry in %s (R5.94): %s. " \
        "Map them; the pull-request check fails on them." % (len(bad), rel, shown), \
        [_item("ci.unmapped", "warn", "%d: %s" % (len(bad), shown))]


def check_affected_targets(root, cfg):
    """DL-125 (DS269): WARN, never fail, for tracked paths that map to no target and are not in `no_target`."""
    import importlib.util
    src = os.path.join(PLUGIN, "templates", "shared", "scripts", "delivery", "affected_targets.py")
    try:
        spec = importlib.util.spec_from_file_location("affected_targets", src)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        st = mod.status(root)
    except Exception:
        return None
    if not st or not st[2]:
        return None
    shown = ", ".join(st[2][:5]) + (" and %d more" % (len(st[2]) - 5) if len(st[2]) > 5 else "")
    return True, ("WARN DL-125 %d tracked path%s map to no lifecycle target, so a change to %s runs every target: %s. Add them to a "
                  "target's `inputs` or to `no_target` in lifecycle.json (affected_targets.py scaffold adds a start)."
                  % (len(st[2]), "" if len(st[2]) == 1 else "s", "one" if len(st[2]) == 1 else "any", shown)), \
        [_item("lifecycle.affected_targets", "warn", "%d unmapped paths" % len(st[2]))]


def check_plugins(root, cfg):
    items = compat_items()
    if not items:
        return None      # nothing to say: no row (also when no plugin is installed)
    return True, "WARN plugins.compat: " + "; ".join(i["detail"] for i in items), items


E2E_SPEC_DEFAULT = ["e2e/*.spec.*", "*/e2e/*.spec.*", "**/*.cy.*", "tests/e2e/test_*.py", "**/e2e/**/*.spec.*"]  # as delivery_common


def e2e_gate_problem(root):
    """DL397: a hint when e2e spec files exist but gate.json has no ui-changed (e2e) step, else None."""
    import fnmatch
    gate = _read_json(os.path.join(root, "scripts", "delivery", "gate.json"))
    steps = gate.get("steps")
    if not isinstance(steps, list):
        return None
    if any(isinstance(s, dict) and s.get("scope") == "ui-changed" for s in steps):
        return None
    pats = gate.get("e2e_spec_paths")
    pats = pats if isinstance(pats, list) and pats else E2E_SPEC_DEFAULT
    try:
        out = subprocess.run(["git", "ls-files"], cwd=root, capture_output=True, text=True, timeout=30)
        files = out.stdout.splitlines() if out.returncode == 0 else []
    except (OSError, subprocess.SubprocessError):
        return None
    hit = [f for f in files if any(fnmatch.fnmatchcase(f, str(p)) for p in pats)]
    if not hit:
        return None
    return ("no e2e step in gate.json: %d e2e spec file(s) match e2e_spec_paths (%s) but no step has scope "
            "\"ui-changed\". Add an e2e step with \"scope\": \"ui-changed\" (the kit's ts template has one), or "
            "branch_gate.py --e2e-only and the pre-push e2e check cannot pass." % (len(hit), hit[0]))


def e2e_unmapped_specs(root):
    """DL558 (D458): the tracked e2e spec files that gate.json's e2e_map names in no entry."""
    import fnmatch
    gate = _read_json(os.path.join(root, "scripts", "delivery", "gate.json"))
    emap = gate.get("e2e_map")
    if not isinstance(emap, dict) or not isinstance(emap.get("specs"), list):
        return []
    mapped = {str(m.get("spec", "")).strip() for m in emap["specs"] if isinstance(m, dict)}
    pats = gate.get("e2e_spec_paths")
    pats = pats if isinstance(pats, list) and pats else E2E_SPEC_DEFAULT
    try:
        out = subprocess.run(["git", "ls-files"], cwd=root, capture_output=True, text=True, timeout=30)
        files = out.stdout.splitlines() if out.returncode == 0 else []
    except (OSError, subprocess.SubprocessError):
        return []
    return sorted(f for f in files if any(fnmatch.fnmatchcase(f, str(p)) for p in pats) and f not in mapped)


def check_gate_steps(root, cfg):
    problem = e2e_gate_problem(root)
    if problem is not None:
        return False, problem, [_item("gate.e2e_step", "fail", problem)]
    unmapped = e2e_unmapped_specs(root)
    if not unmapped:
        return None
    detail = ("%d e2e spec(s) no e2e_map entry names (%s%s). The gate runs them with every affected run; "
              "add each to e2e_map with the screen paths it visits." % (
                  len(unmapped), ", ".join(unmapped[:5]), ", ..." if len(unmapped) > 5 else ""))
    return True, "WARN gate.e2e_map: " + detail, [_item("gate.e2e_map", "warn", detail)]


def _stack_module():
    """stack.py of the shipped templates (DL406)."""
    import importlib.util
    path = os.path.join(PLUGIN, "templates", "shared", "scripts", "delivery", "stack.py")
    if not os.path.exists(path):
        return None
    spec = importlib.util.spec_from_file_location("delivery_stack", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def check_stack(root, cfg):
    """DL406 (R5.66): `stack.tools`. A tool found in the files that is neither known nor declared FAILS at once,
    whatever enforcement.mode says."""
    st = _stack_module()
    if st is None:
        return False, "stack.py is missing from the plugin templates", [_item("stack.tools", "fail", "stack.py is missing")]
    items, bad = [], []
    for msg in st.problems(cfg):
        bad.append(msg)
        items.append(_item("stack.tools", "fail", msg))
    for tool, r in sorted(st.resolve(root, cfg).items()):
        where = " (%s)" % r["evidence"] if r["evidence"] else ""
        if r["status"] == "known":
            items.append(_item("stack.tools", "ok", "%s%s: known" % (tool, where)))
        elif r["status"] == "declared":
            note = "declared" if r["judged"] else "declared; delivery runs its commands but cannot judge them"
            items.append(_item("stack.tools", "ok", "%s%s: %s" % (tool, where, note)))
        else:
            msg = ("%s found (%s) but delivery cannot check it: declare it under stack in .delivery/config.json, "
                   "or remove it" % (tool, r["evidence"]))
            bad.append(msg)
            items.append(_item("stack.tools", "fail", msg))
    if bad:
        return False, "; ".join(bad[:3]), items
    return True, "%d tool(s), none unchecked" % len(items), items


PIN_TOOLS = ("node", "pnpm", "go", "golangci-lint", "gitleaks")
_SH_PIN = re.compile(r"^\s*(?:export\s+|readonly\s+|local\s+)?(NODE|PNPM|GO|GOLANGCI_LINT|GOLANGCI|GITLEAKS)_VERSION="
                     r"[\"']?(?:\$\{\w+:-)?([^\"'\s}]+)", re.IGNORECASE | re.MULTILINE)
_YML_ENV_PIN = re.compile(r"^\s*(NODE|PNPM|GO|GOLANGCI_LINT|GOLANGCI|GITLEAKS)_VERSION:\s*[\"']?([^\"'\s#]+)", re.MULTILINE)
_YML_FIELD = re.compile(r"^\s*-?\s*(node-version|go-version|version):\s*[\"']?([^\"'\s#]+)")
_YML_USES = re.compile(r"^\s*-?\s*uses:\s*([^\s#@]+)")
_USES_TOOL = {"pnpm/action-setup": "pnpm", "golangci/golangci-lint-action": "golangci-lint",
              "gitleaks/gitleaks-action": "gitleaks"}


def _pin_tool(name):
    name = name.lower().replace("_", "-")
    return "golangci-lint" if name.startswith("golangci") else name


def _norm_version(v):
    v = v.strip().strip("\"'")
    return v[1:] if v[:1] in ("v", "V") and v[1:2].isdigit() else v


def _same_version(a, b):
    """True when one dotted version is the other or a prefix of it ("1.23" and "1.23.4")."""
    pa, pb = _norm_version(a).split("."), _norm_version(b).split(".")
    n = min(len(pa), len(pb))
    return pa[:n] == pb[:n]


def setup_pins(root):
    """{tool: (version, file)} that scripts/delivery/agent_setup.sh pins."""
    rel = "scripts/delivery/agent_setup.sh"
    try:
        with open(os.path.join(root, *rel.split("/")), encoding="utf-8", errors="replace") as f:
            text = f.read()
    except OSError:
        return {}
    pins = {}
    for m in _SH_PIN.finditer(text):
        pins.setdefault(_pin_tool(m.group(1)), (m.group(2), rel))
    if "gitleaks" not in pins and "tools.json" in text:
        g = _read_json(os.path.join(root, "scripts", "delivery", "tools.json")).get("gitleaks")
        ver = g if isinstance(g, str) else g.get("version") if isinstance(g, dict) else None
        if ver:
            pins["gitleaks"] = (str(ver), "scripts/delivery/tools.json")
    return pins


def workflow_pins(root):
    """{tool: [(version, file), ...]} the CI workflows pin. Expressions (${{ }}) are not pins."""
    wf = os.path.join(root, ".github", "workflows")
    pins = {}
    try:
        names = sorted(n for n in os.listdir(wf) if n.endswith((".yml", ".yaml")))
    except OSError:
        return None
    if not names:
        return None
    for name in names:
        rel = ".github/workflows/" + name
        try:
            with open(os.path.join(wf, name), encoding="utf-8", errors="replace") as f:
                text = f.read()
        except OSError:
            continue
        for m in _YML_ENV_PIN.finditer(text):
            pins.setdefault(_pin_tool(m.group(1)), []).append((m.group(2), rel))
        uses = None
        for line in text.splitlines():
            if re.match(r"^\s*-\s", line):
                uses = None  # a new step
            u = _YML_USES.match(line)
            if u:
                uses = u.group(1)
                continue
            k = _YML_FIELD.match(line)
            if not k or "${{" in line:
                continue
            key, val = k.group(1), k.group(2)
            tool = {"node-version": "node", "go-version": "go"}.get(key) or _USES_TOOL.get(uses or "")
            if tool:
                pins.setdefault(tool, []).append((val, rel))
    return pins


def check_agent_setup_pins(root, cfg):
    """DL446: the tool pins of agent_setup.sh agree with the ones CI uses."""
    if not os.path.isfile(os.path.join(root, "scripts", "delivery", "agent_setup.sh")):
        return None  # skipped: nothing to compare, so no row (like `rust` on other tracks)
    ci = workflow_pins(root)
    if ci is None:
        return True, "skipped: no CI workflow in .github/workflows", [_item("setup.pins", "skip", "no workflow")]
    local = setup_pins(root)
    items, bad, warn = [], [], []
    for tool in PIN_TOOLS:
        mine, theirs = local.get(tool), ci.get(tool) or []
        if not mine and not theirs:
            continue
        if not mine or not theirs:
            where = mine[1] if mine else theirs[0][1]
            ver = mine[0] if mine else theirs[0][0]
            msg = "%s %s is pinned only in %s" % (tool, ver, where)
            warn.append(msg)
            items.append(_item("setup.pins", "warn", msg))
            continue
        diff = [(v, f) for v, f in theirs if not _same_version(mine[0], v)]
        if diff:
            msg = "%s: %s in %s but %s in %s" % (tool, mine[0], mine[1], diff[0][0], diff[0][1])
            bad.append(msg)
            items.append(_item("setup.pins", "fail", msg))
        else:
            items.append(_item("setup.pins", "ok", "%s %s matches CI" % (tool, mine[0])))
    if bad:
        return False, "agent_setup.sh and CI pin different versions: " + "; ".join(bad) + \
            ". Make them the same.", items
    if warn:
        return True, "WARN " + "; ".join(warn), items
    return True, "%d tool pin(s) match CI" % len(items) if items else "no tool pins found", items


# --- stale PRs and branches (DL450, D406) ------------------------------------------------------------

STALE_CACHE = os.path.join(".delivery", "stale-cache.json")
STALE_FIX = "python3 scripts/delivery/cleanup.py --sweep"
_TASK_RE = re.compile(r"[A-Za-z]+\d+")


def _keep_patterns(root):
    """The default keep list plus cleanup.keep_branches of .delivery/config.json (exact names or * globs)."""
    out = ["ci-pass-records"]
    try:
        with open(os.path.join(root, ".delivery", "config.json"), encoding="utf-8") as f:
            cfg = json.load(f)
        extra = (cfg.get("cleanup") or {}).get("keep_branches") if isinstance(cfg, dict) else None
        out += [str(x) for x in extra or [] if isinstance(x, str) and x]
    except (OSError, ValueError, AttributeError):
        pass
    return out


def _kept(name, keep):
    import fnmatch
    return any(name == k or ("*" in k and fnmatch.fnmatchcase(name, k)) for k in keep)


def _gh_names(root, path, jq, deadline):
    """Every name a paged `gh api` list gives, or None when gh cannot run, fails or the deadline passes."""
    import time
    names = []
    for page in range(1, 51):
        left = deadline - time.monotonic()
        if left <= 0:
            return None
        res = H.gh(root, ["api", "%s%sper_page=100&page=%d" % (path, "&" if "?" in path else "?", page), "--jq", jq],
                   timeout=left)
        if res is None or res[0] != 0:
            return None
        got = [l.strip() for l in res[1].splitlines() if l.strip()]
        names += got
        if len(got) < 100:
            return names
    return names


def stale_counts(root, budget=60.0):
    """DL450: {"prs": N, "branches": M} of open PRs and remote branches whose task (the leading letters and digits of
    the branch name) the registry shows Live or Dropped, the keep list skipped; or {"skipped": reason}. Never raises."""
    import time
    try:
        import delivery_ledger as L
        record = L._registry_statuses(root)
    except Exception:  # noqa: BLE001
        record = None
    if not record:
        return {"skipped": "no project registry (docs/project/registry.json)"}
    closed = {t for t, s in record.items() if s in ("live", "dropped")}
    deadline = time.monotonic() + budget
    res = H.gh(root, ["api", "repos/{owner}/{repo}", "--jq", ".default_branch"], timeout=max(0.1, budget))
    if res is None:
        return {"skipped": "gh cannot run"}
    if res[0] != 0:
        return {"skipped": "gh cannot read the repository"}
    keep = _keep_patterns(root) + [res[1].strip() or "main"]
    prs = _gh_names(root, "repos/{owner}/{repo}/pulls?state=open", ".[].head.ref", deadline)
    branches = _gh_names(root, "repos/{owner}/{repo}/branches", ".[].name", deadline)
    if prs is None or branches is None:
        return {"skipped": "gh could not list the open PRs or the branches in time"}

    def stale(name):
        m = _TASK_RE.match(name)
        return bool(m) and m.group(0) in closed and not _kept(name, keep)
    return {"prs": sum(1 for n in prs if stale(n)), "branches": sum(1 for n in set(branches) if stale(n))}


def write_stale_cache(root, counts):
    """Best effort: keep the counts with the time, for the SessionStart hook."""
    try:
        import delivery_ledger as L
        data = dict(counts, at=L.iso())
        path = os.path.join(root, STALE_CACHE)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f)
        os.replace(tmp, path)
    except Exception:  # noqa: BLE001
        pass


def stale_line(counts):
    """The WARN text for counts above zero, else None."""
    if not isinstance(counts, dict) or "skipped" in counts:
        return None
    prs, branches = int(counts.get("prs") or 0), int(counts.get("branches") or 0)
    if prs + branches <= 0:
        return None
    return "%d open PRs and %d branches belong to Live or Dropped tasks" % (prs, branches)


def check_stale_prs_branches(root, cfg):
    """DL450 (D406): WARN with the counts and the fix when open PRs or branches belong to Live or Dropped tasks.
    No gh or no registry: an ok row that says it was skipped and why. Never fails."""
    counts = stale_counts(root)
    if "skipped" in counts:
        return True, "skipped: " + counts["skipped"]
    write_stale_cache(root, counts)
    line = stale_line(counts)
    if line:
        return True, "WARN %s. Fix: %s" % (line, STALE_FIX)
    return True, "no open PRs or branches of Live or Dropped tasks"


CHECKS = (("config", check_config), ("smoke", check_smoke), ("gh", check_gh), ("tz", check_tz), ("tz-match", check_tz_match), ("hooks", check_hooks), ("ledger", check_ledger),
          ("ci", check_ci), ("rust", check_rust),
          ("scripts", check_scripts), ("same-tree", check_same_tree), ("secret-scan", check_secret_scan), ("workflow-guards", check_workflow_guards), ("fail-fast", check_fail_fast), ("ci-filters", check_ci_filters), ("shard-names", check_shard_names), ("run-times-shape", check_run_times_shape), ("unmapped", check_unmapped), ("affected-targets", check_affected_targets), ("plugins", check_plugins),
          ("gate-steps", check_gate_steps), ("stack", check_stack), ("agent-setup-pins", check_agent_setup_pins),
          ("stale-prs-branches", check_stale_prs_branches))


def run_checks(root):
    cfg = H.load_config(root)
    out = []
    for name, fn in CHECKS:
        items = None
        try:
            res = fn(root, cfg)
            if res is None:
                continue
            ok, detail = res[0], res[1]
            items = res[2] if len(res) > 2 else None
        except Exception as exc:  # noqa: BLE001 - a crashing check is a failing check
            ok, detail = False, "check crashed (%s: %s)" % (type(exc).__name__, exc)
        row = {"check": name, "ok": ok, "detail": detail}
        if items is not None:
            row["items"] = items
        out.append(row)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="delivery_doctor.py", description=__doc__.split("\n\n")[0])
    ap.add_argument("action", nargs="?", default="self-check", choices=["self-check"])
    ap.add_argument("--root", help="repository root (default: nearest folder up with .delivery/)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    root = os.path.abspath(args.root) if args.root else H.find_root({})
    if not root or not os.path.isdir(os.path.join(root, ".delivery")):
        print("delivery_doctor: no .delivery/ folder found", file=sys.stderr)
        return 2
    results = run_checks(root)
    if args.json:
        print(json.dumps({"root": root, "ok": all(r["ok"] for r in results), "checks": results}))
    else:
        for r in results:
            print("%-4s %-7s %s" % ("ok" if r["ok"] else "FAIL", r["check"], r["detail"]))
    return 0 if all(r["ok"] for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
