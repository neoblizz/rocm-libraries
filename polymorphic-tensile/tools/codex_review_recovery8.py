#!/usr/bin/env python3
"""Usage: PYTHONPATH=$D/tools:$D/tools/demand python3 -PBO tools/codex_review_recovery8.py REV. CPU archive only."""

from collections import Counter
from copy import deepcopy
import re
import sys

from detaxis.recovery import PATTERN, protected
from detaxis.registry import candidate, ledger
from graph_origami.evidence import encode, git, parse, require, sha, verified


PANEL = '8c3216f0dac3f1f2ec6fc3a640061dda46648447'
GATES = '618a3e10325b2c81ce0e07b307d490f616ad31fe'


def check(revision):
    require(re.fullmatch('[a-f0-9]{10,40}', revision), 'need commit ID')
    git('merge-base', '--is-ancestor', GATES, revision)
    git('merge-base', '--is-ancestor', revision, 'origin/pt/codex-detaxis')
    for path in ('tools/detaxis/recovery.py', 'tools/detaxis/axis.py', 'tools/detaxis/registry.py', 'tools/graph_core.py'):
        verified(path, revision)
    pins = verified('tools/graph_viz/evidence.sha256', revision).decode().splitlines()
    misses = []
    for name in (PATTERN, 'graph-core-uso2-keep-start-count'):
        path = 'graph/patterns/' + name + '.json'
        expected = sha(verified(path, revision)) + '  ' + path
        if [line for line in pins if line.endswith('  ' + path)] != [expected]:
            misses.append(name)
    pattern = parse(verified('graph/patterns/' + PATTERN + '.json', revision))
    require(pattern['qualification']['source_commit'] == GATES and not pattern['measured_recovery']
            and pattern['unpriced'] is True and pattern['kind'] == 'correctness', 'not the D7 bitwise rule')
    gate = parse(verified('graph/edits/codex-detaxis-axis.json', GATES))
    plan = parse(verified('graph/detaxis/axis.json', PANEL))
    blocked = ledger()
    counts = Counter()
    for row in plan['rows']:
        kernel = plan['kernels'][row['uid']]
        word = int.from_bytes(bytes.fromhex(row['launch'][12])[4:8], 'little')
        allowed = protected(pattern, row, kernel, word, blocked)
        original, = [arm for arm in gate['arms'] if arm['arm'] == 'off' and arm['key']['id'] == row['id']]
        axes = original['prediction']['preserved']
        expected = [axis[:-1] for axis in axes] + (['both'] if len(axes) == 2 else [])
        require(not original['observed']['violations'] and allowed == ([] if row['layout'] == 'NN' else expected),
                'offer outside the gated axes')
        counts['+'.join(allowed) or 'none'] += 1
    require(counts == {'row': 23, 'col': 2, 'row+col+both': 5, 'none': 4}, 'incomplete roster')
    sample, = [row for row in plan['rows'] if row['id'] == 'd7-0ae556f8bd1cc9bf']
    word = sample['predictions']['off']['word']
    shape = tuple(sample['cell'][field] for field in ('M', 'N', 'batch', 'K'))
    accepted = []
    for key, value in [('index', None), ('index', True), ('index', -1), ('uid', None), ('uid', ''), ('symbol_sha256', '')]:
        altered = deepcopy(plan['kernels'][sample['uid']])
        altered['recipe'][key] = value
        try:
            derived = candidate(shape, altered, blocked)
            if isinstance(derived, dict) and protected(pattern, derived, altered, word, blocked):
                accepted.append([key, value])
        except ValueError:
            continue
    print(encode(dict(offers=counts, manifest_misses=misses, malformed_offers=accepted)).decode(), end='')
    require(not misses and not accepted, 'missing pins or invalid identity offered')


if __name__ == '__main__':
    check(sys.argv[1])
