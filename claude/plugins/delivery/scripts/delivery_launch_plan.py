#!/usr/bin/env python3
"""Launch-plan pre-flight (DL-147): what to know before writing a brief, and a ready `delivery` block.

    delivery_launch_plan.py --task ID [--where cloud|local] [--root DIR]

Prints, in one short block: the open tasks of the same area (DL-40), the caps with what runs now (DL-38), whether
the agent should run in the cloud or on this PC (DL-39), the measured agent time (p75 of the last runs, DL-30), and a
`delivery` block with the typed fields the launch check reads: task, branch, where, model, effort, eta, ui and, for a
local launch, pc_bound. Reading the siblings here counts as asking the DL-40 question, so the launch is not refused
for it a second time. It reads the ledger and the project record and writes only the DL-40 memory. No model, no network.
"""
import argparse
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import hook_pre_tool as P  # noqa: E402
import hooklib as H  # noqa: E402


def slug_of(root, tid):
    reg = H.read_json(os.path.join(root, H.record_dir(root), 'registry.json'))
    tasks = reg.get('tasks') if isinstance(reg, dict) else None
    for t in tasks if isinstance(tasks, list) else []:
        if isinstance(t, dict) and str(t.get('id')) == tid:
            title = str(t.get('title') or t.get('name') or t.get('summary') or '')
            words = re.findall(r'[a-z0-9]+', title.lower())[:3]
            if words:
                return '-'.join(words)
    return 'work'


def plan_lines(root, tid, where=None):
    cfg = H.load_config(root)
    ledger = H.load_ledger(root)
    cloud = len(H.running_agents(ledger, 'cloud'))
    local = len(H.running_agents(ledger, 'local'))
    caps = cfg['caps']
    cap_cloud, cap_local = int(caps.get('cloud', 50)), int(caps.get('local', 3))
    cap_total = int(caps.get('total', cap_cloud + cap_local))
    out = ['Launch plan for %s' % tid]
    sib = P.dl40_siblings(root, 'Task %s' % tid, {'task': tid})
    if sib:
        _, area, others = sib
        out.append('Same area "%s", open: %s. One agent and one branch carry every open task of an area (DL-40): '
                   'add them to the brief, or launch again if they are truly parallel.' % (area, ', '.join(others[:8])))
        P.mark_bundling_told(root, 'local', tid, others)
        P.mark_bundling_told(root, 'cloud', tid, others)
    else:
        out.append('No other open task in its area (DL-40 has nothing to ask).')
    out.append('Running now: cloud %d of %d, local %d of %d, total %d of %d (DL-38).'
               % (cloud, cap_cloud, local, cap_local, cloud + local, cap_total))
    room_cloud = cloud < cap_cloud and cloud + local < cap_total
    room_local = local < cap_local and cloud + local < cap_total
    advice = where or ('cloud' if room_cloud else 'local')
    if not room_cloud and not room_local:
        out.append('No room: every cap is reached. Wait for an agent to finish; a launch now is refused.')
    elif advice == 'cloud':
        out.append('Where: cloud (DL-39). Use this PC only for a build, test, install or hardware step only it can do.')
    else:
        out.append('Where: local. Name the PC-bound step in pc_bound, or launch in the cloud (DL-39).')
    try:
        import delivery_eta as E
        est = E.estimate_ledger(ledger, 'agent', advice)
    except Exception:  # noqa: BLE001
        est = {'n': 0, 'p75': None}
    if est['n'] >= P.ETA_MIN_SAMPLES and est['p75'] is not None:
        eta_min = max(1, int(round(est['p75'])))
        out.append('Measured: %d %s agents, median %g min, p75 %g min. An eta above %g min needs an eta-reason (DL-30).'
                   % (est['n'], advice, est['median'], est['p75'], est['p75'] * P.ETA_SLACK))
    else:
        eta_min = 20
        out.append('Measured: too few %s agents to estimate (%d); the default eta is %d min.' % (advice, est['n'], eta_min))
    out += ['', 'Paste this block into the brief:', '```delivery',
            'task: %s' % tid, 'branch: %s-%s' % (tid, slug_of(root, tid)), 'where: %s' % advice,
            'model: %s' % P.LAUNCH_DEFAULT_MODEL, 'effort: %s' % P.LAUNCH_DEFAULT_EFFORT,
            'eta: work %d = %d min' % (eta_min, eta_min),
            'ui: none  # or the screens whose e2e specs the agent runs (DL-89)']
    if advice == 'local':
        out.append('pc_bound: <the build, test, install or hardware step that needs this PC>')
    out += ['owns:', '  - <paths this agent writes>', '```']
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--task', required=True)
    ap.add_argument('--where', choices=('cloud', 'local'))
    ap.add_argument('--root')
    a = ap.parse_args(argv)
    root = H.find_root({'cwd': a.root} if a.root else {})
    if not root:
        print('No .delivery/ folder: this project does not use the delivery rules.')
        return 0
    print('\n'.join(plan_lines(root, a.task, a.where)))
    return 0


if __name__ == '__main__':
    try:
        code = main()
    except Exception as exc:  # noqa: BLE001
        print('delivery_launch_plan: %s: %s' % (type(exc).__name__, exc), file=sys.stderr)
        code = 1
    sys.exit(code)
