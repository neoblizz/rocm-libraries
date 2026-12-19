#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m sweep12p.register P01 [--write]. Fetch origin first."""

import argparse
from collections import Counter, defaultdict, deque
import subprocess

from eval12 import history, plan, pool, preflight, screen, sg2
from graph_origami.evidence import ROOT, git, parse, require, sha, verified
from perfwave9.panel import compact, save, uid_number
from sk11 import fresh
from sweep12p import b1, equality, joint, physical, preflight as x2, transfer, x3eq


CONTRACT = dict(scope='P1 protected batch-one GSU edits; pool only; SHA256(logic_file)[0] in 0..7',
                primary='P1 minus zero; all first passes including unresolved', pass_iff='upper < 0',
                secondary='F0 minus zero; sign hits, all-call precision, recall, class and file descriptive')
LIMIT, CAP = 2050, 160
PEER = 'origin/pt/codex-sweep12s'
RELEASE = 'ce9e73739f5'
DIGITS = '01234567'


def contract(group):
    if int(group[1:]) < 3:
        return CONTRACT
    terms = dict(CONTRACT, D19='F2+GA3 minus Fp8 on GA3 additions with S F0 >= 262144 cycles; batch and cumulative in plan order')
    if int(group[1:]) >= 5:
        terms.update(scope='P1 protected batch-one GSU edits; pool only; SHA256(census path UTF-8)[0] in 0..b per S3',
                     D19='X1 scalar fp8 GA3 1->2 only, S F0 >=262144 cycles; descriptive at n>=10; R50 at 15:00 PST')
    if int(group[1:]) >= 7:
        terms['scope'] = 'P1 protected batch-one GSU edits; pool only; 0..f per S3/S4/S6, S01 remains excluded'
    if int(group[1:]) >= 11:
        terms['scope'] = 'P1 protected batch-one GSU edits; pool only; 0..7 after S02 handback'
    if group == 'P15':
        terms['scope'] = 'C20 packed X3 Equality, 0..7, GA2 1->2, P1 F0 vs zero, pool only'
    if group == 'P17':
        terms.update(scope='B8 GA2 1->2, Half E + ReLU, P1 F0+E vs zero on pool lanes 4–6; S32 handoff',
                     limitation='Three bodies only; paired interval resamples observed support only')
    if group == 'P18':
        terms.update(scope='D30 exact revoked S07 transfer, 160 X3f GA2 additions on pool lanes 1–5',
                     source='S07 no Slurm dispatch; no D28b, D29b or D19 evidence')
    if group in ('P16', 'P19', 'P20'):
        scope = {'P16': 'B1 full FNUZ Equality, digit 3, GA2 1->2, P1 F0 vs zero; pool lane 0 only',
                 'P19': 'B9 Half gradient B, NN K1023 digit b via S32, GA2 1->2, P1 F0+B vs zero; pool lane 0 only',
                 'P20': 'B3 FNUZ Equality F bounds, digit b via S29, GA2 1->2, P1 F0 vs zero; pool lane 0 only'}[group]
        terms.update(scope=scope,
                     singleton=True, primary='descriptive point only: first-pass absolute log error P1 minus zero',
                     pass_iff=None, secondary='no independent floor: resolution, sign, rank and inference unavailable')
    return terms


