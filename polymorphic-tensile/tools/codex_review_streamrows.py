#!/usr/bin/env python3
"""Usage: codex_review_streamrows.py TRUSTED_CORE_REV [--peer 9e95e691a6b]. No fitting, CPU only."""

import argparse
from collections import Counter, defaultdict
import re

from codex_review_corefolds import cell_of, load
from codex_review_folds import bytes_per, shape
from codex_review_graphrows import Snapshot, exact
from codex_review_phase3 import keyed
from codex_review_queue import require


NAMES = dict(f8n='fp8', f8='fp8', bf8n='bf8', c32='c64', c64='c128')


def audit(core, peer, model):
    primary = [row for row in core.csv('graph/measurements.csv').values()
               if row['case'] in ('streamk', 'work_stealing') and not row['edit_id'].startswith('p3_')]
    secondary = keyed([row for row in peer.csv('graph/codex/measurements.csv').values()
                       if row['case'] == 'stream'], 'source')
    require(len(secondary) == len(primary) == 71, 'CDNA roster')
    problems, frame = defaultdict(list), Counter()
    for entry in primary:
        source, context = entry['source'].split('; ')
        row = secondary.pop((source,))
        name = row['study'] + ':' + row['cell'] + '/' + row['edit']
        frame[row['scope']] += 1
        raw, metadata = core.lines(source + ';' + context)
        require(shape(row) == tuple(entry[field] for field in ('arch', 'M', 'N', 'K', 'batch')), name)
        require((entry['valid'] == 'yes' and not entry['exclude']) == (row['scope'] == 'test'), name)
        exact(row, mt='x'.join(entry[field] for field in ('MT0', 'MT1', 'DU')),
              layout=entry['transA'] + entry['transB'], gsu=entry['GSU_inc'] or 1)
        if row['study'] == 'ws':
            expected = metadata['arms']['Q']
            exact(row, grid=expected['grid'], cell=raw['cell'])
            exact(entry, occupancy=expected['occupancy'], solution='ws-cell' + row['cell'])
            require(row['detail'] == raw['pair'] and f"parts={expected['parts']}" in
                    (entry['base_edit'] or entry['edit']), name)
            require(metadata['arms']['S']['grid'] == expected['grid'], name)
        else:
            exact(metadata, solution=row['pin'], cell=row['cell'], sk_grid=row['grid'])
            exact(entry, solution=row['pin'])
            exact(raw, solution=row['pin'], cell=row['cell'], file=metadata['file'])
            require(raw['edit_final'] == row['realized_grid'], name)
        base = cell_of(entry, False)
        edited = base
        for field in ('base_edit', 'edit'):
            edited, _, refusal = model.apply_edit(edited, model.parse_edit(entry[field]))
            require(not refusal, (name, refusal))
        structure = model.streamk_structure(edited)
        regime = model.regime(base)
        widths = bytes_per(row)
        operands = re.split('/|->', row['dtype'])[:2]
        expected_types = tuple(NAMES.get(dtype, dtype) for dtype in operands)
        actual = entry['dtype'], entry['dtypeB'] or entry['dtype']
        if expected_types != actual:
            problems['A/B type'].append((name, actual, expected_types))
        for field, derived, reference in [
                ('A/B/D bytes', [regime[key] for key in ('bpe', 'bpe_b', 'bpe_d')], widths),
                ('workspace bytes', structure['ws_bpe'], int(row['ws_bytes'])),
                ('grid', structure['grid_used'], int(row['grid'])),
                ('effective GSU', structure['gsu_eff'], int(row['gsu'])),
                ('queue', edited.get('WA') == 'queue', row['study'] == 'ws'),
                ('stealing', bool(edited.get('WQS')), row['edit'] in ('steal', 'steal_increment'))]:
            if derived != reference:
                problems[field].append((name, derived, reference))
    require(not secondary, 'unmatched streams')
    print('matched source IDs:', len(primary), 'scope:', dict(frame))
    for key, issues in problems.items():
        print(key, len(issues), issues[:8])
    return int(bool(problems))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('--peer', default='9e95e691a6b')
    args = parser.parse_args()
    core = Snapshot(args.revision)
    with load(core) as model:
        return audit(core, Snapshot(args.peer), model)


if __name__ == '__main__':
    raise SystemExit(main())
