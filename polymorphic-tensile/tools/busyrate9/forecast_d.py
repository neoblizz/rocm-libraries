#!/usr/bin/env python3
"""Usage: PYTHONPATH=C_PEER_TOOLS:tools:RATE/py python3 -B -m busyrate9.forecast_d [--write]. CPU only."""

import argparse
import os
from pathlib import Path
import subprocess
import sys

from busyrate9 import cohort, cohort_d, evaluate, forecast_c, held, predict, reduction
from busyrate9.predict import compact
from busyrate9.score import EDITS, OUT
from graph_origami import extensions
from graph_origami.evidence import GRAPH, ROOT, encode, git, parse, publish, require, sha, verified
from perfwave9 import forecast, inventory, panel, protocol, schedule
from splitx.forecast import runtime


PARENT = '1d39f7aea2a0d462d34158d8f9cf92fe0600b1e1'
PARENT_SHA = '6e16c1e39bfeb8742451adec3931af03690110fee1d0e28a0f96ee97d254e88a'
PROTOCOL = '9e03d82736bb4708dcccb69cd00992bb1d85c08e'
HELD = OUT / 'held-d.json'
DETAILS = OUT / 'd-components.jsonl'
EDIT = EDITS / 'codex-busyrate9-d-forecast.json'
PRIMARY = dict(forecast_c.PRIMARY, inference=dict(seed=9327, draws=10000),
               population='all valid D first-pass bodies once in plan order; no filtering on sign, noise or repeats',
               secondary=['F1-F0', 'add and remove separately', 'ext-zero', 'signs vs always-slower', 'rank', 'resolution'])


def parent():
    git('merge-base', '--is-ancestor', PARENT, PROTOCOL)
    raw = verified(forecast_c.HELD, PARENT)
    model = parse(raw)
    require(sha(raw) == PARENT_SHA and model['peer'] == cohort.SNAPSHOT and model['ops'] == forecast_c.OPS
            and model['methods'] == forecast_c.METHODS and model['arms'] == held.LOGICAL,
            'not the original C model')
    for name, digest in model['sources'].items():
        require(sha(verified(name, PARENT)) == digest, 'changed price source: ' + name)
    for name, digest in model['profiles'].items():
        require(sha(verified(OUT / name, PARENT)) == digest, 'changed probe profile: ' + name)
    for module in (forecast, inventory, panel, protocol, schedule):
        path = Path(module.__file__)
        require(path.read_bytes() == evaluate.blob(cohort.SNAPSHOT, 'tools/perfwave9/' + path.name),
                'must price with the original C decoder')
    return model


def load():
    model = parent()
    frame, prices, jobs, hashes = cohort_d.registered()
    proof = parse(cohort_d.PROOF.read_bytes())
    require(proof['peer_sha256'] == hashes and proof['history'] == frame['history']
            and proof['sha256'] == cohort_d.DIGEST and proof['packets_sha256'] == prices['packets_sha256']
            and all(item == dict(unique=186, overlap=0) for item in proof['identity'].values())
            and proof['algorithm'] == 'MultipleBuffer', 'D exposure or packet drift')
    graph = (ROOT / GRAPH).read_bytes()
    require(prices['stock'] == model['stock'] and prices['native'] == model['ext']
            and sha(graph) == prices['graph_sha256'] == model['graph_sha256']
            and extensions.constants()[1] == prices['constants_sha256'] == model['constants_sha256'],
            'changed model inputs')
    images = cohort_d.bind(frame, prices, jobs, cohort_d.PACKETS.read_bytes())
    return model, frame, prices, jobs, hashes, images, parse(graph)


def independent(lane, data=None):
    modules = Path(forecast.__file__).resolve().parents[1]
    build = forecast.PREVIOUS / lane
    env = dict(os.environ, PYTHONPATH=f'{modules}:tools:{build}/py', HIP_VISIBLE_DEVICES='-1')
    return parse(subprocess.check_output([sys.executable, '-B', '-m', 'busyrate9.forecast_d', '--lane', lane],
                                         cwd=ROOT, env=env, input=compact(data)))


