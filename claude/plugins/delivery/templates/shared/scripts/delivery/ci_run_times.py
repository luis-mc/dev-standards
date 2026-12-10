#!/usr/bin/env python3
"""Write how long this CI run took: the `ci-run-times` artifact (DELIVERYSPEC DL-82; DS26).

The last job of the CI workflow runs this script. It reads the run's jobs from the GitHub API, writes
`ci-run-times.json` (wall time, scope, each job's queue and run time, longest first) and a job summary, and the
workflow uploads the file under the stable artifact name `ci-run-times` (artifact_prune.py keeps the newest, a
progress page reads it). The target (`--target-minutes`, default 15) is report-only: the script never fails the
run; a missing token or an API error writes a note and exits 0.

    ci_run_times.py [--target-minutes N] [--out FILE]

Environment (set by GitHub Actions): GITHUB_TOKEN, GITHUB_REPOSITORY, GITHUB_RUN_ID, GITHUB_RUN_ATTEMPT,
GITHUB_STEP_SUMMARY; CI_SCOPE (optional, the ci_scope.py result to show). Python 3.8+, standard library only.

DL513 adds three figures to the JSON and the summary:
  * gate time per job: the latest end of the jobs it `needs` minus the run start (the `needs` come from the workflow
    file, `--workflow`, default `.github/workflows/ci.yml`; a missing file gives no gate times);
  * the cache fallback count: how many warning annotations carry FALLBACK_MARKER. A cache or install step that falls
    back (`|| ...`) must print `::warning::delivery-cache: fallback <what>`; the report counts those lines;
  * the max/mean time ratio of every sharded job (job names ending in `K/N`, e.g. `e2e (2/4)`), the figure
    `shard_balance.py check` fails on (DL514).
DL532: `ci_report.sharded_jobs` (globs) names jobs that are sharded without K/N; jobs that look sharded but match
nothing are listed under `shardUnparsed`; a run with a failed or cancelled shard, a rerun, or a dispatch narrowed to
failed tests (env CI_RERUN_FAILED_ONLY) gets `shardSkipped` with the reason.
DL517: a run with sharded jobs should upload an artifact whose name holds TIMING_ARTIFACT_MARKER; when none did, the
report prints a `::warning::` line.
"""
from __future__ import annotations

import argparse
import json
import os
import fnmatch
import re
import sys
import urllib.request
from datetime import datetime, timezone

ARTIFACT_NAME = "ci-run-times"
FALLBACK_MARKER = "delivery-cache: fallback"  # printed by a fallback path as `::warning::delivery-cache: fallback ...`
TIMING_ARTIFACT_MARKER = "timings"  # a sharded run should upload an artifact with this in its name
SHARD_NAME = re.compile(r"^(?P<group>.*?)[\s(\[]*(?P<k>\d+)\s*/\s*(?P<n>\d+)[\s)\]]*$")


def parse(ts: str | None) -> float | None:
    if not ts:
        return None
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def seconds(start: str | None, end: str | None) -> int | None:
    a, b = parse(start), parse(end)
    return None if a is None or b is None else max(0, round(b - a))


def parse_needs(text: str) -> dict[str, list[str]]:
    """Job id (and its `name:`) -> the jobs it needs, from a workflow file. A small text reader: it takes jobs at two
    spaces of indent under `jobs:`, and `needs:` as a word, an inline list or a block list."""
    out: dict[str, list[str]] = {}
    in_jobs, job, name, needs, block = False, None, None, [], False

    def close() -> None:
        if job is not None:
            for key in {job, name or job}:
                out[key] = needs

    for line in text.replace("\r\n", "\n").split("\n"):
        if re.match(r"^jobs:\s*$", line):
            in_jobs = True
            continue
        if not in_jobs:
            continue
        if line and not line.startswith(" ") and not line.startswith("#"):
            break
        m = re.match(r"^  ([\w-]+):\s*$", line)
        if m:
            close()
            job, name, needs, block = m.group(1), None, [], False
            continue
        m = re.match(r"^    name:\s*(.+?)\s*$", line)
        if m:
            name = m.group(1).strip("'\"")
            continue
        m = re.match(r"^    needs:\s*(.*?)\s*$", line)
        if m:
            val = m.group(1)
            block = not val
            needs = [v.strip().strip("'\"") for v in val.strip("[]").split(",") if v.strip()]
            continue
        if block:
            m = re.match(r"^      -\s*(\S+)\s*$", line)
            if m:
                needs.append(m.group(1))
                continue
            if line.strip():
                block = False
    close()
    return out


