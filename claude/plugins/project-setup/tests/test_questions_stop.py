#!/usr/bin/env python3
"""SO6: the questions Stop hook (Q-1, Q-5; Q-2 lives in the delivery hook since DL171) against recorded inputs, plus the claude-setup wiring.
No network. Run: python3 claude/plugins/project-setup/tests/test_questions_stop.py"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]  # claude/plugins/project-setup/tests
SKILL = ROOT / "claude/plugins/project-setup/skills/claude-setup"
HOOK = SKILL / "assets/.claude/hooks/questions_stop.py"


def skill_text(folder):
    """SKILL.md plus its references/*.md, which SKILL.md reads on demand (D351)."""
    folder = Path(folder)
    parts = [folder / "SKILL.md"] + sorted((folder / "references").glob("*.md"))
    return "\n".join(p.read_text(encoding="utf-8") for p in parts if p.is_file())


def run(data, env=None, home=None):
    e = dict(os.environ)
    e.pop("CLAUDE_QUESTIONS_STOP", None)
    e.pop("CLAUDE_PROJECT_DIR", None)
    e["HOME"] = e["USERPROFILE"] = home or tempfile.mkdtemp()
    e.update(env or {})
    p = subprocess.run([sys.executable, str(HOOK)], input=json.dumps(data), capture_output=True,
                       text=True, env=e)
    return p.returncode, p.stderr


def transcript(tmp, ask=False):
    rows = [{"type": "user", "message": {"role": "user", "content": "do it"}}]
    content = [{"type": "text", "text": "working"}]
    if ask:
        content.append({"type": "tool_use", "name": "AskUserQuestion", "input": {}})
    rows.append({"type": "assistant", "message": {"role": "assistant", "content": content}})
    rows.append({"type": "user", "message": {"role": "user", "content": [
        {"type": "tool_result", "content": "ok"}]}})
    p = Path(tmp) / "t.jsonl"
    p.write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
    return str(p)


def main():
    errors = []
    tmp = tempfile.mkdtemp()

    def expect(name, code, data, **kw):
        rc, err = run(data, **kw)
        if rc != code:
            errors.append(f"{name}: exit {rc}, wanted {code} ({err.strip()})")
        elif code == 2 and "AskUserQuestion" not in err:
            errors.append(f"{name}: reason does not name AskUserQuestion")

    expect("plain question at end (Q-2 moved to delivery, DL171)", 0, {"last_assistant_message": "Done with part one.\n\nShould I rename the module?"})
    expect("question in bold (Q-2 moved to delivery, DL171)", 0, {"last_assistant_message": "Notes.\n\n**Do you want me to continue?**"})
    expect("options listed (Q-2 moved to delivery, DL171)", 0, {"last_assistant_message": "Two ways.\n\nWhich one do you prefer:\n- A: keep it\n- B: drop it"})
    expect("option lines (Q-2 moved to delivery, DL171)", 0, {"last_assistant_message": "Pick one.\n\nOption A: keep it\nOption B: drop it"})
    expect("list after a lead-in paragraph (Q-2 moved to delivery, DL171)", 0, {"last_assistant_message": "Choose how to go on.\n\n1. keep it\n2. drop it"})
    expect("parked", 2, {"last_assistant_message": "Finished. I will ask the open questions later."})
    expect("waiting on decision", 2, {"last_assistant_message": "Waiting on your decision for the schema."})
    expect("AskUserQuestion used", 0, {"last_assistant_message": "Should I rename the module?",
                                       "transcript_path": transcript(tmp, ask=True)})
    expect("no ask in transcript, no plain-text check", 0, {"last_assistant_message": "Should I rename the module?",
                                                    "transcript_path": transcript(tmp)})
    expect("stop_hook_active", 0, {"last_assistant_message": "Should I rename it?", "stop_hook_active": True})
    expect("code block question", 0, {"last_assistant_message": "Added the check.\n\n```\nprint('what now, you?')  # really?\n```\n\nDone."})
    expect("question only in code block at end", 0, {"last_assistant_message": "Result:\n\n```\nDo you agree?\n```"})
    expect("quoted question", 0, {"last_assistant_message": "The log said:\n\n> Do you want to continue?"})
    expect("inline code", 0, {"last_assistant_message": "The flag `--yes` answers \"do you want to go on?\". Done."})
    expect("plain statement", 0, {"last_assistant_message": "All done. Tests pass."})
    expect("rhetorical not addressed", 0, {"last_assistant_message": "The cache was stale. Why did it fail?"})
    expect("turn without any question", 0, {"last_assistant_message": "Everything is done.\n\nNo question for you."})
    expect("empty input", 0, {})
    p = subprocess.run([sys.executable, str(HOOK)], input="not json", capture_output=True, text=True)
    if p.returncode != 0:
        errors.append("bad JSON must fail open")

    # D371: a project with a .delivery/ folder gets no output from this hook; the delivery hook checks there.
    proj = Path(tempfile.mkdtemp())
    (proj / ".delivery").mkdir()
    ledger = proj / ".delivery" / "ledger.json"
    plain = Path(tempfile.mkdtemp())
    parked = "Parked: I will ask later."

    def silent(name, data, env=None):
        e = dict(os.environ)
        e.pop("CLAUDE_QUESTIONS_STOP", None)
        e.pop("CLAUDE_PROJECT_DIR", None)
        e["HOME"] = e["USERPROFILE"] = tempfile.mkdtemp()
        e.update(env or {})
        p = subprocess.run([sys.executable, str(HOOK)], input=json.dumps(data), capture_output=True,
                           text=True, env=e)
        if p.returncode != 0 or p.stdout or p.stderr:
            errors.append(f"{name}: wanted exit 0 and no output, got {p.returncode} {p.stdout!r} {p.stderr!r}")

    from datetime import datetime, timedelta, timezone
    due = (datetime.now(timezone.utc) + timedelta(minutes=30)).isoformat()
    silent("delivery project, parked, no ledger", {"last_assistant_message": parked, "cwd": str(proj)})
    ledger.write_text(json.dumps({"agents": [{"state": "done"}]}))
    silent("delivery project, parked, agents done", {"last_assistant_message": parked, "cwd": str(proj)})
    (proj / "sub").mkdir()
    silent("delivery project, cwd in a subfolder", {"last_assistant_message": parked, "cwd": str(proj / "sub")})
    silent("delivery project by CLAUDE_PROJECT_DIR", {"last_assistant_message": parked, "cwd": str(plain)},
           env={"CLAUDE_PROJECT_DIR": str(proj)})
    ledger.write_text(json.dumps({"agents": [{"task": "T1", "state": "pushed", "eta": {"due": due}}]}))
    silent("delivery project, soon-due agent: no note", {"last_assistant_message": parked, "cwd": str(proj)})
    # A project without .delivery/ behaves as before.
    expect("no .delivery/, parked", 2, {"last_assistant_message": parked, "cwd": str(plain)})
    expect("no .delivery/, plain question", 0, {"last_assistant_message": "Should I go on?", "cwd": str(plain)})
    expect("no .delivery/, statement", 0, {"last_assistant_message": "All done.", "cwd": str(plain)})

    # Q-5 and DL124: decide() still lets a park through while agents run (checked in-process,
    # because the hook itself now skips a project with .delivery/).
    import importlib.util
    spec = importlib.util.spec_from_file_location("questions_stop_mod", HOOK)
    qs = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(qs)
    home = tempfile.mkdtemp()
    msg = {"last_assistant_message": parked, "cwd": str(proj)}

    def blocks(data):
        return qs.decide(data, home) is not None

    cases = [
        ("parked, agents running", {"agents": [{"state": "running"}]}, msg, False),
        ("parked, agents done", {"agents": [{"state": "done"}]}, msg, True),
        ("plain question, agents running", {"agents": [{"state": "running"}]},
         {"last_assistant_message": "Should I go on?", "cwd": str(proj)}, False),
        ("parked, agent with eta", {"agents": [{"task": "T1", "state": "pushed", "eta": {"due": due}}]}, msg, False),
        ("parked, eta agent done", {"agents": [{"task": "T1", "state": "done", "eta": {"due": due}}]}, msg, True),
        ("parked, eta agent with done_at",
         {"agents": [{"task": "T1", "state": "pushed", "eta": {"due": due}, "done_at": "x"}]}, msg, True),
    ]
    for name, data, inp, want in cases:
        ledger.write_text(json.dumps(data))
        qs.NOTE.clear()
        if blocks(inp) != want:
            errors.append(f"decide {name}: wanted block={want}")
    ledger.write_text(json.dumps({"agents": [{"task": "T1", "state": "pushed", "eta": {"due": due}}]}))
    qs.NOTE.clear()
    qs.decide(msg, home)
    if not qs.NOTE or "wait for the report of agent T1" not in qs.NOTE[0]:
        errors.append("soon-due agent: no 'questions wait' note")
    ledger.write_text("{bad json")
    if not blocks(msg):
        errors.append("decide parked, bad ledger: wanted a block")
    ledger.unlink()
    if not blocks(msg):
        errors.append("decide parked, no ledger: wanted a block")

    # switches
    q = {"last_assistant_message": "I will ask the open questions later."}
    expect("env off", 0, q, env={"CLAUDE_QUESTIONS_STOP": "off"})
    expect("switch not set", 2, q)
    home = tempfile.mkdtemp()
    (Path(home) / ".claude").mkdir()
    (Path(home) / ".claude/settings.json").write_text(json.dumps({"questionsStop": "off"}))
    expect("settings key off", 0, q, home=home)
    (Path(home) / ".claude/settings.json").write_text(json.dumps({"env": {"CLAUDE_QUESTIONS_STOP": "off"}}))
    expect("settings env off", 0, q, home=home)

    # wiring
    settings = json.loads((SKILL / "assets/.claude/settings.json").read_text())
    stop = json.dumps(settings.get("hooks", {}).get("Stop", []))
    if "questions_stop.py" not in stop:
        errors.append("settings template has no Stop hook for questions_stop.py")
    skill = skill_text(SKILL)
    for need in ("questions_stop.py", "CLAUDE_QUESTIONS_STOP", "hooks.Stop"):
        if need not in skill:
            errors.append(f"SKILL.md lacks {need}")
    # S2 (DS305): the delivery plugin's rule is the source. claude-setup writes
    # its copy only to a user-level target and removes an identical project copy.
    for need in ("### `rules/clarifying-questions.md` — user level only",
                 "For a project target, write no copy"):
        if need not in skill:
            errors.append(f"SKILL.md lacks {need!r}")
    # D368: the delivery plugin's file is the one copy; claude-setup copies it at install time.
    if (SKILL / "assets/.claude/rules/clarifying-questions.md").exists():
        errors.append("claude-setup still ships its own clarifying-questions.md")
    for need in ("<luismc-delivery>/rules/clarifying-questions.md", "skip the file"):
        if need not in skill:
            errors.append(f"SKILL.md lacks {need!r}")
    for rule in (ROOT / "claude/plugins/delivery/rules/clarifying-questions.md",):
        # SO7: a rule tag names a rule ID, never the hook path; DELIVERYSPEC Q-1/Q-2 name the hook.
        text = rule.read_text()
        for tag in ("<!-- check: Q-1 -->", "<!-- check: Q-2 -->"):
            if tag not in text:
                errors.append(f"{rule.name} lacks the tag {tag}")

    for e in errors:
        print("FAIL:", e)
    print(f"questions_stop: {len(errors)} problems")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