def predict_d(lane=None):
    model, frame, prices, jobs, hashes, images, graph = load()
    if lane:
        return held.reference(lane, frame, images, graph, prices)
    require(runtime(predict.NATIVE) == model['rate'] and reduction.native()[1] == model['native'],
            'different C rate or reduction binaries')
    controls = independent('ext', independent('stock'))
    details, rows = [], {}
    for row in frame['rows']:
        case = row['id']
        recipe = frame['kernels'][row['uid']]['recipe']
        prior = prices['rows'][case]
        cycles, bills = {}, {}
        terms = held.logical(images[case])
        for arm, item in terms.items():
            cycles[arm], bills[arm] = forecast_c.endpoint(row, recipe, item, graph, controls[case][arm],
                                                         prior['cycles'][arm], -1)
        for alias, source in (('X', 'S'), ('Y', 'R')):
            if alias in terms:
                require(cycles[alias] == cycles[source] and bills[alias] == bills[source], 'packet alias drift')
                del bills[alias]
        changes = {name: forecast.contrast(cycles, *arms) for name, arms in held.LOGICAL.items()}
        for name, contrasts in changes.items():
            for key, values in contrasts.items():
                require([values[index] for index in (0, 1, 5)] == prior['delta_pct'][name][key], 'comparator drift')
        details.append(compact(dict(case=case, arms=bills)))
        rows[case] = dict(uid=row['uid'], body=row['body'], ga=row['ga'], natural=row['natural'], parts=row['parts'],
                          tiles=row['tiles'], dtype=row['cell']['dtype'], out=row['out'], novel_macro=row['novel_macro'],
                          flags=prior['flags'], cycles=cycles, delta_pct=changes, comparisons=jobs['jobs'][case]['pairs'],
                          ops={arm: item['ops'] for arm, item in terms.items()}, packets_sha256=sha(compact(images[case])))
    components = b''.join(details)
    require(len(rows) == 186 and sum(len(values) for row in rows.values() for values in row['comparisons'].values())
            == 1800, 'incomplete D forecast')
    adapter = {path.name: sha(path.read_bytes()) for path in [Path(__file__), Path(cohort_d.__file__)]}
    return dict(model, schema='busyrate9/held-d/1', tranche='D', primary=PRIMARY, preregistration=PROTOCOL,
                parent=PARENT, parent_sha256=PARENT_SHA, price_decoder=cohort.SNAPSHOT, adapter=adapter,
                plan=cohort_d.PLAN, peer=cohort_d.PEER, peer_sha256=hashes, packets_sha256=prices['packets_sha256'],
                disjoint_sha256=sha(cohort_d.PROOF.read_bytes()), components_sha256=sha(components), rows=rows), components


def record(document):
    base = parse(verified(forecast_c.EDIT, PARENT))
    evidence = dict(parent=PARENT, parent_sha256=PARENT_SHA, plan=cohort_d.DIGEST, held=sha(compact(document)),
                    details=document['components_sha256'], profiles=document['profiles'], proof=document['disjoint_sha256'])
    return dict(base, regime='D: 186 new static GA2 MI300X incumbents, 750 W; 105 add, 81 remove, GA3 inapplicable',
                status='prospective confirmation after failed C; no automatic enable rule', primary=PRIMARY,
                predicted_delta='held-d.json:rows[case].delta_pct[edit][contrast]', evidence=evidence)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lane', choices=('stock', 'ext'), help=argparse.SUPPRESS)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    output = predict_d(args.lane)
    if args.lane:
        sys.stdout.buffer.write(compact(output))
    else:
        document, components = output
        publish(HELD, compact(document), args.write)
        publish(DETAILS, components, args.write)
        publish(EDIT, encode(record(document)), args.write)