def closure(group, recheck=()):
    blocked, entries, manifests, proof = history.history(['SG', 'ST', 'LK', 'FB', 'K2'])
    reserved = [row for panel in screen.ORDER for _, row in screen.reserved(panel)]
    raw = sg2.PRIVATE.read_bytes()
    require(sha(raw) == parse(verified(sg2.OUT, 'HEAD'))['sha256'] and len(reserved) == 5021, 'reservation drift')
    fresh.include(blocked, reserved if group == 'SG2' else reserved + parse(raw))
    proof.update(E4=len(reserved), SG2=sha(raw), plans={})
    refs = [pool.branch(group), PEER, 'origin/pt/codex-cov12', 'origin/pt/codex-cov12b', pool.OWN]
    proof['tips'] = {ref: git('rev-parse', ref) for ref in refs}
    git('merge-base', '--is-ancestor', RELEASE, proof['tips'][PEER])
    proof['release'] = git('rev-parse', RELEASE)
    git('merge-base', '--is-ancestor', 'c5ddf39cd5f', proof['tips'][PEER])
    proof['S6'] = git('rev-parse', 'c5ddf39cd5f')
    for ref, pin in proof['tips'].items():
        directory = 'polymorphic-tensile/graph/' + ('eval12' if ref == pool.OWN else ref.split('/')[-1])
        for name in git('ls-tree', '-r', '--name-only', pin, '--', directory).splitlines():
            base = name.split('/')[-1]
            if ref == pool.OWN and base in ('reservations.json', 'sg2-reserve.json'):
                verified(history.OUT / base, pin)
                continue
            if not name.endswith('.json') or not any(token in base for token in ('plan', 'reserv', 'control', 'proof')):
                continue
            data = subprocess.check_output(['git', 'show', f'{pin}:{name}'], cwd=ROOT.parent)
            if ref == pool.branch(group) and base in {panel.lower() + '-plan.json' for panel in recheck}:
                require(data == (ROOT.parent / name).read_bytes(), 'changed registration')
                continue
            frame = parse(data)
            if group == 'P18' and ref == PEER and name == transfer.ROOT + 'plan.json':
                source, proof['D30'] = transfer.intake(pin)
                require(frame == source, 'not exact S07')
                continue
            fresh.include(blocked, frame['rows'])
            proof['plans'][name] = sha(data)
    require(recheck or not pool.path(group, 'plan.json').exists(), 'already registered')
    joint.extend(blocked, entries, proof)
    proof['after'] = history.digest({key: blocked[key] for key in fresh.packets.KEYS})
    return blocked, entries, manifests, proof


def check(groups, write):
    blocked, entries, _, proof = closure(groups[0], groups)
    plans = {group: verified(pool.path(group, 'plan.json'), proof['tips'][pool.branch(group)]) for group in groups}
    rows = [row for raw in plans.values() for row in parse(raw)['rows']]
    files = parse(verified(ROOT / 'graph/eval10/l-census.json', history.BASE))['files']
    if 'SG2' in plans:
        from sweep12p.sign import reserve
        require(groups == ['SG2'] and rows == reserve(), 'changed SG2 population')
    if 'P18' in plans:
        source, _ = transfer.intake(proof['tips'][PEER])
        require(groups == ['P18'] and rows == source['rows'] and parse(plans['P18'])['replicate'] == source['replicate'],
                'P18 must contain only the complete transfer')
    if 'P17' in plans:
        from sweep12p.auxiliary import intake
        offered, source = intake(proof)
        require(groups == ['P17'] and rows == offered and parse(plans['P17'])['history']['B8'] == source, 'B8 drift')
    if 'P19' in plans:
        from sweep12p.gradient import intake
        offered, source = intake(proof)
        require(groups == ['P19'] and rows == offered and parse(plans['P19'])['history']['B9'] == source, 'B9 drift')
    if 'P20' in plans:
        offered, source = b1.intake(proof)
        require(groups == ['P20'] and rows == offered and parse(plans['P20'])['history']['S29'] == source, 'S29 drift')
    require(all(row['logic_file'] in files and (group in ('SG2', 'P17', 'P18', 'P19', 'P20') or int(group[1:]) < 11 or owns(row))
                for group, raw in plans.items() for row in parse(raw)['rows']),
            'partition drift')
    proof.update(joint=history.check(rows, blocked, entries), n=len(rows),
                 path_bytes='UTF-8 census file key unchanged; ' + {'P18': 'D30 exact S07, not a new draw',
                    'P17': 'B8 incl. digit a via S32', 'P19': 'B9 digit b via S32',
                    'P20': 'B3 digit b via S29'}.get(groups[0], 'sha256 first nibble 0..7 from P11'),
                 ratified={group: sha(raw) for group, raw in plans.items()})
    if write:
        save(pool.path(groups[0], 'd18.json'), compact(proof), True)
    print(proof['n'], proof['joint'], proof['tips'])


