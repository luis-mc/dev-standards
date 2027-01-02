#!/usr/bin/env python3
"""PostToolUse / PostToolUseFailure recorder and UserPromptSubmit answer marker.

DELIVERYSPEC section 2 "Who writes each field". Reads the hook JSON from stdin and writes
the ledger (.delivery/ledger.json) through delivery_ledger. It only records: it never blocks,
prints nothing, exits 0 always (every error is one line on stderr and one line in .delivery/blocks.log), and is a no-op in a
repository without a .delivery/ folder. Standard library only.

Recorded:
  Bash   git push of a train branch (pushed), gh pr create / ready (pr, ci), gh pr merge
         (merged), msiexec / schtasks UpdateNow (installs), ci_watch.py (red on failure; green is set only by the watcher).
         A call moved to the background (or run_in_background) is not recorded as done: one bash.backgrounded event
         names the branch and verb, and the watcher reconciles (adopts the PR, re-points the head). Command lines
         are split by hooklib.split_shell (quotes, heredocs, redirections).
  Agent, RemoteTrigger create|run   an agents[] row; a fenced ```delivery block in the prompt
         gives task, branch, owns and the eta breakdown (setup, work, checks)
  Artifact publish   publishes[]
  AskUserQuestion    owner_questions[]; the next UserPromptSubmit marks them answered
  UserPromptSubmit   owner_prompt {at, session, asked_for_questions} (Q-5 reads it)

Disable: CLAUDE_DELIVERY_HOOKS=off.
"""
from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import delivery_ledger as L  # noqa: E402
import hooklib as H  # noqa: E402
import adapter_commands as AC  # noqa: E402  the host command words (DL521)

DEFAULT_TRAIN_RE = r"^(release/\d+[a-z]?|.+-integration)$"   # DS95: an <id>-integration branch is a train too (hooklib.is_release_branch)
FENCE_RE = re.compile(r"```delivery[ \t]*\r?\n(.*?)```", re.S)
PR_URL_RE = re.compile(r"/pull/(\d+)")
ARTIFACT_URL_RE = re.compile(r"https://claude\.ai/(?:code/)?artifact/[\w-]+")
TOOL_ERR_RE = re.compile(r"Exit code (\d+)")
TASK_ID = r"[A-Z]{2,5}\d+"
BRANCH_ID_RE = re.compile(r"[Bb]ranch\s+[`'\"]*(" + TASK_ID + r")-")      # DS267: `Branch `DS258-slug``, `branch DS258-slug`
TASK_MENTION_RE = re.compile(r"\bTask\s+(" + TASK_ID + r")\b|\((" + TASK_ID + r")\)")
BACKGROUND_RE = re.compile(r"moved to the background|running in the background|started in the background", re.I)


def warn(msg: str) -> None:
    try:
        print("luismc-delivery: " + msg.replace("\n", " "), file=sys.stderr)
    except Exception:  # noqa: BLE001
        pass


# --- parsing helpers ---------------------------------------------------------------------

# One-line form: `eta: setup 5 + work 60 + checks 10 = 75 min` (the "= total" and the unit are optional).
ETA_LINE_RE = re.compile(
    r"^\s*setup\s+(?P<setup>\d+(?:\.\d+)?)\s*(?:min|m)?\s*\+\s*work\s+(?P<work>\d+(?:\.\d+)?)\s*(?:min|m)?\s*\+\s*"
    r"checks\s+(?P<checks>\d+(?:\.\d+)?)\s*(?:min|m)?\s*(?:=\s*(?P<total>\d+(?:\.\d+)?)\s*(?:min|m)?)?\s*$",
    re.I)


