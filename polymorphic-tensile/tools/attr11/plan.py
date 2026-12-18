#!/usr/bin/env python3
"""Usage: tools/attr11/cpu.sh python3 -B -m attr11.plan [--draft | --write]."""

import argparse
from collections import Counter
from functools import partial
import math
import subprocess

from attr11 import common
from attr11.common import ADD, COVER, DATA, FIRST, FROZEN, METRICS, OUT, PANELS, PROGRAM, SECOND
from busyrate9 import neighbors, reduction
from cover11 import wire
from eval10.panel import strict
from ga3_10 import clock_run
from ga3_10.clock_plan import frequency
from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha, unique
from perfwave9 import protocol, schedule, trace
from perfwave9.panel import compact


def blob(revision, name):
    return subprocess.check_output(['git', 'show', f'{revision}:polymorphic-tensile/{name}'], cwd=ROOT)


def sources():
    peers = {}
    for path in sorted((PROGRAM / 'peer').glob('*/*')):
        if path.suffix in ('.py', '.patch'):
            name = str(path.relative_to(PROGRAM / 'peer'))
            revision = ADD if name.startswith('add11/') else COVER
            require(path.read_bytes() == blob(revision, 'tools/' + name), 'unbound peer source')
            peers[name] = sha(path.read_bytes())
    require(len(peers) == 13, 'prepare.sh peers required')
    return peers


def binaries():
    built = unique((name, digest) for digest, name in
                   (line.split() for line in (PROGRAM / 'build.log').read_text().splitlines()))
    for label, control in [('traffic', 'control'), ('ramp', 'instrument'), ('ea', 'control')]:
        prior = parse(blob(ADD, f'graph/edits/codex-add11-{label}-forecast.json'))['binaries']
        keys = [control, *(name for name in prior if name.startswith('/'))]
        require(all(built[key] == prior[key] for key in keys), 'changed SDK or control')
        if label != 'ramp':
            abi = 'base' if label == 'traffic' else 'abi1'
            require(built[abi + '/probe'] == prior['probe'], 'non-identical A or scalar probe')
    return built


