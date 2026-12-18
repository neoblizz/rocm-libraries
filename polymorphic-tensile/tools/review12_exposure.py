#!/usr/bin/env python3
"""Usage: python3 -B tools/review12_exposure.py EVAL_REV [--reserved --sg2 [P01@REV ... S09@REV B6@REV E@REV] | PANEL ...]."""

from collections import Counter, defaultdict, deque
import json
from math import prod
from pathlib import Path
import subprocess
import sys

from review9_clock import blob, require, sha
from review11_panel import close
from review11_sk import FIELDS, compact, uid_number


def identities(row):
    return dict(uid=str(uid_number(row['uid'])), **{field: row[field] for field in FIELDS[1:] if field in row})


def matching_bound(edges):
    neighbors = defaultdict(set)
    for component, problem in edges:
        neighbors[component].add(problem)
    assigned = {}

    def augment(component, visited):
        for problem in neighbors[component]:
            if problem in visited:
                continue
            visited.add(problem)
            if problem not in assigned or augment(assigned[problem], visited):
                assigned[problem] = component
                return True
        return False

    for component in neighbors:
        augment(component, set())
    return len(assigned)


def slurm_bound(pin, group, prior, links, ledger):
    report = json.loads(blob(pin, f'graph/codex-sweep12s/{group.lower()}-supply.json'))
    require(report['after'] == group and report['history']['after'] == prior, 'wrong supply cutoff')
    blocked = set().union(*ledger.values())
    joint = set()
    for wire in ('x1', 'x3f'):
        source = blob(pin, f'graph/eval12/{wire}-d27.json')
        receipt = report['classes'][wire]
        raw = (Path.home() / f'pt-data/codex-eval12/{wire}-eligible.json').read_bytes()
        require(sha(compact(json.loads(source))) == receipt['source'] and
                sha(raw) == json.loads(source)['eligible_sha256'], 'D27 source drift')
        edges = []
        for row in json.loads(raw):
            if sha(row['logic_file'].encode())[0] not in digits(group):
                continue
            component = set(identities(row).values()) - {row['problem']}
            close(component, links)
            if component.isdisjoint(blocked) and row['problem'] not in blocked:
                edges.append((min(component), row['problem']))
        counts = len(edges), len({key for key, _ in edges}), len({key for _, key in edges})
        require(counts == (receipt['leads'], receipt['components'], receipt['problems']), 'supply counts')
        print(wire, counts, 'component-problem bound', matching_bound(edges))
        joint.update(edges)
    print('joint component-problem bound', matching_bound(joint))


def ab_candidates(pin, prior):
    plan = json.loads(blob(pin, 'graph/codex-cov12b/b1ab-plan.json'))
    inputs = plan['inputs']
    name = 'graph/codex-cov12b/unreleased.json'
    raw = blob('ca5d62572af', name)
    require(raw == blob(pin, name) and sha(raw) == inputs['screen'] and plan['closure']['closed'] == prior,
            'AB screen or exclusion drift')
    for module, digest in inputs['modules'].items():
        require(sha(blob(pin, 'tools/cov12b/' + module)) == digest, 'AB module drift')
    frame = json.loads(raw)['diagnostic']
    rows = [row for row in frame['rows'] if (row['scale_ab'], row['scale_cd'], row['out'], row['cell']['dtype'],
            row['cell']['dtypeB']) == ('Scalar', False, 'f32', 'bf8', 'fp8')]
    rows.sort(key=lambda row: (prod(row['cell'][key] for key in 'MNK'), row['id']))
    require(len(rows) == 2 and plan['rows'] == rows[:1] and plan['cohort'] == 'B1AB' and
            plan['selector']['flags'] == {'11111': 2} and not plan['selector']['refusals'] and
            plan['kernels'] == {rows[0]['uid']: frame['kernels'][rows[0]['uid']]}, 'AB control selection')
    return rows


def controls(pin):
    name = 'graph/edits/codex-cov12-eq-controls.json'
    edit = blob(pin, name)
    frozen = json.loads(blob(pin, 'orchestration/ledger/frozen.json'))
    require(sha(edit) == frozen['polymorphic-tensile/' + name]['sha256'], 'control freeze')
    files = json.loads(edit)['evidence']['files']

    def bound(filename):
        path = 'graph/codex-cov12/' + filename
        raw = blob(pin, path)
        require(sha(raw) == files[path], 'control input: ' + path)
        return raw

    aliases = bound('eq-aliases.json')
    plans = []
    rows = []
    for tag, count in [('eqf', 1), ('eqs', 6)]:
        plan = json.loads(bound(tag + '-plan.json'))
        require(sha(bound(tag + '-packets.tsv')) == plan['cpu']['packets'] and len(plan['rows']) == count and
                all((row['wire'], row['ga'], row['natural'], row['parts']) == ('x3' + tag[-1], 2, 1, 2)
                    for row in plan['rows']), 'control packet or regime')
        rows.extend(plan['rows'])
        plans.append(plan['closure'])
    require(plans[0] == plans[1] and len({row['logic_file'] for row in rows}) == 7 and
            plans[0]['additions'] == dict(entries=232, sha256=sha(aliases)) and len(json.loads(aliases)) == 232,
            'control closure')
    return rows, json.loads(aliases), plans[0]