def parse_delivery_block(text: str) -> dict:
    """The first fenced ```delivery block as a dict. Lines are `key: value`:
    task, branch, where, model, effort, basis, owns (comma list), setup/work/checks (minutes),
    total (minutes, default setup+work+checks).
    `eta: setup 5 + work 60 + checks 10 = 75 min` is the one-line form; separate lines win when both exist."""
    m = FENCE_RE.search(text or "")
    if not m:
        return {}
    raw = {}
    for line in m.group(1).splitlines():
        key, sep, value = line.partition(":")
        if sep and key.strip():
            raw[key.strip().lower()] = value.strip()
    out: dict = {}
    for k in ("task", "branch", "where", "model", "effort", "basis"):
        if raw.get(k):
            out[k] = raw[k]
    if raw.get("owns"):
        out["owns"] = [g.strip() for g in raw["owns"].split(",") if g.strip()]
    one = ETA_LINE_RE.match(raw.get("eta", "")) if raw.get("eta") else None
    br = {}
    for k in ("setup", "work", "checks"):
        try:
            br[k] = float(raw[k]) if k in raw else (float(one.group(k)) if one else None)
        except ValueError:
            br[k] = None
    br = {k: v for k, v in br.items() if v is not None}
    if br:
        out["breakdown"] = br
        try:
            if "total" in raw:
                out["total_min"] = float(raw["total"])
            elif one and one.group("total") and not any(k in raw for k in ("setup", "work", "checks")):
                out["total_min"] = float(one.group("total"))
            else:
                out["total_min"] = sum(br.values())
        except ValueError:
            out["total_min"] = sum(br.values())
    return out


def infer_task(prompt: str, root=None) -> dict:
    """DS267: {task, branch?} guessed from a prompt with no ```delivery block. First a branch written as
    `<ID>-slug`, else the first `Task <ID>` or `(<ID>)` in the first 600 characters. With a readable project
    record only an ID that exists there counts. {} when nothing fits."""
    known = None
    if root is not None:
        try:
            known = L.project_statuses(root) or None
        except Exception:  # noqa: BLE001
            known = None
    text = prompt or ""
    for m in BRANCH_ID_RE.finditer(text):
        if known is None or m.group(1) in known:
            tail = re.match(r"[\w./-]+", text[m.start(1):])
            return {"task": m.group(1), "branch": tail.group(0).rstrip(".-/") if tail else None}
    for m in TASK_MENTION_RE.finditer(text[:600]):
        tid = m.group(1) or m.group(2)
        if known is None or tid in known:
            return {"task": tid}
    return {}


def infer_cloud_task(inp: dict, root=None) -> dict:
    """DL436: {task, branch?} for a RemoteTrigger create or run with no ```delivery block. The routine's name
    comes first (`<ID> wave 6 ...`, in `name` or `body.name` or `description`), then the prompt text as
    infer_task reads it. With a readable project record only an ID that exists there counts."""
    known = None
    if root is not None:
        try:
            known = L.project_statuses(root) or None
        except Exception:  # noqa: BLE001
            known = None
    body = inp.get("body") if isinstance(inp.get("body"), dict) else {}
    for name in (inp.get("name"), body.get("name"), inp.get("description")):
        if isinstance(name, str):
            m = re.match(r"\s*[`'\"]*(" + TASK_ID + r")\b", name)
            if m and (known is None or m.group(1) in known):
                return {"task": m.group(1)}
    return infer_task("\n".join(find_strings(inp)), root)


def find_strings(obj, limit: int = 200):
    """Every string in a nested structure (depth-first, bounded)."""
    stack, n = [obj], 0
    while stack and n < limit:
        cur = stack.pop()
        if isinstance(cur, str):
            n += 1
            yield cur
        elif isinstance(cur, dict):
            stack.extend(cur.values())
        elif isinstance(cur, list):
            stack.extend(cur)


def response_text(data: dict) -> str:
    resp = data.get("tool_response")
    if resp is None:
        resp = data.get("error", "")
    if isinstance(resp, str):
        return resp
    return "\n".join(find_strings(resp))


def split_commands(command: str) -> list[list[str]]:
    """Each simple command in a shell line as an argv list (best effort)."""
    out = []
    for part in H.split_shell(command):
        argv = _argv(part)
        if argv:
            out.append(argv)
    return out


def _keep_backslashes(part: str) -> str:
    """Double an unquoted backslash that is not escaping a space, quote or backslash, so Windows paths keep their text."""
    out, q, i = [], "", 0
    while i < len(part):
        c = part[i]
        if q:
            if c == q:
                q = ""
        elif c in "\"'":
            q = c
        elif c == "\\":
            nxt = part[i + 1:i + 2]
            if nxt and (nxt.isspace() or nxt in "\"'\\"):
                out.append(part[i:i + 2])
                i += 2
                continue
            out.append("\\\\")
            i += 1
            continue
        out.append(c)
        i += 1
    return "".join(out)


