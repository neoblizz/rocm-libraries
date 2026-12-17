#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m perfwave9.panel_d [--write]  # continue the C draw on CPU"""

import argparse
from collections import Counter

from detaxis.packet import uid_number
from detaxis.registry import expand
from graph_origami.evidence import encode, require, sha
from perfwave9.inventory import OUT, RELEASES
from perfwave9.panel import IDENTITY, compact, save, supported
from perfwave9.panel_c import LIMITS, QUOTA, SEED, choose, stratum, universe
from perfwave9.protocol import C_DIGEST, plan


PATH = OUT / 'd-plan.json'


def token(row, field):
    return str(uid_number(row[field])) if field == 'uid' else row[field]


def draw():
    prior, kernels, blocked, proof, counts, cells = universe()
    earlier = plan('C')
    prefix = choose(cells)
    replay = [row for group in sorted(cells) for row in prefix if stratum(row) == group]
    require(replay == earlier['rows'] and proof == earlier['history'] and counts == earlier['schedules'],
            'cannot continue a different draw')
    for row in prefix:
        for field in (*IDENTITY, 'macro'):
            blocked[field].add(token(row, field))
    expand(list(kernels.values()), blocked)
    proof['including_c'] = {key: len(values) for key, values in blocked.items()}
    proof['including_c_sha256'] = sha(encode({key: sorted(values) for key, values in blocked.items()}))
    proof['sha256']['graph/perfwave9/c-plan.json'] = C_DIGEST
    remaining, supply = {}, {}
    for group in ('GA2/g>1', 'GA2/g1'):
        pool = cells[group]
        remaining[group] = [row for row in pool if all(token(row, field) not in blocked[field] for field in IDENTITY)]
        supply[group] = dict(original_rows=len(pool), original_bodies=len({row['body'] for row in pool}),
                             eligible_rows=len(remaining[group]), eligible_bodies=len({row['body'] for row in remaining[group]}))
    require(supply['GA2/g>1']['eligible_bodies'] <= supply['GA2/g1']['eligible_bodies'], 'scarce cell changed')
    selected = choose(remaining, prefix)
    rows = [dict(row, novel_macro=row['macro'] not in blocked['macro'])
            for group in sorted(remaining) for row in selected if stratum(row) == group]
    occupied = {(field, token(row, field)) for row in rows for field in IDENTITY}
    for group in remaining:
        picks = [row for row in rows if stratum(row) == group]
        left = [row for row in remaining[group] if not any((field, token(row, field)) in occupied for field in IDENTITY)]
        require(len(picks) == QUOTA or not left, 'partial cell with further eligible keys')
        supply[group].update(selected=len(picks), novel=sum(row['novel_macro'] for row in picks),
                             remaining_bodies=len({row['body'] for row in left}))
    for field in (*IDENTITY, 'id'):
        keys = {token(row, field) for row in rows}
        excluded = blocked[field] if field != 'id' else {row['id'] for row in prior['rows'] + prefix}
        require(len(keys) == len(rows) and not keys.intersection(excluded), 'D overlap: ' + field)
    schedules = Counter(supported(item, blocked) or ('eligible' if item['recipe']['size']['globalAccumulation'] == 2
                        else 'non_ga2') for (release, _), item in kernels.items() if release in RELEASES)
    chosen = {row['uid']: kernels[row['release'], row['index']] for row in rows}
    for kernel in chosen.values():
        kernel.pop('aliases')
    return dict(schema='perfwave9/panel/1', cohort='D', seed=SEED, limits=LIMITS, history=proof, releases=prior['releases'],
                embargo='Independent frozen D forecast, committed release and timing start before 16:30 PST 2026-12-17',
                continuation='Replay C in full, keep seeded order, priority and per-cell counts, subtract C and all '
                             'aliases, GA2 only, g>1 first; novelty reported after C. No replacement or balancing down.',
                supply=supply, eligible_bodies={group: info['eligible_bodies'] for group, info in supply.items()},
                schedules=schedules, rows=rows, kernels=chosen)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    frame = draw()
    raw = compact(frame)
    save(PATH, raw, args.write)
    print(sha(raw), len(raw), frame['history']['including_c'])
    print(frame['supply'], frame['schedules'])
