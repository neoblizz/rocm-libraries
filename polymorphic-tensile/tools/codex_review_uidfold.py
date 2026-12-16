#!/usr/bin/env python3
"""Usage: codex_review_uidfold.py REV BASE_GFX1201 E1_GFX1201. Offline LOCO index overlap, not dispatch."""

import argparse
from collections import Counter, defaultdict
from contextlib import redirect_stdout
import io
from pathlib import Path
from statistics import median

from codex_review_corefolds import cell_of, load
from codex_review_corev3 import Snapshot, audit, partitions, require, split
from codex_review_r2pins import metadata


def identities(libraries, rdna):
    types = {'bf16': 'BFloat16', 'f16': 'Half', 'bf8': 'BFloat8', 'fp8': 'Float8'}
    pins = {int(row['solution']) for row in rdna if row['solution']}
    left, right = [metadata(folder, pins) for folder in libraries]
    require(len(pins) == 53 and left == right, 'mapping or descriptor drift')
    index = {key: record['solutionUid'] for key, record in left.items()}
    require(len(set(index.values())) == len(index) and all(index.values()), 'reference UID ambiguity')
    found = {}
    for row in rdna:
        mid = row['mid']
        if not row['solution']:
            require(row['selection'] == 'heuristic', mid)
            continue
        pin = int(row['solution'])
        record = left[pin]
        problem = record['problemType']
        for operand, field in [('a', 'dtype'), ('b', 'dtypeB')]:
            require(problem[operand + 'Type'] == types[row[field] or row['dtype']], (mid, operand))
        for layout in ('transA', 'transB'):
            require(row[layout] in ('T', 'N') and problem[layout] == (row[layout] == 'T'), (mid, layout))
        sizes = record['sizeMapping']
        if 'non_tensile_kernel' in row['tags']:
            require(pin == 10793 and record['kernelName'].startswith('wvSplitK_') and sizes['staggerU'] == 0,
                    (mid, 'custom'))
        else:
            tile = [int(row[key]) for key in ('MT0', 'MT1', 'DU')]
            require(tile == sizes['macroTile'][:2] + [sizes['depthU']], (mid, 'tile'))
            for field, name in [('SU', 'staggerU'), ('shift', 'staggerStrideShift'), ('mapping', 'staggerUMapping')]:
                require(int(row[field]) == sizes[name], (mid, field))
        found[mid] = index[pin]
    print('reference maps agree', len(index), 'labels', len(found), 'missing', len(rdna) - len(found),
          'custom', index[10793])
    return found


def identity(model, row):
    before, _, errors = model.apply_edit(cell_of(row, False), model.parse_edit(row['base_edit']))
    after, _, refused = model.apply_edit(before, model.parse_edit(row['edit']))
    require(not errors and not refused, row['mid'])
    start, end = [list(model.final_action(state)) for state in (before, after)]
    start[3] = end[3] = None
    return start == end


def report(model, snapshot, libraries):
    frames = defaultdict(dict)
    with redirect_stdout(io.StringIO()):
        rows, held = audit(snapshot, model, frames)
    rdna = [row for row in rows.values() if row['arch'] == 'gfx1201' and row['usable']]
    labels = identities(libraries, rdna)
    groups = defaultdict(list)
    by_family = defaultdict(Counter)
    for name, column, test in partitions(rows):
        if column != 'loco':
            continue
        candidates, _, _ = split(rows, name, test)
        training = [row for row in candidates if row['trainable']]
        require({row['problem'] for row in training}.isdisjoint(row['problem'] for row in test.values()), name)
        seen = {labels[row['mid']] for row in training if row['mid'] in labels}
        pinned = {labels[row['mid']] for row in training if row['mid'] in labels and row['selection'] == 'pinned'}
        for mid, row in test.items():
            if row['arch'] != 'gfx1201' or not row['usable']:
                continue
            group = 'unknown' if mid not in labels else 'seen' if labels[mid] in seen else 'not-in-labels'
            by_family[row['family']][group] += 1
            control = identity(model, row)
            groups['all', group].append((row, control))
            if row['family'] == 'kernel_substitution' or 'null_failed' in row['tags'] or control:
                continue
            groups['changed-clean', group].append((row, control))
            if row['selection'] == 'pinned':
                groups['changed-clean-pinned', 'seen' if labels[mid] in pinned else 'not-in-labels'].append((row, control))
    require(sum(sum(counts.values()) for counts in by_family.values()) == len(rdna) == 832, 'test coverage')
    for family, counts in sorted(by_family.items()):
        print(family, 'seen/not-in-labels/unknown', *(counts[key] for key in ('seen', 'not-in-labels', 'unknown')))
    for key, members in sorted(groups.items()):
        errors = []
        for row, _ in members:
            mid = row['mid']
            gated = frames['loco', 'structure'][mid][1]
            estimates = (held['structure'][mid], held['anchored'][mid], gated, 0.)
            errors.append(tuple(abs(value - row['y']) for value in estimates))
        print(*key, 'rows/problems/labels/identity', len(members), len({row['problem'] for row, _ in members}),
              len({labels[row['mid']] for row, _ in members if row['mid'] in labels}), sum(flag for _, flag in members),
              'structure/anchored/gated-structure/zero', *(round(median(field), 6) for field in zip(*errors, strict=True)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('libraries', type=Path, nargs=2)
    args = parser.parse_args()
    source = Snapshot(args.revision)
    with load(source) as graph:
        report(graph, source, args.libraries)
