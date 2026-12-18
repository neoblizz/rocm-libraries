#!/usr/bin/env python3
"""Usage: bash tools/ga3_10/confirm.sh --check | --admit PEER | --write (one blind G publication)."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import re

from busyrate9 import cohort, predict
from detaxis.registry import expand
from ga3_10 import forecast, frontier, roster, support
from ga3_10.frame import OUT, TOOLS
from graph_origami import backend, extensions
from graph_origami.evidence import GRAPH, ROOT, encode, git, parse, publish, require, sha, unique, verified
from perfwave9 import panel_d, protocol, schedule
from perfwave9 import forecast as native
from perfwave9.panel import IDENTITY, compact


PLAN = 'graph/eval10/g-plan.json'
PROOF = OUT / 'g-admission.json'
HELD = OUT / 'held-g.json'
BILLS = OUT / 'g-components.jsonl'
EDIT = ROOT / 'graph/edits/codex-ga3-10-g-forecast.json'
METHODS = [*forecast.methods('E')[:-1], 'Fp+M', 'zero']
SEED = 10032
PRIOR = support.FREEZE
REGISTRATION = '6f3734fd3325174fcf9c53cae972cee9b16338e6'
PLAN_SHA = '0d18144c327e14ece19a30585dc3e2d54aa8bfe58b648c4cb1e60e84cb6bbcb2'
PACKETS_SHA = '327f920f1057bec8bdeefbeebb2ca169bc72c5a3fec7d81533839745a224a73d'
CELLS = {'GA3/g1': 128, 'GA3/g2': 128, 'GA3/g4': 128, 'GA3/g8': 116, 'GA3/forced4': 128, 'GA3/forced8': 128}


def check_sources():
    reference = parse(verified(forecast.PATHS['E'], PRIOR))
    for name, digest in reference['adapter'].items():
        require(sha(verified(TOOLS / name, PRIOR)) == digest, 'changed E adapter')
    from eval10 import panel, strata

    for module in (panel, strata, protocol, schedule, native):
        path = Path(module.__file__)
        require(path.read_bytes() == roster.blob('tools/' + path.parent.name + '/' + path.name, roster.DECODER),
                'different E decoder')
    parent, profile = forecast.model()
    require(profile == reference['refill'] and all(reference[key] == parent[key] for key in
            ('native', 'sources', 'profiles', 'constants_sha256', 'graph_sha256', 'rate', 'stock', 'ext')),
            'changed E backend or price sources')
    return reference, parent, profile


def contrast(method, comparator, population):
    result = forecast.primary('E')
    result.update(method=method, comparator=comparator, population=population,
                  rule=f'paired body percentile 95% CI upper({method} minus {comparator}) < 0',
                  inference=dict(seed=SEED, draws=10000))
    return result


def primary():
    return contrast('Fp', 'F0', 'E-like G cases in plan order: 1->2 and natural 2/4/8->1; no forced 1->4/8')


def secondaries():
    return [contrast(method, base, 'M changes the price; report forced 1->4 and 1->8 separately')
            for method, base in [('F2+GA3', 'F2'), ('Fp+M', 'Fp')]]


def compose(price, arms, refill_us):
    cycles = {}
    for arm, parts in [('S', price['natural']), ('T', price['parts'])]:
        original = price['cycles'][arm]
        bill = arms[arm]
        prior = bill['refill']
        require(original[3] == bill['f2']['original'] and original[5] == bill['f2']['total']
                and original[6] == prior['total'] == original[5] + prior['cycles'], 'incorrect Fp or F2')
        term = frontier.price(original[3], price['tiles'], prior['occupancy'], prior['groups'], parts, refill_us)
        require(dict(term, total=prior['total']) == prior, 'different refill cost')
        cycles[arm] = [*original, term['total']]
    delta = native.delta(cycles['S'], cycles['T'])
    require(delta[:-2] + delta[-1:] == price['delta_pct']['gsu_strict']['edit'], 'changed inherited contrast')
    return dict(price, cycles=cycles, delta_pct={'gsu_strict': {'edit': delta}})


def history(frame):
    from eval10 import strata

    previous, kernels, blocked, proof, releases = strata.history()
    panel_f, _, _ = support.frozen('F')
    require(proof == panel_f['history'] and releases == panel_f['releases'] == frame['releases'], 'prior census')
    for row in panel_f['rows']:
        for field in (*IDENTITY, 'macro'):
            blocked[field].add(panel_d.token(row, field))
    expand(list(kernels.values()), blocked)
    chosen, _ = panel_d.crosswalk(frame['rows'], kernels, blocked, previous + panel_f['rows'], 3)
    require(chosen == frame['kernels'], 'different incumbent before closure')
    proof.update(including_f={key: len(values) for key, values in blocked.items()},
                 including_f_sha256=sha(encode({name: sorted(values) for name, values in blocked.items()})))
    proof['sha256'][support.PLANS['F']] = sha(compact(panel_f))
    require(proof == frame['history'], 'exclusion digest differs from G')
    return dict(including_f=proof['including_f'], including_f_sha256=proof['including_f_sha256'],
                excluded=['phases 5-9', 'waves 1-3', 'split8', 'A/B/C/D', 'P20', 'E/F'],
                disjoint_fields=list(IDENTITY), g_history_sha256=sha(encode(frame['history'])))


def category(row):
    forced = row['natural'] == 1 and row['parts'] in (4, 8)
    regime = 'forced' + str(row['parts']) if forced else 'primary'
    require(row['stratum'] == regime, 'changed G population')
    return 'GA3/' + regime if forced else support.category(row)


def replicas(rows):
    ranks = defaultdict(list)
    for row in rows:
        ranks[category(row)].append((sha(('pw10-G-replicate:' + row['uid']).encode('ascii')), row['id']))
    require({key: len(values) for key, values in ranks.items()} == CELLS, 'different registered counts')
    return sorted(case for values in ranks.values() for _, case in sorted(values)[:(len(values) + 9) // 10])


def material(peer):
    from eval10 import panel

    require(re.fullmatch('[0-9a-f]{11,40}', peer), 'expected blind G commit')
    revision = git('rev-parse', '--verify', peer + '^{commit}')
    git('merge-base', '--is-ancestor', revision, 'origin/pt/codex-eval10')
    data = {name: roster.blob('graph/eval10/g-' + name, revision) for name in ('packets.tsv', 'jobs.json', 'gate.json')}
    jobs, gate = parse(data['jobs.json']), parse(data['gate.json'])
    registration = jobs['registration']
    git('merge-base', '--is-ancestor', registration, revision)
    plan = roster.blob(PLAN, registration)
    frame = parse(plan)
    cases = {row['id'] for row in frame['rows']}
    require(frame['cohort'] == 'G' and registration == REGISTRATION and plan == roster.blob(PLAN, revision)
            and sha(plan) == jobs['plan_sha256'] == PLAN_SHA and replicas(frame['rows']) == jobs['replicate']
            and jobs['build']['packets_sha256'] == sha(data['packets.tsv']) == PACKETS_SHA
            and jobs['build']['input_sha256'] == sha(panel.pack_input(frame))
            and (jobs['blocks'], jobs['warm'], jobs['hot']) == (8, 4, 48), 'not the G registration')
    require(gate['schema'] == 'eval10/blind/1' and not gate['replicates'] and not any(gate['run']['codes'])
            and gate['run']['jobs_sha256'] == sha(data['jobs.json']) and len(cases) == len(frame['rows'])
            and gate['rows'].keys() == jobs['jobs'].keys() == cases, 'incomplete blind G')
    images = protocol.bind(frame, data['packets.tsv'].decode('ascii'), resolve=panel.strict)
    for row in frame['rows']:
        case = row['id']
        result = gate['rows'][case]
        require(not result['pairs'] and not result['failed'] and set(result['gates']) == {'S', 'T'}
                and all(len(checks) == 4 and all(code == 8 for code, _ in checks) for checks in result['gates'].values())
                and jobs['jobs'][case]['release'] == row['release']
                and jobs['jobs'][case]['command'] == schedule.command(row, images[case], ['ST']), 'blind job drift')
    proof = dict(peer=revision, plan=registration, plan_sha256=sha(plan), raw_packets=sha(compact(images)),
                 peer_sha256={name: sha(content) for name, content in data.items()}, replicate=jobs['replicate'])
    return frame, images, proof


def admit(peer):
    frame, images, proof = material(peer)
    proof['exclusions'] = history(frame)
    graph = parse((ROOT / GRAPH).read_bytes())
    groups = defaultdict(list)
    counts = Counter()
    for row in frame['rows']:
        case = row['id']
        kernel = frame['kernels'][row['uid']]
        recipe = kernel['recipe']
        size = recipe['size']
        natural, parts = row['natural'], row['parts']
        require((natural, parts) in {(1, 2), (1, 4), (1, 8), (2, 1), (4, 1), (8, 1)} and row['ga'] == 3
                and row['arch'] == 'gfx942' and row['cell']['batch'] == 1 and kernel['threads'] in (128, 256)
                and size['CUOccupancy'] > 0 and size['globalAccumulation'] == 3
                and size['matrixInstruction'] == [16, 16, 8 if row['cell']['dtype'] == 'f32' else 16, 1]
                and not any(backend.cache_hint(size, side) for side in 'AB'), 'unsupported inline G launch')
        counts[f'{natural}->{parts}'] += 1
        digest = frame['releases'][row['release']]['tables'][kernel['table']]['source']
        groups[kernel['filename'], digest].append((case, kernel['logic_index'], row['uid'], 3))
        for item in images[case].values():
            cell, _ = native.graph_input(row, recipe, item, graph, predict.NATIVE)
            launch, _ = extensions.resolved_launch(cell, recipe)
            forecast.protected(row, recipe, item, launch['grid'])
            require(len(item['launches']) == 1 and cell['K'] >= item['gsu'] * cell['DU'], 'unsupported grid')
    with ProcessPoolExecutor(2) as workers:
        modes = unique(pair for values in workers.map(cohort.verify_logic, groups.items()) for pair in values)
    require(modes.keys() == images.keys() and not any(modes.values()), 'missing inline schedule')
    proof.update(decoder=roster.DECODER, inherited=PRIOR, counts=counts, mbsk=modes)
    publish(PROOF, encode(proof), True)
    print('G no prices', len(images), counts, proof['exclusions']['including_f'])


def freeze(reference, parent, profile):
    require(not any(path.exists() for path in (HELD, BILLS, EDIT)), 'already published; never reprice G')
    admission = parse(verified(PROOF, 'HEAD'))
    frame, images, proof = material(admission['peer'])
    require(all(admission[key] == value for key, value in proof.items()) and admission['mbsk'].keys() == images.keys()
            and not any(admission['mbsk'].values()), 'changed between admission and publication')
    base, raw = forecast.priced(frame, images, {}, parent, profile)
    bills = unique((record['case'], record['arms']) for record in map(parse, raw.splitlines()))
    rows = {case: compose(item, bills[case], profile['refill_us']) for case, item in base.items()}
    paths = dict(reference['graph_paths'])
    paths['Fp+M'] = 'Fp + ' + forecast.replay.PATH
    wrapper = {name: sha(verified(TOOLS / name, 'HEAD')) for name in ('confirm.py', 'confirm.sh')}
    ops = [*reference['ops'], dict(op='compose', name='Fp+M', base='Fp', increment='same M as F2+GA3',
                                   structural_changes=[])]
    second, composition = secondaries()
    document = dict(reference, tranche='G', inherited=PRIOR, primary=primary(), key_secondary=second,
                    primary_stratum='primary', primary_n=500, cells=CELLS,
                    composition_secondary=composition, methods=METHODS, rows=rows, ops=ops, graph_paths=paths,
                    plan=proof['plan'], plan_sha256=proof['plan_sha256'], peer=proof['peer'], wrapper=wrapper,
                    peer_sha256=proof['peer_sha256'], packets_sha256=proof['peer_sha256']['packets.tsv'],
                    strict_stock_bodies=len(rows), components_sha256=sha(raw), disjoint_sha256=sha(PROOF.read_bytes()),
                    calibration_expectation='S13: Fp beats F0 on E-like cells; M may overprice when added to Fp. §12.')
    raw_document = compact(document)
    original = parse(verified(forecast.RECORD, PRIOR))
    record = dict(schema='ga3-10/confirmation/1', regime='gfx942 static GA3 protected ST, 750 W; blind G',
                  status='prospective; no labels or timing', nodes=original['nodes'], edges=original['edges'],
                  ops=ops, structural_changes=[], paths=paths, methods=METHODS, primary=primary(),
                  secondaries=secondaries(), gate=original['gate'], sensitivity=original['sensitivity'],
                  predicted_delta='graph/ga3-10/held-g.json:rows[case].delta_pct.gsu_strict.edit', measured_delta=None,
                  evidence=dict(inherited=PRIOR, wrapper=wrapper, plan=proof['plan_sha256'], proof=sha(PROOF.read_bytes()),
                                packets=document['packets_sha256'], forecast=sha(raw_document), components=sha(raw)))
    publish(HELD, raw_document, True)
    publish(BILLS, raw, True)
    publish(EDIT, encode(record), True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--check', action='store_true')
    action.add_argument('--admit', metavar='GATE_COMMIT')
    action.add_argument('--write', action='store_true')
    args = parser.parse_args()
    model = check_sources()
    if args.check:
        print('verified E adapter and backend', PRIOR)
    elif args.admit:
        admit(args.admit)
    else:
        freeze(*model)
