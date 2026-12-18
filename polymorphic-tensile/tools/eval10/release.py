#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m eval10.release E|F|G|L|L2 [--issue BUILDER_COMMIT]"""

import argparse
from collections import Counter
from datetime import datetime
import math
import re

from eval10 import gate, panel, score, timed
from graph_origami.backend import cache_hint, valid_cost
from graph_origami.evidence import GRAPH, ROOT, encode, git, parse, require, sha, unique, verified
from graph_origami.extensions import CONSTANTS
from perfwave9.panel import compact, save
from perfwave9.protocol import packets as decode_packets
from splitx.score import finite


MODEL = '1d85937ff1912bcf0a80bd3648a16380bcdbb20c'
ADAPTER = '948a98dee796b71717c46a512b723eb2abb66d1e'
REFILL = 'polymorphic-tensile/graph/ga3-10/refill.json'
PROFILE = 'bc5a91cf3b9e395e2d3ec261ad99033610fd35ab56744ecdcc032b92c40f32c1'
CONDITIONAL = 'pw10-8098acbaa57f1c63'
JOINT = 'c7a432d1b9e7c1120aebcb9a1be180858bd02698'
WRAPPER = 'c17c3c60cfd7fa4ca8369c3078604bf639da1df6'
G_ADMISSION = 'fd1a4fa51f39ecb36c83fb070cd7593d4d8e52b6'
G_FORECAST = '31ce5fd73170eb2ec21ff6cf49c31b7e9010411b'
L_ADMISSION = '19e155a56daf00c58ca39f475decf4ba9f97e4b6'
L_FORECAST = 'f2f2d1aa58be24794de81e72d964e412ce9e2f55'
L2_ADMISSION = '8ed5a2d22f029925c373b3223d36072218e9fbb6'
ADMISSIONS = {'G': G_ADMISSION, 'L': L_ADMISSION, 'L2': L2_ADMISSION}
BLIND = {'E': '749d0a976ef', 'F': '02b0700c7d6', 'G': '7e93a8b066e', 'L': '02708b6eb3b', 'L2': '20c16969370'}


def publication(branch, revision):
    require(branch in (timed.OWN, timed.PEER) and re.fullmatch('[a-f0-9]{10,40}', revision), 'unrecognized origin')
    return origin_push(branch, revision)


def origin_push(branch, revision):
    require(re.fullmatch('origin/pt/[a-z0-9-]+', branch) and re.fullmatch('[a-f0-9]{10,40}', revision), 'origin ref')
    name = branch.split('/', 1)[1]
    git('fetch', '-q', 'origin', name)
    pin = git('rev-parse', '--verify', revision + '^{commit}')
    tip = git('rev-parse', branch)
    require(git('ls-remote', '--exit-code', 'origin', 'refs/heads/' + name).split() == [tip, 'refs/heads/' + name],
            'origin moved; verify again')
    git('merge-base', '--is-ancestor', pin, tip)
    history = git('reflog', 'show', '--date=iso-strict', '--format=%H %gD %gs', branch)
    matches = re.findall(rf'^{pin} refs/remotes/{re.escape(branch)}@\{{([^}}]+)\}} update by push$', history, re.M)
    require(len(matches) == 1, 'need the unique shared origin push event')
    committed = git('log', '-1', '--no-walk', '--format=%cI', pin)
    now = datetime.now().astimezone().replace(microsecond=0)
    require(datetime.fromisoformat(committed) <= datetime.fromisoformat(matches[0]) <= now, 'invalid publication')
    return dict(branch=branch, revision=pin, committed=committed, pushed=matches[0], observed_tip=pin,
                verified_tip=tip, verified_at=now.isoformat())


def joint(revision, group='E'):
    peer = publication(timed.PEER, revision)
    timed.forecast_cutoff(group, peer)
    pin = peer['revision']
    git('merge-base', '--is-ancestor', ADMISSIONS.get(group, MODEL), pin)
    added = git('diff', '--name-only', '--diff-filter=A', pin + '^', pin).splitlines()
    expected = timed.forecasts(group)
    require(set(expected.values()) <= set(added), 'need the complete forecast in one new publication')
    peer['joint'] = {key: sha(timed.blob(pin, name)) for key, name in expected.items()}
    for name in expected.values():
        require(timed.blob(pin, name) == timed.blob(peer['verified_tip'], name), 'peer amended its forecast')
    return peer


