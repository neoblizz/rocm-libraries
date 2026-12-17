#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m perfwave9.panel_e [--write]  # phase 10 registration only"""

import argparse
from collections import Counter

from graph_origami.evidence import require, sha
from perfwave9.inventory import OUT
from perfwave9.panel import compact, save
from perfwave9.panel_c import LIMITS, QUOTA, SEED
from perfwave9.panel_d import after_c, continue_draw, crosswalk, extend_history


PATH = OUT / 'e-plan.json'
SPLITS = (1, 2, 4, 8)


def exact_cell(row):
    return f"GA{row['ga']}/g{row['natural']}"


def draw():
    prior, kernels, blocked, proof, cells, prefix = after_c()
    prefix.extend(extend_history('D', kernels, blocked, proof)['rows'])
    pools = {f'GA3/g{split}': [] for split in SPLITS}
    ignored = Counter()
    for name in ('GA3/g1', 'GA3/g>1'):
        for row in cells[name]:
            group = exact_cell(row)
            if group in pools:
                pools[group].append(row)
            else:
                ignored[group] += 1
    rows, supply = continue_draw(pools, blocked, prefix, classify=exact_cell)
    require(all(row['ga'] == 3 and row['natural'] in SPLITS and row['parts'] == (2 if row['natural'] == 1 else 1)
                for row in rows), 'wrong inline reduction regime')
    chosen, schedules = crosswalk(rows, kernels, blocked, prior['rows'] + prefix, 3)
    order = sorted(supply, key=lambda group: (supply[group]['eligible_bodies'], group))
    return dict(schema='perfwave9/panel/1', cohort='E', seed=SEED, limits=LIMITS, history=proof, releases=prior['releases'],
                embargo='Phase 10 GA3 holdout. Registration only; no pricing, launches or timing in phase 9.',
                continuation='Replay C stream, close C and D aliases. Keep original priority, prefix counts within '
                             'exact natural g and original seeded tie order. Report novelty after D. No replacement.',
                quota=QUOTA, selection_order=order, other_original_rows=ignored, supply=supply,
                eligible_bodies={group: info['eligible_bodies'] for group, info in supply.items()},
                schedules=schedules, rows=rows, kernels=chosen)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    frame = draw()
    raw = compact(frame)
    save(PATH, raw, args.write)
    print(sha(raw), len(raw), frame['history']['including_d'])
    print(frame['schedules'], frame['selection_order'], frame['supply'], frame['other_original_rows'])
