#!/usr/bin/env python3
"""Usage: bash tools/ga3_10/blind.sh roster [--write] (CPU admission, no prices)."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import subprocess

from busyrate9 import cohort, reduction
from ga3_10.frame import OUT
from graph_origami.evidence import ROOT, encode, parse, publish, require, sha, unique
from perfwave9 import panel_e, protocol, schedule
from perfwave9.panel import compact


TERM = '1d85937ff1912bcf0a80bd3648a16380bcdbb20c'
DECODER = '71433c1df17133552f36e294c486d9479435c26b'
PEER = '02b0700c7d60faed5555230f90cc4bafda2f63d6'
PROOF = OUT / 'admission.json'
COUNTS = {'E': (506, 52, 1012), 'F': (132, 15, 396)}


def blob(path, revision=PEER):
    return subprocess.check_output(['git', 'show', f'{revision}:polymorphic-tensile/{path}'], cwd=ROOT)


def fallback(row, item, helpers):
    if row['ga'] == 3:
        require(row['cell']['batch'] == 1 and len(item['launches']) == 1, 'invalid inline arm')
        return None
    require(row['ga'] == 2 and item['gsu'] == 2 and len(item['launches']) == 2, 'invalid GA2 split')
    helper = item['launches'][1]
    cell = row['cell']
    count = cell['M'] * cell['N'] * cell['batch']
    profile = helpers[row['out']]['2']
    wide = profile['symbol'] == helper['symbol']
    span = 1024 if wide else 256
    require(helper['width'] == 256 and helper['groups'] == (count + span - 1) // span
            and helper['raw'][24:26] == [cell['batch'], 2], 'unresolved helper geometry')
    if cell['batch'] > 1:
        return 'batch'
    if not wide:
        return 'different_helper'
    if not profile['levels'][0]['elements'] <= count <= profile['levels'][-1]['elements']:
        return 'outside_profile'
    return None


def material(group):
    from eval10 import panel

    plan, pin, expected = panel.REGISTRATIONS[group]
    path = plan.relative_to(ROOT).as_posix()
    raw = blob(path, pin)
    require(raw == blob(path) and sha(raw) == expected, 'registration changed')
    frame = parse(raw)
    data = {name: blob('graph/eval10/' + group.lower() + '-' + name)
            for name in ('packets.tsv', 'jobs.json', 'gate.json')}
    hashes = {name: sha(value) for name, value in data.items()}
    packets, jobs, gate = data['packets.tsv'], parse(data['jobs.json']), parse(data['gate.json'])
    count, repeats, launches = COUNTS[group]
    require(frame['cohort'] == group and jobs['registration'] == pin and jobs['plan_sha256'] == expected
            and jobs['build']['packets_sha256'] == hashes['packets.tsv'] and len(packets.splitlines()) == launches
            and jobs['build']['input_sha256'] == sha(panel.pack_input(frame)) and len(frame['rows']) == count
            and jobs['replicate'] == panel.replicas(frame['rows'], group) and len(jobs['replicate']) == repeats
            and (jobs['blocks'], jobs['warm'], jobs['hot']) == (8, 4, 48), 'unregistered panel')
    require(gate['schema'] == 'eval10/blind/1' and not gate['replicates'] and not any(gate['run']['codes'])
            and gate['run']['jobs_sha256'] == hashes['jobs.json']
            and gate['rows'].keys() == jobs['jobs'].keys() == {row['id'] for row in frame['rows']}, 'gate binding')
    images = protocol.bind(frame, packets.decode('ascii'), resolve=panel.strict)
    for row in frame['rows']:
        case = row['id']
        arms, check = images[case], gate['rows'][case]
        require(not check['pairs'] and not check['failed'] and set(check['gates']) == {'S', 'T'}
                and all(len(witnesses) == 4 and all(code == 8 for code, _ in witnesses)
                        for witnesses in check['gates'].values()), 'not a blind gate pass')
        require(jobs['jobs'][case]['command'] == schedule.command(row, arms, ['ST'], strided=group == 'F')
                and jobs['jobs'][case]['release'] == row['release'] and row['ga'] == (3 if group == 'E' else 2),
                'different registered job')
    return frame, images, dict(plan=pin, plan_sha256=expected, peer_sha256=hashes)


def prepare(group):
    from eval10 import panel, strata

    for module in (panel, strata, protocol, schedule):
        path = Path(module.__file__)
        require(path.read_bytes() == blob('tools/' + path.parent.name + '/' + path.name, DECODER), 'wrong decoder')
    frame, images, proof = material(group)
    rebuilt = panel_e.draw() if group == 'E' else strata.draw()
    require(frame == rebuilt and sha(compact(rebuilt)) == proof['plan_sha256'], 'exposure or registration drift')
    groups = defaultdict(list)
    fallbacks = {}
    helpers = reduction.profiles()[3]
    for row in frame['rows']:
        case = row['id']
        kernel = frame['kernels'][row['uid']]
        size = kernel['recipe']['size']
        expected = [16, 16, 8 if row['cell']['dtype'] == 'f32' else 16, 1]
        require(row['arch'] == 'gfx942' and size['matrixInstruction'] == expected and kernel['threads'] in (128, 256)
                and size['globalAccumulation'] == row['ga'] and size['CUOccupancy'] > 0, 'unresolved matrix work')
        digest = frame['releases'][row['release']]['tables'][kernel['table']]['source']
        groups[kernel['filename'], digest].append((case, kernel['logic_index'], row['uid'], row['ga']))
        split, = [item for item in images[case].values() if item['gsu'] > 1]
        reason = fallback(row, split, helpers)
        if reason:
            fallbacks[case] = reason
    with ProcessPoolExecutor(2) as workers:
        modes = unique(pair for values in workers.map(cohort.verify_logic, groups.items()) for pair in values)
    require(len(modes) == (506 if group == 'E' else 0) and len(fallbacks) == (0 if group == 'E' else 50),
            'different reducer support')
    return dict(proof, history=frame['history'], logic_files=len(groups), mbsk=modes, native_fallback=fallbacks,
                cells=Counter(panel.category(row) for row in frame['rows']),
                raw_packets=sha(compact(images)), closures='Replayed draw, body/UID/symbol/problem exclusion, strict ST')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    proof = dict(schema='ga3-10/admission/1', peer=PEER, decoder=DECODER, term=TERM,
                 panels={group: prepare(group) for group in COUNTS})
    publish(PROOF, encode(proof), args.write)
    for group, record in proof['panels'].items():
        print(group, record['cells'], 'native post fallback', Counter(record['native_fallback'].values()))