def fallback_reasons(frame, packets):
    profile = verified('graph/busyrate9/post-rates.json', '117f0c31d76')
    require(sha(profile) == '16aa5657d418b54a0e336bd13363e6ad5678142e5b00aa2e4a8501e578bd610d', 'R17 drift')
    rates = parse(profile)['slots']
    decoded = decode_packets(packets)
    fallback = {}
    for row in frame['rows']:
        if row['ga'] == 3:
            continue
        case, cell = row['id'], row['cell']
        helper = decoded[case, 'T' if row['natural'] == 1 else 'S', 1]
        slot = rates[row['out']][str(helper['gsu'])]
        lengths = [level['elements'] for level in slot['levels']]
        elements = cell['M'] * cell['N'] * cell['batch']
        vector = math.gcd(cell['M'], 4) if elements > 2048 else 1
        require(row['ga'] == 2 and helper['width'] == 256 and helper['gsu'] == 2
                and helper['raw'][24:26] == [cell['batch'], 2]
                and helper['groups'] == math.ceil(elements / (256 * vector)), 'invalid PostGSU geometry')
        if cell['batch'] > 1:
            fallback[case] = 'batch'
        elif helper['symbol'] != slot['symbol']:
            fallback[case] = 'different_helper'
        elif not min(lengths) <= elements <= max(lengths):
            fallback[case] = 'outside_profile'
    return fallback


def native_fallback(frame, packets):
    reasons = fallback_reasons(frame, packets)
    require(len(reasons) == {'F': 50, 'L': 12, 'L2': 2}[frame['cohort']], 'R17 support drift')
    return sorted(reasons)


def stock_refusals(frame):
    hinted = []
    for row in frame['rows']:
        size = frame['kernels'][row['uid']]['recipe']['size']
        hints = [cache_hint(size, operand) for operand in ('A', 'B')]
        if any(hints):
            cell = row['cell']
            require(hints == [0, 4] and row['layout'] == 'TN' and cell['dtype'] == 'f32'
                    and [cell[key] for key in ('M', 'N', 'K', 'batch', 'MT0', 'MT1', 'DU')] ==
                    [64, 128, 256, 304, 64, 128, 32] and size['CUOccupancy'] == 2, 'unexpected hint')
            hinted.append(row['id'])
    require(hinted == ([CONDITIONAL] if frame['cohort'] == 'F' else []), 'stock refusal scope')
    return hinted


def check_refusals(held, bills, refused):
    expected = {case: dict(S='DBL_MAX', T='DBL_MAX') for case in refused}
    require(held['stock_refusals'] == expected and held['strict_stock_bodies'] == len(bills) - len(refused),
            'wrong stock coverage')
    for case, item in held['rows'].items():
        arms = bills[case]
        require(arms.keys() == {'S', 'T'} and item.get('conditional', False) is (case in expected)
                and item.get('stock_refusal') == expected.get(case), 'wrong conditional identity')
        for arm, bill in arms.items():
            require(('DBL_MAX' in item['stock_flags'][arm]) == ('conditional_after_rank' in item['flags'][arm])
                    == (case in expected) and bill.get('stock_refusal') == expected.get(case, {}).get(arm)
                    and ('conditional' in bill) == (case in expected), 'inconsistent conditional flags')
        if case in expected:
            hashes = arms['S']['conditional']
            require(hashes == arms['T']['conditional'] and hashes['conditional.cpp'] == held['adapter']['conditional.cpp']
                    and hashes['gemm_extensions.cpp'] == sha(timed.blob(held['rate']['revision'],
                        'shared/origami/src/origami/gemm_extensions.cpp'))
                    and all(hashes[name] == held['native'][name] for name in ('liborigami.a', 'libnanobind-static-abi3.a'))
                    and re.fullmatch('[a-f0-9]{64}', hashes['_dispatched.so']), 'conditional binary or source drift')