def cell(row):
    return '/'.join([row['noise_cell'], row['cell']['dtype'], row['cell']['dtypeB'], row['out']])


def owns(row):
    digit = sha(row['logic_file'].encode())[0]
    return digit in DIGITS


def remaining(blocked, entries, aliases, chosen):
    excluded = {key: values.copy() for key, values in blocked.items()}
    fresh.include(excluded, chosen)
    fresh.close(excluded, entries)
    counts = {}
    for extension in ('x1', 'x1f', 'x2g', 'x2i', 'x2v', 'x3f', 'x3s', 'x4t', 'x4p', 'x4m'):
        stage = 'd27' if extension in preflight.WIRES else 'census'
        if extension == 'x1f':
            raw = physical.supply()[0]
            stage = 'd27'
        elif extension in ('x2i', 'x2v'):
            raw = x2.load(extension)[1]
            stage = 'd27'
        else:
            raw = preflight.load(extension, stage)[1]
        leads = [row for row in raw if sha(row['logic_file'].encode())[0] in DIGITS and fresh.fresh(row, excluded)]
        counts[extension] = dict(stage=stage, leads=len(leads), files=len({row['logic_file'] for row in leads}),
                                 components=len({aliases[str(uid_number(row['uid']))] for row in leads}),
                                 problems=len({row['problem'] for row in leads}))
    return counts


def draw(options, aliases, covered, seed, wire='x1'):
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
                    selected.append(dict(candidate, stratum=key, wire=wire))
                    totals[name] += 1
                    shapes.add(candidate['problem'])
                    used.add(alias)
                    break
            if queue and totals[name] < CAP:
                files.append(name)
    return selected


