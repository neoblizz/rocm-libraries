#!/usr/bin/env python3
"""Usage: python3 -B tools/review10_census.py [revision] (CPU-only source accounting)."""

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


if __name__ == '__main__':
    audit(*sys.argv[1:])