def check_cycles(row, cycles, deltas, occupancy, refill_us, native=False, *, compose=False):
    require(set(cycles) == {'S', 'T'} and len(deltas) == 8 + compose and deltas[-1] == 0
            and all(finite(value) and value > -100 for value in deltas), 'wrong price vector')
    capacity = 304 * occupancy
    tiles = row['tiles']
    for arm, parts in [('S', row['natural']), ('T', row['parts'])]:
        values = cycles[arm]
        require(len(values) == 7 + compose and all(finite(value) and valid_cost(value) for value in values),
                'bad endpoint cycles')
        if native:
            require(values[2:4] == values[4:6], 'expected native post at both clocks')
        extra = math.ceil(tiles * parts / capacity) - math.ceil(tiles / capacity)
        increment = extra * refill_us * 2100
        require(math.isclose(values[6], values[5] + increment, rel_tol=1e-12), 'wrong refill term')
        if compose:
            require(values[7] == values[3] + increment and values[6] == values[5] + increment,
                    'not the same Fp and F2 refill')
    expected = [100 * (after - before) / before for before, after in zip(cycles['S'], cycles['T'])]
    require(all(math.isclose(got, want, rel_tol=1e-12, abs_tol=1e-12) for got, want in zip(deltas, expected)),
            'not after / before')


def reference_files(revision, inherited):
    paths = {GRAPH: inherited['graph_sha256'], **inherited['sources']}
    paths.update({'graph/busyrate9/' + name: digest for name, digest in inherited['profiles'].items()})
    for name, digest in paths.items():
        require(sha(timed.blob(revision, 'polymorphic-tensile/' + name)) == digest, 'reference drift: ' + name)
    require(sha(timed.blob(inherited['ext']['revision'], CONSTANTS)) == inherited['constants_sha256'],
            'reference constants drift')


def confirmation(held, revision, frame, images, config):
    reference = parse(timed.blob(JOINT, timed.FORECASTS['E']))
    require(held['inherited'] == JOINT and held['adapter'] == reference['adapter']
            and held['ops'][:-1] == reference['ops'] and held['ops'][-1] == dict(
                op='compose', name='Fp+M', base='Fp', increment='same M as F2+GA3', structural_changes=[])
            and all(held['graph_paths'][name] == path for name, path in reference['graph_paths'].items()),
            'changed E adapter or path')
    for name in ('confirm.py', 'confirm.sh'):
        path = 'polymorphic-tensile/tools/ga3_10/' + name
        require(sha(timed.blob(revision, path)) == held['wrapper'][name] == sha(timed.blob(WRAPPER, path)),
                'changed composition wrapper')
    path = 'polymorphic-tensile/graph/ga3-10/g-admission.json'
    raw = timed.blob(revision, path)
    proof = parse(raw)
    require(raw == timed.blob(G_ADMISSION, path) and sha(raw) == held['disjoint_sha256']
            and proof['exclusions']['g_history_sha256'] == sha(encode(frame['history']))
            and proof['raw_packets'] == sha(compact(images)) and proof['replicate'] == config['replicate']
            and proof['mbsk'].keys() == images.keys() and not any(proof['mbsk'].values())
            and all(held[key] == proof[key] for key in ('plan', 'plan_sha256', 'peer', 'peer_sha256', 'inherited', 'decoder'))
            and held['peer'] == git('rev-parse', BLIND['G']), 'different G exposure or admission')
    require(held['primary_stratum'] == 'primary' and held['primary_n'] == 500
            and held['cells'] == score.G_CELLS == Counter(panel.category(row) for row in frame['rows'])
            and all(row['stratum'] == (f"forced{row['parts']}" if row['parts'] in (4, 8) else 'primary')
                    for row in frame['rows']), 'wrong G primary or forced strata')
    counts = Counter(row['stratum'] for row in frame['rows'] if
                     held['rows'][row['id']]['delta_pct']['gsu_strict']['edit'][5] !=
                     held['rows'][row['id']]['delta_pct']['gsu_strict']['edit'][6])
    require(counts == {'primary': 113, 'forced4': 128, 'forced8': 128}, 'unexpected support')
    return dict(inherited=JOINT, composition_secondary=held['composition_secondary'], primary_n=500,
                primary_stratum='primary', cells=score.G_CELLS, changed=counts, admission_sha256=sha(raw))