def _argv(part: str) -> list[str]:
    try:
        argv = shlex.split(_keep_backslashes(part), posix=True)
    except ValueError:
        argv = part.split()
    while argv and re.match(r"^\w+=", argv[0]):  # env prefix
        argv.pop(0)
    return argv


def _is_abs(d: str) -> bool:
    return os.path.isabs(d) or bool(re.match(r"^[A-Za-z]:[\\/]", d)) or d.startswith("/")


def _cd_target(part: str, cwd: str | None) -> str | None:
    """The directory a `cd <dir>` part moves to, or None when the part is not a cd."""
    words = part.strip().split(None, 1)
    if len(words) != 2 or words[0].lower() not in ("cd", "chdir", "set-location", "sl", "push-location", "pushd"):
        return None
    d = re.sub(r"^-(?:literal)?path\s+", "", words[1].strip(), flags=re.I).strip().strip("\"'")
    if d.startswith("/d "):
        d = d[3:].strip().strip("\"'")
    if not d or d == "-":
        return None
    return os.path.normpath(os.path.join(cwd, d)) if cwd and not _is_abs(d) else d


def split_commands_cwd(command: str, cwd: str | None) -> list[tuple[list[str], str | None]]:
    """Each simple command with the directory it runs in: `cd <dir> && ...` and `git -C <dir> ...` move it."""
    out = []
    cur = cwd
    for part in H.split_shell(command):
        moved = _cd_target(part, cur)
        if moved is not None:
            cur = moved
            continue
        argv = _argv(part)
        if argv:
            where = cur
            if os.path.basename(argv[0]) in ("git", "git.exe") and "-C" in argv[1:3]:
                i = argv.index("-C")
                if i + 1 < len(argv):
                    d = argv[i + 1]
                    where = os.path.normpath(os.path.join(cur, d)) if cur and not _is_abs(d) else d
                    argv = argv[:i] + argv[i + 2:]
            out.append((argv, where))
    return out


def rev_parse(ref: str, cwd: str | None) -> str | None:
    try:
        p = subprocess.run(["git", "rev-parse", "--verify", "--quiet", ref], cwd=cwd or None,
                           capture_output=True, text=True, timeout=5)
        out = p.stdout.strip()
        return out if p.returncode == 0 and re.fullmatch(r"[0-9a-f]{7,64}", out) else None
    except Exception:  # noqa: BLE001
        return None


def branch_sha(branch: str, cwd: str | None) -> str | None:
    """DS97: the head of a PR's branch: the local branch, else its origin copy (a branch pushed from a worktree)."""
    return rev_parse(branch, cwd) or rev_parse("origin/%s" % branch, cwd)


def opt_value(argv: list[str], *names: str) -> str | None:
    for i, a in enumerate(argv):
        for n in names:
            if a == n and i + 1 < len(argv):
                return argv[i + 1]
            if a.startswith(n + "="):
                return a.split("=", 1)[1]
    return None


def current_branch(cwd: str | None) -> str | None:
    try:
        p = subprocess.run(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=cwd or None,
                           capture_output=True, text=True, timeout=5)
        return p.stdout.strip() or None if p.returncode == 0 else None
    except Exception:  # noqa: BLE001
        return None


def pr_number(argv: list[str]) -> int | None:
    t = H.gh_target(argv)
    if t["number"] is not None:
        return t["number"]
    for a in argv[3:]:
        m = PR_URL_RE.search(a)
        if m:
            return int(m.group(1))
    return None


# --- recorders (each mutates the ledger dict inside one update) -----------------------------

def is_train_branch(led: dict, cfg: dict, branch: str | None) -> bool:
    if not branch:
        return False
    if L.find_train(led, branch=branch):
        return True
    return bool(re.search(cfg.get("train_branch_re") or DEFAULT_TRAIN_RE, branch))


CMDS = None  # the command table of config ci.service, read once per run (DL521)


def cmds() -> dict:
    global CMDS
    if CMDS is None:
        CMDS = AC.load()
    return CMDS


def _is_pr_group(prog, argv) -> bool:
    group = AC.words(cmds(), "pr_group")
    return bool(group) and AC.is_program(cmds(), prog) and [a.lower() for a in argv[1:len(group)]] == group[1:]


