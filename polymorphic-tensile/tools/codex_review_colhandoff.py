#!/usr/bin/env python3
"""Usage: codex_review_colhandoff.py REVIEW_ROOT PROBE_ARCHIVE BUILD [--rev REV] (CPU only)."""

import argparse
import json
from math import log2
from pathlib import Path
import re
import subprocess

from codex_review_graphrows import Snapshot
from codex_review_ring import CASES, SCOPED, contrast, panel, probe, replay, require, sha, unique


ALLOWED = {'bigq512', 'biggate512', 'gate512'}
CONTROLS = {'q512', 'kv8192', 'gate128'}
HOST = '6f2eb8050f6532874ffca9318b2ca944c30f674d7e7d7ee6431253ac97584d96'
PATCH = '6a55be3ebd7'


def compare_host(build, archive):
    sizes = []
    for name in ('release', 'handoff'):
        path = build / name / 'tensilelite/libtensilelite-host.so.1'
        if name == 'handoff':
            require(sha(path.read_bytes()) == HOST, 'host provenance')
        sizes.append(int(re.search(r'(?m)^\.text\s+(\d+)\s+',
                                   subprocess.check_output(['size', '-A', path], text=True))[1]))
    require(sizes == [4746616, 4747288], sizes)
    label = 'SolutionHeuristics.ColumnBandUsesTwoStartsOnlyOnQualifiedLaunches'
    failed = (archive / 'handoff/baseline-red.log').read_text()
    passed = (archive / 'handoff/coverage-final.log').read_text()
    require('[  FAILED  ] ' + label in failed and failed.count('Expected equality of these values:') == 6,
            'unpatched control')
    require('[       OK ] ' + label in passed and '[  PASSED  ] 31 tests.' in passed
            and '[  FAILED  ]' not in passed, 'archived host tests')
    print('archived red/green tests; .text bytes', sizes, 'host', HOST[:12])


def transfer(snapshot, archive, root, items, cells, capped, build):
    tag, expect = ('cap', ALLOWED) if capped else ('unchanged', CONTROLS)
    entries = json.loads(snapshot.text(f'data/codex_col_band_host_{tag}.json'), object_pairs_hook=unique)
    require(entries.keys() == expect, tag)
    for name, row in entries.items():
        raw = json.loads((archive / f'handoff-probes/{name}.json').read_text(), object_pairs_hook=unique)
        require(raw == row and row['host'] == HOST and set(row) == {'host', 'traces'}, name)
        pin, dtype, height, width, depth, _ = CASES[name]
        item, baseline = items[pin], cells[name]
        start = f"START probe {name} {dtype} {height} {width} {depth} {SCOPED[pin]} {item['uid']}"
        for (arm, fill), record in zip([('A', 'general'), ('C', 'general'), ('C', 'columns')],
                                       row['traces'], strict=True):
            reference, = [line for line in baseline['verify'] if line.startswith(f'VALID {arm} {fill} 0 ')]
            template = dict(baseline['probes'][arm], validation=reference.split()[-4:])
            require(record.count('$BUILD') == 2, name)
            probe(root, name, arm, item, template, start, reference, capped,
                  text=record.replace('$BUILD', str(build)))
    print(tag, len(entries) * 3, 'direct dispatches with full packets and prior byte checks')


def patterns(snapshot, panels):
    graph = json.loads(snapshot.text('graph/patterns/col-band-cap.json'), object_pairs_hook=unique)
    regime = graph['regime']
    require(regime['solution_uid'] == '366143595390346780' and regime['tokens'] == 512 and
            sorted(regime['measured_handoff_M_K']) == sorted([CASES[key][2], CASES[key][4]] for key in ALLOWED),
            'qualification boundary')
    support = graph['measured_recovery']
    require(len(support) == 9 and {row['cell'] for row in support} == CASES.keys() - {'gate128'}, 'pattern cells')
    for row in support:
        name = row['cell']
        pin, dtype, height, width, depth, _ = CASES[name]
        require(row['handoff'] == (name in ALLOWED), name)
        stats = []
        for square, (root, items, cells) in enumerate(panels):
            item = items[pin]
            _, blocks = replay(root, name, item, cells[name], bool(square))
            stats.append((contrast(blocks, 'CA'), contrast(blocks, 'NA')[5]))
        (prior, first_sd), (cap, second_sd) = stats
        across, bands = height // item['shape'][0], width // item['shape'][1]
        phases = min(32, across, depth * (2 if dtype == 'hh' else 1) // 256)
        published = round(prior[0], 8)
        price = 100 * ((1 + published / 100) ** (log2(min(8, bands)) / log2(phases)) - 1)
        predicted = round(published - round(price, 6), 6)
        for key, value in dict(C_A_pct=prior[0], F_A_pct=cap[0], C_A_null_sd_pp=first_sd,
                               F_A_null_sd_pp=second_sd, predicted_recovery_pp=predicted,
                               historical_recovery_pp=prior[0] - cap[0]).items():
            require(abs(row[key] - value) <= .00000051, (name, key))
        require(all(abs(value - bound) <= .00000051 for value, bound in
                    zip(row['F_A_ci95_pct'], cap[2:4], strict=True)), (name, 'interval'))
        if name in ALLOWED:
            require(second_sd <= 1 and cap[3] <= 1, 'unqualified')
        print(name, 'F/A, CI, null SD:', *(round(value, 4) for value in [cap[0], *cap[2:4], second_sd]),
              'qualified' if name in ALLOWED else '-')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for label in ('root', 'archive', 'build'):
        parser.add_argument(label, type=Path)
    parser.add_argument('--rev', default='c6ed3a616b3')
    args = parser.parse_args()
    snapshot = Snapshot(args.rev)
    note = 'handoff/col-band-cap.md'
    require(snapshot.text(note) == Snapshot(PATCH).text(note), 'handoff note')
    compare_host(args.build, args.archive)
    panels = []
    for square, folder in [(False, 'r51'), (True, 'r57/square')]:
        root = args.root / folder
        items, cells = panel(root, args.rev, square)
        transfer(snapshot, args.archive, root, items, cells, square, args.build)
        panels.append((root, items, cells))
    patterns(snapshot, panels)


if __name__ == '__main__':
    main()