def b3_supply(pin):
    registry = json.loads(blob(pin, 'orchestration/ledger/frozen.json'))
    screen = blob('ca5d62572af', 'graph/codex-cov12b/unreleased.json')
    diagnostic = json.loads(screen)['diagnostic']
    rows = []
    for tag, digit, site in [('multiple_key_guards', '3', 'p'), ('allocation_bound', 'b', 's')]:
        path = f'graph/edits/codex-cov12b-unreleased_{tag}.json'
        edit = blob(pin, path)
        require(sha(edit) == registry['polymorphic-tensile/' + path]['sha256'], 'B3 unsealed')
        evidence = json.loads(edit)['evidence']
        raw = blob(pin, evidence['supply'])
        frame = json.loads(raw)
        inputs = frame['inputs']
        require(sha(raw) == evidence['sha256'] and inputs == evidence['inputs'] and not frame['registration']
                and sha(screen) == inputs['screen'] and frame['counts'] == evidence['counts'], 'B3 artifacts')
        for filename, digest in inputs['policy'].items():
            require(sha(blob('671aebfb541', filename)) == digest, 'B3 P1 drift')
        for module, digest in dict(inputs['modules'], **{'price.py': inputs['adapter'], 'supply.py': inputs['source']}).items():
            require(sha(blob(pin, 'tools/cov12b/' + module)) == digest, 'B3 module drift')
        row, = frame['rows']
        require(row in diagnostic['rows'] and frame['kernels'] == {row['uid']: diagnostic['kernels'][row['uid']]}
                and frame['selector']['flags'] == {'11111': 2} and not frame['selector']['refusals']
                and frame['packet_hashes'].keys() == {row['id']}, 'B3 D27 or identity')
        require(sha(row['logic_file'].encode())[0] == digit and
                frame['files'][row['logic_file']]['owner'] == 'codex-sweep12' + site and
                (row['wire'], row['ga'], row['natural'], row['parts'], row['layout']) == ('b1', 2, 1, 2, 'TN'), 'B3 regime')
        rows.append(row)
    return rows


def b6_controls(pin, prior):
    prefix = 'graph/codex-cov12b/b6e-'
    plan = blob(pin, prefix + 'plan.json')
    frame = json.loads(plan)
    require(frame['closure']['closed'] == prior and frame['selector']['flags'] == {'11111': 4}
            and not frame['selector']['refusals'], 'B6 D27 or prior')
    jobs = blob(pin, 'graph/codex-cov12b/b7e-jobs.json')
    oracle = json.loads(jobs)
    original = json.loads(blob(pin, prefix + 'jobs.json'))
    for field in ('probe', 'probe_source'):
        require(original['build'].pop(field) != oracle['build'].pop(field), 'B7 verifier unchanged')
    require(oracle == original and oracle['plan_sha256'] == sha(plan) and
            sha(blob(pin, prefix + 'packets.tsv')) == frame['packets'], 'B7 changed controls')
    path = 'graph/edits/codex-cov12b-oracle.json'
    edit = blob(pin, path)
    frozen = json.loads(blob(pin, 'orchestration/ledger/frozen.json'))
    evidence = json.loads(edit)['evidence']
    veto = blob(pin, prefix + 'veto.json')
    require(sha(edit) == frozen['polymorphic-tensile/' + path]['sha256'] and sha(jobs) == evidence['jobs']
            and sha(veto) == evidence['veto'] and not json.loads(veto)['admitted'] and
            json.loads(edit)['predicted_delta'] == json.loads(blob(pin, 'graph/edits/codex-cov12b-aux.json'))[
                'predicted_delta'], 'B7 seal, veto or predictions')
    require([row['id'] for row in frame['rows']] == ['cov12b-8194fb329c491947', 'cov12b-345001247837e47d'],
            'different B6 roster')
    return frame['rows']


