#!/usr/bin/env python3
"""Usage: python3 -B tools/review9_gate.py {079c535fa8f,50ee0fae9f2,f3c9ea955e3} [DATA] (offline gates)."""

from collections import Counter, defaultdict
import json
from pathlib import Path
import sys

from review9_forecast import blob, encoded, load, load_c, packets, require, sha


def seal(commit, prefix=''):
    path = f'graph/perfwave9/{prefix}freeze.json'
    raw = blob(commit, path)
    manifest = json.loads(raw)
    registry = json.loads(blob(commit, 'orchestration/ledger/frozen.json'))
    require(sha(raw) == registry['polymorphic-tensile/' + path]['sha256'], path)
    for name, expected in manifest['staged'].items():
        require(sha(blob(commit, name)) == expected, name)
    print('seal', sha(raw), registry['polymorphic-tensile/' + path]['time'])
    return manifest


def check_case(row, lines, expected, pairs=(), variants=None):
    arms = {arm for arm, post in expected if not post}
    bindings, gates, calls, seen = set(), set(), set(), set()
    failures = 0
    for line in lines:
        tag, arm, *fields = line.split()
        if tag in ('PAIR', 'SLOT') and pairs:
            continue
        require(arm in arms, line)
        if tag in ('BIND', 'PICK', 'EDIT'):
            index, uid, symbol = fields
            target = row if not variants else variants[{'L': 'Q', 'V': 'W'}.get(arm, arm)]
            require(tag == 'BIND' or tag == ('EDIT' if variants and arm != 'A' else 'PICK'), line)
            require((tag, arm) not in bindings and (int(index), encoded(int(uid)), symbol)
                    == (target['index'], target['uid'], target['symbol']), line)
            bindings.add((tag, arm))
        if tag == 'PACK':
            post, symbol, image, grid, width = fields
            key = arm, int(post)
            packet = expected[key]
            require(key not in seen and (int(grid), int(width), symbol, image) == (*packet[3:6], sha(packet[6])), line)
            seen.add(key)
        if tag == 'GATE':
            pattern, status, checksum, again, repeat, passed = map(int, fields)
            require((arm, pattern) not in gates and 0 <= pattern <= 3 and passed == 1
                    and status == again and checksum == repeat, line)
            require(status == 8 or (status == 10 and pattern in (1, 2) and arm not in 'SRTU'
                                    and not (pattern == 2 and arm in 'CD')), line)
            failures += status == 10
            gates.add((arm, pattern))
        if tag == 'CALLS':
            total = 8 + 833 * sum(arm in pair for pair in pairs)
            require(arm not in calls and list(map(int, fields)) == [total, total if (arm, 1) in expected else 0], line)
            calls.add(arm)
    require(len(gates) == 4 * len(arms) == 2 * len(bindings) and calls == arms and seen == expected.keys(), row['id'])
    return Counter(arms=len(arms), gates=len(gates), unprotected_mismatches=failures)


def main(commit, data=Path.home() / 'pt-data/codex-perfwave9'):
    data = Path(data)
    lane = {'50ee0fae9f2': 'c', 'f3c9ea955e3': 'd', '079c535fa8f': ''}[commit[:11]]
    prefix = lane + '-' if lane else ''
    folder = data / (lane + 'gates')
    manifest = seal(commit, prefix)
    gate = blob(commit, f'graph/perfwave9/{prefix or "dp-"}gate.json')
    require(sha(gate) == manifest['gate_sha256'], 'gate hash')
    report = json.loads(gate)
    plan, prices, work = load_c(commit, lane) if lane else load(commit)
    by_case = defaultdict(dict)
    for (key, arm, post), item in packets(data / (prefix + 'packed.tsv'), prices, work).items():
        by_case[key][arm, post] = item
    expected = {row['id']: row for row in plan['rows']}
    for group, cases in manifest['admit'].items():
        require(sorted(cases) == sorted(key for key, job in work['jobs'].items() if job['tranche'] == group), group)
    counts = Counter()
    for name, batch in report['batches'].items():
        raw = (folder / (name + '.out')).read_bytes()
        require(sha(raw) == batch['stdout'] and not (folder / (name + '.err')).read_bytes(), name)
        lines = iter(raw.decode().splitlines())
        require(next(lines).startswith('DEVICE gfx942 304 '), name)
        for header in lines:
            tag, key = header.split()
            require(tag == 'CASE', header)
            segment = list(iter(lambda: next(lines), 'END ' + key))
            counts.update(check_case(expected.pop(key), segment, by_case.pop(key)))
    require(not expected and not by_case, 'missing evidence')
    print('batches', len(report['batches']), counts)


if __name__ == '__main__':
    main(*sys.argv[1:])