def check_library_admission(proof, frame, images, config, reasons):
    group, rows = frame['cohort'], frame['rows']
    cells = Counter(panel.category(row) for row in rows)
    post = {}
    for row in rows:
        if row['ga'] == 2:
            case, cell = row['id'], row['cell']
            helper = images[case]['T']['launches'][1]
            vector = math.gcd(cell['M'], 4) if cell['M'] * cell['N'] > 2048 else 1
            post[case] = dict(arm='T', vector=vector, groups=helper['groups'], packet=helper['sha'],
                              fallback=reasons.get(case))
    expected = {'L': {'different_helper': 8, 'outside_profile': 4}, 'L2': {'outside_profile': 2}}
    require(proof['peer'] == git('rev-parse', BLIND[group]) and proof['inherited'] == JOINT and proof['strided']
            and proof['exclusions'][group.lower() + '_history_sha256'] == sha(encode(frame['history']))
            and proof['raw_packets'] == sha(compact(images)) and proof['replicate'] == config['replicate']
            and proof['mbsk'].keys() == {row['id'] for row in rows if row['ga'] == 3} and not any(proof['mbsk'].values())
            and proof['logic_files'] == len({row['logic_file'] for row in rows}) == {'L': 26, 'L2': 24}[group]
            and proof['cells'] == cells == +Counter(score.LIBRARY_CELLS[group]) and proof['post'] == post
            and proof['native_fallback'] == reasons and Counter(reasons.values()) == expected[group],
            'different library exposure, schedule or helper support')
    if group == 'L2':
        require(proof['predecessor'] == L_FORECAST and proof['kernels_sha256'] == frame['kernels_sha256']
                and proof['exclusions']['including_l_sha256'] == frame['history']['including_l_sha256'],
                'different L2 kernel directory or exposure')


def library(held, revision, frame, images, config, packets):
    group = frame['cohort']
    predecessor, pin = ('L', L_FORECAST) if group == 'L2' else ('G', G_FORECAST)
    reference = parse(timed.blob(pin, timed.FORECASTS[predecessor]))
    require(all(held[key] == reference[key] for key in ('inherited', 'adapter', 'ops', 'graph_paths', 'methods',
                                                       'wrapper', 'decoder', 'fallback', 'units', 'term')),
            'changed adapter or composition')
    wrappers = [('confirm', 'wrapper', WRAPPER), ('library', 'library_wrapper', L_ADMISSION)]
    extra = {}
    if group == 'L2':
        wrappers.append(('replicate', 'replication_wrapper', L2_ADMISSION))
        require(held['predecessor'] == L_FORECAST and held['library_wrapper'] == reference['library_wrapper']
                and held['kernels_sha256'] == frame['kernels_sha256'] and held['regularity'] == frame['regularity'],
                'changed L2 registration or regularity test')
        extra = {key: held[key] for key in ('predecessor', 'kernels_sha256', 'regularity')}
    for stem, field, wrapper_pin in wrappers:
        for name in (stem + '.py', stem + '.sh'):
            path = 'polymorphic-tensile/tools/ga3_10/' + name
            require(sha(timed.blob(revision, path)) == held[field][name] == sha(timed.blob(wrapper_pin, path)),
                    'changed publication wrapper: ' + name)
    path = f'polymorphic-tensile/graph/ga3-10/{group.lower()}-admission.json'
    raw = timed.blob(revision, path)
    proof = parse(raw)
    reasons = fallback_reasons(frame, packets)
    check_library_admission(proof, frame, images, config, reasons)
    require(raw == timed.blob(ADMISSIONS[group], path) and sha(raw) == held['disjoint_sha256']
            and all(held[key] == proof[key] for key in ('plan', 'plan_sha256', 'peer', 'peer_sha256', 'decoder', 'cells'))
            and not held['refusals'] and held['primary_stratum'] == 'all' and held['primary_n'] == len(images) == frame['limit']
            and held['secondary_groups'] == frame['secondary'] and all(held[key]['population'] ==
                f'all priced {group} rows in plan order' for key in ('primary', 'key_secondary', 'composition_secondary')),
            'different library admission or population')
    changed = Counter()
    for row in frame['rows']:
        item = held['rows'][row['id']]
        require(item['native_fallback'] == reasons.get(row['id']), 'wrong library helper reason')
        prices = item['delta_pct']['gsu_strict']['edit']
        if prices[6] != prices[5]:
            changed[panel.category(row)] += 1
    expected = {'L': {'GA2/g1': 37, 'GA3/g1': 437}, 'L2': {'GA2/g1': 3, 'GA3/g1': 1308}}
    require(changed == expected[group], 'wrong library refill support')
    return dict(inherited=JOINT, composition=G_FORECAST, composition_secondary=held['composition_secondary'],
                primary_n=len(images), primary_stratum='all', cells=score.LIBRARY_CELLS[group],
                secondary_groups=frame['secondary'], changed=changed, admission_sha256=sha(raw),
                fallback_reasons=reasons, **extra)