def e_supply(pin, prior):
    folder = 'graph/codex-cov12b/'
    registry = json.loads(blob(pin, 'orchestration/ledger/frozen.json'))
    screen = blob('71957c73331', folder + 'outputs.json')
    report = json.loads(screen)
    reservations = blob('81f56a118c9', folder + 'b6e-plan.json')
    controls = json.loads(reservations)['rows']
    rows = []
    for tag, count, control in zip(('auxiliary_E', 'fp8_E'), (2, 1), controls, strict=True):
        path = f'graph/edits/codex-cov12b-{tag}.json'
        edit = blob(pin, path)
        evidence = json.loads(edit)['evidence']
        raw = blob(pin, evidence['supply'])
        offer = json.loads(raw)
        source = offer['inputs']
        proof = source['proofs']
        require(sha(edit) == registry['polymorphic-tensile/' + path]['sha256'] and
                sha(raw) == evidence['sha256'] and evidence['inputs'] == source and not offer['registration'] and
                sha(screen) == source['screen'] and prior == evidence['closure'] == offer['closure']['closed'], 'E seal')
        require(offer['closure']['plans']['polymorphic-tensile/' + folder + 'b6e-plan.json'] ==
                dict(rows=2, sha256=sha(reservations)) and sha(reservations) == proof['registration'] and
                proof['gate'] == sha(blob('1f48dbbed25', folder + 'b7e-gate.json')) and
                proof['captures'] == sha(blob('1f48dbbed25', folder + 'b7e-trace.json')) and
                proof['admitted'] == 16 and offer['proof_case'] == control['id'], 'E control proof')
        for name, digest in {**source['modules'], **proof['verifier'], 'aux_supply.py': source['source'],
                             'aux_price.py': source['price']}.items():
            require(sha(blob(pin, 'tools/cov12b/' + name)) == digest, name)
        for name, digest in source['policy'].items():
            require(sha(blob('671aebfb541', name)) == digest, 'E P1 source')
        require(source['rates'] == sha(blob('2c3954bfe76', folder + 'ewriter-rates.json')) and
                offer['selector']['flags'] == {'11111': 2 * count} and not offer['selector']['refusals'] and
                len(offer['rows']) == count == offer['counts']['unlocked'], 'E rates or selector')
        for row in offer['rows']:
            case = row['id']
            require(row in report['diagnostic']['rows'] and row['release'] == control['release'] and
                    offer['kernels'][row['uid']] == report['diagnostic']['kernels'][row['uid']] and
                    offer['packet_hashes'][case] == report['preflight']['packet_hashes'][case] and
                    offer['files'][row['logic_file']]['fresh'] == [case] and
                    (row['ga'], row['natural'], row['parts'], row['auxiliary'], row['epilogue']) ==
                    (2, 1, 2, 'f16', 'relu'), 'different E nominee')
            rows.append(row)
    require([row['id'] for row in rows] == ['cov12b-be55ef052457d9d2', 'cov12b-3c424674c2d4514e',
            'cov12b-b2ef91ced6955bfa'] and len({row['problem'] for row in rows + controls}) == 5, 'E redraw')
    return rows


def equality_supply(pin):
    registry = json.loads(blob(pin, 'orchestration/ledger/frozen.json'))
    rows = []
    for tag in ('eqf', 'eqs'):
        name = f'graph/edits/codex-cov12-{tag}.json'
        edit = blob(pin, name)
        require(sha(edit) == registry['polymorphic-tensile/' + name]['sha256'], 'Equality freeze')
        evidence = json.loads(edit)['evidence']
        raw = blob(pin, evidence['supply'])
        frame = json.loads(raw)
        require(sha(raw) == evidence['sha256'] and frame['inputs'] == evidence['inputs'] and
                frame['counts'] == evidence['counts'] and not frame['registration'], 'not frozen supply')
        for path, digest in frame['inputs']['p1'].items():
            require(sha(blob('671aebfb541', path)) == digest, 'X3 price source')
        proof = frame['inputs']['proofs']
        for field in ('plan', 'jobs', 'gate', 'joint', 'packets'):
            suffix = 'tsv' if field == 'packets' else 'json'
            require(sha(blob(pin, f'graph/codex-cov12/{tag}-{field}.{suffix}')) == proof[field], 'control ' + field)
        cohort = frame['rows']
        require(len(cohort) == frame['counts']['unique'] and {row['id'] for row in cohort} ==
                frame['packet_hashes'].keys() and set(proof['exposed_F0']).isdisjoint(frame['packet_hashes']),
                'X3 packet coverage')
        for row in cohort:
            owner = 'codex-sweep12' + ('p' if sha(row['logic_file'].encode())[0] in '01234567' else 's')
            require(frame['files'][row['logic_file']]['owner'] == owner and
                    (row['wire'], row['ga'], row['natural'], row['parts']) == ('x3' + tag[-1], 2, 1, 2),
                    'X3 partition or regime')
        rows.extend(cohort)
    return rows


def physical(pin, covered):
    def frozen(revision, suffix):
        name = 'graph/edits/codex-cov12-x1f' + suffix + '.json'
        registry = json.loads(blob(revision, 'orchestration/ledger/frozen.json'))
        raw = blob(revision, name)
        require(sha(raw) == registry['polymorphic-tensile/' + name]['sha256'], 'X1-F freeze')
        return raw

    rule = frozen('ed7eedbec55', '-rule')
    evidence = json.loads(frozen(pin, ''))['evidence']
    payload = blob(pin, evidence['supply'])
    supply = json.loads(payload)
    require(rule == frozen(pin, '-rule') and sha(rule) == evidence['inputs']['rule'] and
            sha(payload) == evidence['sha256'] and not supply['registration'] and
            supply['batches'] == evidence['batches'] and supply['inputs'] == evidence['inputs'], 'X1-F inputs')
    counts = json.loads(rule)['evidence']['counts']
    require(all(supply['counts'][key] == value for key, value in counts.items()), 'X1-F draw')
    rows = []
    for suffix, digits in [('p', '01234567'), ('s', '89abcdef')]:
        owner = 'codex-sweep12' + suffix
        batch = supply['batches'][owner]
        raw = blob(pin, 'graph/codex-cov12/' + batch['file'])
        group = json.loads(raw)
        files = Counter(row['logic_file'] for row in group)
        require(sha(raw) == batch['sha256'] and len(group) == batch['pairs'] and len(files) == batch['files']
                and files.keys() <= covered.keys(), 'X1-F shard or new file')
        for name, size in files.items():
            info = supply['files'][name]
            require(sha(name.encode())[0] in digits and info['owner'] == owner and
                    info['candidates'] == info['accepted'] == size and info['d27']['flags'] == {'11111': 2 * size}
                    and info['d27']['refusals'] == 0, 'X1-F D27: ' + name)
        for row in group:
            cell = row['cell']
            elements = (cell['M'] + cell['N']) * cell['K'] + cell['M'] * cell['N']
            key = compact([9421205, row['logic_file'], row['uid'], row['problem']])
            require(row['id'] == 'cov12-' + sha(key)[:16] and cell['batch'] == 1 and
                    4 * elements > (640 << 20) and (row['wire'], row['stratum']) == ('x1', 'X1-F'), 'X1-F key')
        rows.extend(group)
    require(len(rows) == counts['preflight'] == supply['counts']['accepted'] and
            {row['id'] for row in rows} == supply['packet_hashes'].keys(), 'X1-F packet roster')
    return rows


