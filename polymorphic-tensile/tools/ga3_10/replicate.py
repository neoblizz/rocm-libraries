#!/usr/bin/env python3
"""Usage: bash tools/ga3_10/replicate.sh --check | --admit PEER | --verify | --write. No L2 timing inputs."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
import re

from busyrate9 import predict, reduction
from detaxis.registry import expand
from ga3_10 import additions, confirm, forecast, library, roster, support
from ga3_10.frame import OUT, TOOLS
from ga3_10.library import coverage
from graph_origami import backend, extensions
from graph_origami.evidence import GRAPH, ROOT, encode, git, parse, publish, require, sha, unique, verified
from perfwave9 import panel_d, protocol, schedule
from perfwave9 import forecast as native
from perfwave9.panel import IDENTITY, compact


PRIOR = 'f2f2d1aa58be24794de81e72d964e412ce9e2f55'
CONTRACT = '39742e0ad3ca8b4ac7cedde295cc4e124c982cdf'
REGISTRATION = 'df5e1a39ac83846969d4a48d9759b4e17f923d6a'
PLAN = 'graph/eval10/l2-plan.json'
KERNELS = 'graph/eval10/l2-kernels.json'
PLAN_SHA = '81523268f90701c98f68f8b731122a33fdf1776ddf9636a51d70aa3d2ccec68a'
KERNELS_SHA = '1220f8c61a7171c0112c38507bf6c72f5023ee0e88c78d578b4d7712a8d98231'
PACKETS_SHA = 'f65e164d1100c4dc208d884792125c8b2df074e783733e505997cd514aafb7f1'
JOBS_SHA = '2bf1165a7d14a96855792cc8d349840fec8b80bf1bbe25e3d5b0b670a19194ad'
PROOF = OUT / 'l2-admission.json'
HELD = OUT / 'held-l2.json'
BILLS = OUT / 'l2-components.jsonl'
EDIT = ROOT / 'graph/edits/codex-ga3-10-l2-forecast.json'
CELLS = {'GA2/g1': 13, 'GA3/g1': 1561, 'GA3/g>1': 426}
SEED = 10036


def contrast(method, comparator):
    result = library.contrast(method, comparator)
    result.update(population='all priced L2 rows in plan order', inference=dict(seed=SEED, draws=10000))
    return result


def primary():
    return contrast('Fp', 'F0')


def secondaries():
    return [contrast(test['method'], test['comparator']) for test in library.secondaries()]


def replicas(rows):
    ranks = defaultdict(list)
    for row in rows:
        ranks[library.category(row)].append((sha(('pw10-L2-replicate:' + row['uid']).encode('ascii')), row['id']))
    require({key: len(values) for key, values in ranks.items()} == CELLS, 'wrong L2 populations')
    return sorted(case for values in ranks.values() for _, case in sorted(values)[:(len(values) + 9) // 10])


def registration():
    raw = roster.blob(PLAN, REGISTRATION)
    kernels = roster.blob(KERNELS, REGISTRATION)
    frame = parse(raw)
    require(sha(raw) == PLAN_SHA and frame['cohort'] == 'L2' and 'kernels' not in frame
            and frame['kernels_sha256'] == sha(kernels) == KERNELS_SHA and frame['secondary'] == library.GROUPS
            and frame['primary'] == dict(method='Fp', comparator='F0', seed=SEED, draws=10000,
                                         population='all priced L2 rows')
            and frame['regularity']['seed'] == additions.SEED == SEED and frame['regularity']['draws'] == additions.DRAWS,
            'different L2 plan or kernel directory')
    frame['kernels'] = parse(kernels)
    require(frame['kernels'].keys() == {row['uid'] for row in frame['rows']} and len(frame['kernels']) == 2000,
            'incomplete kernel directory')
    return frame


def material(peer):
    from eval10 import panel

    require(re.fullmatch('[0-9a-f]{11,40}', peer), 'expected blind L2 commit')
    revision = git('rev-parse', '--verify', peer + '^{commit}')
    git('merge-base', '--is-ancestor', REGISTRATION, revision)
    git('merge-base', '--is-ancestor', revision, 'origin/pt/codex-eval10')
    frame = registration()
    data = {name: roster.blob('graph/eval10/l2-' + name, revision) for name in ('packets.tsv', 'jobs.json', 'gate.json')}
    jobs, gate = parse(data['jobs.json']), parse(data['gate.json'])
    wire = ('\n'.join(protocol.inputs(frame, resolve=panel.strict, strided=True)) + '\n').encode()
    require(jobs['registration'] == REGISTRATION and sha(roster.blob(PLAN, revision)) == jobs['plan_sha256'] == PLAN_SHA
            and sha(roster.blob(KERNELS, revision)) == KERNELS_SHA and replicas(frame['rows']) == jobs['replicate']
            and jobs['build']['packets_sha256'] == sha(data['packets.tsv']) == PACKETS_SHA
            and jobs['build']['input_sha256'] == sha(wire) and len(data['packets.tsv'].splitlines()) == 4013
            and (jobs['blocks'], jobs['warm'], jobs['hot']) == (8, 4, 48), 'not the L2 registration')
    cases = {row['id'] for row in frame['rows']}
    require(gate['schema'] == 'eval10/blind/1' and not gate['replicates'] and not any(gate['run']['codes'])
            and gate['run']['jobs_sha256'] == sha(data['jobs.json']) == JOBS_SHA and len(cases) == len(frame['rows']) == 2000
            and gate['rows'].keys() == jobs['jobs'].keys() == cases, 'incomplete blind L2')
    images = protocol.bind(frame, data['packets.tsv'].decode('ascii'), resolve=panel.strict)
    for row in frame['rows']:
        case = row['id']
        result = gate['rows'][case]
        require(not result['pairs'] and not result['failed'] and set(result['gates']) == {'S', 'T'}
                and all(len(checks) == 4 and all(code == 8 for code, _ in checks) for checks in result['gates'].values())
                and jobs['jobs'][case]['release'] == row['release']
                and jobs['jobs'][case]['command'] == schedule.command(row, images[case], ['ST'], strided=True),
                'blind L2 job drift: ' + case)
    proof = dict(peer=revision, plan=REGISTRATION, plan_sha256=PLAN_SHA, kernels_sha256=KERNELS_SHA,
                 raw_packets=sha(compact(images)), peer_sha256={name: sha(content) for name, content in data.items()},
                 replicate=jobs['replicate'])
    return frame, images, proof


def history(frame):
    from eval10 import strata

    previous, kernels, blocked, proof, releases = strata.history()
    panel_f, _, _ = support.frozen('F')
    panel_g = parse(roster.blob(confirm.PLAN, confirm.REGISTRATION))
    panel_l = parse(roster.blob(library.PLAN, library.REGISTRATION))
    require(releases == panel_g['releases'] == panel_f['releases'] and panel_l['releases'] == frame['releases']
            and releases == {key: value for key, value in frame['releases'].items() if key != 'EqBias'},
            'different L2 history releases')
    for key, prior, path in [('including_f', panel_f, support.PLANS['F']), ('including_g', panel_g, confirm.PLAN),
                             ('including_equality', None, None), ('including_l', panel_l, library.PLAN)]:
        if prior:
            require(proof == prior['history'], 'changed exposure closure before ' + key)
            proof['sha256'][path] = sha(compact(prior))
            previous.extend(prior['rows'])
            for row in prior['rows']:
                for field in (*IDENTITY, 'macro'):
                    blocked[field].add(panel_d.token(row, field))
        else:
            library.census(frame, kernels)
        expand(list(kernels.values()), blocked)
        proof[key] = {name: len(values) for name, values in blocked.items()}
        proof[key + '_sha256'] = sha(encode({name: sorted(values) for name, values in blocked.items()}))
    require(proof == frame['history'], 'different L2 exposure closure')
    chosen, _ = panel_d.crosswalk(frame['rows'], kernels, blocked, previous, 3)
    require(chosen == frame['kernels'] and all(row['novel_macro'] == (row['macro'] not in blocked['macro'])
                                                for row in frame['rows']), 'different L2 incumbent or novelty')
    return dict(including_l=proof['including_l'], including_l_sha256=proof['including_l_sha256'],
                excluded=['phases 5-9', 'waves 1-3', 'split8', 'A/B/C/D', 'P20', 'E/F/G/L', 'Equality aliases'],
                disjoint_fields=list(IDENTITY), l2_history_sha256=sha(encode(proof)))


def admit(peer, write):
    frame, images, proof = material(peer)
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
                and not any(backend.cache_hint(size, side) for side in 'AB'), 'unsupported L2 launch: ' + case)
        counts[f'GA{mode}/{natural}->{parts}'] += 1
        digest = frame['releases'][row['release']]['tables'][kernel['table']]['source']
        groups[row['release'], kernel['filename'], digest].append((case, kernel['logic_index'], row['uid'], mode))
        split, = [item for item in images[case].values() if item['gsu'] > 1]
        if mode == 2:
            post[case] = library.helper_support(row, split, helpers)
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
        modes = unique(pair for values in workers.map(library.logic, groups.items()) for pair in values)
    require(modes.keys() == {row['id'] for row in frame['rows'] if row['ga'] == 3} and not any(modes.values()),
            'different MBSK schedule')
    proof.update(decoder=roster.DECODER, inherited=support.FREEZE, counts=counts, cells=CELLS, mbsk=modes,
                 logic_files=len(groups), native_fallback=fallbacks, post=post, strided=True, predecessor=PRIOR)
    publish(PROOF, encode(proof), write)
    print('L2 validation only; no prices', len(images), counts, Counter(fallbacks.values()), proof['exclusions'])


def check_sources():
    prior, parent, profile = library.check_sources()
    reference = parse(verified(library.HELD, PRIOR))
    for name, digest in reference['library_wrapper'].items():
        require(sha(verified(TOOLS / name, PRIOR)) == digest, 'changed L wrapper')
    require(all(reference[key] == prior[key] for key in ('adapter', 'wrapper', 'methods', 'inherited', 'ops',
            'refill', 'native', 'graph_paths', 'sources', 'profiles', 'rate', 'stock', 'ext', 'decoder')),
            'different L adapter or service inputs')
    require(parse(verified(additions.EDIT, CONTRACT))['future_descriptive_check'] == additions.TEST
            and verified(TOOLS / 'additions.py', CONTRACT), 'changed regularity test')
    return reference, parent, profile


def freeze(reference, parent, profile):
    require(not any(path.exists() for path in (HELD, BILLS, EDIT)), 'already published; never reprice L2')
    proof = verified(PROOF, 'HEAD')
    admission = parse(proof)
    frame, images, binding = material(admission['peer'])
    require(all(admission[key] == value for key, value in binding.items()) and admission['cells'] == CELLS
            and admission['exclusions']['l2_history_sha256'] == sha(encode(frame['history']))
            and admission['mbsk'].keys() | admission['post'].keys() == images.keys()
            and not any(admission['mbsk'].values()), 'changed between admission and publication')
    wrapper = {name: sha(verified(TOOLS / name, 'HEAD')) for name in ('replicate.py', 'replicate.sh')}
    base, raw = forecast.priced(frame, images, admission['native_fallback'], parent, profile)
    bills = unique((record['case'], record['arms']) for record in map(parse, raw.splitlines()))
    rows = {case: confirm.compose(item, bills[case], profile['refill_us']) for case, item in base.items()}
    support_report = coverage(frame['rows'], rows, admission)
    secondary, composition = secondaries()
    document = dict(reference, tranche='L2', primary=primary(), key_secondary=secondary, primary_n=len(rows),
                    cells=CELLS, composition_secondary=composition, regularity=frame['regularity'], predecessor=PRIOR,
                    rows=rows, plan=REGISTRATION, plan_sha256=PLAN_SHA, kernels_sha256=KERNELS_SHA,
                    peer=binding['peer'], replication_wrapper=wrapper, peer_sha256=binding['peer_sha256'],
                    packets_sha256=PACKETS_SHA, strict_stock_bodies=len(rows), components_sha256=sha(raw),
                    disjoint_sha256=sha(proof), refusals=support_report['refused'],
                    calibration_expectation='S24 §19: expect lower error on GA3, not established on GA2.')
    raw_document = compact(document)
    original = parse(verified(library.EDIT, PRIOR))
    record = dict(original, schema='ga3-10/replication/1', regime='gfx942, 750 W, static GA2/3, protected ST, blind L2',
                  primary=primary(), secondaries=secondaries(), coverage=support_report,
                  regularity=additions.TEST, predicted_delta='graph/ga3-10/held-l2.json:rows[case].delta_pct.gsu_strict.edit',
                  evidence=dict(inherited=support.FREEZE, composition=library.PRIOR, predecessor=PRIOR,
                                wrapper=reference['wrapper'], library_wrapper=reference['library_wrapper'],
                                replication_wrapper=wrapper, plan=PLAN_SHA, kernels=KERNELS_SHA, proof=sha(proof),
                                packets=PACKETS_SHA, forecast=sha(raw_document), components=sha(raw), regularity=CONTRACT))
    publish(HELD, raw_document, True)
    publish(BILLS, raw, True)
    publish(EDIT, encode(record), True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--check', action='store_true')
    action.add_argument('--admit', metavar='GATE_COMMIT')
    action.add_argument('--verify', action='store_true')
    action.add_argument('--write', action='store_true')
    args = parser.parse_args()
    model = check_sources()
    if args.check:
        print('L2 registered', len(registration()['rows']), 'L path', PRIOR)
    elif args.write:
        freeze(*model)
    else:
        admit(args.admit or parse(PROOF.read_bytes())['peer'], bool(args.admit))
