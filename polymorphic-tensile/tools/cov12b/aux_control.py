#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m cov12b.aux_control register|recheck|request|jobs [--write]."""

import argparse
import fcntl
from math import prod
import os
import sys

from cov12b import aux_price, aux_rates, aux_wire, census, checks, control, directory, outputs, route, side
from eval12 import forecast
from graph_origami.evidence import ROOT, encode, git, parse, require, sha, unique, verified
from perfwave9.panel import compact, save


SCREEN = '71957c733316910d054c3b554c0feeab27cc2da0'
PLAN = census.OUT / 'b6e-plan.json'
PACKETS = census.OUT / 'b6e-packets.tsv'
JOBS = census.OUT / 'b6e-jobs.json'
GATE = census.OUT / 'b6e-gate.json'
EDIT = checks.EDIT / 'codex-cov12b-aux.json'
CONTROLS = ('cov12b-8194fb329c491947', 'cov12b-345001247837e47d')
OFFERS = ('cov12b-be55ef052457d9d2', 'cov12b-3c424674c2d4514e', 'cov12b-b2ef91ced6955bfa')


def seal(path, revision):
    raw = verified(path, revision)
    registry = parse(git('show', f'{revision}:polymorphic-tensile/orchestration/ledger/frozen.json'))
    require(registry[path.relative_to(ROOT.parent).as_posix()]['sha256'] == sha(raw), 'missing or changed freeze')
    return parse(raw)['evidence']


def screen():
    raw = verified(outputs.OUT, SCREEN)
    report = parse(raw)
    require(sha(raw) == seal(outputs.EDIT, SCREEN)['screen'] and not report['registration']
            and report['inputs']['model'] == forecast.P1 and report['preflight']['d27']['flags'] == {'11111': 62},
            'wrong B4 cut')
    require(seal(aux_rates.EDIT, aux_price.SERVICE)['table'] == aux_price.DIGEST and len(aux_price.rates()) == 15,
            'wrong B5a cut')
    return report


def choose(report):
    rows = unique((row['id'], row) for row in report['diagnostic']['rows'] if row['release'] in (side.HALF, side.FNUZ))
    require(len(rows) == 14 and len({row['problem'] for row in rows.values()}) == 5, 'different B4 roster')
    for name, case in zip((side.HALF, side.FNUZ), CONTROLS, strict=True):
        eligible = [row for row in rows.values() if row['layout'] == 'TN' and row['release'] == name]
        require(min(eligible, key=lambda row: prod(row['cell'][key] for key in 'MNK'))['id'] == case,
                'different TN minimum-work control')
    selected = [rows[case] for case in CONTROLS + OFFERS]
    require([report['files'][row['logic_file']]['digit'] for row in selected] == list('c64a6')
            and len({row['problem'] for row in selected}) == 5, 'different B4 partition')
    return selected[:2], selected[2:]


def register(revisions):
    report = screen()
    controls, offers = choose(report)
    blocked, entries, closure = route.closure(revisions)
    closure['before_control'] = route.confirm(aux_wire.frame_for(report, controls + offers), blocked, entries)
    frame = aux_wire.frame_for(report, controls)
    closure['joint'] = route.confirm(frame, blocked, entries)
    selector = aux_wire.d27(frame, report['preflight'])
    stream, build, _ = aux_wire.serialize(frame, report['preflight'])
    inputs = dict(screen=sha(verified(outputs.OUT, SCREEN)), pin=SCREEN, policy=report['inputs']['policy'],
                  model=forecast.P1, method=aux_price.METHOD, service=aux_price.SERVICE, rates=aux_price.DIGEST,
                  modules={name: sha((checks.TOOLS / name).read_bytes()) for name in
                           ('aux_control.py', 'aux_wire.py', 'aux-live.patch', 'aux-live.sh', 'aux_gate.py', 'side.py',
                            'side.patch', 'outputs.py', 'route.py', 'checks.py', 'charge.py', 'aux_probe.py')})
    return dict(frame, schema='cov12b/exposed/1', cohort='B6E', inputs=inputs, closure=closure,
                selector=selector, packets=sha(stream), build=build,
                role='Two public forward E controls, permanently excluded even on failure. No timing.')


