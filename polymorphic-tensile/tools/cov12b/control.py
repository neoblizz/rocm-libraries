#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m cov12b.control register|jobs|recheck [--preview|--write]."""

import argparse
import fcntl
from math import prod
import os
from pathlib import Path

from cov12b import census, checks, fnuz, route, unreleased
from graph_origami.evidence import ROOT, encode, git, parse, require, sha, verified
from perfwave9.panel import compact, save


LOCK = Path.home() / 'pt-locks/sweep12-register.lock'
PLAN = census.OUT / 'b1ab-plan.json'
PACKETS = census.OUT / 'b1ab-packets.tsv'
JOBS = census.OUT / 'b1ab-jobs.json'
GATE = census.OUT / 'b1ab-gate.json'
EDIT = checks.EDIT / 'codex-cov12b-ab.json'


def choose(report):
    def work(row):
        return prod(row['cell'][field] for field in 'MNK'), row['id']

    rows = sorted(route.rows_for(report, fnuz.AB), key=work)
    require(len(rows) == 2 and rows[0]['problem'] == 'gfx942|1024|8192|57344|1' and
            rows[1]['problem'] == 'gfx942|4096|4096|49152|1', 'changed F control choice; never replace')
    return rows


def register(revisions):
    report = route.screen()
    rows = choose(report)
    blocked, entries, closure = route.closure(revisions)
    closure['before_control'] = route.confirm(route.frame_for(report, rows), blocked, entries)
    frame = route.frame_for(report, rows[:1])
    closure['joint'] = route.confirm(frame, blocked, entries)
    decision = route.d27(frame)
    stream, build, _ = route.serialize(frame)
    inputs = dict(screen=sha(verified(unreleased.OUT, route.CUT)), pin=route.CUT, policy=report['inputs']['policy'],
                  modules={name: sha((checks.TOOLS / name).read_bytes()) for name in
                           ('control.py', 'route.py', 'fnuz.py', 'checks.py', 'pool.sh')})
    return dict(frame, schema='cov12b/exposed/1', cohort='B1AB', inputs=inputs, closure=closure,
                selector=decision, packets=sha(stream), build=build,
                role='One lower M*N*K bf8 x fp8 -> Float AB-only F control. Never eligible for a sweep. No timing.')


def recheck(revisions):
    raw = verified(PLAN, revisions[checks.OWNER])
    blocked, entries, proof = route.closure(revisions, {str(PLAN.relative_to(ROOT.parent)): sha(raw)})
    proof['joint'] = route.confirm(parse(raw), blocked, entries)
    return proof


def jobs(remote):
    raw = verified(PLAN, 'HEAD')
    frame = parse(raw)
    require(route.d27(frame) == frame['selector'], 'changed native D27')
    stream, build, tasks = route.serialize(frame, remote)
    require(sha(stream) == frame['packets'] and frame['build'] == build, 'different registered packets')
    job = dict(schema='cover11/jobs/1', plan_sha256=sha(raw), build=build, jobs=tasks)
    prices = route.prices(frame, stream.decode('ascii'), power_cap_w=750, cus=304)
    case, = tasks
    item = prices[case]
    cycles = {arm: item['cycles'][arm]['F0'] for arm in 'ST'}
    prediction = dict(method='F0', zero=0, cycles=cycles, delta_cycles=cycles['T'] - cycles['S'],
                      delta_pct=item['predicted_delta'], case=case)
    record = dict(schema='cov12b/exposed/1', id='codex-cov12b-ab', regime='gfx942 304 CU 750 W, AB-only F, batch=1',
                  ops=['USO1 both ends', 'same exact incumbent GA2 GSU 1->2'], structural_changes=[],
                  nodes=['GlobalSplitU', 'GRID_FILL', 'WORKSPACE', 'POSTGSU', 'TIME'],
                  edges=['perf:SummationSplit->GRID_FILL', 'perf:GRID_FILL->TIME'], graph_path=item['path'],
                  predicted_delta=prediction, measured_delta=None, scope='Public ABI control; correctness only',
                  evidence=dict(plan=sha(raw), jobs=sha(compact(job)), packets=sha(stream), inputs=frame['inputs'],
                                selector=frame['selector'], closure=frame['closure']['closed'],
                                runner=sha((checks.TOOLS / 'gate.py').read_bytes())))
    return {PACKETS: stream, JOBS: compact(job), EDIT: encode(record)}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('step', choices=['register', 'jobs', 'recheck'])
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument('--write', action='store_true')
    mode.add_argument('--preview', action='store_true')
    args = cli.parse_args()
    if args.step == 'recheck':
        print(compact(recheck(checks.tips())).decode(), end='')
        return
    if args.step == 'register':
        if args.write:
            require(os.path.samefile(8, LOCK), 'D18 lock on fd 8 required')
            fcntl.flock(8, fcntl.LOCK_EX | fcntl.LOCK_NB)
            require(git('rev-parse', 'HEAD') == checks.tips()[checks.OWNER], 'not at remote tip')
        revisions = checks.tips() if args.preview or args.write else parse(PLAN.read_bytes())['closure']['tips']
        bundle = {PLAN: compact(register(revisions))}
    else:
        if args.write:
            recheck(checks.tips())
        bundle = jobs(args.write)
    for path, raw in bundle.items():
        if not args.preview:
            save(path, raw, args.write)
        print(path.name, sha(raw), len(raw))


if __name__ == '__main__':
    main()
