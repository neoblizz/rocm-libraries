#!/usr/bin/env python3
"""Usage: bash tools/add11/cpu.sh forecast --attribution COMMIT [--write] (A, masked CPU only)."""

import argparse
from math import isfinite

from add11 import adapter, admission, price
from add11.capture import OUT, TOOLS
from busyrate9 import predict, reduction
from ga3_10 import frontier
from graph_origami.evidence import GRAPH, ROOT, encode, git, parse, publish, require, sha, verified
from perfwave9.panel import compact


METHODS = [*adapter.NAMES, 'PA', 'zero']
EDIT = 'gsu_strict'
PRICES = OUT / 'a-prices.json'
BILLS = OUT / 'a-components.jsonl'
RECORD = ROOT / 'graph/edits/codex-add11-pa.json'
FILES = ('price.py', 'traffic.py', 'components.cpp', 'adapter.py', 'admission.py', 'cpu.sh', 'forecast.py', 'fp8.py')
PATHS = dict(F0='static grid and warm reuse, occupancy clocks, native post',
             Fp='F0 with misses / padded matrix work -> compute clock -> TIME, native post',
             F2='phase-10 replacement service on supported paths only',
             PA='Fp - incremental split epilogue and post + live partial W/R at stream rate + one GA2 launch',
             zero='no change')
PATHS['F2+GA3'] = 'historical F2 plus resident cohort refill; comparator only'


def sources(pin):
    return {name: sha(verified(TOOLS / name, pin)) for name in FILES}


def percentages(cycles, methods):
    require(cycles.keys() == {'S', 'T'} and methods[-1] == 'zero' and len(set(methods)) == len(methods)
            and all(len(values) == len(methods) - 1 and all(isfinite(value) and value > 0 for value in values)
                    for values in cycles.values()), 'incomplete or invalid endpoint proof')
    vector = [100 * (after / before - 1) for before, after in zip(cycles['S'], cycles['T'], strict=True)] + [0.]
    require(all(isfinite(value) and value > -100 for value in vector), 'invalid ratio')
    return vector


def validate(document):
    transmitted = parse(compact(document))
    for item in transmitted['rows'].values():
        require(item['delta_pct'][EDIT]['edit'] == percentages(item['cycles'], transmitted['methods']),
                'transmitted vector does not reproduce from endpoints')


def calculate(frame, images, reasons, rates, reference=None):
    rows, components = {}, []
    for row, cycles, bills in adapter.evaluate(frame, images, reasons):
        case = row['id']
        arms = images[case]
        require(case not in rows and list(arms) == ['S', 'T'] and (row['natural'], row['parts']) == (1, 2),
                'expected a distinct protected addition')
        if reference is not None:
            require(cycles == reference[case]['cycles'], 'different typed comparator endpoint')
        paid = price.price(row, bills, rates)
        for arm in 'ST':
            cycles[arm].append(paid[arm])
        predictions = percentages(cycles, METHODS)
        require(len(predictions) == len(METHODS) and predictions[-1] == 0. and
                cycles['S'][1] == cycles['S'][4], 'invalid vector or changed incumbent')
        components.append(compact(dict(case=case, arms=bills, PA=paid)))
        rows[case] = dict(uid=row['uid'], body=row['body'], symbol=row['symbol'], problem=row['problem'],
                          ga=row['ga'], natural=row['natural'], parts=row['parts'], tiles=row['tiles'],
                          batch=row['cell']['batch'], dtype=row['cell']['dtype'], out=row['out'],
                          cycles=cycles, delta_pct={EDIT: dict(edit=predictions)}, comparisons={EDIT: dict(edit='ST')},
                          packets_sha256=sha(compact(arms)), native_fallback=reasons.get(case),
                          ops={arm: item['ops'] for arm, item in arms.items()})
    require(len(rows) == len(frame['rows']) and rows.keys() == images.keys(), 'missing or extra forecast')
    return rows, b''.join(components)


def graph_record(document, target):
    return dict(schema='add11/pa/1', cohort=document['cohort'], regime=document['regime'], deployment=False,
                ops=['set GlobalSplitU 1->2 on the same protected static incumbent',
                     'replace split-only epilogue and helper service by absolute partial traffic and GA2 launch'],
                nodes=['GlobalSplitU', 'GRID_FILL', 'PARTIAL_BYTES', 'POSTGSU', 'TIME'], structural_changes=[],
                edges=['perf:GRID_FILL->TIME (unchanged)', 'perf:PARTIAL_BYTES->TIME', 'perf:POSTGSU->TIME'],
                path=PATHS['PA'], parameters=document['rates'], primary=document['primary'],
                predicted_delta=dict(file=target.relative_to(ROOT).as_posix(), sha256=sha(compact(document)),
                                     field=f"rows[case].delta_pct.gsu_strict.edit[{document['methods'].index('PA')}]",
                                     units='percent latency T vs S',
                                     count=len(document['rows'])), measured_delta=None,
                evidence=dict(components=document['components_sha256'], plan=document['plan_sha256'],
                              packets=document['packets_sha256'], contract='notes/codex-add11.md:A7',
                              rule='tools/add11/price.py:price; tools/add11/components.cpp:components'))


def freeze(pin, write):
    git('merge-base', '--is-ancestor', pin, 'origin/pt/codex-add11')
    frame, images, proof = admission.material()
    require(verified(admission.PROOF, pin) == encode(proof), 'different A admission')
    hashes = proof['hashes']
    rates = price.constants(pin)
    code = sources(pin)
    rows, components = calculate(frame, images, proof['fallback'], rates)
    require(len(rows) == 310, 'not the registered A population')
    document = dict(schema='add11/held/1', cohort='A', tranche='A', plan=admission.PLAN, peer=admission.GATE,
                    plan_sha256=hashes['a-plan.json'], kernels_sha256=hashes['a-kernels.json'],
                    packets_sha256=hashes['a-packets.tsv'], gate_sha256=hashes['a-gate.json'],
                    admission_sha256=sha(encode(proof)), components_sha256=sha(components),
                    methods=METHODS, primary=frame['primary'], graph_paths=PATHS, rates=rates,
                    regime='gfx942, 304 CUs, 750 W, warm static strict ST GA2/3, GA3 includes A-batch',
                    graph_sha256=sha(verified(GRAPH, pin)), native=predict.NATIVE, build=adapter.native()[1],
                    sources=code, profiles={path.name: digest for path, digest in reduction.TABLES.items()},
                    comparator_refill_sha256=sha(verified(frontier.PROFILE, pin)),
                    units='cycles except zero; delta 100 * (T/S - 1) percent latency, positive slower', rows=rows)
    validate(document)
    publish(BILLS, components, write)
    publish(PRICES, compact(document), write)
    publish(RECORD, encode(graph_record(document, PRICES)), write)
    require(parse(PRICES.read_bytes()) == document, 'serialization drift')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--attribution', required=True)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    freeze(git('rev-parse', args.attribution + '^{commit}'), args.write)