def inputs(panel, source=None):
    if source is None:
        require(panel in PANELS, 'exposed panels only')
        revision = FIRST if panel in ('A', 'L3') else SECOND
        peer = 'codex-add11' if panel == 'A' else 'codex-cover11'
        expected, transport = PANELS[panel], wire
    else:
        require(panel in ('L8', 'L7', 'L9', 'L11'), 'outside T19')
        revision, expected, peer, transport = source
    git('merge-base', '--is-ancestor', revision, 'origin/pt/codex-eval11')
    prefix = 'graph/eval11/' + panel.lower() + '-'
    names = ['plan', 'jobs', 'kernels', 'gate', 'release', 'commitment', 'reveal']
    raw = {name: blob(revision, prefix + name) for name in
           [*(name + '.json' for name in names), 'labels.jsonl', 'packets.tsv']}
    hashes = {name: sha(value) for name, value in raw.items()}
    frame, jobs, kernels, gate, receipt, commit, reveal = (parse(raw[name + '.json']) for name in names)
    witness = receipt['peers'][peer]
    disclosed = reveal['all_registered'][panel][peer]
    git('merge-base', '--is-ancestor', witness['revision'], witness['verified_tip'])
    git('merge-base', '--is-ancestor', witness['verified_tip'], disclosed['verified_tip'])
    git('merge-base', '--is-ancestor', witness['revision'], 'origin/pt/' + peer)
    price = blob(witness['revision'], witness['path'].removeprefix('polymorphic-tensile/'))
    folder = peer if panel == 'L11' else peer[6:]
    components = blob(witness['revision'], f'graph/{folder}/{panel.lower()}-components.jsonl')
    forecast = parse(price)
    require(receipt['panel'] == commit['panel'] == frame['cohort'] == forecast['cohort'] == panel
            and receipt['decision'] == 'released' and disclosed['verified_at'] >= witness['verified_at']
            and disclosed == dict(witness, verified_tip=disclosed['verified_tip'], verified_at=disclosed['verified_at'])
            and blob(reveal['commitment']['revision'], prefix + 'commitment.json') == raw['commitment.json']
            and commit['receipt_sha256'] == hashes['release.json'] and commit['labels_sha256'] == hashes['labels.jsonl']
            and sha(price) == witness['sha256'] == commit['forecast_sha256'][peer]
            and sha(components) == forecast['components_sha256'], 'unbound label or peer vector')
    require(hashes['kernels.json'] == frame['kernels_sha256'] == forecast['kernels_sha256']
            and hashes['plan.json'] == jobs['plan_sha256'] == receipt['plan_sha256'] == forecast['plan_sha256']
            and hashes['packets.tsv'] == jobs['build']['packets_sha256'] == forecast['packets_sha256']
            == receipt['packets_sha256'] and hashes['jobs.json'] == gate['run']['jobs_sha256']
            and not any(gate['run']['codes']), 'job or gate changed')
    trace.metadata([gate['run'][key] for key in ('before', 'after')])
    frame['kernels'] = kernels
    if panel == 'A':
        images = protocol.bind(frame, raw['packets.tsv'].decode(), resolve=strict)
        packed = ('\n'.join(protocol.inputs(frame, resolve=strict, strided=True)) + '\n').encode()
        command = partial(schedule.command, strided=True)
    else:
        images = transport.bind(frame, raw['packets.tsv'].decode())
        packed, command = transport.pack_input(frame), transport.command
    require(sha(packed) == jobs['build']['input_sha256'], 'typed transport drift')
    labels = unique((row['case'], row) for row in map(parse, raw['labels.jsonl'].splitlines()))
    bills = unique((row['case'], row['arms']) for row in map(parse, components.splitlines()))
    require(len(labels) == expected and list(labels) == [row['id'] for row in frame['rows']]
            and labels.keys() == bills.keys() == images.keys() == receipt['rows'].keys() == gate['rows'].keys()
            == jobs['jobs'].keys() == forecast['rows'].keys(), 'incomplete panel')
    evidence = dict(reveal=revision, hashes=hashes, forecast=witness['revision'], forecast_sha256=sha(price),
                    components_sha256=sha(components), commitment=reveal['commitment']['revision'])
    return frame, jobs, images, command, labels, bills, receipt, forecast, gate, evidence


def endpoint(panel, row, arm, launch, bill, padded, fp8):
    main, *post = launch['launches']
    groups = main['groups']
    parts = row['natural'] if arm == 'S' else row['parts']
    require((main['raw'][1] & 0x3fff) == launch['gsu'] == parts and groups == row['tiles'] * parts
            and len(post) == int(row['ga'] == 2 and parts > 1) and launch['mode'] == 1 and launch['mask'] == 3
            and not launch['effective'] and [item['sha'] for item in launch['launches']]
            == bill.get('packets', bill.get('packet_sha256')), 'wrong split, USO or packet')
    curve, _, profiles, _ = reduction.profiles()
    load = 512 * bill['misses'] / padded
    clocks = {'F0': frequency(curve, groups)}
    if panel == 'A':
        intensity = reduction.pressure(row, bill['misses'])
        require(intensity == bill['intensity'] and intensity in (load, None), 'A pressure')
        rates = curve if intensity is None else neighbors.rates(profiles, load)
        clocks['Fp'] = frequency(rates, groups)
        require(clocks['Fp'] == bill['clock_ghz'], 'A Fp GHz')
    else:
        require(clocks['F0'] == bill['f1']['clock'], 'typed F0 GHz')
        if panel in ('L7', 'L8', 'L9'):
            intensity = reduction.pressure(row, bill['misses'])
            require(intensity == bill['pressure'] and intensity in (load, None), 'T19 pressure')
            rates = curve if intensity is None else neighbors.rates(profiles, load)
            clocks['Fp'] = frequency(rates, groups)
            require(clocks['Fp'] == bill['f2']['clock'], 'T19 applied clock')
        if panel in ('L3', 'L4', 'L11'):
            clocks['Fp-reuse'] = frequency(neighbors.rates(profiles, load), groups)
            require(bill['reuse'] == dict(pressure=load, ghz=clocks['Fp-reuse']), 'Fp-reuse GHz')
        if panel in ('L4', 'L11'):
            clocks['Fp8'] = frequency(neighbors.rates(fp8, load), groups)
            require(bill['fp8'] == dict(pressure=load, ghz=clocks['Fp8']), 'Fp8 GHz')
    return dict(grid=groups, pressure=load, ghz=clocks)