def registered(revision):
    raw = verified(PLAN, revision)
    frame = parse(raw)
    require(frame['rows'] == choose(screen())[0] and all(sha((checks.TOOLS / name).read_bytes()) == digest
            for name, digest in frame['inputs']['modules'].items()), 'different control roster or binding')
    return frame, sha(raw)


def recheck(revisions):
    frame, digest = registered(revisions[checks.OWNER])
    blocked, entries, proof = route.closure(revisions, {str(PLAN.relative_to(ROOT.parent)): digest})
    proof['joint'] = route.confirm(frame, blocked, entries)
    return proof


def jobs():
    frame, digest = registered('HEAD')
    cut = screen()['preflight']
    require(aux_wire.d27(frame, cut) == frame['selector'], 'changed E selector')
    stream, build, tasks = aux_wire.serialize(frame, cut)
    require(sha(stream) == frame['packets'] and build == frame['build'], 'changed E packet')
    job = dict(schema='cover11/jobs/1', plan_sha256=digest, build=build, jobs=tasks)
    prices = aux_price.prices(frame, stream.decode('ascii'), power_cap_w=750, cus=304)
    require(set(prices) == set(CONTROLS), 'different E controls')
    for row in frame['rows']:
        case = row['id']
        forecast.check_price(row, prices[case], tasks[case], False, expected_method=aux_price.METHOD)
    record = dict(schema='cov12b/exposed/1', id=EDIT.stem, regime='gfx942 304 CU 750 W, Half E, ReLU + bias, batch=1',
                  ops=['USO1 both ends', 'same exact incumbent GA2 GSU 1->2', 'charge E at actual final writer'],
                  structural_changes=[], nodes=['GlobalSplitU', 'GRID_FILL', 'WORKSPACE', 'POSTGSU', 'EPILOGUE', 'TIME'],
                  edges=['perf:SummationSplit->GRID_FILL', 'perf:GRID_FILL->TIME', 'perf:EPILOGUE->TIME'],
                  graph_path=prices[CONTROLS[0]]['path'], predicted_delta=prices, measured_delta=None,
                  scope='Two public ABI controls; untimed correctness only, no held-out forecasts',
                  evidence=dict(plan=digest, jobs=sha(compact(job)), packets=sha(stream), inputs=frame['inputs'],
                                selector=frame['selector'], closure=frame['closure']['closed'],
                                price=sha((checks.TOOLS / 'aux_price.py').read_bytes())))
    return {PACKETS: stream, JOBS: compact(job), EDIT: encode(record)}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('step', choices=['register', 'request', 'jobs', 'recheck'])
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument('--write', action='store_true')
    mode.add_argument('--preview', action='store_true')
    args = cli.parse_args()
    if args.step == 'recheck':
        sys.stdout.buffer.write(compact(recheck(checks.tips())))
        return
    if args.step == 'request':
        frame, _ = registered(checks.tips()[checks.OWNER])
        sys.stdout.buffer.write(side.pack_input(frame))
        return
    if args.step == 'register':
        if args.write:
            require(os.path.samefile(8, control.LOCK), 'D18 lock required on fd 8')
            fcntl.flock(8, fcntl.LOCK_EX | fcntl.LOCK_NB)
            require(git('rev-parse', 'HEAD') == checks.tips()[checks.OWNER], 'not at remote tip')
        revisions = checks.tips() if args.preview or args.write else parse(PLAN.read_bytes())['closure']['tips']
        frame = register(revisions)
        bundle = {PLAN: compact(frame)}
        print(frame['closure']['closed'], frame['closure']['before_control'], frame['selector']['flags'])
    else:
        bundle = jobs()
        if args.write:
            require(bundle[PACKETS] == (directory.DATA / 'b6e.tsv').read_bytes() and
                    parse(bundle[JOBS])['build']['input_sha256'] == sha((directory.DATA / 'b6e.in').read_bytes()),
                    'pool and local serialization differ')
        for case, item in parse(bundle[EDIT])['predicted_delta'].items():
            print(case, {key: item['delta_pct'][key] for key in ('F0', 'zero', aux_price.METHOD)})
    for path, raw in bundle.items():
        if not args.preview:
            save(path, raw, args.write)
        print(path.name, sha(raw), len(raw))


if __name__ == '__main__':
    main()