def _matches(job_name: str, key: str) -> bool:
    return job_name == key or job_name.startswith(key + " (") or job_name.startswith(key + " / ")


def gate_seconds(jobs: list[dict], needs: dict[str, list[str]], run_start: float | None) -> list[dict]:
    """For every job that has `needs`: latest end among the jobs it needs, minus the run start."""
    out = []
    if run_start is None:
        return out
    for j in jobs:
        name = j.get("name", "")
        keys = next((needs[k] for k in needs if _matches(name, k)), [])
        ends = [e for e in (parse(d.get("completed_at")) for d in jobs if any(_matches(d.get("name", ""), k) for k in keys))
                if e is not None]
        if keys and ends:
            out.append({"name": name, "needs": keys, "gateSeconds": max(0, round(max(ends) - run_start))})
    out.sort(key=lambda g: (-g["gateSeconds"], g["name"]))
    return out


LOOSE_SHARD = re.compile(r"^(?P<group>.*\S)\s+\(?(?P<k>\d+)\)?$")  # `e2e shard 1`, `Go tests (race) 1`: no K/N


def configured_group(name: str, patterns: list[str]) -> str | None:
    """The first configured pattern (a case-insensitive glob) that matches the job name, else None."""
    for pat in patterns:
        if fnmatch.fnmatchcase(name.lower(), pat.lower()):
            return pat
    return None


def loose_groups(times: list[dict], patterns: list[str] | None = None) -> dict[str, list[str]]:
    """DL532: jobs that look sharded (`<group> N`, two or more with the same group) but have no K/N and match no
    configured pattern. The check cannot grade them, so the report names them."""
    groups: dict[str, list[str]] = {}
    for t in times:
        n = t["name"]
        if SHARD_NAME.match(n) or configured_group(n, patterns or []):
            continue
        m = LOOSE_SHARD.match(n)
        if m:
            groups.setdefault(m.group("group").strip(), []).append(n)
    return {g: v for g, v in groups.items() if len(v) > 1}


def skip_reason(run: dict, times: list[dict], names: set[str], narrowed: bool = False) -> str | None:
    """DL532: why this run's shard ratio is not graded. A failed or cancelled shard ends early, so the ratio is
    noise; a rerun of failed jobs, or a dispatch narrowed to failed tests, runs fewer tests per shard."""
    if int(run.get("run_attempt") or 1) > 1:
        return "rerun (attempt %s) runs only some shards" % run.get("run_attempt")
    if narrowed:
        return "dispatch rerun narrowed to failed tests"
    bad = sorted(t["name"] for t in times if t["name"] in names and t.get("conclusion") in ("failure", "cancelled", "timed_out"))
    if bad:
        return "shard failed or cancelled (%s)" % ", ".join(bad[:3])
    return None


def shard_ratios(times: list[dict], patterns: list[str] | None = None) -> dict[str, dict]:
    """Group the jobs named `<group> K/N`, plus any job a configured pattern (`ci_report.sharded_jobs`) matches;
    ratio = slowest shard over the mean."""
    groups: dict[str, list[int]] = {}
    for t in times:
        cg = configured_group(t["name"], patterns or [])
        m = SHARD_NAME.match(t["name"])
        if cg:
            groups.setdefault(cg, []).append(t["seconds"])
        elif m:
            groups.setdefault(m.group("group").strip() or "shards", []).append(t["seconds"])
    out = {}
    for g, secs in groups.items():
        mean = sum(secs) / len(secs)
        out[g] = {"shards": len(secs), "maxSeconds": max(secs), "meanSeconds": round(mean, 1),
                  "ratio": round(max(secs) / mean, 2) if mean > 0 else 1.0}
    return out


