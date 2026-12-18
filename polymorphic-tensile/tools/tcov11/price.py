#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m tcov11.price x4ta [--write]. Exposed ABI rehearsal only."""

import argparse

from cover11 import forecast, price
from ga3_10 import replicate
from ga3_10.roster import blob
from graph_origami.evidence import ROOT, parse, require, sha, verified
from perfwave9.panel import compact, save
from tcov11 import census, supply, wire


L4 = '5cc0145d92f'
METHODS = ['F0', 'Fp', 'Fp-reuse', 'Fp8', 'F2', 'F2+GA3', 'zero']


def calibration():
    original = parse(blob('graph/eval11/l4-plan.json', supply.PEER))
    previous = parse(verified('graph/cover11/held-l4.json', L4))
    require(original['calibration'] == previous['calibration'] and previous['methods'] == METHODS,
            'different L4 transfer ladder')
    for name in ('price', 'forecast'):
        verified(f'tools/cover11/{name}.py', 'f38d63da96c')
    rates = forecast.calibration(original, L4)
    require(rates is not None, 'missing exposed calibration')
    return rates, original['calibration']


def prices(frame, packets, parent, profile, rates):
    """Select the L4 tariff only. The supplied packet set, incumbent, problem and case IDs do not change."""
    require(wire.extension(frame) == 'x4t' and rates is not None, 'wrong transfer population')
    inputs = dict(cohort='L4', rows=frame['rows'], kernels=frame['kernels'])
    rows, details = price.price(inputs, packets, parent, profile, rates)
    names = forecast.project_f2(rows, details, price.methods('L4', rates))
    require(names == METHODS and rows.keys() == {row['id'] for row in frame['rows']}, 'incomplete transfer')
    return rows, details


def rehearsal(tag):
    require(tag == 'x4ta', 'exposed rehearsal only')
    plan = (census.OUT / (tag + '-plan.json')).read_bytes()
    raw = (census.OUT / (tag + '-packets.tsv')).read_bytes()
    frame = parse(plan)
    require(frame['schema'] == 'cover11/proof/1' and frame['cohort'] == tag, 'not a proof')
    packets = wire.bind(frame, raw.decode())
    previous, parent, profile = forecast.check()
    rates, receipt = calibration()
    rows, details = prices(frame, packets, parent, profile, rates)
    graph = parse(verified(replicate.EDIT, forecast.PRIOR))
    return dict(schema='polymorphic-tensile/graph-v2-edit-record/1', id='codex-tcov11-' + tag,
                status='exposed correctness proof; never a held-out prediction or timing label', edit=price.EDIT,
                regime='gfx942, static TN F8/B8 to BF16; unchanged X1 scalar wire; USO1 protected',
                ops=[dict(op='admit matching explicit storage and MFMA operands on the incumbent'),
                     dict(op='change resolved GSU only, 1 to 2 on this exposure')], structural_changes=[],
                nodes=graph['nodes'], edges=graph['edges'], methods=METHODS,
                paths=forecast.graph_paths(previous, METHODS, 'L4'), predicted_delta=rows, measured_delta=None,
                evidence=dict(plan=sha(plan), packets=sha(raw), components=sha(details), rates=receipt['sha256'],
                              graph=previous['graph_sha256'], constants=previous['constants_sha256'], parent=L4))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('tag', choices=['x4ta'])
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    record = rehearsal(args.tag)
    save(ROOT / 'graph/edits' / (record['id'] + '.json'), compact(record), args.write)
    print(record['id'], sha(compact(record)), len(record['predicted_delta']), 'exposures')
