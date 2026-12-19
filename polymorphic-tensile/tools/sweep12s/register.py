#!/usr/bin/env python3
"""Usage: git fetch origin; tools/cover11/cpu.sh python3 -B -m sweep12s.register S01 [--write|--check]."""

import argparse
from collections import Counter, defaultdict, deque
from pathlib import Path
import re
import subprocess

from eval12 import history, plan, preflight, screen, sg2
from graph_origami.evidence import ROOT, git, parse, require, sha, verified
from perfwave9.panel import compact, save, uid_number
from sk11 import fresh


OUT = ROOT / 'graph/codex-sweep12s'
DATA = Path.home() / 'pt-data/codex-sweep12s'
OWN = 'origin/pt/codex-sweep12s'
PEER = 'origin/pt/codex-sweep12p'
LIMIT, CAP = 1200, 80
CONTRACT = dict(scope='Single pinned Slurm node; P1 protected GSU edits; SHA256(logic_file)[0] in 8..f',
                primary='P1 minus zero; all first passes including unresolved', pass_iff='upper < 0',
                secondary='F0 and zero; strict sign hits, all-call precision, recall, class and file descriptive')


def path(group, suffix):
    require(re.fullmatch('S[0-9]{2,3}', group), 'bad cohort')
    return OUT / (group.lower() + '-' + suffix)


def closure(group, check):
    blocked, entries, manifests, proof = history.history(['SG', 'ST', 'LK', 'FB', 'K2'])
    reserved = [row for panel in screen.ORDER for _, row in screen.reserved(panel)]
    raw = sg2.PRIVATE.read_bytes()
    require(sha(raw) == parse(verified(sg2.OUT, 'HEAD'))['sha256'] and len(reserved) == 5021, 'reservation drift')
    fresh.include(blocked, reserved + parse(raw))
    proof.update(E4=len(reserved), SG2=sha(raw), plans={}, tips={})
    proof['path_bytes'] = 'UTF-8, unchanged graph/eval10/l-census.json files key, no newline'
    for ref in (OWN, PEER, 'origin/pt/codex-cov12', 'origin/pt/codex-cov12b', 'origin/pt/codex-eval12'):
        tip = proof['tips'][ref] = git('rev-parse', ref)
        if ref.endswith('codex-eval12'):
            for suffix in ('*-plan.json', '*-reserve.json', 'reservations.json'):
                names = git('ls-tree', '-r', '--name-only', tip, '--', 'polymorphic-tensile/graph/eval12').splitlines()
                current = {ROOT.parent / name for name in names if Path(name).match(suffix)}
                require(current == set(history.OUT.glob(suffix)), 'review new eval12 input')
                for source in current:
                    verified(source, tip)
            continue
        directory = 'polymorphic-tensile/graph/' + ref.split('/')[-1]
        if ref.endswith('codex-cov12'):
            git('merge-base', '--is-ancestor', '5ca61fe8003', tip)
            catalog = directory + '/eq-aliases.json'
            data = subprocess.check_output(['git', 'show', f'{tip}:{catalog}'], cwd=ROOT.parent)
            require(sha(data) == 'cd85613f0ffe2b541872244ef6325fd09f958eeb0e83e2b5f62e3abea6262e1d', 'C16 catalog drift')
            entries.extend(parse(data))
            proof['C16'] = dict(catalog=catalog, sha256=sha(data), controls=0)
            catalog = directory + '/b0-aliases.json'
            data = subprocess.check_output(['git', 'show', f'{tip}:{catalog}'], cwd=ROOT.parent)
            entries.extend(parse(data))
            digest = sha(compact(entries))
            require(len(entries) == 172011 and digest == '3557f074c462eddfb7809191b113aad7530d9148541a71122f9ed9179e5a0640',
                    'C19 joint directory drift')
            proof['C19'] = dict(catalog=catalog, sha256=sha(data), joint_sha256=digest, entries=len(entries))
        if ref.endswith('codex-cov12b'):
            data = subprocess.check_output(['git', 'show', f'{tip}:{directory}/aliases.json'], cwd=ROOT.parent)
            require(sha(data) == proof['C19']['sha256'], 'B0 catalog changed')
        for name in git('ls-tree', '-r', '--name-only', tip, '--', directory).splitlines():
            if not name.endswith('.json') or not any(key in Path(name).name for key in ('plan', 'reserv', 'control', 'proof')):
                continue
            if check and ROOT.parent / name == path(group, 'plan.json'):
                continue
            data = subprocess.check_output(['git', 'show', f'{tip}:{name}'], cwd=ROOT.parent)
            rows = parse(data)['rows']
            if ref.endswith('codex-cov12') and Path(name).name in ('eqf-plan.json', 'eqs-plan.json'):
                proof['C16']['controls'] += len(rows)
            fresh.include(blocked, rows)
            proof['plans'][name] = sha(data)
    require(proof['C16']['controls'] == 7, 'missing C16 controls')
    fresh.close(blocked, entries)
    proof['after'] = history.digest({key: blocked[key] for key in fresh.packets.KEYS})
    return blocked, entries, manifests, proof


