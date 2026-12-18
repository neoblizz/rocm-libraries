#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m eval12.sg2 [--write]. D12 reservation only, before Fp8+W."""

import argparse
from collections import Counter, defaultdict, deque

from eval12 import preflight, screen
from eval12.history import DATA, check, digest, history, path
from graph_origami.evidence import parse, require, sha, verified
from perfwave9.panel import compact, save, uid_number
from sk11 import fresh


SEED = 9421206
OUT = path('SG2', 'reserve.json')
PRIVATE = DATA / 'reserve-sg2.json'
BYTES = dict(fp8=1, bf8=1, f16=2, bf16=2, f32=4)


def stratum(row):
    cell = row['cell']
    require(row['natural'] == cell['GSU'] and row['parts'] == 1 and row['ga'] == 3, 'wrong SG2 direction')
    return f"{row['natural']}/{cell['MT0']}x{cell['MT1']}/{BYTES[row['out']]}"


def draw(rows, aliases):
    strata = defaultdict(list)
    for row in rows:
        strata[stratum(row)].append(row)
    for bucket in strata.values():
        bucket.sort(key=lambda row: sha(compact([SEED, row['id']])), reverse=True)
    queue = deque(sorted(strata, key=lambda name: sha(compact([SEED, name]))))
    result, used, problems = [], set(), set()
    while queue and len(result) < 1000:
        name = queue.popleft()
        bucket = strata[name]
        while bucket:
            row = bucket.pop()
            key = aliases[str(uid_number(row['uid']))]
            if key not in used and row['problem'] not in problems:
                used.add(key)
                problems.add(row['problem'])
                result.append(row)
                break
        if bucket:
            queue.append(name)
    return result


def reserve():
    blocked, entries, _, proof = history()
    earlier = [row for group in screen.ORDER for _, row in screen.reserved(group)]
    require(len(earlier) == 5021, 'incomplete E4 exclusion')
    fresh.include(blocked, earlier)
    fresh.close(blocked, entries)
    report, leads = preflight.load('x1', 'd27')
    require(sha(compact(report)) == sha(verified(path('x1', 'd27.json'), 'HEAD')), 'changed D27 leads')
    supply = [row for row in leads if row['ga'] == 3 and row['natural'] > 1 and fresh.fresh(row, blocked)]
    selected = draw(supply, screen.components(entries))
    evidence = check(selected, blocked, entries)
    raw = compact(selected)
    PRIVATE.write_bytes(raw)
    return dict(schema='eval12/sg2-reservation/1', status='reservation only; no forecasts, live gates or timing',
                seed=SEED, cap=1000, axes=['serialized natural GSU', 'MT0xMT1', 'D storage bytes'],
                prior=proof, reserve_sha256=sha(verified(screen.RECEIPT, 'HEAD')), prior_n=len(earlier),
                closure=digest({key: blocked[key] for key in fresh.packets.KEYS}), d27=sha(compact(report)),
                leads=len(supply), lead_bodies=len({row['body'] for row in supply}), eligible=Counter(map(stratum, supply)),
                selected=Counter(map(stratum, selected)), n=len(selected), files=len({row['logic_file'] for row in selected}),
                ordered_ids=sha(compact([row['id'] for row in selected])), sha256=sha(raw), **evidence)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    result = reserve()
    save(OUT, compact(result), parser.parse_args().write)
    print(result['leads'], result['lead_bodies'], result['n'], result['files'], result['ordered_ids'], result['hits'])