def physical_draw(frame, jobs, covered, ledger):
    prior = frame['history']
    pin = prior['C9']
    slurm = frame['cohort'].startswith('S')
    limit, cap = (1200, 80) if slurm else (1024, 160)
    require(pin.startswith('0e3ac22c6c2') and prior['cap'] == cap and
            prior['limit' if slurm else 'physical_limit'] == limit, 'C9 pin')
    raw = blob(pin, 'graph/codex-cov12/supply-x1f.json')
    require(sha(raw) == prior['physical_manifest'], 'C9 manifest')
    packets = json.loads(raw)['packet_hashes']
    seed = frame['primary']['seed']

    def rank(key):
        return sha(compact([seed, key]))

    buckets = defaultdict(lambda: defaultdict(list))
    for row in physical(pin, covered):
        if sha(row['logic_file'].encode())[0] not in digits(frame['cohort']):
            continue
        if any(value in ledger[field] for field, value in identities(row).items()):
            continue
        stratum = '/'.join((row['noise_cell'], row['cell']['dtype'], row['cell']['dtypeB'], row['out']))
        label = 'X1-F/' + stratum if slurm else stratum
        buckets[row['logic_file']][stratum].append(dict(row, allocation='X1-F', stratum=label))
    require(sum(len(rows) for cells in buckets.values() for rows in cells.values()) == prior['physical_eligible'],
            'C9 eligibility')
    queues = {}
    for name, cells in buckets.items():
        strata = deque(deque(sorted(cells[key], key=lambda item: rank(item['id']))) for key in sorted(cells, key=rank))
        order = deque()
        while strata and len(order) < cap:
            queue = strata.popleft()
            order.append(queue.popleft())
            if queue:
                strata.append(queue)
        queues[name] = order
    selected = []
    while queues and len(selected) < limit:
        for name in sorted(queues, key=rank):
            selected.append(queues[name].popleft())
            if not queues[name]:
                del queues[name]
            if len(selected) == limit:
                break
    require(selected == frame['rows'] and sha(compact([row['id'] for row in selected])) == prior['ordered_ids'],
            'C9 draw')
    require(all(job['packets_sha256'] == packets[case] for case, job in jobs.items()), 'C9 packet drift')
    print(frame['cohort'], 'X1-F draw and packets', prior['physical_eligible'], '->', len(selected))


def digits(group):
    if group.startswith('S'):
        return '89abcdef'
    number = int(group[1:])
    if 5 <= number <= 6:
        return '0123456789ab'
    if 7 <= number <= 10:
        return '0123456789abcdef'
    return '01234567'


def slurm_draw(frame, ledger, links, covered, source):
    group, prior = frame['cohort'], frame['history']
    wire, = frame['extensions']
    if wire == 'x3f':
        require(frame['abi'] == 'abi3f' and prior['D28b'].startswith('44482ee7eec') and
                prior['optional_fabric'].startswith('7b48310691b') and frame['forecast'] == '671aebfb541',
                'D28b registration pins')
        for row in frame['rows']:
            require((row['ga'], row['natural'], row['parts'], row['release']) == (2, 1, 2, 'Single') and
                    row['cell']['dtype'] == row['cell']['dtypeB'] == row['out'] == 'f32', 'not FB support')
    require(prior['handback'].startswith('2bf65682cc2') and prior['cap'] == 80 and prior['limit'] == 1200,
            'wrong handback or cap')
    subprocess.run(['git', 'merge-base', '--is-ancestor', prior['handback'], prior['tips']['origin/pt/codex-sweep12p']],
                   check=True)

    def rank(value):
        return sha(compact([frame['primary']['seed'], value]))

    buckets = defaultdict(lambda: defaultdict(list))
    for row in source:
        if sha(row['logic_file'].encode())[0] not in digits(group):
            continue
        if any(value in ledger[key] for key, value in identities(row).items()):
            continue
        key = '/'.join((row['noise_cell'], row['cell']['dtype'], row['cell']['dtypeB'], row['out']))
        buckets[row['logic_file']][key].append(dict(row, wire=wire, stratum=key))
    require(sum(len(rows) for cells in buckets.values() for rows in cells.values()) == prior['eligible'], wire + ' leads')
    queues = {name: deque(deque(sorted(cells[key], key=lambda row: rank(row['id'])))
                          for key in sorted(cells, key=rank)) for name, cells in buckets.items()}
    used, selected, counts = set(), [], Counter()
    for already_covered in (False, True):
        files = deque(sorted((name for name in queues if (name in covered) == already_covered), key=rank))
        while files and len(selected) < prior['limit']:
            name = files.popleft()
            cells = queues[name]
            while cells:
                queue = cells.popleft()
                row = queue.popleft()
                if queue:
                    cells.append(queue)
                tokens = set(identities(row).values())
                close(tokens, links)
                if used.isdisjoint(tokens):
                    selected.append(row)
                    used.update(tokens)
                    counts[name] += 1
                    break
            if cells and counts[name] < prior['cap']:
                files.append(name)
    require(selected == frame['rows'] and sha(compact([row['id'] for row in selected])) == prior['ordered_ids'],
            wire + ' draw')
    print(group, wire.upper(), 'exact draw', prior['eligible'], '->', len(selected), 'files', len(counts))