def rec_bash(led, data, cfg, failed: bool, now: str) -> None:
    global CMDS
    CMDS = AC.for_config(cfg)
    inp = data.get("tool_input") or {}
    command = inp.get("command") or ""
    text = response_text(data)
    code_m = TOOL_ERR_RE.search(text) if failed else None
    exit_code = int(code_m.group(1)) if code_m else (1 if failed else 0)
    # CO688: a call that was moved to the background (or started with run_in_background) has not finished: its
    # push or PR is not done yet and the only PostToolUse it gets is this answer. Record that, not the work.
    backgrounded = bool(inp.get("run_in_background")) or bool(BACKGROUND_RE.search(text))
    waiting = []
    for argv, cwd in split_commands_cwd(command, data.get("cwd")):
        prog = os.path.basename(argv[0])
        if backgrounded and not failed and _is_git_or_pr_write(prog, argv):
            waiting.append(_backgrounded_ref(argv, cwd))
            continue
        if prog in ("git", "git.exe") and "push" in argv[:3]:
            _rec_push(led, cfg, argv, cwd, failed, now)
        elif _is_pr_group(prog, argv) and len(argv) > 2:
            _rec_gh_pr(led, cfg, argv, text, cwd, failed, now)
        elif prog in ("msiexec", "msiexec.exe") or (prog.startswith("schtasks") and "UpdateNow" in command):
            _rec_install(led, argv, command, exit_code, now)
        elif any(os.path.basename(a) == "ci_watch.py" for a in argv[:3]):
            if not inp.get("run_in_background"):    # a backgrounded start has not finished: nothing to record
                _rec_ci_watch(led, argv, exit_code, now, text)
    if waiting:
        L.add_event(led, "bash.backgrounded", "; ".join(waiting), "hook_post_tool", now)


def _is_git_or_pr_write(prog, argv) -> bool:
    if prog in ("git", "git.exe"):
        return "push" in argv[:3]
    if not _is_pr_group(prog, argv):
        return False
    for k in ("pr_create", "pr_ready", "pr_merge"):
        w = AC.words(cmds(), k)
        if w and [a.lower() for a in argv[1:len(w)]] == [x.lower() for x in w[1:]]:
            return True
    return False


def _backgrounded_ref(argv, cwd) -> str:
    """'<branch> <verb>' for the event: which branch is waiting on which push or PR step."""
    if os.path.basename(argv[0]) in ("git", "git.exe"):
        args = [a for a in argv[argv.index("push") + 1:] if not a.startswith("-")]
        branches = [a.split(":")[-1].replace("refs/heads/", "").lstrip("+") for a in args[1:]]
        return "%s push" % (", ".join(branches) or current_branch(cwd) or "?")
    verb = "pr " + argv[2]
    branch = opt_value(argv, "--head", "-H") if argv[2] == "create" else None
    if branch and ":" in branch:
        branch = branch.split(":", 1)[1]
    return "%s %s" % (branch or current_branch(cwd) or (argv[3] if len(argv) > 3 and not argv[3].startswith("-") else "?"), verb)


def _push_branches(argv, cwd):
    """Branch names a `git push` writes. None when it deletes (--delete, -d, or a `:name` refspec): not a push.
    A source of HEAD or @ is the current branch of the command's directory (DL54 F4)."""
    rest = argv[argv.index("push") + 1:]
    if any(a == "--delete" or a == "-d" or (a.startswith("-") and not a.startswith("--") and "d" in a[1:] and
                                           not a.startswith("-o")) for a in rest):
        return None
    args = [a for a in rest if not a.startswith("-")]
    branches = []
    for a in args[1:]:  # args[0] is the remote
        src, _, dst = a.lstrip("+").partition(":")
        if _ and not src:
            return None     # `:name` deletes the remote branch
        name = (dst or src).replace("refs/heads/", "")
        if name in ("HEAD", "@") or (not dst and src in ("HEAD", "@")):
            name = current_branch(cwd) or ""
        if name:
            branches.append(name)
    if not branches:
        cur = current_branch(cwd)
        branches = [cur] if cur else []
    return branches


