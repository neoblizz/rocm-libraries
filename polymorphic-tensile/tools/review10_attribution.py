#!/usr/bin/env python3
"""Usage: python3 -B tools/review10_attribution.py [revision [data_root]] (P20 only)."""

from collections import defaultdict
import json
from math import ceil, isclose
from pathlib import Path
from struct import unpack_from
import sys

from review9_clock import blob, require, sha
from review9_forecast import packets


def main(commit='3dbf6bfcbbd', root=Path.home() / 'pt-data'):
    path = 'graph/edits/codex-ga3-10-attribution.json'
    seal = blob(commit, path)
    design = json.loads(seal)
    registry = json.loads(blob(commit, 'orchestration/ledger/frozen.json'))
    require(sha(seal) == registry['polymorphic-tensile/' + path]['sha256'], 'not sealed')
    for name, digest in design['staged'].items():
        require(sha(blob(commit, name)) == digest, name)
    old = '117f0c31d76'
    work = json.loads(blob(commit, 'graph/ga3-10/attribution-jobs.json'))
    copies = json.loads(blob(commit, 'graph/ga3-10/observers.json'))
    forecasts = list(map(json.loads, blob(commit, 'graph/ga3-10/attribution-prices.jsonl').splitlines()))
    prices = {row['case']: row for row in forecasts}
    jobs = json.loads(blob(old, 'graph/perfwave9/inline-run.json'))
    plan = json.loads(blob(old, 'graph/perfwave9/inline-plan.json'))
    bills = {row['case']: row for row in map(json.loads, blob(old, 'graph/busyrate9/p20-bills.jsonl').splitlines())}
    frames = {row['id']: row for panel in ('plan', 'c-plan') for row in
              json.loads(blob(old, f'graph/perfwave9/{panel}.json'))['rows']}
    retained = {}
    for case, job in jobs['jobs'].items():
        tokens = job['command'].split()
        retained[case] = {tokens[offset]: tokens[offset:offset+13] for offset in range(8, 8 + 13*int(tokens[7]), 13)}
    eligible = {case for case, arms in retained.items() if {'2', '4', '8'} <= arms.keys()}
    require(len(eligible) == len(forecasts) == 528 and eligible == work['jobs'].keys() == prices.keys() == copies.keys()
            and len({row['body'] for row in forecasts}) == 528 and jobs['build'] == work['build'], 'selection')
    raw = packets(Path(root) / 'codex-perfwave9/inline-packed.tsv', {'packets_sha256': design['evidence']['packets']}, jobs)
    strata = defaultdict(list)
    for case, price in prices.items():
        row, job = frames[case], work['jobs'][case]
        prior = jobs['jobs'][case]
        require(all(job[key] == prior[key] for key in ('weight', 'tranche', 'release')) and
                price['uid'] == row['uid'] == job['uid'] and price['natural'] == row['natural'] == job['natural'] and
                price['body'] == row['body'] == copies[case]['body'] and row['ga'] == 3, case)
        require(sha((Path(root) / 'codex-ga3-10/copies' / (case + '.hsaco')).read_bytes()) == copies[case]['copy'], case)
        strata[row['natural'] == 1].append((sha(('ga3-10:' + row['uid']).encode()), case))
        tokens = prior['command'].split()
        expected = tokens[:7] + ['4']
        for arm in ('S' if row['natural'] == 1 else '1', '2', '4', '8'):
            parts = plan['cases'][case]['arms'][arm]
            expected.extend(retained[case][arm])
            point = price['arms'][str(parts)]
            natural, split, _, grid, width, symbol, binary = raw[case, arm, 0]
            require((case, arm, 1) not in raw and (natural, split, grid, width, symbol) ==
                    (row['natural'], parts, parts * row['tiles'], job['width'], row['symbol']) and
                    unpack_from('<I', binary, 4)[0] == 0xc000 + parts and sha(binary) == point['packet'], case)
            for index, method in enumerate(('F0', 'F1', 'F2')):
                cycles = bills[case]['cycles'][arm][index]
                require(point['cycles'][method] == cycles and isclose(point['delta_pct'][method],
                        100 * (cycles / price['arms']['1']['cycles'][method] - 1), abs_tol=1e-10), case)
            require(isclose(point['pre_service_us'] + point['service_us']['new'], point['cycles']['F2'] / 2100), case)
        require(job['command'].split() == expected, case)
    selected = sorted(key for group in strata.values() for _, key in sorted(group)[:ceil(len(group)/10)])
    require(len(strata[True]) == 116 and len(selected) == 54 and selected == design['replicas'], 'hash subset')
    print('seal', sha(seal), 'copies', len(copies), 'replicas', len(selected), 'pilots', len(design['pilots']))


if __name__ == '__main__':
    main(*sys.argv[1:])
