#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m sweep12p.counters P01 R 0 [--write]."""

import argparse
from pathlib import Path

from add11 import reader
from eval12 import pool
from graph_origami.evidence import parse, require, sha, verified
from perfwave9 import trace
from perfwave9.panel import compact
from perfwave9.worker import digest
from sweep12p.dispatch import attribute
from sweep12p.filler import FREEZE


DATA = Path.home() / 'pt-data/codex-sweep12p'


def audit(panel, group, offset):
    spec = parse(verified(FREEZE, 'HEAD'))
    manifest = spec['panels'][panel]
    folder = DATA / f'f1-{panel}-{group}-{offset}'
    start, end = [parse((folder / (name + '.json')).read_bytes()) for name in ('start', 'end')]
    trace.metadata([start['before'], end['after']])
    pool.validate_pci(start['pci'])
    require(start['freeze'] == digest(FREEZE) and start['mode'] == f'F1-{panel}-{group}-{offset:04d}'
            and start['initial'] == end['codes'] == [0] * 8 and start['exposed'], 'wrong F1 window')
    jobs = verified(pool.path(panel, 'jobs.json'), 'HEAD')
    blind = verified(pool.path(panel, 'gate.json'), 'HEAD')
    require(sha(jobs) == manifest['jobs'] and sha(blind) == manifest['gate'], 'changed revealed input')
    jobs, blind = parse(jobs)['jobs'], parse(blind)
    metrics = spec['metrics'][group]
    cases = manifest['cases'][offset:offset + 32]
    result = {}
    for index, case in enumerate(cases):
        root = folder / case
        receipt = parse((root / 'receipt.json').read_bytes())
        job = jobs[case]
        require(receipt == dict(case=case, gpu=index % 8, group=group, packet=job['packets_sha256'],
                                pmc=digest(root / 'pmc.gz'), stdout=digest(root / 'stdout')), 'capture drift')
        lines = iter((root / 'stdout').read_text().splitlines())
        trace.expect(lines, blind['device'])
        gate = trace.validate(lines, job, False)
        require(not gate['failed'] and not gate['pairs'] and next(lines, None) is None and
                compact(gate['gates']) == compact(blind['rows'][case]['gates']), 'not the same blind launch')
        rows = sorted(reader.csv_rows(root / 'pmc.gz', metrics), key=lambda row: row['id'])
        require(rows and len({row['agent'] for row in rows}) == 1, 'missing or mixed counter dispatches')
        _, arms, _ = trace.decode(job['command'])
        expected = [(arm, post, tuple(map(int, packet.split()[5:]))) for pattern in range(4)
                    for arm in ('S', 'T') for trial in range(2) for post, packet in enumerate(arms[arm][2])]
        result[case] = dict(receipt=receipt, dispatches=rows, expected=expected,
                            medians=attribute(rows, expected, metrics))
    return dict(cases=result, window=dict(start=start['started'], end=end['ended'], seconds=trace.stamp(end['ended']) -
                                         trace.stamp(start['started'])), metrics=metrics, capture=digest(folder / 'start.json'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('panel')
    parser.add_argument('group')
    parser.add_argument('offset', type=int)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    record = audit(args.panel, args.group, args.offset)
    print(record['window'], len(record['cases']))
    if args.write:
        target = DATA / f'f1-{args.panel}-{args.group}-{args.offset}.json'
        target.write_bytes(compact(record))
