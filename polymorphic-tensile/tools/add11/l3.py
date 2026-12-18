#!/usr/bin/env python3
"""Usage: bash tools/add11/cpu.sh l3 --gate COMMIT --a-freeze COMMIT [--write] (masked CPU)."""

import argparse
from collections import Counter
from datetime import datetime, timedelta
import subprocess

from add11 import adapter, admission, forecast, fp8, price
from add11.capture import OUT
from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha, verified
from perfwave9 import trace
from perfwave9.panel import IDENTITY, compact
from perfwave9.panel_d import token
from perfwave9.worker import PTQ, output


PRICES = OUT / 'l3-prices.json'
COMPONENTS = OUT / 'l3-components.jsonl'
RECORD = ROOT / 'graph/edits/codex-add11-pa-l3.json'


def blob(pin, name):
    require(name in ('plan.json', 'kernels.json', 'screen.json', 'gate.json', 'packets.tsv', 'jobs.json'),
            'untimed registration artifacts only')
    return subprocess.check_output(['git', 'show', f'{pin}:polymorphic-tensile/graph/eval11/l3-{name}'], cwd=ROOT)


def clean(frame, screen):
    history = parse(admission.read('history.json'))
    existing = parse(admission.read('a-plan.json'))
    require(frame['cohort'] == 'L3' and frame['forecasts'] == {'codex-cover11': 'all', 'codex-add11': 'additions'}
            and frame['history']['a_plan_sha256'] == sha(admission.read('a-plan.json'))
            and frame['history']['registry_sha256'] == sha(admission.read('history.json'))
            and screen['hits'] == frame['history']['hits'] == admission.disjoint(frame['rows'], history),
            'different secondary or exposed panel')
    for field in IDENTITY:
        prior = {token(row, field) for row in existing['rows']}
        require(prior.isdisjoint(token(row, field) for row in frame['rows']), 'overlap with A: ' + field)


def material(gate_pin, wire):
    git('merge-base', '--is-ancestor', gate_pin, admission.PEER)
    files = {name: blob(gate_pin, name) for name in
             ('plan.json', 'kernels.json', 'screen.json', 'gate.json', 'packets.tsv', 'jobs.json')}
    hashes = {key: sha(raw) for key, raw in files.items()}
    frame, screen, gate, jobs = (parse(files[key + '.json']) for key in ('plan', 'screen', 'gate', 'jobs'))
    registration = jobs['registration']
    git('merge-base', '--is-ancestor', registration, gate_pin)
    require(all(blob(registration, name) == files[name] for name in ('plan.json', 'kernels.json', 'screen.json'))
            and frame['kernels_sha256'] == hashes['kernels.json'] and frame['screen_sha256'] == hashes['screen.json']
            and jobs['plan_sha256'] == hashes['plan.json'] and jobs['build']['packets_sha256'] == hashes['packets.tsv']
            and gate['run']['jobs_sha256'] == hashes['jobs.json'] and not any(gate['run']['codes']), 'unbound L3')
    clean(frame, screen)
    frame['kernels'] = parse(files['kernels.json'])
    images = wire.bind(frame, files['packets.tsv'].decode('ascii'))
    require(sha(wire.pack_input(frame)) == jobs['build']['input_sha256'] and
            jobs['jobs'].keys() == images.keys() == gate['rows'].keys(), 'mismatched FNUZ dispatch')
    trace.metadata([gate['run'][key] for key in ('before', 'after')])
    for row in frame['rows']:
        case = row['id']
        witness = gate['rows'][case]
        require(wire.command(row, images[case], ['ST']) == jobs['jobs'][case]['command'] and not witness['failed'] and
                not witness['pairs'] and set(witness['gates']) == {'S', 'T'} and
                all(len(values) == 4 and all(code == 8 for code, _ in values) for values in witness['gates'].values()),
                'missing passing gate')
    expected = {row['id'] for row in frame['rows'] if row['natural'] == 1}
    frame, images = fp8.additions(frame, images)
    require(images and expected == images.keys(), 'unsupported L3 additions')
    return registration, hashes, frame, images


def committed(pin):
    return datetime.fromisoformat(git('log', '-1', '--format=%cI', pin))


def freeze(gate_pin, anchor, write):
    git('merge-base', '--is-ancestor', anchor, 'origin/pt/codex-add11')
    output(PTQ, 'check-frozen', forecast.PRICES)
    original = verified(forecast.PRICES, anchor)
    parent = parse(original)
    require(parent['cohort'] == 'A' and parent['sources'] == forecast.sources(anchor) and
            parent['rates'] == price.constants(parent['rates']['attribution']), 'not the unchanged A price')
    with fp8.interface() as (peer, wire):
        registration, hashes, frame, images = material(gate_pin, wire)
        reference, reasons = fp8.parity(frame, images, peer)
        rows, components = forecast.calculate(frame, images, reasons, parent['rates'], reference)
    require(adapter.native()[1] == parent['build'], 'different compiled components')
    methods = ['PA', 'zero']
    slot = forecast.METHODS.index('PA')
    for entry in rows.values():
        entry['cycles'] = {arm: [costs[slot]] for arm, costs in entry['cycles'].items()}
        entry['delta_pct'][forecast.EDIT]['edit'] = forecast.percentages(entry['cycles'], methods)
    deadline = max(committed(anchor), committed(registration)) + timedelta(minutes=45)
    if write:
        require(datetime.now().astimezone() < deadline, 'past the S6 deadline')
    document = dict(schema='add11/held/1', cohort='L3', tranche='L3', scope='additions', plan=registration,
                    peer=gate_pin, plan_sha256=hashes['plan.json'], packets_sha256=hashes['packets.tsv'], hashes=hashes,
                    components_sha256=sha(components), methods=methods, primary=None,
                    secondary=dict(parent['primary'], seed=frame['primary']['seed']),
                    anchor=anchor, anchor_sha256=sha(original), deadline=deadline.isoformat(), rates=parent['rates'],
                    regime='gfx942, 750 W, scalar FNUZ ST additions only, batch 1, native Fp=F0 fallback',
                    units=parent['units'], graph_paths=parent['graph_paths'], build=parent['build'], rows=rows)
    forecast.validate(document)
    publish(COMPONENTS, components, write)
    publish(PRICES, compact(document), write)
    publish(RECORD, encode(forecast.graph_record(document, PRICES)), write)
    print('typed additions', len(rows), Counter(row['ga'] for row in rows.values()))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--gate', required=True)
    parser.add_argument('--a-freeze', required=True)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    freeze(git('rev-parse', args.gate + '^{commit}'), git('rev-parse', args.a_freeze + '^{commit}'), args.write)