def _rec_push(led, cfg, argv, cwd, failed, now):
    branches = _push_branches(argv, cwd)
    if branches is None:
        return
    for b in branches:
        if not is_train_branch(led, cfg, b):
            continue
        t = L.find_train(led, branch=b)
        if t is None:
            continue
        if failed:
            L.add_event(led, "push.failed", t["id"], "hook_post_tool", now)
            continue
        if t.get("pr") and t.get("state") not in ("merged", "live", "cleaned"):
            # a fix-forward push to a release branch that already has its PR: CI starts over on the new head
            ci = t.setdefault("ci", {})
            sha = rev_parse(b, cwd)
            if sha:
                ci["head_sha"] = sha
            ci["state"] = "queued"
            ci["run_ids"] = []
            ci["started_at"] = None
            t["green_at"] = None
            t["pushed_at"] = now
            L.set_train_state(t, "ci", now)
            L.add_event(led, "train.repushed", t["id"], "hook_post_tool", now)
            continue
        L.set_train_state(t, "pushed", now)
        t["pushed_at"] = now
        L.add_event(led, "train.pushed", t["id"], "hook_post_tool", now)


def _rec_gh_pr(led, cfg, argv, text, cwd, failed, now):
    verb = argv[2]
    if verb in ("create", "ready"):
        branch = opt_value(argv, "--head", "-H") if verb == "create" else None
        if branch and ":" in branch:        # owner:branch
            branch = branch.split(":", 1)[1]
        num = None
        m = PR_URL_RE.search(text)
        if m:
            num = int(m.group(1))
        elif verb == "ready":
            num = pr_number(argv)
        t = None
        if num is not None:
            t = L.find_train(led, pr=num)
        if t is None:
            br = branch or current_branch(cwd)
            t = L.find_train(led, branch=br) if br else None
        if t is None and not failed and verb == "create" and num is not None:
            br = branch or current_branch(cwd)
            if br and re.search(cfg.get("train_branch_re") or DEFAULT_TRAIN_RE, br):
                t = L.new_train(led, br, cfg=cfg)       # a release PR opened before any train was planned
                sha = branch_sha(br, cwd)
                if sha:
                    t["ci"]["head_sha"] = sha
        if t is None or failed:
            if failed and t is not None:
                L.add_event(led, "pr.%s.failed" % verb, t["id"], "hook_post_tool", now)
            return
        if num is not None:
            t["pr"] = num
        if verb == "create" and not (t.get("ci") or {}).get("head_sha"):
            sha = branch_sha(t["branch"], cwd)
            if sha:
                t.setdefault("ci", {})["head_sha"] = sha
        if verb == "ready" or "--draft" not in argv:
            if t.get("state") in ("planned", "joining", "joined", "pushed"):
                L.set_train_state(t, "ci", now)
        L.add_event(led, "pr.%s" % verb, t["id"], "hook_post_tool", now)
    elif verb == "merge":
        num = pr_number(argv)
        t = L.find_train(led, pr=num) if num is not None else None
        if t is None:
            return
        repo = H.gh_target(argv)["repo"]
        if repo and t.get("repo") and str(t["repo"]).lower() != repo.lower():
            return          # same number in another repo: not this train's PR
        if failed:
            L.add_event(led, "merge.failed", t["id"], "hook_post_tool", now)
            return
        L.set_train_state(t, "merged", now)
        L.add_event(led, "train.merged", t["id"], "hook_post_tool", now)


def _rec_install(led, argv, command, exit_code, now):
    if "msiexec" in command.lower():
        m = re.search(r"([\w.\-]+?)(?:[-_ ]?([\d.]{3,}))?\.msi", command)
        product, version, via = (m.group(1) if m else "msi"), (m.group(2) if m else None), "msiexec"
    else:
        m = re.search(r"(\w+?)UpdateNow", command)
        product, version, via = (m.group(1).lower() if m else "unknown"), None, "schtasks UpdateNow"
    state = "failed" if exit_code else ("installing" if via != "msiexec" else "done")
    row = {"product": product, "version": version, "via": via, "state": state,
           "started": now, "ended": now if state in ("done", "failed") else None, "log": None}
    led["installs"].append(row)
    L.add_event(led, "install.%s" % state, product, "hook_post_tool", now)


