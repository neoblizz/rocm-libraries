#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -m cover11.report x1 [--write]  # graph guard and notes table."""

import argparse
from collections import Counter

from cover11 import census, releases
from ga3_10 import replicate
from graph_origami.evidence import ROOT, encode, parse, require, sha, verified
from perfwave9.panel import save


AXES = ('files', 'solutions', 'exact_keys')


def record(data, previous):
    extension = data['extension']
    totals = data['totals']
    added = {key: totals[key] for key in AXES}
    schedule = {name: totals[name].get('GA2', 0) + totals[name].get('GA3', 0)
                for name in ('schedules', 'keys_by_schedule')}
    admitted = dict(files=sum(any(info['schedules'].get(mode) for mode in ('GA2', 'GA3'))
                              for group in data['releases'].values() for info in group['tables'].values()),
                    solutions=schedule['schedules'], exact_keys=schedule['keys_by_schedule'])
    exposed = len(data['proofs'])
    require(sum(totals['tested'].values()) == exposed and totals['tested_files'] <= admitted['files'],
            'inconsistent gate coverage')
    graph = parse(verified(replicate.EDIT, '8d626dcf891'))
    path = census.OUT / (extension + '-exclusions.json')
    signature = sha(path.read_bytes())
    return dict(schema='cover11/guard/1', id='codex-cover11-' + extension + '-interface',
                status='admission only; correctness measured, no performance labels',
                regime='MI300X 304 CU; protected ST, same serialized incumbent, dense static GA2/GA3',
                nodes=graph['nodes'], edges=graph['edges'], structural_changes=[],
                ops=[dict(op='bind serialized operand, output and epilogue fields', extension=extension),
                     dict(op='reject unresolved launch or unsupported schedule'),
                     dict(op='cut eligibility on exposure closure; do not substitute')],
                graph_path='Exact key -> UID -> serialized USO1 split and helper -> GA -> GRID_FILL, POSTGSU -> TIME',
                predicted_delta=dict(unchanged_packet_identity_pct=0.,
                                     rule='Same config and packet minus itself. Not a price for a previously refused key.',
                                     edit='gsu_strict prices require a separate, prospective evaluator-bound vector.'),
                measured_delta=None, correctness=dict(exposed_cases=exposed, distinct_texts=totals['tested_bodies'],
                                                       files=totals['tested_files'], passed=8 * exposed, failed=0),
                counts=dict(previous=previous, added_source_and_serialized=added, admitted_schedules=admitted,
                            combined_source={key: previous[key] + added[key] for key in AXES},
                            units='YAML entries, not unique texts. Mapped keys before per-problem guards.'),
                evidence=dict(path=str(path.relative_to(ROOT)), sha256=signature, source_sha256=data['source'],
                              receipts=data['proof_sha256'], exclusions={key: len(value) for key, value in data['keys'].items()}))


def table(data):
    yield '| Release | A/B/D | Files | Solutions | Exact keys | GA2/GA3 solutions | GA2/GA3 proofs |'
    yield '|---|---|---:|---:|---:|---:|---:|'
    for name, row in data['releases'].items():
        schedules, proofs = (Counter(row[key]) for key in ('schedules', 'tested'))
        yield (f"| {name} | {row['dtype']} | {row['files']} | {row['solutions']:,} | {row['exact_keys']:,} | "
               f"{schedules['GA2']:,}/{schedules['GA3']:,} | {proofs['GA2']}/{proofs['GA3']} |")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('extension', choices=releases.POPULATION)
    parser.add_argument('--previous', nargs='*', default=[])
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    baseline = parse(census.OUTPUT.read_bytes())['screened']
    require(len(set([*args.previous, args.extension])) == len(args.previous) + 1, 'duplicate extension')
    counts = {key: baseline[key] for key in AXES}
    for prior in args.previous:
        old = parse((census.OUT / (prior + '-exclusions.json')).read_bytes())
        for key in AXES:
            counts[key] += old['totals'][key]
    data = parse((census.OUT / (args.extension + '-exclusions.json')).read_bytes())
    result = record(data, counts)
    save(ROOT / 'graph/edits' / (result['id'] + '.json'), encode(result), args.write)
    print('\n'.join(table(data)))


if __name__ == '__main__':
    main()