def components(group, held, revision):
    folder = 'polymorphic-tensile/graph/ga3-10/'
    parent = verified('graph/busyrate9/held-c.json', '1d39f7aea2a')
    inherited = parse(parent)
    require(sha(parent) == held['parent_sha256'] and held['parent'] == git('rev-parse', '1d39f7aea2a')
            and all(held[key] == inherited[key] for key in ('stock', 'ext', 'rate', 'native', 'graph_sha256',
                                                           'constants_sha256', 'profiles', 'sources'))
            and all(held['graph_paths'][key] == inherited['graph_paths'][key] for key in ('gsu_strict', 'F0', 'F1', 'F2')),
            'changed reference model')
    reference_files(revision, inherited)
    for name in ('forecast.py', 'roster.py', 'frontier.py', 'factorial.py', 'replay.py', 'blind.sh',
                 'conditional.py', 'conditional.cpp'):
        source = 'polymorphic-tensile/tools/ga3_10/' + name
        require(sha(timed.blob(revision, source)) == held['adapter'][name] == sha(timed.blob(ADAPTER, source)),
                'changed prediction code: ' + name)
    require(held['term'] == MODEL and held['decoder'] == git('rev-parse', '71433c1df17'), 'wrong term or decoder')
    if group in ('E', 'F'):
        require(held['disjoint_sha256'] == sha(timed.blob(ADAPTER, folder + 'admission.json'))
                and held['peer'] == git('rev-parse', BLIND['F']), 'wrong admission')
    data = timed.blob(revision, folder + group.lower() + '-components.jsonl')
    require(sha(data) == held['components_sha256'], 'changed component bills')
    return unique((record['case'], record['arms']) for record in map(parse, data.splitlines()))


def check_bill(bill, launches, values, *, inline=False):
    fill, pressure = bill['f1'], bill['f2']
    require(bill['packet_sha256'] == [packet['sha'] for packet in launches]
            and bill['refill']['groups'] == launches[0]['groups']
            and [fill['original'], pressure['original'], fill['total'], pressure['total'], bill['refill']['total']]
            == values[2:] and (bill['pressure'] is not None or fill == pressure), 'unbound ladder')
    for arm in (fill, pressure):
        expected = arm['original'] - arm.get('old', 0) + arm.get('new', 0) + arm.get('store_floor', 0)
        require(math.isclose(arm['total'], expected, rel_tol=1e-12), 'not nested reduction')
        if inline:
            require(0 < arm['old'] < arm['epilogue'] and arm['store_floor'] == 0 and
                    arm['new'] == arm['sync'] + max(arm['reads'], arm['adds']) + arm['final_store'], 'inline service')
    fixed = ('new', 'sync', 'reads', 'adds', 'final_store') if inline else ('new', 'old')
    require(all(fill.get(key) == pressure.get(key) for key in fixed), 'service changed with pressure clock')


