#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m sweep12p.register P01 [--write]. Fetch origin first."""

import argparse
from collections import Counter, defaultdict, deque
import subprocess

from eval12 import history, plan, pool, preflight, screen, sg2
from graph_origami.evidence import ROOT, git, parse, require, sha, verified
from perfwave9.panel import compact, save, uid_number
from sk11 import fresh


CONTRACT = dict(scope='P1 protected batch-one GSU edits; pool only; SHA256(logic_file)[0] in 0..7',
                primary='P1 minus zero; all first passes including unresolved', pass_iff='upper < 0',
                secondary='F0 minus zero; sign hits, all-call precision, recall, class and file descriptive')
LIMIT, CAP = 1200, 80
PEER = 'origin/pt/codex-sweep12s'


def closure(group):
    blocked, entries, manifests, proof = history.history(['SG', 'ST', 'LK', 'FB', 'K2'])
    reserved = [row for panel in screen.ORDER for _, row in screen.reserved(panel)]
    raw = sg2.PRIVATE.read_bytes()
    require(sha(raw) == parse(verified(sg2.OUT, 'HEAD'))['sha256'] and len(reserved) == 5021, 'reservation drift')
    fresh.include(blocked, reserved + parse(raw))
    proof.update(E4=len(reserved), SG2=sha(raw), plans={})
    refs = [pool.branch(group)]
    if PEER in git('for-each-ref', '--format=%(refname:short)', 'refs/remotes/origin/pt').splitlines():
        refs.append(PEER)
    proof['tips'] = {ref: git('rev-parse', ref) for ref in refs}
    for ref, pin in proof['tips'].items():
        directory = 'polymorphic-tensile/graph/' + ref.split('/')[-1]
        for name in git('ls-tree', '-r', '--name-only', pin, '--', directory).splitlines():
            if not name.endswith(('-plan.json', '-reserve.json', '-reservations.json')):
                continue
            data = subprocess.check_output(['git', 'show', f'{pin}:{name}'], cwd=ROOT.parent)
            frame = parse(data)
            fresh.include(blocked, frame['rows'])
            proof['plans'][name] = sha(data)
    require(not pool.path(group, 'plan.json').exists(), 'already registered')
    fresh.close(blocked, entries)
    proof['after'] = history.digest({key: blocked[key] for key in fresh.packets.KEYS})
    return blocked, entries, manifests, proof


def cell(row):
    return '/'.join([row['noise_cell'], row['cell']['dtype'], row['cell']['dtypeB'], row['out']])


def draw(options, aliases, covered, seed):
    def rank(value):
        return sha(compact([seed, value]))

    buckets = defaultdict(lambda: defaultdict(list))
    for row in options:
        buckets[row['logic_file']][cell(row)].append(row)
    used, shapes, selected, totals = set(), set(), [], Counter()
    for covered_first in (False, True):
        files = deque(sorted((name for name in buckets if (name in covered) == covered_first), key=rank))
        queues = {name: deque(sorted(buckets[name], key=rank)) for name in files}
        for name in files:
            for rows in buckets[name].values():
                rows.sort(key=lambda row: rank(row['id']), reverse=True)
        while files and len(selected) < LIMIT:
            name = files.popleft()
            queue = queues[name]
            while queue:
                key = queue.popleft()
                bucket = buckets[name][key]
                candidate = bucket.pop()
                if bucket:
                    queue.append(key)
                alias = aliases[str(uid_number(candidate['uid']))]
                if alias not in used and candidate['problem'] not in shapes:
                    selected.append(dict(candidate, stratum=key, wire='x1'))
                    totals[name] += 1
                    shapes.add(candidate['problem'])
                    used.add(alias)
                    break
            if queue and totals[name] < CAP:
                files.append(name)
    return selected


def register(group, write):
    require(pool.sweep(group), 'expected P01 etc.')
    seed = 12100 + int(group[1:])
    blocked, entries, manifests, proof = closure(group)
    base = verified(history.OUT / 'mi300x-coverage.json', 'HEAD')
    covered = parse(base)['files']
    _, rows = preflight.load('x1', 'd27')
    leads = [row for row in rows if sha(row['logic_file'].encode())[0] in '01234567' and fresh.fresh(row, blocked)]
    selected = draw(leads, screen.components(entries), covered, seed)
    print(group, len(leads), 'leads;', len(selected), 'selected;', len({row['logic_file'] for row in selected}), 'files', flush=True)
    require(len(selected) >= 8, 'not enough supply for eight lanes')
    proof.update(coverage=sha(base), cap=CAP, limit=LIMIT, eligible=len(leads),
                 rule='uncovered first, file then GA/direction/dtype round robin, SHA256([seed,key])',
                 ordered_ids=sha(compact([row['id'] for row in selected])))
    plan.EXTENSIONS[group] = ['x1']
    plan.CONTRACTS[group] = CONTRACT
    screen.SEEDS[group] = seed
    result = plan.register(group, [], write, (blocked, entries, manifests, proof, selected))
    require(max(map(len, result.values())) < 5_000_000, 'oversized registration')
    for suffix, data in result.items():
        if write:
            target = pool.path(group, suffix)
            target.parent.mkdir(exist_ok=True)
            save(target, data, True)
        print(suffix, len(data), sha(data))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('group')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    register(args.group, args.write)
