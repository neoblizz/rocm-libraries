#!/usr/bin/env python3
"""Usage: python3 -B tools/review10_census.py [revision [l|l2]] (CPU-only source accounting)."""

from collections import Counter
import json
from pathlib import Path
import sys

from review9_clock import blob, git, require, sha


def audit(revision='44453664903'):
    report = json.loads(blob(revision, 'graph/eval10/l-census.json'))
    base = 'projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full/aquavanjaram'
    source = Path(__file__).resolve().parents[2] / base
    paths = {}
    for line in git('ls-tree', '--full-tree', '-r', '117f0c31d76:' + base).decode().splitlines():
        _, kind, digest, name = line.split()
        require(kind == 'blob' and name.endswith('.yaml') and name not in paths, name)
        paths[name] = digest
    require(paths.keys() == report['files'].keys() and len(paths) == report['file_count'] == 859, 'census')
    families, reasons = Counter(), Counter()
    accepted = set()
    for name, digest in paths.items():
        family, method, _ = name.split('/', 2)
        item = report['files'][name]
        raw = (source / name).read_bytes()
        require(item['blob'] == digest and item['sha256'] == sha(raw), name)
        families[family] += 1
        reasons[item['reason']] += 1
        if family != 'gfx942':
            require(item['reason'] == 'different_cu_count', name)
        elif method in ('Equality', 'GridBased'):
            exact = raw.split(b'\nExactLogic:\n', 1)[1].split(b'\nRangeLogic:', 1)[0]
            require(exact.count(b'- - [') == item['keys'] == sum(item['strata'].values()) and
                    item['first_exact'].keys() == item['strata'].keys(), name)
            if item['reason'] == 'check_serialized_release':
                accepted.add(name)
        else:
            require(item['reason'] == {'FreeSize': 'free_size_no_exact_incumbent', 'StreamK': 'stream_k_not_static',
                                       'Experimental': 'experimental_selector'}[method], name)
    require(families == report['families'] and sum(item.get('keys', 0) for item in report['files'].values()) ==
            report['exact_keys'] == 35595928, 'file or key count')
    print('859 file hashes verified', reasons)
    print('admitted to screening', Counter(name.split('/')[1] for name in accepted),
          sum(len(report['files'][name]['strata']) for name in accepted), 'strata')
    return accepted


def screening(revision='bc6bb46321d', lane='l'):
    pin, size = {'l': ('bc6bb46321d', 1000), 'l2': ('df5e1a39ac8', 2000)}[lane]

    def source(name):
        prefix = 'l' if name == 'census' else lane
        return blob(revision, f'graph/eval10/{prefix}-{name}.json')

    census, report, plan = [json.loads(source(name)) for name in ('census', 'screen', 'plan')]
    require(sha(source('census')) == plan['census_sha256'] == report['census_sha256'] and
            sha(source('screen')) == plan['screen_sha256'] and sha(source('plan')) ==
            sha(blob(pin, f'graph/eval10/{lane}-plan.json')), 'registration drift')
    files = {key for key, info in census['files'].items() if info['reason'] == 'check_serialized_release'}
    require(report['files'].keys() == files, 'missing source file')
    covered = Counter((row['logic_file'], row['stratum']) for row in plan['rows'])
    eligible, reasons = set(), Counter()
    for name, item in report['files'].items():
        base = census['files'][name]
        require(item['by_stratum'].keys() == base['strata'].keys() == item['selected'].keys() and
                all(item[key] == base[key] for key in ('dtype', 'layout', 'keys', 'solutions')), name)
        for cell, counts in item['by_stratum'].items():
            require(sum(counts.values()) == base['strata'][cell] and min(counts.values()) > 0 and
                    counts.keys() == item['first_example'][cell].keys() and
                    covered[name, cell] == item['selected'][cell] <= counts.get('eligible', 0), (name, cell))
            reasons.update(counts)
            if counts.get('eligible'):
                eligible.add((name, cell))
    require(reasons == report['reasons'] and set(covered) <= eligible and len(covered) == report['selected_cells']
            and len(eligible) == report['eligible_cells'] and sum(covered.values()) == report['selected'] == size
            and {key for key, _ in eligible} == {key for key, _ in covered}, 'screen coverage')
    problems = {(row['cell']['M'], row['cell']['N'], row['cell']['batch'], row['cell']['K']) for row in plan['rows']}
    if lane == 'l2':
        raw = blob('bc6bb46321d', 'graph/eval10/l-screen.json')
        prior, delta = json.loads(raw), report['delta_from_l']
        require(sha(raw) == delta['l_screen_sha256'] and delta['source_files'] == delta['source_keys'] == 0,
                'changed census')
        require(delta['reasons'] == {key: reasons[key] - prior['reasons'].get(key, 0)
                                     for key in reasons.keys() | prior['reasons'].keys()}, 'reason deltas')
        for name, item in report['files'].items():
            old = prior['files'][name]
            require(item['selected_l'] == old['selected'], name)
            for cell, counts in item['by_stratum'].items():
                require(counts.get('eligible', 0) - old['by_stratum'][cell].get('eligible', 0) ==
                        item['eligible_delta'][cell] <= 0, (name, cell))
        print('missing cells: (eligible keys, L coverage)', sorted((report['files'][name]['by_stratum'][cell]['eligible'],
              prior['files'][name]['selected'][cell]) for name, cell in eligible - covered.keys()))
    for name, cell in eligible - covered.keys() if lane == 'l' else ():
        item = report['files'][name]
        require(item['by_stratum'][cell]['eligible'] == 1 and
                tuple(item['first_example'][cell]['eligible']['key'][:4]) in problems, 'unexplained missing cell')
    print('source keys', reasons.total(), 'eligible', reasons['eligible'], 'cells', len(covered), '/', len(eligible),
          'files', len({key for key, _ in covered}))


if __name__ == '__main__':
    audit()
    screening(*sys.argv[1:])
