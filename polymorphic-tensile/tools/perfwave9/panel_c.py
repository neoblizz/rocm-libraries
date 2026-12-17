#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m perfwave9.panel_c [--write]  # CPU only, embargoed"""

import argparse
from collections import Counter, defaultdict
import random

from detaxis.packet import uid_number
from detaxis.registry import expand
from graph_origami.evidence import encode, parse, require, sha
from perfwave9.inventory import HISTORY, OUT, RELEASES, load, tables
from perfwave9.panel import IDENTITY, candidates, compact, history, save, supported
from perfwave9.protocol import PANEL_DIGEST, plan
from perfwave9.queue_registry import REGISTRY


PATH = OUT / 'c-plan.json'
SEED = 9420917
QUOTA = 128
LIMITS = dict(max_dim=65536, allocation=640 << 20)


def stratum(row):
    return f"GA{row['ga']}/" + ('g1' if row['natural'] == 1 else 'g>1')


def exclusion(kernels, prior):
    blocked, proof = history(kernels)
    require(proof['closed_sha256'] == prior['history']['closed_sha256'], 'history changed')
    for row in prior['rows']:
        for field in (*IDENTITY, 'macro'):
            blocked[field].add(str(uid_number(row[field])) if field == 'uid' else row[field])
    expand(list(kernels.values()), blocked)
    proof['including_ab'] = {key: len(values) for key, values in blocked.items()}
    proof['sha256']['graph/perfwave9/plan.json'] = PANEL_DIGEST
    raw = REGISTRY.read_bytes()
    proof['sha256']['graph/perfwave9/sk-registry.json'] = sha(raw)
    for item in parse(raw)['rows'].values():
        for arm in item['arms'].values():
            blocked['uid'].add(str(uid_number(arm['uid'])))
            for field in ('symbol', 'body'):
                blocked[field].add(arm[field])
    expand(list(kernels.values()), blocked)
    proof['including_queue'] = {key: len(values) for key, values in blocked.items()}
    proof['including_queue_sha256'] = sha(encode({key: sorted(values) for key, values in blocked.items()}))
    return blocked, proof


def choose(cells, prefix=(), *, classify=stratum):
    seen, result, counts = set(), [], Counter()

    def keys(row):
        return [(field, row[field]) for field in ('band', 'size_class', 'macro', 'natural')]

    def priority(row):
        return (*(counts[key] for key in keys(row)), not row['novel_macro'], row['id'])

    for group in sorted(cells, key=lambda name: (len({row['body'] for row in cells[name]}), name)):
        counts.clear()
        for row in prefix:
            if classify(row) == group:
                counts.update(keys(row))
        pool = [row for row in cells[group] if not any((key, row[key]) in seen for key in IDENTITY)]
        for _ in range(QUOTA):
            if not pool:
                break
            row = min(pool, key=priority)
            result.append(row)
            counts.update(keys(row))
            seen.update((key, row[key]) for key in IDENTITY)
            pool = [option for option in pool if not any((key, option[key]) in seen for key in IDENTITY)]
    return result


def universe():
    prior = plan()
    rng = random.Random(SEED)
    kernels = {}
    for job in tables({**RELEASES, **HISTORY}):
        release, _, _ = job
        _, items, choices = load(job)
        del choices
        for index, item in items.items():
            require((release, index) not in kernels, 'duplicate release index')
            kernels[release, index] = item
    blocked, proof = exclusion(kernels, prior)
    cells, counts = defaultdict(list), Counter()
    for job in tables(RELEASES):
        header, items, choices = load(job)
        require(header == prior['releases'][job[0]]['tables'][job[2]], 'changed input')
        eligible = {}
        for index, item in items.items():
            reason = supported(item, blocked)
            counts[reason or 'eligible'] += 1
            if not reason:
                eligible[index] = item
        for row in candidates(eligible, choices, blocked, rng, **LIMITS):
            row['id'] = 'pw9-' + sha(compact([SEED, row['uid'], row['problem']]))[:16]
            cells[stratum(row)].append(row)
    return prior, kernels, blocked, proof, counts, cells


def draw():
    prior, kernels, blocked, proof, counts, cells = universe()
    available = {group: len({row['body'] for row in pool}) for group, pool in cells.items()}
    print('candidate bodies before within-C dedup', available, counts, flush=True)
    rows = choose(cells)
    print('draw', len(rows), Counter(map(stratum, rows)), Counter(row['novel_macro'] for row in rows), flush=True)
    require(len(cells) == 4 and min(Counter(map(stratum, rows)).values()) >= 100, 'insufficient held-out support')
    quota = min(Counter(map(stratum, rows)).values())
    rows = [row for group in sorted(cells) for row in [item for item in rows if stratum(item) == group][:quota]]
    for field in (*IDENTITY, 'id'):
        values = {str(uid_number(row[field])) if field == 'uid' else row[field] for row in rows}
        excluded = blocked[field] if field != 'id' else {row['id'] for row in prior['rows']}
        require(len(values) == len(rows) and not values.intersection(excluded), 'C overlap: ' + field)
    chosen = {row['uid']: kernels[row['release'], row['index']] for row in rows}
    for kernel in chosen.values():
        kernel.pop('aliases')
    return dict(schema='perfwave9/panel/1', cohort='C', seed=SEED, limits=LIMITS, history=proof, releases=prior['releases'],
                embargo='No timing without an independent published forecast for exactly C by 17:00 PST on 2026-12-17',
                eligible_bodies=available, schedules=counts, rows=rows, kernels=chosen)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    frame = draw()
    raw = compact(frame)
    save(PATH, raw, args.write)
    print(sha(raw), len(raw), frame['history']['including_queue'])
