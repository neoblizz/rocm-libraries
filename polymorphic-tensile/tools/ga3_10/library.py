#!/usr/bin/env python3
"""Usage: bash tools/ga3_10/library.sh --build | --admit | --verify | --write. Blind L admission and forecast."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from math import gcd
from pathlib import Path

import yaml

from busyrate9 import cohort, predict, reduction
from detaxis.registry import expand
from ga3_10 import confirm, forecast, roster, support
from ga3_10.frame import DATA, OUT, TOOLS
from graph_origami import backend, extensions
from graph_origami.evidence import GRAPH, ROOT, encode, git, parse, publish, require, sha, unique, verified
from perfwave9 import inventory, panel_d, protocol, schedule
from perfwave9 import forecast as native
from perfwave9.panel import IDENTITY, compact


PLAN = 'graph/eval10/l-plan.json'
PROOF = OUT / 'l-admission.json'
HELD = OUT / 'held-l.json'
BILLS = OUT / 'l-components.jsonl'
EDIT = ROOT / 'graph/edits/codex-ga3-10-l-forecast.json'
PRIOR = '31ce5fd73170eb2ec21ff6cf49c31b7e9010411b'
REGISTRATION = 'bc6bb46321dd8fc9aaf0a3a2bf502593f9f3a88b'
BLIND = '02708b6eb3b1e343c52d031ffb223ccb998069fe'
PLAN_SHA = '235a70a8a4e8c5b1511a22d079b28b75eecc1b91519cb2291d486eb82223733d'
PACKETS_SHA = '0267fe4dd396521a3abd5cc80543ef077b07949979c5bdbd9af7b0ffb7cf4b1c'
CELLS = {'GA2/g1': 57, 'GA3/g1': 650, 'GA3/g>1': 293}
SEED = 10034
GROUPS = ['GA x direction', 'dtype', 'layout', 'size_class', 'macro_class']


def category(row):
    return f"GA{row['ga']}/" + ('g1' if row['natural'] == 1 else 'g>1')


def replicas(rows):
    ranks = defaultdict(list)
    for row in rows:
        ranks[category(row)].append((sha(('pw10-L-replicate:' + row['uid']).encode('ascii')), row['id']))
    require({key: len(values) for key, values in ranks.items()} == CELLS, 'wrong L populations')
    return sorted(case for values in ranks.values() for _, case in sorted(values)[:(len(values) + 9) // 10])


def contrast(method, comparator):
    result = confirm.contrast(method, comparator, 'all priced L rows in plan order')
    result.update(inference=dict(seed=SEED, draws=10000), cells='GA x direction; empty cells cannot pass')
    return result


def primary():
    return contrast('Fp', 'F0')


def secondaries():
    return [contrast('F2+GA3', 'F2'), contrast('Fp+M', 'Fp')]


def material():
    from eval10 import panel

    git('merge-base', '--is-ancestor', REGISTRATION, BLIND)
    git('merge-base', '--is-ancestor', BLIND, 'origin/pt/codex-eval10')
    data = {name: roster.blob('graph/eval10/l-' + name, BLIND) for name in ('packets.tsv', 'jobs.json', 'gate.json')}
    jobs, gate = parse(data['jobs.json']), parse(data['gate.json'])
    plan = roster.blob(PLAN, REGISTRATION)
    frame = parse(plan)
    cases = {row['id'] for row in frame['rows']}
    wire = ('\n'.join(protocol.inputs(frame, resolve=panel.strict, strided=True)) + '\n').encode()
    require(frame['cohort'] == 'L' and jobs['registration'] == REGISTRATION and plan == roster.blob(PLAN, BLIND)
            and sha(plan) == jobs['plan_sha256'] == PLAN_SHA and replicas(frame['rows']) == jobs['replicate']
            and jobs['build']['packets_sha256'] == sha(data['packets.tsv']) == PACKETS_SHA
            and jobs['build']['input_sha256'] == sha(wire) and len(data['packets.tsv'].splitlines()) == 2057
            and (jobs['blocks'], jobs['warm'], jobs['hot']) == (8, 4, 48) and frame['secondary'] == GROUPS
            and frame['primary'] == dict(method='Fp', comparator='F0', seed=SEED, draws=10000,
                                         population='all priced L rows'), 'not the L registration')
    require(gate['schema'] == 'eval10/blind/1' and not gate['replicates'] and not any(gate['run']['codes'])
            and gate['run']['jobs_sha256'] == sha(data['jobs.json']) and len(cases) == len(frame['rows']) == 1000
            and gate['rows'].keys() == jobs['jobs'].keys() == cases, 'incomplete blind L')
    images = protocol.bind(frame, data['packets.tsv'].decode('ascii'), resolve=panel.strict)
    for row in frame['rows']:
        case = row['id']
        result = gate['rows'][case]
        require(not result['pairs'] and not result['failed'] and set(result['gates']) == {'S', 'T'}
                and all(len(checks) == 4 and all(code == 8 for code, _ in checks) for checks in result['gates'].values())
                and jobs['jobs'][case]['release'] == row['release']
                and jobs['jobs'][case]['command'] == schedule.command(row, images[case], ['ST'], strided=True),
                'blind job drift: ' + case)
    proof = dict(peer=BLIND, plan=REGISTRATION, plan_sha256=sha(plan), raw_packets=sha(compact(images)),
                 peer_sha256={name: sha(content) for name, content in data.items()}, replicate=jobs['replicate'])
    return frame, images, proof


def census(frame, kernels):
    from eval10 import eq_inventory

    require(Path(eq_inventory.__file__).read_bytes() == roster.blob('tools/perfwave9/inventory.py', BLIND),
            'different Equality decoder')
    folder = DATA / 'eqbias/Tensile/library/gfx942'
    require({path.name: sha(path.read_bytes()) for path in folder.iterdir()} == frame['releases']['EqBias']['images'],
            'different Equality library')
    requested = defaultdict(dict)
    for row in frame['rows']:
        cell = row['cell']
        key = tuple(cell[field] for field in ('M', 'N', 'batch', 'K'))
        requested[row['release'], frame['kernels'][row['uid']]['table']][key] = row['index']
    matched = 0
    for job in inventory.tables({**inventory.RELEASES, 'EqBias': folder}):
        release, _, prefix = job
        if release == 'EqBias':
            cache = DATA / 'eq-index'
            eq_inventory.index_table(job, cache_root=cache)
            header, items, choices = eq_inventory.load(job, cache_root=cache)
            for index, kernel in items.items():
                require((release, index) not in kernels, 'duplicate Equality index')
                kernels[release, index] = kernel
        else:
            header, _, choices = inventory.load(job)
        require(header == frame['releases'][release]['tables'][prefix], 'different serialized table')
        wanted = requested[release, prefix]
        found = {tuple(shape): index for shape, index in choices if tuple(shape) in wanted}
        require(found == wanted, 'L incumbent not assigned to its exact source key')
        matched += len(found)
    require(matched == len(frame['rows']), 'missing exact dispatch')


def history(frame):
    from eval10 import strata

    previous, kernels, blocked, proof, releases = strata.history()
    panel_f, _, _ = support.frozen('F')
    panel_g = parse(roster.blob(confirm.PLAN, confirm.REGISTRATION))
    require(sha(compact(panel_g)) == confirm.PLAN_SHA and releases == panel_g['releases'] == panel_f['releases']
            and releases == {key: value for key, value in frame['releases'].items() if key != 'EqBias'},
            'different history releases')
    for key, prior, path in [('including_f', panel_f, support.PLANS['F']), ('including_g', panel_g, confirm.PLAN),
                             ('including_equality', None, None)]:
        if prior:
            require(proof == prior['history'], 'changed historical exclusions before ' + key)
            proof['sha256'][path] = sha(compact(prior))
            previous.extend(prior['rows'])
            for row in prior['rows']:
                for field in (*IDENTITY, 'macro'):
                    blocked[field].add(panel_d.token(row, field))
        else:
            census(frame, kernels)
        expand(list(kernels.values()), blocked)
        proof[key] = {name: len(values) for name, values in blocked.items()}
        proof[key + '_sha256'] = sha(encode({name: sorted(values) for name, values in blocked.items()}))
    require(proof == frame['history'], 'different L exposure closure')
    chosen, _ = panel_d.crosswalk(frame['rows'], kernels, blocked, previous, 3)
    require(chosen == frame['kernels'] and all(row['novel_macro'] == (row['macro'] not in blocked['macro'])
                                                for row in frame['rows']), 'different L incumbent or novelty')
    return dict(including_equality=proof['including_equality'], including_equality_sha256=proof['including_equality_sha256'],
                excluded=['phases 5-9', 'waves 1-3', 'split8', 'A/B/C/D', 'P20', 'E/F/G', 'Equality aliases'],
                disjoint_fields=list(IDENTITY), l_history_sha256=sha(encode(proof)))


def logic(group):
    (release, filename, digest), records = group
    if release != 'EqBias':
        return cohort.verify_logic(((filename, digest), records))
    raw = (inventory.FAMILY / 'Equality' / filename).read_bytes()
    require(sha(raw) == digest, 'different Equality logic')
    header = yaml.load(raw.split(b'\nExactLogic:\n', 1)[0], Loader=yaml.CSafeLoader)
    entries = unique((item['SolutionIndex'], item) for item in header['Solutions'])
    modes = []
    for case, index, uid, mode in records:
        state = header['DefaultSolution'] | entries[index]
        require(state['SolutionUID'] == uid and state['GlobalSplitUAlgorithm'] ==
                ('MultipleBufferSingleKernel' if mode == 3 else 'MultipleBuffer'), 'wrong Equality algorithm')
        if mode == 3:
            modes.append((case, state['MbskPrefetchMethod']))
    return modes


def helper_support(row, split, helpers):
    require(row['ga'] == 2 and split['gsu'] == 2 and len(split['launches']) == 2, 'not GA2 split two')
    helper = split['launches'][1]
    cell = row['cell']
    elements = cell['M'] * cell['N'] * cell['batch']
    vector = gcd(cell['M'], 4) if elements > 2048 else 1
    span = 256 * vector
    require(cell['batch'] == 1 and helper['width'] == 256 and helper['raw'][24:26] == [1, 2]
            and helper['groups'] == (elements + span - 1) // span, 'wrong L PostGSU geometry: ' + row['id'])
    if vector == 2:
        require(helper['symbol'] != helpers[row['out']]['2']['symbol'], 'unexpected R17 identity')
        reason = 'different_helper'
    else:
        reason = roster.fallback(row, split, helpers)
    return dict(arm='T' if row['natural'] == 1 else 'S', vector=vector, groups=helper['groups'],
                packet=helper['sha'], fallback=reason)


def admit(write):
    frame, images, proof = material()
    proof['exclusions'] = history(frame)
    graph = parse((ROOT / GRAPH).read_bytes())
    helpers = reduction.profiles()[3]
    groups, fallbacks, counts, post = defaultdict(list), {}, Counter(), {}
    for row in frame['rows']:
        case = row['id']
        kernel = frame['kernels'][row['uid']]
        recipe = kernel['recipe']
        size = recipe['size']
        mode, natural, parts = row['ga'], row['natural'], row['parts']
        require((natural, parts) in {(1, 2), (2, 1), (4, 1), (8, 1)} and mode in (2, 3)
                and row['arch'] == 'gfx942' and row['cell']['batch'] == 1 and kernel['threads'] in (128, 256)
                and size['CUOccupancy'] > 0 and size['globalAccumulation'] == mode
                and size['matrixInstruction'] == [16, 16, 8 if row['cell']['dtype'] == 'f32' else 16, 1]
                and not any(backend.cache_hint(size, side) for side in 'AB'), 'unsupported L launch: ' + case)
        counts[f'GA{mode}/{natural}->{parts}'] += 1
        digest = frame['releases'][row['release']]['tables'][kernel['table']]['source']
        groups[row['release'], kernel['filename'], digest].append((case, kernel['logic_index'], row['uid'], mode))
        split, = [item for item in images[case].values() if item['gsu'] > 1]
        if mode == 2:
            post[case] = helper_support(row, split, helpers)
            if post[case]['fallback']:
                fallbacks[case] = post[case]['fallback']
        else:
            require(roster.fallback(row, split, helpers) is None, 'unsupported GA3')
        for item in images[case].values():
            cell, _ = native.graph_input(row, recipe, item, graph, predict.NATIVE)
            launch, _ = extensions.resolved_launch(cell, recipe)
            forecast.protected(row, recipe, item, launch['grid'])
            require(cell['K'] >= item['gsu'] * cell['DU'], 'unsupported grid: ' + case)
    with ProcessPoolExecutor(2) as workers:
        modes = unique(pair for values in workers.map(logic, groups.items()) for pair in values)
    require(modes.keys() == {row['id'] for row in frame['rows'] if row['ga'] == 3} and not any(modes.values()),
            'different MBSK schedule')
    proof.update(decoder=roster.DECODER, inherited=support.FREEZE, counts=counts, cells=CELLS, mbsk=modes,
                 logic_files=len(groups), native_fallback=fallbacks, post=post, strided=True)
    publish(PROOF, encode(proof), write)
    print('L validation only; no prices', len(images), counts, Counter(fallbacks.values()), proof['exclusions'])


def check_sources():
    original, parent, profile = confirm.check_sources()
    reference = parse(verified(confirm.HELD, PRIOR))
    for name, digest in reference['wrapper'].items():
        require(sha(verified(TOOLS / name, PRIOR)) == digest, 'changed G composition wrapper')
    require(reference['adapter'] == original['adapter'] and reference['methods'] == confirm.METHODS
            and reference['inherited'] == support.FREEZE, 'different G adapter')
    return reference, parent, profile


def coverage(rows, prices, admission):
    strata = defaultdict(Counter)
    fallback = {}
    for row in rows:
        case = row['id']
        quote = prices[case]
        require(set(quote['cycles']) == set('ST') and not quote.get('stock_refusal')
                and len(quote['delta_pct']['gsu_strict']['edit']) == len(confirm.METHODS)
                and quote['native_fallback'] == admission['native_fallback'].get(case), 'unreported refusal: ' + case)
        key = '/'.join((row['logic_file'], row['stratum'], category(row)))
        stats = strata[key]
        stats.update(bodies=1, endpoints=2, packets=2 + int(case in admission['post']), refused=0)
        if quote['native_fallback']:
            post = admission['post'][case]
            require(post['fallback'] == quote['native_fallback'] and all(values[2:4] == values[4:6]
                    for values in quote['cycles'].values()), 'incorrect fallback model: ' + case)
            fallback[case] = dict(stratum=key, **post)
            stats[post['fallback']] += 1
    require(fallback.keys() == admission['native_fallback'].keys() and len(rows) == len(prices), 'incomplete census')
    return dict(by_stratum=strata, refused={}, native_fallback=fallback,
                rule='Per logic file x macro/size class x GA/direction. R17 service fallbacks are priced, not refused.')


def freeze(reference, parent, profile):
    require(not any(path.exists() for path in (HELD, BILLS, EDIT)), 'already published; never reprice L')
    proof = verified(PROOF, 'HEAD')
    admission = parse(proof)
    frame, images, binding = material()
    require(all(admission[key] == value for key, value in binding.items()) and admission['cells'] == CELLS
            and admission['exclusions']['l_history_sha256'] == sha(encode(frame['history']))
            and admission['mbsk'].keys() | admission['post'].keys() == images.keys()
            and not any(admission['mbsk'].values()), 'changed between admission and publication')
    wrapper = {name: sha(verified(TOOLS / name, 'HEAD')) for name in ('library.py', 'library.sh')}
    base, raw = forecast.priced(frame, images, admission['native_fallback'], parent, profile)
    bills = unique((record['case'], record['arms']) for record in map(parse, raw.splitlines()))
    rows = {case: confirm.compose(item, bills[case], profile['refill_us']) for case, item in base.items()}
    support_report = coverage(frame['rows'], rows, admission)
    secondary, composition = secondaries()
    document = dict(reference, tranche='L', primary=primary(), key_secondary=secondary, primary_stratum='all',
                    primary_n=len(rows), cells=CELLS, secondary_groups=GROUPS, composition_secondary=composition,
                    rows=rows, plan=REGISTRATION, plan_sha256=PLAN_SHA, peer=BLIND, library_wrapper=wrapper,
                    peer_sha256=binding['peer_sha256'], packets_sha256=PACKETS_SHA, strict_stock_bodies=len(rows),
                    components_sha256=sha(raw), disjoint_sha256=sha(proof), refusals=support_report['refused'],
                    calibration_expectation='S17 §15: lower error on GA3, not GA2 adds; GA2 removals unavailable.')
    raw_document = compact(document)
    original = parse(verified(confirm.EDIT, PRIOR))
    record = dict(schema='ga3-10/library/1', regime='gfx942, 750 W, static GA2/3, protected ST, blind L',
                  status='prospective; no labels or timing', structural_changes=[], primary=primary(),
                  secondaries=secondaries(), secondary_groups=GROUPS, coverage=support_report,
                  **{key: original[key] for key in ('nodes', 'edges', 'ops', 'paths', 'methods', 'gate', 'sensitivity')},
                  predicted_delta='graph/ga3-10/held-l.json:rows[case].delta_pct.gsu_strict.edit', measured_delta=None,
                  evidence=dict(inherited=support.FREEZE, composition=PRIOR, wrapper=reference['wrapper'],
                                library_wrapper=wrapper, plan=PLAN_SHA, proof=sha(proof), packets=PACKETS_SHA,
                                forecast=sha(raw_document), components=sha(raw)))
    publish(HELD, raw_document, True)
    publish(BILLS, raw, True)
    publish(EDIT, encode(record), True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--admit', action='store_true')
    action.add_argument('--verify', action='store_true')
    action.add_argument('--write', action='store_true')
    args = parser.parse_args()
    model = check_sources()
    if args.write:
        freeze(*model)
    else:
        admit(args.admit)