def register(group, write):
    if group == 'SG2':
        from sweep12p.sign import registration
        return registration(closure(group), write)
    require(pool.sweep(group), 'expected P01 etc.')
    seed = 12100 + int(group[1:])
    blocked, entries, manifests, proof = closure(group)
    base = verified(history.OUT / 'mi300x-coverage.json', 'HEAD')
    if group in ('P17', 'P19', 'P20'):
        from sweep12p import auxiliary, gradient
        if group == 'P17':
            selected, proof['B8'] = auxiliary.intake(proof)
            rule = 'Both B8 offers in Half then FNUZ file order; no substitutions'
        elif group == 'P19':
            selected, proof['B9'] = gradient.intake(proof)
            rule = 'Only B9 NN K1023 nominee, S32 handoff; no substitutions'
        else:
            selected, proof['S29'] = b1.intake(proof)
            proof['supply'] = proof['S29']['supply']
            rule = 'Only B3 allocation_bound nominee, S29 handoff; no substitutions'
        proof.update(coverage=sha(base), remaining={}, ordered_ids=sha(compact([row['id'] for row in selected])),
                     rule=rule)
        plan.EXTENSIONS[group] = [selected[0]['wire']]
        plan.CONTRACTS[group] = contract(group)
        screen.SEEDS[group] = seed
        result = plan.register(group, [], write, (blocked, entries, manifests, proof, selected))
        for suffix, data in result.items():
            if write:
                save(pool.path(group, suffix), data, True)
            print(suffix, len(data), sha(data))
        return
    if group == 'P18':
        original, record = transfer.intake(proof['tips'][PEER])
        require(record == proof['D30'], 'missing D30 release')
        selected = original['rows']
        proof.update(coverage=sha(base), remaining={}, ordered_ids=sha(compact([row['id'] for row in selected])),
                     rule='S07 exact D30 transfer; no substitutions; fresh pool gate and prices')
        plan.EXTENSIONS[group] = ['x3f']
        plan.CONTRACTS[group] = contract(group)
        screen.SEEDS[group] = seed
        result = plan.register(group, [], write, (blocked, entries, manifests, proof, selected))
        for suffix, data in result.items():
            if write:
                save(pool.path(group, suffix), data, True)
            print(suffix, len(data), sha(data))
        return
    covered = parse(base)['files']
    _, rows = preflight.load('x1', 'd27')
    leads = [row for row in rows if sha(row['logic_file'].encode())[0] in DIGITS and fresh.fresh(row, blocked)]
    aliases = screen.components(entries)
    git('merge-base', '--is-ancestor', '090f9781387', proof['tips'][PEER])
    proof['S4'] = git('rev-parse', '090f9781387')
    extra = []
    for extension in equality.WIRES:
        offer = equality.supply(extension)
        extra.extend(dict(row, stratum=cell(row), allocation=row['stratum']) for row in offer['rows']
                     if owns(row) and fresh.fresh(row, blocked))
    reserved = {key: values.copy() for key, values in blocked.items()}
    fresh.include(reserved, extra)
    fresh.close(reserved, entries)
    for extension in ('x2i', 'x2v', 'x3f'):
        candidates = (x2.load(extension) if extension.startswith('x2') else preflight.load(extension, 'd27'))[1]
        options = [row for row in candidates if owns(row) and fresh.fresh(row, reserved)]
        additional = draw(options, aliases, covered, seed, extension)[:160]
        extra.extend(additional)
        fresh.include(reserved, additional)
        fresh.close(reserved, entries)
    limit = min(LIMIT - len(extra), 245 * (8 - len({row['wire'] for row in extra})))
    selected = extra + draw([row for row in leads if fresh.fresh(row, reserved)], aliases, covered, seed)[:limit]
    physical_rows, _, manifest = physical.supply()
    available = [row for row in physical_rows if owns(row) and fresh.fresh(row, blocked)]
    if len(available) >= 8:
        selected = draw(available, aliases, covered, seed)[:1024]
        proof.update(C9=git('rev-parse', physical.PIN), physical_manifest=manifest, allocation='X1-F',
                     physical_eligible=len(available), physical_limit=1024)
        extra = []
    if extra:
        proof.update(binding=git('rev-parse', equality.COV), by_wire=Counter(row['wire'] for row in selected), x1_cap=limit)
    if group == 'P15':
        offer, digest = x3eq.supply()
        selected = [row for row in offer['rows'] if owns(row) and fresh.fresh(row, blocked)]
        require(len(selected) == 16 and len({row['logic_file'] for row in selected}) == 4, 'C20 conflict; withhold')
        proof.update(C20=git('rev-parse', x3eq.PIN), supply=digest,
                     order='All fresh 0–7 packed Equality rows in frozen C20 order; no replacement')
    if group == 'P16':
        offer, digest = b1.supply()
        selected = [row for row in offer['rows'] if owns(row) and fresh.fresh(row, blocked)]
        require(len(selected) == 1 and sha(selected[0]['logic_file'].encode())[0] == '3', 'B1 conflict; withhold')
        proof.update(B1=git('rev-parse', b1.PIN), supply=digest, order='Only full FNUZ offer; no replacement')
    print(group, len(leads), 'leads;', len(selected), 'selected;', len({row['logic_file'] for row in selected}), 'files', flush=True)
    require(len(selected) >= 8 or group == 'P16' and len(selected) == 1, 'not enough supply for registered lanes')
    proof.update(coverage=sha(base), cap=CAP, limit=LIMIT, eligible=len(leads),
                 remaining=remaining(blocked, entries, aliases, selected),
                 rule=proof.get('order', 'uncovered first, file then GA/direction/dtype round robin, SHA256([seed,key])'),
                 ordered_ids=sha(compact([row['id'] for row in selected])))
    plan.EXTENSIONS[group] = list(dict.fromkeys(row['wire'] for row in selected))
    plan.CONTRACTS[group] = contract(group)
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
    parser.add_argument('group', nargs='+')
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    if args.check:
        check(args.group, args.write)
    else:
        group, = args.group
        register(group, args.write)
