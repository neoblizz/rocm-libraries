#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m add11.admission [--write] (masked CPU, no labels)."""

import argparse
from collections import Counter
from math import ceil
import subprocess

from add11.capture import OUT
from busyrate9 import meter, reduction
from eval10 import panel
from ga3_10 import library, roster
from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha
from perfwave9 import protocol, schedule, trace
from perfwave9.panel import IDENTITY, compact
from perfwave9.panel_d import token


PLAN = 'cd3f096fb2b4f274fbc9da4152989b7f6d9e626b'
JOBS = '486c5c6202a3f75a8cd19a6ae8c8e89e4c8de352'
GATE = '5a2de7075d4cd42172ea93811f6b1175f4893515'
PEER = 'origin/pt/codex-eval11'
PROOF = OUT / 'a-admission.json'
INPUTS = {'history.json': PLAN, 'a-screen.json': PLAN, 'a-plan.json': PLAN, 'a-kernels.json': PLAN,
          'a-packets.tsv': JOBS, 'a-jobs.json': JOBS, 'a-gate.json': GATE}


def read(name):
    revision = INPUTS[name]
    path = 'polymorphic-tensile/graph/eval11/' + name
    require(git('rev-parse', f'{revision}:{path}') == git('rev-parse', f'{GATE}:{path}'), 'changed registration')
    return subprocess.check_output(['git', 'show', f'{revision}:{path}'], cwd=ROOT)


def disjoint(rows, history):
    keys = history['keys']
    hits = {}
    for field in IDENTITY:
        prior = set(keys[field])
        values = {token(row, field) for row in rows}
        hits[field] = len(values & prior)
        require(len(values) == len(rows) and len(prior) == history['counts'][field] and not hits[field],
                'duplicate or exposed ' + field)
    return hits


def inline(row, arms):
    cell = row['cell']
    batch = cell['batch']
    tiles = ceil(cell['M'] / cell['MT0']) * ceil(cell['N'] / cell['MT1']) * batch
    require(row['ga'] == 3 and batch >= 1 and row['tiles'] == tiles, 'physical batch or grid mismatch')
    for arm, count in (('S', 1), ('T', 2)):
        item = arms[arm]
        require(item['gsu'] == count and len(item['launches']) == 1, 'not an inline split')
        main, = item['launches']
        require(main['raw'][4:8] == [cell[key] for key in ('M', 'N', 'batch', 'K')]
                and main['groups'] == tiles * count, 'serialized dimensions or grid')
        if batch == 1 and count == 2:
            require(roster.fallback(row, item, {}) is None, 'unexpected inline fallback')


def material():
    for start, end in ((PLAN, JOBS), (JOBS, GATE), (GATE, PEER)):
        git('merge-base', '--is-ancestor', start, end)
    blobs = {name: read(name) for name in INPUTS}
    digests = {name: sha(raw) for name, raw in blobs.items()}
    frame = parse(blobs['a-plan.json'])
    kernels, screen = parse(blobs['a-kernels.json']), parse(blobs['a-screen.json'])
    jobs, gates = parse(blobs['a-jobs.json']), parse(blobs['a-gate.json'])
    history = parse(blobs['history.json'])
    require(frame['cohort'] == 'A' and frame['seed'] == 9421101 and frame['edit'] == 'gsu_strict'
            and frame['primary'] == dict(GA2=['PA', 'F2+GA3'], GA3=['PA', 'Fp'], draws=10000, seed=11001)
            and frame['forecasts'] == {'codex-add11': 'all'} and frame['kernels_sha256'] == digests['a-kernels.json']
            and frame['screen_sha256'] == digests['a-screen.json'] and frame['history']['registry_sha256'] ==
            digests['history.json'] and 'kernels' not in frame, 'unbound panel')
    frame['kernels'] = kernels
    rows = frame['rows']
    hits = disjoint(rows, history)
    strata = Counter((row['ga'], row['panel_stratum']) for row in rows)
    require(hits == frame['history']['hits'] == screen['hits'] and set(kernels) == {row['uid'] for row in rows}
            and strata == {(3, 'A'): 287, (3, 'A-batch'): 16, (2, 'A'): 7}, 'different history or stratum')
    packing = ('\n'.join(protocol.inputs(frame, resolve=panel.strict, strided=True)) + '\n').encode()
    images = protocol.bind(frame, blobs['a-packets.tsv'].decode('ascii'), resolve=panel.strict)
    require(jobs['registration'] == PLAN and jobs['plan_sha256'] == digests['a-plan.json'] and
            jobs['build']['packets_sha256'] == digests['a-packets.tsv'] and jobs['build']['input_sha256'] == sha(packing)
            and jobs['replicate'] == frame['replicate'] and len(frame['replicate']) == 33
            and images.keys() == gates['rows'].keys() == jobs['jobs'].keys() and len(images) == len(rows)
            and gates['run']['commit'] == JOBS and gates['run']['jobs_sha256'] == digests['a-jobs.json']
            and gates['device'] == meter.DEVICE and gates['run']['codes'] == [0, 0], 'unbound packet or gate')
    trace.metadata([gates['run'][key] for key in ('before', 'after')])
    helpers = reduction.profiles()[3]
    reasons, tally = {}, Counter()
    for row in rows:
        case = row['id']
        arms, witness, job = images[case], gates['rows'][case], jobs['jobs'][case]
        require(row['arch'] == 'gfx942' and (row['natural'], row['parts']) == (1, 2)
                and (row['panel_stratum'] == 'A-batch') == (row['cell']['batch'] > 1)
                and job['command'] == schedule.command(row, arms, ['ST'], strided=True)
                and job['release'] == row['release'] and not witness['failed'] and not witness['pairs']
                and set(witness['gates']) == {'S', 'T'} and all(len(values) == 4 and
                    all(code == 8 for code, _ in values) for values in witness['gates'].values()), 'wrong ST witness')
        require(arms['S']['launches'][0]['space'] == 0 and arms['T']['launches'][0]['space'] == row['workspace_bytes']
                and all(item['effective'] == 0 and item['mask'] == 3 for item in arms.values()), 'unprotected packet')
        if row['ga'] == 3:
            inline(row, arms)
        else:
            support = library.helper_support(row, arms['T'], helpers)
            if support['fallback']:
                reasons[case] = support['fallback']
        tally['launches'] += sum(len(item['launches']) for item in arms.values())
        tally['patterns'] += sum(map(len, witness['gates'].values()))
    require(tally == {'launches': 627, 'patterns': 2480} and reasons == jobs['post_fallback_reasons'], 'admission drift')
    evidence = dict(plan=PLAN, jobs=JOBS, gate=GATE, hashes=digests, hits=hits, census=dict(tally), fallback=reasons,
                    counts={f'GA{ga}/{name}': count for (ga, name), count in strata.items()},
                    packets=sha(compact(images)), regime='A; protected static, E6+E7 only; no measured outcomes')
    return frame, images, evidence


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    result = material()[2]
    publish(PROOF, encode(result), parser.parse_args().write)
    print(result['census'], result['counts'], result['hits'])
