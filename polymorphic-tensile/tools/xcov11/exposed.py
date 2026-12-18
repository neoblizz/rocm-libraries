#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m xcov11.exposed x3sa [--write]. Untimed proof jobs only."""

import argparse

from cover11 import forecast
from ga3_10 import replicate
from graph_origami.evidence import ROOT, parse, require, sha, verified
from perfwave9.panel import compact, save
from xcov11 import census, price, proof, wire


def record(tag):
    proof.recheck(tag)
    plan = (census.OUT / (tag + '-plan.json')).read_bytes()
    jobs = (census.OUT / (tag + '-jobs.json')).read_bytes()
    frame = parse(plan)
    require(frame['schema'] == 'cover11/proof/1' and frame['cohort'] == tag
            and parse(jobs)['plan_sha256'] == sha(plan), 'not a bound exposed cohort')
    raw = (census.OUT / (tag + '-packets.tsv')).read_bytes()
    packets = wire.bind(frame, raw.decode('ascii'))
    rows, bills = price.prices(frame, packets, *price.forecast.model())
    graph = parse(verified(replicate.EDIT, forecast.PRIOR))
    return dict(schema='polymorphic-tensile/graph-v2-edit-record/1', id='codex-xcov11-' + tag,
                status='Exposed ABI proof only, no timed pairs or held-out score', edit=price.EDIT,
                ops=['Hold USO1 and the incumbent fixed; change only auto split g>1 to 1, else 1 to 2'],
                structural_changes=[], nodes=graph['nodes'], edges=graph['edges'], methods=price.METHODS,
                regime='MI300X 304 CU, batch 1, ' + wire.extension(frame) + ', input preparation outside both arms',
                graph_path='Serialized GSU -> GRID_FILL, PARTIAL_BYTES, POSTGSU -> Origami T / S - 1',
                units='100 * (T / S - 1) percent latency; positive slower',
                predicted_delta={key: dict(zip(price.METHODS, row['delta_pct'][price.EDIT]['edit'], strict=True))
                                 for key, row in rows.items()}, measured_delta=None,
                evidence=dict(plan=sha(plan), packets=sha(raw), jobs=sha(jobs), components=sha(bills),
                              rows=sha(compact(rows)), price=sha((ROOT / 'tools/xcov11/price.py').read_bytes())))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('tag')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    report = record(args.tag)
    path = ROOT / 'graph/edits' / (report['id'] + '.json')
    save(path, compact(report), args.write)
    print(sha(path.read_bytes()), len(report['predicted_delta']), 'exposed cases, no timing')


if __name__ == '__main__':
    main()