def project(group, held, profile, revision):
    frame = panel.plan(group)
    _, registration, plan_digest = panel.REGISTRATIONS[group]
    config = gate.read(timed.path(group, 'jobs.json'))
    packets = timed.path(group, 'packets.tsv').read_text()
    images = panel.bind(frame, packets, resolve=panel.strict)
    require(sha(compact(panel.jobs(frame, packets))) == gate.PANELS[group][0] == sha(compact(config)), 'job drift')
    blind = verified(timed.path(group, 'gate.json'), BLIND[group])
    require(sha(blind) == timed.GATES[group] and parse(blind)['rows'].keys() == config['jobs'].keys(), 'blind gate')
    methods = score.METHODS[group]
    bills = components(group, held, revision)
    require(held['schema'] == 'ga3-10/held/1' and held['refill'] == profile and held['reference_ghz'] == 2.1
            and held['peer_sha256'] == {'jobs.json': gate.PANELS[group][0], 'gate.json': timed.GATES[group],
                                        'packets.tsv': sha(packets.encode())}
            and held['tranche'] == group and held['plan'] == registration and held['plan_sha256'] == plan_digest
            and held['packets_sha256'] == config['build']['packets_sha256'] and tuple(held['methods']) == methods
            and held['arms'] == {'gsu_strict': 'ST'} and held['graph_paths'].keys() == {'gsu_strict', *methods[2:-1]}
            and held['rows'].keys() == config['jobs'].keys() == bills.keys(), 'forecast registration')
    candidate, seed = score.PRIMARY[group]
    tests = [('primary', candidate, 'F0'), ('key_secondary', score.REFILL[group], 'F2')]
    supplement = {}
    if group == 'G':
        supplement = confirmation(held, revision, frame, images, config)
    elif group in panel.LIBRARY:
        supplement = library(held, revision, frame, images, config, packets)
    if 'Fp+M' in methods:
        tests.append(('composition_secondary', 'Fp+M', 'Fp'))
    for field, method, comparator in tests:
        test = held[field]
        require((test['edit'], test['contrast'], test['arms'], test['method'], test['comparator']) ==
                ('gsu_strict', 'edit', 'ST', method, comparator) and test['inference'] == dict(draws=10000, seed=seed),
                'wrong test: ' + field)
    prices = {}
    fallback = native_fallback(frame, packets) if group == 'F' else sorted(supplement.get('fallback_reasons', {}))
    refused = stock_refusals(frame)
    check_refusals(held, bills, refused)
    for row in frame['rows']:
        case = row['id']
        item = held['rows'][case]
        require(all(item[key] == row[key] for key in ('uid', 'body', 'ga', 'natural', 'parts', 'tiles', 'novel_macro', 'out'))
                and item['dtype'] == row['cell']['dtype'] and item['ops'] == {arm: images[case][arm]['ops'] for arm in 'ST'}
                and item['packets_sha256'] == sha(compact(images[case]))
                and bool(item['native_fallback']) == (case in fallback)
                and item['comparisons'] == {'gsu_strict': {'edit': 'ST'}}, 'wrong forecast identity')
        prices[case] = item['delta_pct']['gsu_strict']['edit']
        occupancy = frame['kernels'][row['uid']]['recipe']['size']['CUOccupancy']
        check_cycles(row, item['cycles'], prices[case], occupancy, profile['refill_us'], case in fallback,
                     compose='Fp+M' in methods)
        for arm in 'ST':
            image, bill = images[case][arm], bills[case][arm]
            check_bill(bill, image['launches'], item['cycles'][arm][:7], inline=row['ga'] == 3 and image['gsu'] > 1)
            if image['gsu'] == 1 or case in fallback:
                require(item['cycles'][arm][2:4] == item['cycles'][arm][4:6], 'replacement outside service support')
            if item['dtype'] == 'f32':
                require(bill['pressure'] is None, 'pressure extrapolation')
            if case in refused:
                require(case in fallback and len(set(item['cycles'][arm][2:])) == 1, 'conditional ladder drift')
    return dict(registration=registration, plan_sha256=plan_digest, packets_sha256=held['packets_sha256'],
                methods=list(methods), primary=held['primary'], key_secondary=held['key_secondary'],
                graph_paths=held['graph_paths'], rows=prices, components_sha256=held['components_sha256'],
                replicate=config['replicate'], native_fallback=fallback, stock_refusals=refused, **supplement)