def summarize(run: dict, jobs: list[dict], now: datetime, scope: str = "", target_seconds: int = 900,
              needs: dict[str, list[str]] | None = None, fallback_count: int | None = None,
              artifact_names: list[str] | None = None, sharded_jobs: list[str] | None = None,
              narrowed: bool = False) -> dict:
    """Wall time runs from the run's start to `now` (this job is the last). Jobs that never ran (skipped, this
    one) are left out. Longest first."""
    times = []
    for j in jobs:
        ran = seconds(j.get("started_at"), j.get("completed_at"))
        if ran is None or j.get("conclusion") == "skipped":
            continue
        times.append({"name": j.get("name", ""), "conclusion": j.get("conclusion") or j.get("status", ""),
                      "queuedSeconds": seconds(j.get("created_at"), j.get("started_at")) or 0, "seconds": ran})
    times.sort(key=lambda t: (-t["seconds"], t["name"]))
    wall = seconds(run.get("run_started_at") or run.get("created_at"), now.isoformat()) or 0
    patterns = list(sharded_jobs or [])
    shards = shard_ratios(times, patterns)
    shard_names = {t["name"] for t in times if configured_group(t["name"], patterns) or SHARD_NAME.match(t["name"])}
    unparsed = loose_groups(times, patterns)
    names = artifact_names or []
    found = any(TIMING_ARTIFACT_MARKER in n for n in names)
    return {"event": run.get("event", ""), "headSha": run.get("head_sha", ""), "scope": scope, "wallSeconds": wall,
            "targetSeconds": target_seconds, "overTarget": wall > target_seconds, "jobs": times,
            "gate": gate_seconds(jobs, needs or {}, parse(run.get("run_started_at") or run.get("created_at"))),
            "fallbackMarker": FALLBACK_MARKER, "cacheFallbackCount": fallback_count, "shards": shards,
            "shardSkipped": skip_reason(run, times, shard_names, narrowed) if shards else None,
            "shardUnparsed": unparsed, "shardedJobsConfigured": bool(patterns),
            "timingArtifact": {"expected": bool(shards), "found": found,
                               "missing": bool(shards) and artifact_names is not None and not found}}


def minutes(s: int) -> str:
    return f"{s // 60}:{s % 60:02d}"


def to_markdown(t: dict) -> str:
    verdict = "over" if t["overTarget"] else "within"
    rows = [f"| {j['name']} | {j['conclusion']} | {minutes(j['queuedSeconds'])} | {minutes(j['seconds'])} |"
            for j in t["jobs"]]
    extra = []
    if t.get("gate"):
        extra += ["", "| Job | Gate time (latest `needs` end) |", "| --- | ---: |",
                  *[f"| {g['name']} | {minutes(g['gateSeconds'])} |" for g in t["gate"]]]
    count = t.get("cacheFallbackCount")
    extra += ["", f"Cache fallbacks (`{t.get('fallbackMarker', FALLBACK_MARKER)}`): "
              + ("unknown" if count is None else str(count))]
    for g, v in sorted(t.get("shards", {}).items()):
        extra.append(f"Shards {g}: max/mean {v['ratio']:.2f} ({minutes(v['maxSeconds'])} max, "
                     f"{minutes(round(v['meanSeconds']))} mean, {v['shards']} shards)")
    if t.get("shardSkipped"):
        extra.append(f"Shard ratio skipped: {t['shardSkipped']}")
    for g, names in sorted((t.get("shardUnparsed") or {}).items()):
        extra.append(f"::warning::jobs '{g}' ({len(names)}) look sharded but have no K/N in the name and match no "
                     "`ci_report.sharded_jobs` pattern, so their ratio is not checked")
    if t.get("shardedJobsConfigured") and not t.get("shards"):
        extra.append("::warning::`ci_report.sharded_jobs` is set but no job matched it, so no shard ratio is checked")
    if t.get("timingArtifact", {}).get("missing"):
        extra.append(f"::warning::no timing artifact (a name with '{TIMING_ARTIFACT_MARKER}') was uploaded by this "
                     "run, so shard weights cannot be refreshed")
    return "\n".join([
        f"## CI run time: {minutes(t['wallSeconds'])} ({verdict} the {minutes(t['targetSeconds'])} target, report only)",
        "", f"Scope: {t['scope'] or 'unknown'} · event: {t['event']} · head {t['headSha'][:8]}", "",
        "| Job | Result | Queued | Ran |", "| --- | --- | ---: | ---: |", *rows, *extra])