def _rec_ci_watch(led, argv, exit_code, now, text=""):
    """ci_watch.py result. A pass never turns a train green here: ci_watch.py can pass on one workflow while another
    required one still runs (RELEASE-41), so only delivery_watch.py, which reads every required workflow of the
    head commit, sets green. A failure is safe to record at once. The train is found by head SHA only."""
    if exit_code == 0 and not re.search(r"\bsucceeded\b", text or ""):   # empty or partial output: it did not finish
        return
    sha = next((a for a in argv[2:] if re.fullmatch(r"[0-9a-fA-F]{7,40}", a)), None)
    if not sha:
        return
    t = next((x for x in led["trains"] if (x.get("ci") or {}).get("head_sha", "") and
              x["ci"]["head_sha"].startswith(sha[:7])), None)
    if t is None:                       # another repository's sha, or a head no train has: record nothing but the event
        L.add_event(led, "ci_watch.no_train", sha[:7], "hook_post_tool", now)
        return
    if exit_code == 0:
        L.add_event(led, "ci_watch.passed", t["id"], "hook_post_tool", now)
    elif exit_code == 1:
        t["ci"]["state"] = "failure"
        L.set_train_state(t, "red", now)
        L.add_event(led, "ci.failure", t["id"], "hook_post_tool", now)
    else:
        L.add_event(led, "ci_watch.exit%d" % exit_code, t["id"], "hook_post_tool", now)


def _resp_path(resp, *keys):
    if isinstance(resp, dict):
        for k in keys:
            if isinstance(resp.get(k), str) and resp[k]:
                return resp[k]
    return None


ASYNC_AGENT_RE = re.compile(r"async agent launched|agent (?:was )?launched (?:successfully )?in the background|"
                            r"running in the background", re.I)


def _agent_in_background(inp, resp, text) -> bool:
    """DL529: a background Agent launch returns at once. True when the input asks for it, or the result says so."""
    flag = inp.get("run_in_background")
    if isinstance(flag, str):
        flag = flag.strip().lower() in ("true", "1", "yes")
    if flag:
        return True
    if isinstance(resp, dict) and (resp.get("isAsync") is True or str(resp.get("status") or "").lower() in
                                   ("async_launched", "async-launched", "running")):
        return True
    return bool(ASYNC_AGENT_RE.search(text or ""))