def census(panel, built, fp8, *, source=None, program=PROGRAM):
    frame, jobs, images, command, labels, bills, receipt, forecast, gate, evidence = inputs(panel, source)
    abi = frame.get('abi', 'base')
    build = jobs['build']
    require(build['probe_inputs'] and build['hip'] == built['/opt/rocm/lib/libamdhip64.so']
            and build['probe_source'] == (program / abi / 'original.sha256').read_text().strip()
            and built[abi + '/probe.cpp'] == sha((program / abi / 'probe.cpp').read_bytes()), 'wrong probe')
    build.update(probe=built[abi + '/probe'], probe_source=built[abi + '/probe.cpp'])
    prices, tasks = {}, {}
    for row in frame['rows']:
        case, cell = row['id'], row['cell']
        arms, task, proof = images[case], jobs['jobs'][case], gate['rows'][case]
        label, estimate = labels[case], forecast['rows'][case]
        transmitted = dict(zip(forecast['methods'], estimate['delta_pct']['gsu_strict']['edit'], strict=True))
        packets = sha(compact(arms))
        require(all(receipt['rows'][case][key] == value for key, value in transmitted.items())
                and all(estimate[key] == row[key] == label[key] for key in
                        ('uid', 'body', 'symbol', 'problem', 'ga', 'natural', 'parts'))
                and label['pair'] == 'ST' and label['observed'] == label['first']['observed']
                and packets == estimate['packets_sha256'] and command(row, arms, ['ST']) == task['command']
                and list(arms) == ['S', 'T'] and not proof['failed'] and not proof['pairs']
                and proof['gates'].keys() == {'S', 'T'} and all(len(patterns) == 4 and all(code == 8
                    for code, _ in patterns) for patterns in proof['gates'].values()), 'incumbent changed')
        require(label['workspace_bytes'] == [item['launches'][0]['space'] for item in arms.values()]
                and label['launches'] == [len(item['launches']) for item in arms.values()]
                and row['tiles'] == math.prod([cell['batch'], -(-cell['M'] // cell['MT0']), -(-cell['N'] // cell['MT1'])])
                and row['parts'] == (2 if row['natural'] == 1 else 1), 'geometry mismatch')
        padded = 2 * row['tiles'] * cell['MT0'] * cell['MT1'] * (-(-cell['K'] // cell['DU']) * cell['DU'])
        ends = {arm: endpoint(panel, row, arm, item, bills[case][arm], padded, fp8) for arm, item in arms.items()}
        parts = max(row['natural'], row['parts'])
        partial = 4 * cell['M'] * cell['N'] * cell['batch'] * (parts - int(row['ga'] == 3))
        methods = {key: value for key, value in transmitted.items() if key in ('F0', 'Fp', 'Fp-reuse', 'Fp8', 'F2+GA3')}
        prices[case] = dict(case=case, ga=row['ga'], natural=row['natural'], parts=row['parts'], batch=cell['batch'],
                            dtype='/'.join([cell['dtype'], cell['dtypeB'], row['out']]), packets_sha256=packets,
                            padded=padded, partial_each_way=partial if row['natural'] == 1 else -partial,
                            arms=ends, delta_pct=methods)
        tasks[case] = dict(task, weight=1, gates=proof['gates'])
    require(sha(compact({key: value['packets_sha256'] for key, value in prices.items()})) ==
            receipt['registration']['bound_arms_sha256'], 'aggregate arm binding')
    return dict(panel=panel, build=build, abi=abi, order=common.order(prices), jobs=tasks), prices, labels, evidence


def freeze(write=False, draft=False):
    built, peers = binaries(), sources()
    fp8 = parse(blob(COVER, 'graph/cover11/fp8-array-rates.json'))['profiles']
    prediction, records, bodies, ids = {}, {}, set(), set()
    resolved = 0
    for panel, expected in PANELS.items():
        jobs, prices, labels, evidence = census(panel, built, fp8)
        bodies.update(row['body'] for row in labels.values())
        ids.update(labels)
        resolved += sum(row['resolved'] for row in labels.values())
        raw = b''.join(map(compact, prices.values()))
        jobs_raw = compact(jobs)
        path = OUT / f'{panel.lower()}-predicted.jsonl'
        groups = Counter(f"GA{row['ga']}/" + ('add' if row['natural'] == 1 else 'remove') for row in prices.values())
        prediction[panel] = dict(path=str(path.relative_to(ROOT)), sha256=sha(raw), jobs_sha256=sha(jobs_raw),
                                 evidence=evidence, bodies=expected, groups=groups, passes='C' if panel == 'L3' else 'RWC')
        print(panel, groups, 'cases', len(labels), 'bytes', len(raw), 'jobs', sha(jobs_raw)[:12], flush=True)
        records[path] = raw
        if not draft:
            (DATA / f'{panel}-jobs.json').write_bytes(jobs_raw)
    require(len(ids) == len(bodies) == 8203 and resolved == 8064, 'body collision or scorecard drift')
    if draft:
        return
    staged = common.staged()
    staged['tools/attr11/run.py'] = sha(blob('c5c4bde745e', 'tools/attr11/run.py'))
    record = dict(schema='attr11/forecast/1', status='exposed counter census only', deployment=False,
                  ops=['keep S USO=1, set T GlobalSplitU to 2 if S=1 else 1'], structural_changes=[],
                  nodes=['GlobalSplitU', 'GRID_FILL', 'REDUCTION_TRAFFIC', 'L2_MISS_BYTES', 'CLOCK', 'BUSY', 'TIME'],
                  edges=['perf:GRID_FILL->CLOCK', 'perf:L2_MISS_BYTES->CLOCK', 'perf:CLOCK->TIME',
                         'perf:REDUCTION_TRAFFIC->TIME', 'diagnostic:GRID_FILL->BUSY'],
                  path='same incumbent GSU -> grid, padded pressure, reduction -> Origami T/S; no new price',
                  regime='gfx942 304 CU 750 W warm protected static split, revealed only',
                  units='delta_pct=100*(T/S-1), partial_each_way=T-S logical B, pressure=512*misses/padded ops',
                  contract=dict(revision=git('rev-parse', 'cecefdbef58'), section='notes/codex-attr11.md:T1',
                                questions=['a: EA read pressure and residual ordering', 'b: GHz levels vs changes',
                                           'c: GA2 duty, workspace and post', 'd: resolved sign mechanisms'],
                                bodies=8203, resolved=8064, new_traffic=6203, join_l3=2000, clocks=8203,
                                cuts='T1: six paired last-of-five, no replacement; clock floor 262144 and >=4/6',
                                priority=list(PANELS), max_cases_per_lane=common.LIMIT, max_seconds=300),
                  predicted_delta=prediction, measured_delta=None, metrics=METRICS, definitions=sha(clock_run.SCHEMA.encode()),
                  binaries=built, staged=staged, peers=peers, add11=ADD, cover11=COVER)
    if write:
        OUT.mkdir(exist_ok=True)
    for path, raw in records.items():
        require(len(raw) < 5_000_000, 'oversize')
        publish(path, raw, write)
    publish(FROZEN, encode(record), write)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument('--write', action='store_true')
    actions.add_argument('--draft', action='store_true')
    args = parser.parse_args()
    freeze(args.write, args.draft)