def transfer(pin, frame, jobs):
    prior = frame['history']
    peer = prior['tips']['origin/pt/codex-sweep12s']
    source = 'graph/codex-sweep12s/s07-'
    raw = blob('636c5b23592', source + 'revocation.json')
    record = json.loads(raw)
    require(blob(peer, source + 'revocation.json') == raw and prior['D30'] == dict(
        record, pin=subprocess.check_output(['git', 'rev-parse', '636c5b23592'], text=True).strip(),
        revocation_sha256=sha(raw)), 'D30 revocation')
    for name in ('plan.json', 'jobs.json', 'kernels.json', 'packets.tsv'):
        data = blob(peer, source + name)
        require(data == blob('cf1ed359e10', source + name) and sha(data) == record[name.split('.')[0] + '_sha256'],
                'D30 source drift')
    original = json.loads(blob(peer, source + 'plan.json'))
    for key in ('rows', 'replicate', 'packets_sha256', 'kernels_sha256', 'abi', 'releases', 'forecast', 'edit'):
        require(frame[key] == original[key], 'D30 changed ' + key)
    target = 'graph/codex-sweep12p/p18-'
    screen = json.loads(blob(pin, target + 'screen.json'))
    manifest = json.loads(blob(peer, source + 'jobs.json'))
    require(manifest['plan_sha256'] == record['plan_sha256'] and
            json.loads(blob(pin, target + 'jobs.json')) == dict(manifest, plan_sha256=sha(blob(pin, target + 'plan.json'))),
            'D30 job manifest changed beyond plan binding')
    require(frame['cohort'] == 'P18' and len(frame['rows']) == 160 and len(frame['replicate']) == 16 and
            jobs == manifest['jobs'] and screen['history'] == prior and
            screen['joint'] == dict(components=160, hits=dict.fromkeys(FIELDS, 0)) and
            prior['ordered_ids'] == sha(compact([row['id'] for row in frame['rows']])), 'D30 population')


def partition(frame, jobs):
    group, prior = frame['cohort'], frame['history']
    if group.startswith('P') and int(group[1:]) >= 5:
        peer = prior['tips']['origin/pt/codex-sweep12s']
        require(prior['release'].startswith('ce9e73739f5'), 'unknown transfer')
        subprocess.run(['git', 'merge-base', '--is-ancestor', prior['release'], peer], check=True)
        if int(group[1:]) >= 7:
            require(prior['S6'].startswith('c5ddf39cd5f'), 'missing final handoff')
            subprocess.run(['git', 'merge-base', '--is-ancestor', prior['S6'], peer], check=True)
        if int(group[1:]) >= 11:
            subprocess.run(['git', 'merge-base', '--is-ancestor', '2bf65682cc2', prior['tips']['origin/pt/codex-sweep12p']],
                           check=True)
            subprocess.run(['git', 'merge-base', '--is-ancestor', '8e6b04b3422', peer], check=True)
    owner = 'S07' if group == 'P18' else group
    for row in frame['rows']:
        require(sha(row['logic_file'].encode())[0] in digits(owner), 'outside documented partition: ' + row['id'])
    if group not in ('P05', 'P07'):
        return
    pin = prior['binding']
    require(pin.startswith('4f8659fc5d8'), 'wrong C3 pin')
    registry = json.loads(blob(pin, 'orchestration/ledger/frozen.json'))
    expected = []
    for wire in ('x4e', 'x4p'):
        edit = f'graph/edits/codex-cov12-{wire}.json'
        raw = blob(pin, edit)
        require(sha(raw) == registry['polymorphic-tensile/' + edit]['sha256'], 'C3 freeze')
        evidence = json.loads(raw)['evidence']
        raw = blob(pin, evidence['supply'])
        require(sha(raw) == evidence['sha256'], 'C3 supply')
        supply = json.loads(raw)
        for name, digest in supply['inputs']['p1'].items():
            require(sha(blob('671aebfb541', name)) == digest, 'P1 drift')
        for row in supply['rows']:
            if (sha(row['logic_file'].encode())[0] in '0123456789ab') == (group == 'P05'):
                case = row['id']
                require(jobs[case]['packets_sha256'] == supply['packet_hashes'][case], 'C3 packet drift')
                expected.append(row)
    rows = frame['rows']
    if group == 'P05':
        require(len(expected) == prior['equality'] == 12 and len(rows) == 12 + prior['x1_cap']
                and all(row['wire'] == 'x1' for row in rows[12:]), 'P05 count')
    else:
        counts = Counter(row['wire'] for row in rows)
        require(len(expected) == 1 and counts == prior['by_wire'] and counts['x4e'] == 1 and
                counts['x1'] == prior['x1_cap'] == 980 and max(counts[key] for key in ('x2i', 'x2v', 'x3f')) <= 160,
                'P07 count')
    for planned, original in zip(rows[:len(expected)], expected, strict=True):
        require(planned == dict(original, stratum=planned['stratum'], allocation=original['stratum']), 'C3 draw')
    print(group, 'C3', len(expected), 'files', len({row['logic_file'] for row in expected}))