def rec_agent(led, data, cfg, now, where="local", root=None) -> None:
    inp = data.get("tool_input") or {}
    if where == "cloud":
        action = str(inp.get("action") or "").lower()
        if action not in ("create", "run"):
            return
        prompt = "\n".join(s for s in find_strings(inp) if "```delivery" in s) or "\n".join(find_strings(inp))
    else:
        prompt = inp.get("prompt") or ""
    blk = parse_delivery_block(prompt)
    if not blk.get("task"):      # DS267 (local) and DL436 (cloud): no delivery block: read the task from the prompt or name
        guess = infer_task(prompt, root) if where == "local" else infer_cloud_task(inp, root)
        if guess.get("task"):
            blk["task"] = guess["task"]
            if guess.get("branch") and not blk.get("branch"):
                blk["branch"] = guess["branch"]
    text = response_text(data)
    ident = None
    resp = data.get("tool_response")
    if isinstance(resp, dict):
        for k in ("agentId", "agent_id", "trigger_id", "id", "session_id"):
            if isinstance(resp.get(k), str):
                ident = resp[k]
                break
    if ident is None:
        m = re.search(r"\b(trig_\w+|agent[_-]?id[:= ]+\w+|cse_\w+)", text)
        ident = m.group(1) if m else None
    extra_ids = []
    if where == "cloud":
        # DL605: the row answers to the routine id (trig_) even when the response also carries another id first
        # (a top-level id, a session id, or a nested trigger.id). Every other id of the launch is linked to it.
        found = list(dict.fromkeys(re.findall(r"\b(?:trig|cse)_\w+", text)))
        trig = next((i for i in found if i.startswith("trig_")), None)
        if trig:
            if ident and ident != trig:
                extra_ids.append(ident)
            ident = trig
        extra_ids += [i for i in found if i != ident and i not in extra_ids]
    if where == "cloud":
        # DL96: a run (cse_...) of a launch we already know is the same agent: link the id, add no second row
        known = [i for i in set(re.findall(r"\b(?:trig|cse)_\w+", text)) | {ident, inp.get("trigger_id")}
                 if isinstance(i, str) and i]
        for existing in led["agents"]:
            if isinstance(existing, dict) and existing.get("state") not in L._AGENT_DONE and set(known) & set(L.agent_ids(existing)):
                for i in known:
                    L.link_run_id(existing, i)
                return
    if where == "cloud" and ident is None:
        tid = inp.get("trigger_id")
        refused = bool(re.search(r"\b(?:HTTP\s*)?[45]\d\d\b|error|rate.?limit|refused|denied|too many", text, re.I))
        if str(inp.get("action") or "").lower() == "run" and isinstance(tid, str) and tid and not refused:
            ident = tid
        else:               # the call was refused: nothing started, so no running row (DL-41 would count it)
            L.add_event(led, "agent.launch_refused", str(blk.get("task") or inp.get("description") or ""),
                        "hook_post_tool", now)
            return
    background = _agent_in_background(inp, resp, text)
    bd = blk.get("breakdown") or {}
    eta = None
    if bd:
        due = None
        start = L.parse_iso(now)
        if start and blk.get("total_min") is not None:
            from datetime import timedelta
            due = L.iso(start + timedelta(minutes=blk["total_min"]))
        eta = {"total_min": blk.get("total_min"), "breakdown": bd, "basis": blk.get("basis"), "due": due}
    elif cfg.get("eta_required", True):
        L.add_event(led, "agent.no_eta", str(blk.get("task") or inp.get("description") or ""), "hook_post_tool", now)
    row = {
        "task": blk.get("task") or None, "where": blk.get("where") or where, "id": ident, "session": None,
        "launched_by": data.get("session_id") or None,
        "branch": blk.get("branch"), "base_sha": None, "head_sha": None, "owns": blk.get("owns", []),
        "model": blk.get("model") or inp.get("model"), "effort": blk.get("effort"), "started": now, "eta": eta,
        "log_path": _resp_path(resp, "outputFile", "output_file", "outputPath") if where == "local" else None,
        "last_checked": None, "last_activity": now,
        "state": "running" if background or where == "cloud" else "done",
    }
    if where == "local" and isinstance(resp, dict):
        wt = _resp_path(resp, "worktreePath", "worktree_path", "worktree")
        if wt:
            row["worktree"] = wt
    if where == "local" and not background:
        row["state"] = "done"  # a foreground Agent finished inside the call
    if not row["task"]:   # DL156: the ledger refuses a row without a task; note it instead of losing the whole write
        L.add_event(led, "agent.no_task", str(ident or inp.get("description") or ""), "hook_post_tool", now)
        return
    for i in extra_ids:
        L.link_run_id(row, i)
    led["agents"].append(row)
    L.add_event(led, "agent.%s" % row["state"], str(row["task"] or ident or ""), "hook_post_tool", now)


def rec_artifact(led, data, cfg, now) -> None:
    inp = data.get("tool_input") or {}
    action = str(inp.get("action") or "publish").lower()
    if action != "publish" or inp.get("asset"):
        return
    text = response_text(data)
    m = ARTIFACT_URL_RE.search(text)
    url = m.group(0) if m else inp.get("url")
    title = None
    fp = inp.get("file_path") or ""
    if fp:
        title = Path(fp).stem
    name = title or (url or "artifact")
    vm = re.search(r"version[\"'\s:=]+(\d+)", text, re.I)
    row = next((p for p in led["publishes"] if (url and p.get("url") == url) or p.get("artifact") == name), None)
    if row is None:
        row = {"artifact": name, "url": url, "last_at": None, "last_version": None,
               "last_state_hash": None, "copy_written_at": None}
        led["publishes"].append(row)
    row["url"] = url or row.get("url")
    row["last_at"] = now
    if vm:
        row["last_version"] = int(vm.group(1))
    L.add_event(led, "publish", name, "hook_post_tool", now)


def rec_question(led, data, cfg, now) -> None:
    inp = data.get("tool_input") or {}
    qs = inp.get("questions")
    texts = []
    if isinstance(qs, list):
        for q in qs:
            t = q.get("question") if isinstance(q, dict) else q
            if isinstance(t, str) and t.strip():
                texts.append(t.strip())
    elif isinstance(inp.get("question"), str):
        texts.append(inp["question"])
    for t in texts:
        nums = [int(q["id"][1:]) for q in led["owner_questions"] if re.fullmatch(r"Q\d+", str(q.get("id", "")))]
        led["owner_questions"].append({"id": "Q%d" % (max(nums, default=0) + 1), "text": t,
                                       "asked_at": now, "answered_at": None, "blocks": []})
    if texts:
        L.add_event(led, "owner.asked", "%d" % len(texts), "hook_post_tool", now)