def get(url: str, token: str) -> dict:
    req = urllib.request.Request(url, headers={"authorization": f"Bearer {token}",
                                               "accept": "application/vnd.github+json",
                                               "x-github-api-version": "2022-11-28"})
    with urllib.request.urlopen(req, timeout=30) as res:
        return json.loads(res.read().decode("utf-8"))


def count_fallbacks(api_base: str, jobs: list[dict], token: str, repo: str) -> int | None:
    """Warning annotations of every job that carry FALLBACK_MARKER; None when the annotations cannot be read."""
    total = 0
    try:
        for j in jobs:
            if j.get("id") is None:
                continue
            notes = get(f"https://api.github.com/repos/{repo}/check-runs/{j['id']}/annotations?per_page=100", token)
            total += sum(FALLBACK_MARKER in (n.get("message") or "") for n in notes)  # type: ignore[union-attr]
    except Exception:
        return None
    return total


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--target-minutes", type=int, default=15)
    p.add_argument("--out", default="ci-run-times.json")
    p.add_argument("--config", default=".delivery/config.json", help="read for ci_report.sharded_jobs")
    p.add_argument("--workflow", default=".github/workflows/ci.yml", help="workflow file read for `needs` (gate time)")
    a = p.parse_args(argv)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")

    def note(text: str) -> None:
        print(text)
        if summary:
            with open(summary, "a", encoding="utf-8") as fh:
                fh.write(text + "\n")

    try:
        token, repo, run_id = (os.environ.get(k) for k in ("GITHUB_TOKEN", "GITHUB_REPOSITORY", "GITHUB_RUN_ID"))
        if not token or not repo or not run_id:
            raise ValueError("no token, repository or run id")
        api = f"https://api.github.com/repos/{repo}/actions/runs/{run_id}/attempts/{os.environ.get('GITHUB_RUN_ATTEMPT', '1')}"
        run = get(api, token)
        jobs = get(f"{api}/jobs?per_page=100", token).get("jobs", [])
        try:
            with open(a.workflow, encoding="utf-8") as fh:
                needs = parse_needs(fh.read())
        except OSError:
            needs = {}
        try:
            arts = get(f"https://api.github.com/repos/{repo}/actions/runs/{run_id}/artifacts?per_page=100", token)
            artifact_names = [x.get("name", "") for x in arts.get("artifacts", [])]
        except Exception:
            artifact_names = None
        try:
            with open(a.config, encoding="utf-8") as fh:
                sj = (json.load(fh).get("ci_report") or {}).get("sharded_jobs") or []
        except (OSError, ValueError, AttributeError):
            sj = []
        narrowed = os.environ.get("CI_RERUN_FAILED_ONLY", "").lower() in ("1", "true", "yes")
        times = summarize(run, jobs, datetime.now(timezone.utc), os.environ.get("CI_SCOPE", ""), a.target_minutes * 60,
                          needs, count_fallbacks(api, jobs, token, repo), artifact_names, sj, narrowed)
        with open(a.out, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(times, indent=2) + "\n")
        note(to_markdown(times))
    except Exception as e:  # report only: a failure to measure never fails the run
        note(f"CI run time not written: {e}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