def contract(group, peer, prior, snapshot=None, *, issue_coverage=False):
    held = timed.verify_joint(peer, group)
    profile = timed.blob(peer['revision'], REFILL)
    require(sha(profile) == PROFILE and timed.blob(MODEL, REFILL) == profile, 'different calibration')
    projections = {key: project(key, data, parse(profile), peer['revision']) for key, data in held.items()}
    if group == 'F':
        require(prior and prior['score_sha256'] == sha(verified(timed.path('E', 'score.json'), prior['revision']))
                and peer == gate.read(timed.path('E', 'release.json'))['peer'], 'E not settled')
    if group in panel.LIBRARY:
        frame, projection = panel.plan(group), projections[group]
        for name, owner in (('census', 'L'), ('screen', group)):
            source = timed.path(owner, name + '.json')
            require(sha(verified(source, panel.REGISTRATIONS[owner][1])) == frame[name + '_sha256'], 'changed census')
        if group == 'L2':
            delta = gate.read(timed.path(group, 'screen.json'))['delta_from_l']
            require(sha(verified(timed.path('L', 'screen.json'), panel.L_PIN)) == delta['l_screen_sha256'],
                    'changed L comparison screen')
        coverage = panel.price_coverage(frame, peer['joint'][group], projection['rows'],
                                        projection['fallback_reasons'], held[group]['refusals'])
        save(timed.path(group, 'coverage.json'), compact(coverage), issue_coverage)
    return dict(schema='eval10/release/1', decision='released', panel=group, peer=peer, e_scored=prior,
                staged=timed.staged(group, snapshot), profile_sha256=PROFILE, **projections[group])


def validate(group, pin):
    file = timed.path(group, 'release.json')
    raw = verified(file, pin)
    registry = parse(timed.blob(pin, timed.REGISTRY))
    require(registry[file.relative_to(ROOT.parent).as_posix()]['sha256'] == sha(raw), 'evaluator ptq freeze')
    receipt = parse(raw)
    snapshot = timed.ARCHIVED.get(group)
    if snapshot:
        require(verified(file, snapshot) == raw, 'not the measured release')
    for path in timed.inputs(group):
        if not snapshot or path.suffix in ('.json', '.tsv'):
            verified(path, snapshot or pin)
    require(raw == compact(contract(group, receipt['peer'], receipt['e_scored'], snapshot)), 'release drift')
    return receipt


def issue(group, revision):
    require(group not in timed.ARCHIVED, 'already measured')
    peer = joint(revision, group)
    prior = None
    if group == 'F':
        prior = publication(timed.OWN, git('rev-parse', 'HEAD'))
        require(datetime.fromisoformat(prior['pushed']) <= timed.CUTOFF, 'too late for F')
        prior['score_sha256'] = sha(verified(timed.path('E', 'score.json'), prior['revision']))
        released = gate.read(timed.path('E', 'release.json'))['peer']
        require(all(peer[key] == value for key, value in released.items() if key not in ('verified_tip', 'verified_at')),
                'different forecast from E')
        peer = released
    if group in panel.LIBRARY:
        timed.launch_window(datetime.now().timestamp())
    receipt = contract(group, peer, prior, issue_coverage=True)
    save(timed.path(group, 'release.json'), compact(receipt), True)
    return receipt


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('group', choices=timed.GATES)
    parser.add_argument('--issue')
    args = parser.parse_args()
    result = issue(args.group, args.issue) if args.issue else validate(args.group, 'HEAD')
    print(result['peer'], args.group, len(result['rows']), sha(compact(result)))