def draw(options, aliases, covered, seed, wire='x1'):
    def rank(value):
        return sha(compact([seed, value]))

    buckets = defaultdict(lambda: defaultdict(list))
    for row in options:
        cell = '/'.join([row['noise_cell'], row['cell']['dtype'], row['cell']['dtypeB'], row['out']])
        buckets[row['logic_file']][cell].append(row)
    used, shapes, selected, totals = set(), set(), [], Counter()
    for already in (False, True):
        files = deque(sorted((name for name in buckets if (name in covered) == already), key=rank))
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
                    selected.append(dict(candidate, stratum=key, wire=wire))
                    totals[name] += 1
                    shapes.add(candidate['problem'])
                    used.add(alias)
                    break
            if queue and totals[name] < CAP:
                files.append(name)
    return selected


def register(group, write, check):
    target = path(group, 'plan.json')
    number = int(group[1:])
    seed = 12200 + number
    wire = 'x3f' if number >= 7 else 'x1'
    blocked, entries, manifests, proof = closure(group, check)
    if check:
        rows = parse(verified(target, proof['tips'][OWN]))['rows']
        print(proof['tips'], proof['after'], history.check(rows, blocked, entries))
        return
    require(not target.exists(), 'already registered')
    base = verified(history.OUT / 'mi300x-coverage.json', 'HEAD')
    covered = parse(base)['files']
    if group == 'S05':
        from sweep12s import x3eq
        rows = [row for wire in x3eq.WIRES for row in x3eq.shard(wire)]
        proof.update(C20=git('rev-parse', x3eq.PIN), supply={wire: x3eq.supply(wire)[1] for wire in x3eq.WIRES},
                     order='All Slurm C20 rows, Float then packed in frozen offer order. No padding or redraw.')
    elif group == 'S02':
        from sweep12s import physical
        rows, offer, manifest = physical.supply()
        shard = parse(physical.blob('graph/codex-cov12/x1f-s.json'))
        require(len(shard) == 2374, 'wrong Slurm handback')
    else:
        require(int(group[1:]) >= 3, 'expected post-handback panel')
        proof['handback'] = git('rev-parse', '2bf65682cc2')
        git('merge-base', '--is-ancestor', proof['handback'], proof['tips'][PEER])
        _, rows = preflight.load(wire, 'd27')
    leads = [row for row in rows if sha(row['logic_file'].encode())[0] in '89abcdef' and fresh.fresh(row, blocked)]
    if group == 'S05':
        require(len(leads) == 12 and len({row['logic_file'] for row in leads}) == 3, 'C20 conflict; withhold')
        selected = leads
    else:
        selected = draw(leads, screen.components(entries), covered, seed, wire)
    if wire == 'x3f':
        require(all(row['release'] == 'Single' and (row['ga'], row['natural'], row['parts']) == (2, 1, 2)
                    and row['cell']['dtype'] == row['cell']['dtypeB'] == row['out'] == 'f32'
                    for row in selected), 'non-FB regime; review separately')
        proof.update(D28b=git('rev-parse', '44482ee7eec'), optional_fabric=plan.FABRIC)
    if group == 'S02':
        proof.update(C9=git('rev-parse', physical.PIN), physical_manifest=manifest, allocation='X1-F',
                     physical_eligible=len(leads), withheld=len(shard) - len(leads))
        for row in selected:
            row['stratum'] = 'X1-F/' + row['stratum']
    print(group, len(leads), 'leads;', len(selected), 'selected;', len({row['logic_file'] for row in selected}), 'files', flush=True)
    require(len(selected) >= 8, 'insufficient rows')
    proof.update(coverage=sha(base), cap=CAP, limit=LIMIT, eligible=len(leads),
                 rule=proof.get('order', 'uncovered first, file then GA/direction/dtype round robin, SHA256([seed,key])'),
                 ordered_ids=sha(compact([row['id'] for row in selected])))
    plan.EXTENSIONS[group] = list(dict.fromkeys(row['wire'] for row in selected))
    plan.CONTRACTS[group] = (dict(CONTRACT, price='C20 X3 Equality, GA2 1->2, P1 F0 vs zero')
                             if group == 'S05' else CONTRACT)
    if wire == 'x3f':
        plan.CONTRACTS[group] = dict(CONTRACT, price='GridBased Single f32 GA2 1->2, P1 F2+GA3 vs zero',
                                     D28b='optional frozen F2+GA3+fabric minus F2+GA3, seed 12296 at D19 cut')
    screen.SEEDS[group] = seed
    result = plan.register(group, [], False, (blocked, entries, manifests, proof, selected))
    if group == 'S02':
        require(all(offer['packet_hashes'][case] == job['packets_sha256'] for case, job in
                    parse(result['jobs.json'])['jobs'].items()), 'C9 packet drift')
    require(max(map(len, result.values())) < 5_000_000, 'oversized registration')
    for suffix, data in result.items():
        if write:
            OUT.mkdir(exist_ok=True)
            save(path(group, suffix), data, True)
        print(suffix, len(data), sha(data))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('group')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--write', action='store_true')
    mode.add_argument('--check', action='store_true')
    args = parser.parse_args()
    register(args.group, args.write, args.check)