ASK_QUESTIONS_RE = re.compile(r"\bask\s+(?:me|us)\b[^.\n]{0,30}\bquestions?\b|\bask\s+(?:me\s+)?question", re.I)


def rec_prompt(led, prompt, session, now) -> None:
    """The owner's latest prompt: when, and whether it asked for questions (Q-5 allows a dialog then)."""
    led["owner_prompt"] = {"at": now, "session": session or None,
                           "asked_for_questions": bool(ASK_QUESTIONS_RE.search(prompt))}


def mark_answered(led, now) -> int:
    n = 0
    for q in led["owner_questions"]:
        if not q.get("answered_at"):
            q["answered_at"] = now
            n += 1
    if n:
        L.add_event(led, "owner.answered", "%d" % n, "hook_post_tool", now)
    return n


# --- dispatch -----------------------------------------------------------------------------

def handle(data: dict, root=None) -> bool:
    """Apply one hook payload. Returns True when the ledger was written."""
    event = data.get("hook_event_name") or ""
    tool = data.get("tool_name") or ""
    root = root or L.find_root(data.get("cwd"))
    if root is None or not (Path(root) / L.DIR_NAME).is_dir():
        return False
    cfg = L.load_config(root)
    failed = event == "PostToolUseFailure"
    now = L.iso()

    if event == "UserPromptSubmit":
        prompt = data.get("prompt") if isinstance(data.get("prompt"), str) else ""

        def on_prompt(led):
            rec_prompt(led, prompt, data.get("session_id"), now)
            mark_answered(led, now)
        L.update(root, on_prompt)
        return True

    def fn(led):
        if tool in ("Bash", "PowerShell"):
            rec_bash(led, data, cfg, failed, now)
        elif failed:
            L.add_event(led, "tool.failed", tool, "hook_post_tool", now)
        elif tool in ("Agent", "Task"):
            rec_agent(led, data, cfg, now, "local", root)
        elif tool == "RemoteTrigger":
            rec_agent(led, data, cfg, now, "cloud", root)
        elif tool == "Artifact":
            rec_artifact(led, data, cfg, now)
        elif tool == "AskUserQuestion":
            rec_question(led, data, cfg, now)

    if tool not in ("Bash", "PowerShell", "Agent", "Task", "RemoteTrigger", "Artifact", "AskUserQuestion"):
        return False
    try:
        L.update(root, fn, wait=3)
    except L.LedgerError:
        # CO688: the watcher may hold the lock; a record lost here is lost for good. One more try, with the
        # ledger's own longer wait (3 + 10 s stays inside the hook's 15 s timeout in hooks.json).
        L.update(root, fn, wait=L.LOCK_WAIT_SECONDS)
    return True


def main() -> int:
    if os.environ.get("CLAUDE_DELIVERY_HOOKS", "on").strip().lower() in ("off", "0", "false", "no"):
        return 0
    try:
        text = sys.stdin.buffer.read().decode("utf-8", "replace")
        data = json.loads(text) if text.strip() else {}
        if isinstance(data, dict):
            try:
                handle(data)
            except Exception as exc:  # noqa: BLE001
                _log_failure(data, exc)
                raise
    except Exception as exc:  # noqa: BLE001 - a recorder never fails the tool call
        warn("recorder error: %s" % exc)
    return 0


def _log_failure(data: dict, exc: Exception) -> None:
    """CO688: nobody reads stderr, so a lost record is also one line in .delivery/blocks.log:
    time, kind `post-tool`, the first 120 characters of the command, the error."""
    try:
        root = L.find_root(data.get("cwd"))
        if root is None or not (Path(root) / L.DIR_NAME).is_dir():
            return
        command = " ".join(str((data.get("tool_input") or {}).get("command") or data.get("tool_name") or "").split())[:120]
        line = "\t".join([L.iso(), "post-tool", "other", "%s : %s: %s" % (command, type(exc).__name__, exc)])
        with open(os.path.join(str(root), H.BLOCK_LOG_REL), "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:  # noqa: BLE001
        pass


if __name__ == "__main__":
    sys.exit(main())