def audit(revision, *panels):
    def artifact(path, digest=None):
        raw = blob(revision, 'graph/' + path + '.json')
        require(digest is None or sha(raw) == digest, path)
        return json.loads(raw)

    proof = artifact('eval12/history')
    history = artifact('eval11/history', proof['prior']['history'])['keys']
    ledger = {field: set(history.get(field, [])) for field in FIELDS}
    directory = (Path.home() / 'pt-data/codex-eval12/catalog.json').read_bytes()
    require(sha(directory) == proof['catalog'], 'catalog drift')
    entries = json.loads(directory)
    require(len(entries) == proof['entries'] == 171128, 'incomplete catalog')
    links = defaultdict(set)

    def connect(catalog):
        for entry in catalog:
            for token in entry:
                links[token].add(entry[0])
                links[entry[0]].add(token)

    connect(entries)

    def expose(rows):
        for row in rows:
            for field, value in identities(row).items():
                ledger[field].add(value)

    def expand():
        blocked = set().union(*ledger.values())
        close(blocked, links)
        for entry in entries:
            if entry[0] in blocked:
                for field, value in zip(FIELDS[:-1], entry, strict=True):
                    ledger[field].add(value)
        return sha(compact({field: sorted(values) for field, values in ledger.items()}))

    for name in 'a gf w l3 l4 l5 l6 l7 l8 l9 l11 l12 l13 l14'.split():
        plan = artifact('eval11/' + name + '-plan', proof['prior']['plans'][name.upper()]['plan'])
        expose(plan['rows'])
    for name, source in plan['history']['proof_sources'].items():
        raw = blob(source['revision'], source['path'].removeprefix('polymorphic-tensile/'))
        require(sha(raw) == plan['history']['proof_ledgers'][name], name)
        book = json.loads(raw)
        for field, values in book['keys'].items():
            ledger[field].update(values)
        ledger['code'].update(book.get('trimmed', {}).get('keys', []))
    expose(artifact('sk11/exposed', proof['exposed'])['rows'])
    offer = artifact('sk11/l15-supply', proof['offer'])
    require(expand() == offer['evidence']['closed_sha256'], 'pre-L15 history')
    expose(artifact('eval11/l15-plan', proof['prior']['plans']['L15']['plan'])['rows'])
    require(expand() == proof['closed'] and {key: len(values) for key, values in ledger.items()} == proof['counts'],
            'post-L15 history')
    print('post-L15', proof['closed'], proof['counts'])

    def remaining():
        blocked = set().union(*ledger.values())
        rows = [row for row in offer['rows'] if blocked.isdisjoint(identities(row).values())]
        for kind in ('parallel', 'tree'):
            group = [row for row in rows if row['kind'] == kind]
            print(kind, len(group), 'problems', len({row['problem'] for row in group}),
                  'bodies', len({row['body'] for row in group}))

    remaining()
    revoked = None
    for panel in panels:
        replaced = None
        if panel == '--reserved':
            require(panels in (('--reserved',), ('--reserved', '--sg2')) or
                    (panels[:2] == ('--reserved', '--sg2') and all('@' in name for name in panels[2:])),
                    'reservations are not registrations')
            frame = artifact('eval12/reservations')
            rows = []
            data = Path.home() / 'pt-data/codex-eval12'
            selected = defaultdict(dict)
            for name in frame['priority']:
                raw = (data / ('reserve-' + name + '.json')).read_bytes()
                group = json.loads(raw)
                receipt = frame['reserved'][name]
                require(sha(raw) == receipt['sha256'] and len(group) == receipt['n'], name)
                require(sha(compact([row['id'] for row in group])) == receipt['ordered_ids'], name + ' order')
                rows.extend(group)
                source = {'native': 'x3f', 'packed': 'x3s', 'mixed': 'x4m', 'K2': 'K2'}.get(name, 'x1')
                selected[source].update({row['id']: row for row in group})
                print(name, len(group), len({row['logic_file'] for row in group}), 'files')
            for source, wanted in selected.items():
                if source == 'K2':
                    candidates = [dict(row, noise_cell='parallel') for row in offer['rows'] if row['kind'] == 'parallel']
                else:
                    raw = (data / (source + '-eligible.json')).read_bytes()
                    gate = artifact('eval12/' + source + '-d27')
                    require(sha(raw) == gate['eligible_sha256'], 'eligibility drift')
                    candidates = json.loads(raw)
                    require(len(candidates) == gate['accepted'] == gate['tested'] and
                            gate['endpoints'] == {'11111': 2 * len(candidates)}, 'D27 count')
                require({row['id']: row for row in candidates if row['id'] in wanted} == wanted, 'source ' + source)
        elif panel == '--sg2':
            require(panels[:2] == ('--reserved', '--sg2'), 'exclude original reservations first')
            plan = artifact('eval12/sg2-reserve')
            require(expand() == plan['closure'] and sha(compact(frame)) == plan['reserve_sha256'], 'SG2 prior')
            raw = (data / 'reserve-sg2.json').read_bytes()
            rows = json.loads(raw)
            require(sha(raw) == plan['sha256'] and len(rows) == plan['n'] == 1000 and
                    sha(compact([row['id'] for row in rows])) == plan['ordered_ids'], 'SG2 reservation')
            x1_source = (data / 'x1-eligible.json').read_bytes()
            require(sha(x1_source) == artifact('eval12/x1-d27', plan['d27'])['eligible_sha256'], 'SG2 input')
            wanted = {row['id']: row for row in rows}
            fresh = [row for row in json.loads(x1_source) if row['ga'] == 3 and row['natural'] > 1
                     and all(value not in ledger[key] for key, value in identities(row).items())]
            require(len(fresh) == plan['leads'] and len({row['body'] for row in fresh}) == plan['lead_bodies']
                    and {row['id']: row for row in fresh if row['id'] in wanted} == wanted, 'SG2 support')
            strata = Counter((row['natural'], row['cell']['MT0'], row['cell']['MT1'], row['out']) for row in rows)
            print('SG2 source', len(fresh), 'strata by output type', len(strata))
        elif panel.startswith(('EQ@', 'B0@')):
            pin = panel.split('@')[1]
            if panel.startswith('EQ@'):
                rows, added, receipt = controls(pin)
            else:
                raw = blob(pin, 'graph/codex-cov12/b0-aliases.json')
                added = json.loads(raw)
                require(len(added) == 651 and f"CATALOG = '{sha(raw)}'".encode() in
                        blob('a20155978a4', 'tools/cov12b/directory.py'), 'B0 catalog')
            previous = set(links)
            shared = previous.intersection(set().union(*added))
            components = {token: {token} for token in shared}
            for members in components.values():
                close(members, links)
            connect(added)
            entries.extend(added)
            for token, members in components.items():
                updated = {token}
                close(updated, links)
                require(updated & previous == members, 'new alias joins prior components; recheck history')
            print(panel, 'catalog shared tokens', len(shared), 'no new bridges')
            if panel.startswith('B0@'):
                print('post B0', expand(), 'catalog only')
                continue
            require(expand() == receipt['closed'] and {key: len(values) for key, values in ledger.items()} ==
                    receipt['counts'], 'before controls')
        elif panel.startswith('BOUND@'):
            previous = panels[panels.index(panel) - 1].split('@')[0]
            require(previous.startswith('S') and previous[1:].isdigit(), 'expected preceding Slurm panel')
            slurm_bound(panel.split('@')[1], previous, expand(), links, ledger)
            continue
        elif panel.startswith('AB@'):
            rows = ab_candidates(panel.split('@')[1], expand())
        elif panel.startswith('B6@'):
            rows = b6_controls(panel.split('@')[1], expand())
        elif panel.startswith('E@'):
            require(panels[-1] == panel, 'supply only')
            rows = e_supply(panel.split('@')[1], expand()) + b3_supply('9d039a876eb')[1:]
        elif panel.startswith('HANDOFF@'):
            require(panels[-1] == panel and panel == 'HANDOFF@04ab9f0d7a1' and
                    expand().startswith('06d23a78e095'), 'not S29 handoff cutoff')
            _, offer_row = b3_supply('9d039a876eb')
            require(offer_row['id'] == 'cov12b-e6c32cdcc449ebb4', 'wrong transfer')
            rows = [offer_row]
        elif panel.startswith(('X1F@', 'X3@', 'B3@')):
            require(panels[:2] == ('--reserved', '--sg2') and panels[-1] == panel and panels.count(panel) == 1,
                    'test supply last, never register it')
            pin = panel.split('@')[1]
            rows = (b3_supply(pin) if panel.startswith('B3@') else equality_supply(pin) if panel.startswith('X3@') else
                    physical(pin, artifact('eval12/mi300x-coverage')['files']))
        elif '@' in panel:
            require(panels[:2] == ('--reserved', '--sg2'), 'need both reservation lists')
            group, pin = panel.split('@')
            require(group[0] in 'PS' and group[1:].isdecimal(), 'invalid sweep')
            stem = f'graph/codex-sweep12{group[0].lower()}/{group.lower()}-'
            current = json.loads(blob(pin, stem + 'plan.json'))
            rows = current['rows']
            seed = (12100 if group[0] == 'P' else 12200) + int(group[1:])
            require(current['cohort'] == group and current['primary']['seed'] == seed and
                    current['primary']['draws'] == (0 if group == 'P16' else 10000) and
                    current['primary']['order'] == 'plan', 'sweep decision')
            for field, suffix in [('screen', 'json'), ('kernels', 'json'), ('packets', 'tsv')]:
                require(current[field + '_sha256'] == sha(blob(pin, stem + field + '.' + suffix)), 'sweep ' + field)
            jobs = json.loads(blob(pin, stem + 'jobs.json'))['jobs']
            require(jobs.keys() == {row['id'] for row in rows}, 'jobs')
            partition(current, jobs)
            if group == 'P18':
                transfer(pin, current, jobs)
                require(revoked is not None, 'missing S07 or second transfer')
                replaced = expand()
                for field in FIELDS:
                    ledger[field].difference_update(revoked[field])
                revoked = None
                require(expand() == current['history']['after'], 'D30 pre-draw closure')
                print('D30 without S07', current['history']['after'])
            elif group == 'P16':
                prior = current['history']
                builder = prior['B1']
                require(expand() == prior['after'] and builder.startswith('9d039a876eb'), 'B3 prior')
                pool, _ = b3_supply(builder)
                edit = json.loads(blob(builder, 'graph/edits/codex-cov12b-unreleased_multiple_key_guards.json'))
                raw = blob(builder, edit['evidence']['supply'])
                require(sha(raw) == prior['supply'] and rows == [pool] and current['abi'] == 'abi4m' and
                        current['contract']['singleton'] is True and current['replicate'] == [pool['id']] and
                        json.loads(raw)['packet_hashes'] == {pool['id']: jobs[pool['id']]['packets_sha256']}, 'B3 draw')
            elif group in ('P15', 'S05'):
                prior = current['history']
                require(expand() == prior['after'] and prior['C20'].startswith('a84d2f33630'), 'C20 prior')
                expected = [row for row in equality_supply(prior['C20'])
                            if sha(row['logic_file'].encode())[0] in digits(group)]
                sizes = {'x3s': 16} if group == 'P15' else {'x3f': 4, 'x3s': 8}
                require(expected == rows and Counter(row['wire'] for row in rows) == sizes, 'C20 draw')
                pins = {'x3s': prior['supply']} if group == 'P15' else prior['supply']
                for wire in sizes:
                    c20_bytes = blob(prior['C20'], 'graph/codex-cov12/supply-eq' + wire[-1] + '.json')
                    require(sha(c20_bytes) == pins[wire], 'C20 offer')
                    hashes = json.loads(c20_bytes)['packet_hashes']
                    cases = [row['id'] for row in rows if row['wire'] == wire]
                    require(all(jobs[case]['packets_sha256'] == hashes[case] for case in cases), 'C20 packets')
                    if group == 'S05':
                        lanes = [0, 1, 2, 3] if wire == 'x3f' else [4, 4, 5, 5, 6, 6, 7, 7]
                        require(sorted(jobs[case]['forced_gpu'] for case in cases) == lanes, 'C20 lane split')
            elif any(row.get('allocation') == 'X1-F' for row in rows) or 'C9' in current['history']:
                physical_draw(current, jobs, artifact('eval12/mi300x-coverage')['files'], ledger)
            elif group.startswith('S') and int(group[1:]) >= 3:
                require(expand() == current['history']['after'], 'pre-draw closure')
                coverage = artifact('eval12/mi300x-coverage', current['history']['coverage'])
                wire, = current['extensions']
                require(wire in ('x1', 'x3f'), 'unreviewed Slurm source')
                source = (data / f'{wire}-eligible.json').read_bytes()
                require(sha(source) == artifact(f'eval12/{wire}-d27')['eligible_sha256'], 'Slurm D27 input')
                slurm_draw(current, ledger, links, coverage['files'], json.loads(source))
        else:
            frame = artifact('eval12/' + panel.lower() + '-plan')
            rows = frame['rows']
        require(rows and len({row['id'] for row in rows}) == len(rows), 'case roster')
        seen = set().union(*ledger.values())
        for row in rows:
            identity = identities(row)
            require(set(identity) == set(FIELDS) and seen.isdisjoint(identity.values()), 'alias: ' + row['id'])
            component = set(identity.values())
            close(component, links)
            require(seen.isdisjoint(component), 'transitive overlap: ' + row['id'])
            seen.update(component)
        if panel.startswith(('X1F@', 'X3@', 'B3@', 'HANDOFF@', 'E@')):
            print(panel, len(rows), 'in', len({row['logic_file'] for row in rows}),
                  'files, disjoint supply only; no new coverage or registrations')
            continue
        if panel.startswith('AB@'):
            print(panel, 'exclude', rows[0]['id'], 'unregistered', rows[1]['id'])
            rows = rows[:1]
        if panel.startswith('S07@'):
            before = {field: values.copy() for field, values in ledger.items()}
        expose(rows)
        digest = expand()
        if panel.startswith('S07@'):
            revoked = {field: values - before[field] for field, values in ledger.items()}
        if replaced is not None:
            require(digest == replaced, 'D30 changed the joint exclusion set')
        if panel.startswith('EQ@'):
            require(digest == receipt['including_controls'], 'after controls')
        print(panel, len(rows), 'files', len({row['logic_file'] for row in rows}), 'post', digest,
              Counter((row.get('ga'), row.get('natural')) for row in rows))
        remaining()


if __name__ == '__main__':
    audit(*sys.argv[1:])
