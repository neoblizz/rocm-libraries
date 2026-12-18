#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -m cover11.forecast --check | {L3,L4,L5,L6,L7} [--write]. No timing labels."""

import argparse
from collections import Counter
from datetime import datetime
from pathlib import Path
import subprocess

from cover11 import admit, census, price, secondary
from ga3_10 import forecast, replicate, roster
from graph_origami.evidence import ROOT, git, parse, require, sha, verified
from perfwave9.panel import compact, save


PRIOR = '8d626dcf891d90c11c74d9729397c5d671bde838'
TOOLS = ROOT / 'tools/cover11'
SOURCES = ('admit.py', 'coverage.py', 'forecast.py', 'inventory.py', 'parent.sh', 'price.py', 'proof.py', 'wire.py')
INHERIT = ('native', 'profiles', 'graph_sha256', 'constants_sha256', 'stock', 'ext', 'rate', 'sources')


def check():
    subprocess.run([TOOLS / 'parent.sh'], check=True, cwd=ROOT)
    previous = parse(verified(replicate.HELD, PRIOR))
    parent, profile = forecast.model()
    require(all(previous[key] == parent[key] for key in INHERIT) and previous['refill'] == profile,
            'changed price inputs')
    for name, digest in previous['adapter'].items():
        require(sha(verified('tools/ga3_10/' + name, PRIOR)) == digest, 'adapter drift: ' + name)
    for name in ('forecast.py', 'protocol.py'):
        verified('tools/perfwave9/' + name, roster.DECODER)
    return previous, parent, profile


def graph_paths(previous, methods, group='L3'):
    paths = {key: previous['graph_paths'][key] for key in (price.EDIT, 'F0', 'F2', 'F2+GA3')}
    paths['Fp'] = 'No FNUZ pressure profile -> frozen F0 base clocks and native reduction -> TIME'
    if group == 'L6':
        paths['Fp'] = 'No i8 pressure profile -> frozen F0 base clocks and native reduction -> TIME'
    if group == 'L7':
        paths['Fp'] = previous['graph_paths']['Fp']
        paths['F2'] = 'Different BF16 B-gradient helper -> native post -> F2 = Fp before refill'
    paths['Fp-reuse'] = 'L2_MISS_BYTES / padded FNUZ FLOPs -> frozen phase-9 profiles -> compute -> overlap -> TIME'
    paths['Fp8'] = 'Same pressure as Fp-reuse -> exposed FP8 array profiles -> compute -> overlap -> TIME'
    paths['zero'] = 'No-change comparator; no clock, traffic or refill claim'
    return {key: paths[key] for key in (price.EDIT, *methods)}


def record(group, document, raw, previous, pin, instant):
    graph = parse(verified(replicate.EDIT, PRIOR))
    if group == 'L7':
        graph['nodes'].extend(['BIAS_GRADIENT_B', 'WORKSPACE'])
        graph['edges'].append('req:BIAS_GRADIENT_B->WORKSPACE')
    rows = document['rows']
    paths = document['graph_paths']
    methods = document['methods']
    identity = 'codex-cover11-' + group.lower() + '-forecast'
    evidence = dict(peer=document['peer'], **document['peer_sha256'], admission=document['disjoint_sha256'],
                    parent=PRIOR, forecast=sha(raw), components=document['components_sha256'],
                    graph=previous['graph_sha256'], constants=previous['constants_sha256'])
    predictions = []
    for case, row in rows.items():
        method = document['primary']['GA3'][0] if row['ga'] == 3 else 'F2+GA3'
        value = row['delta_pct'][price.EDIT]['edit'][methods.index(method)]
        predictions.append(dict(cell=case, arm='ST', method=method, pred_pct=value,
                                paths=[paths[price.EDIT], paths[method]]))
    return dict(schema='polymorphic-tensile/graph-v2-edit-record/1', id=identity, model_commit=pin, frozen_at=instant,
                status='frozen before measurement', edit=price.EDIT, ops=document['ops'], structural_changes=[],
                nodes=graph['nodes'], edges=graph['edges'], methods=methods, paths=paths, regime=document['regime'],
                primary=document['primary'], secondaries=document['secondaries'], predictions=predictions,
                predicted_delta=f'graph/cover11/held-{group.lower()}.json:rows[case].delta_pct.gsu_strict.edit',
                measured_delta=None, evidence=evidence)


def material(group, admission):
    frame, packets, binding = admit.registration(group, admission['peer'])
    require(all(admission[key] == value for key, value in binding.items()) and
            admission['checks']['bodies'] == len(frame['rows']) and not any(admission['checks']['hits'].values()),
            'admission mismatch')
    require(admission['checks']['proofs_sha256'] == sha(verified(census.OUT / (admit.EXTENSIONS[group]
            + '-exclusions.json'), 'HEAD')), 'different exposure set')
    if group != 'L3':
        require(admission['checks']['proof_ledgers'] == frame['history']['proof_ledgers']
                and admission['checks']['predecessors'] == frame['history']['predecessors'], 'joint exposure drift')
    return frame, packets, binding


def calibration(frame, pin):
    definition = admit.DEFINITION
    implementation = sha(verified(TOOLS / 'price.py', definition))
    if frame['cohort'] != 'L4':
        require('calibration' not in frame, 'unexpected early rate input')
        return None
    from cover11 import array

    decision, contract = frame['calibration'], frame['prerequisite']
    require(contract['definition'] == definition and contract['price_sha256'] == implementation
            and contract['design_sha256'] == sha(verified(array.PLAN, definition)), 'changed probe or forecast method')
    require(sha(verified(census.OUT / 'held-l3.json', contract['forecast']))
            == sha(verified(census.OUT / 'held-l3.json', pin)), 'different L3 forecast')
    revision = decision['revision']
    git('merge-base', '--is-ancestor', definition, revision)
    git('merge-base', '--is-ancestor', revision, pin)
    relative = array.RATES.relative_to(ROOT.parent).as_posix()
    if decision['profile'] is None:
        require(not git('ls-tree', '--name-only', revision, '--', relative), 'rates published before fallback')
        return None
    raw = verified(array.RATES, revision)
    result = parse(raw)
    registry = parse(roster.blob('orchestration/ledger/frozen.json', revision))
    require(sha(raw) == decision['sha256'] == registry[relative]['sha256']
            and result['receipt_sha256'] == decision['receipt_sha256']
            and result['schema'] == 'cover11/fp8-array-rates/1' and result == array.replay(decision['measurement']),
            'unbound array calibration')
    return result['profiles']


def project_f2(rows, components, methods):
    """D16: expose the pre-refill value already calculated by the unchanged C14 endpoint."""
    offset = methods.index('F2+GA3')
    require('F2' not in methods and methods[-1] == 'zero', 'wrong C14 projection')
    seen = set()
    for line in components.splitlines():
        entry = parse(line)
        case = entry['case']
        require(case in rows and case not in seen and set(entry['arms']) == {'S', 'T'}, 'wrong F2 case')
        seen.add(case)
        row = rows[case]
        for arm, bill in entry['arms'].items():
            values = row['cycles'][arm]
            base, refill = bill['f2']['total'], bill['refill']
            require(len(values) == len(methods) - 1 and 0 < base <= values[offset]
                    and base + refill['cycles'] == refill['total'] == values[offset]
                    and bill['f2']['original'] == values[methods.index('Fp')] == values[methods.index('F0')],
                    'different F2 endpoint or refill')
            values.insert(offset, base)
        vector = price.deltas(row['cycles'])
        output = row['delta_pct'][price.EDIT]
        require(output['edit'] == vector[:offset] + vector[offset + 1:], 'changed C14 comparator')
        output['edit'] = vector
    require(seen == rows.keys() and seen, 'incomplete F2 projection')
    return [*methods[:offset], 'F2', *methods[offset:]]


def document(group, pin, model):
    previous, parent, profile = model
    proof = verified(census.OUT / (group.lower() + '-admission.json'), pin)
    admission = parse(proof)
    frame, packets, binding = material(group, admission)
    wrappers = {name: sha(verified(TOOLS / name, pin)) for name in SOURCES}
    if group in ('L5', 'L6', 'L7'):
        wrappers['secondary.py'] = sha(verified(TOOLS / 'secondary.py', admit.SECONDARY))
        require(wrappers['secondary.py'] == sha(verified(TOOLS / 'secondary.py', pin)), 'changed E16 definition')
    operations = [operation for operation in previous['ops'] if operation.get('name') != 'Fp+M']
    operations.append(dict(op='bind typed launch to existing graph', name=group, structural_changes=[],
                           edit='USO1 fixed; auto GSU g>1 to 1, else 1 to 2; no substitution'))
    rates = calibration(frame, pin)
    comparisons = ['GA2: F2+GA3 minus F0 and zero', 'Spearman', 'resolution', 'direction',
                   'A/B/D', 'output width', 'layout', 'macro area', 'size']
    if group == 'L7':
        from cover11 import gradient

        wrappers['gradient.py'] = sha(verified(TOOLS / 'gradient.py', admit.GRADIENT))
        require(wrappers['gradient.py'] == sha(verified(TOOLS / 'gradient.py', pin)), 'changed D18 price')
        operations[-1]['edit'] = 'BF16 B-gradient, same USO1 incumbent; GA2 1 to 2 including native post and bias scratch'
        methods = secondary.METHODS
        rows, components = gradient.prices(frame, packets, parent, profile)
    elif group in ('L5', 'L6'):
        methods = secondary.METHODS
        comparisons.append('GA2 overall and 1->2: F2+GA3 minus Fp, F0 and zero')
        rows, components = secondary.prices(frame, packets, parent, profile)
    else:
        operations.append(dict(op='rewire pressure eligibility only', name='Fp-reuse', structural_changes=[],
                               base='F0', profile='busyrate9/array-rates.json', fitted=False))
        comparisons.insert(1, 'Fp-reuse minus F0')
        methods = price.methods(group, rates)
        rows, components = price.price(frame, packets, parent, profile, rates)
        if group == 'L4':
            require(rates is not None, 'D16 requires measured FP8 profiles')
            binding['calibration'] = frame['calibration']
            operations.append(dict(op='replace profile only', name='Fp8', structural_changes=[], base='Fp-reuse',
                                   profile=frame['calibration']['profile'], sha256=frame['calibration']['sha256'],
                                   fitted=False))
            comparisons.extend(['GA3: Fp minus zero', 'GA3: Fp8 minus Fp-reuse',
                                'GA2 by direction: Fp8 minus F0 and Fp-reuse minus F0'])
            methods = project_f2(rows, components, methods)
    require(rows.keys() == {row['id'] for row in frame['rows']}, 'unpriced registered row')
    result = dict(schema='cover11/held/1', **binding, parent=PRIOR, tranche=group, methods=methods,
                  primary=dict(frame['primary'], metric='median absolute log-ratio error difference',
                               rule='paired bootstrap over bodies; upper 95% endpoint strictly below zero'),
                  secondaries=comparisons,
                  regime='MI300X gfx942 304 CU 750 W; typed GSU, static GA2/GA3, protected ST, same incumbent',
                  units='100 * (T / S - 1), percent. Positive means slower. Cycles exclude the zero comparator.',
                  ops=operations, graph_paths=graph_paths(previous, methods, group),
                  **{key: previous[key] for key in INHERIT},
                  inherited=previous['inherited'], wrapper=wrappers, refill=profile, disjoint_sha256=sha(proof),
                  coverage=admission['checks'], components_sha256=sha(components), rows=rows,
                  fallback=Counter(row['native_fallback'] or 'inline' for row in rows.values()))
    if group == 'L7':
        result['regime'] = 'MI300X gfx942 304 CU 750 W; BF16 NT B-gradient, GA2 1 to 2 only, protected ST, same incumbent'
    return result, components


def publish(group, model, write):
    tag = group.lower()
    held = census.OUT / ('held-' + tag + '.json')
    graph = ROOT / ('graph/edits/codex-cover11-' + tag + '-forecast.json')
    if write:
        require(not held.exists() and not graph.exists(), 'panel already frozen')
        pin = git('rev-parse', 'HEAD')
        git('merge-base', '--is-ancestor', pin, 'origin/pt/codex-cover11')
    else:
        original = parse(graph.read_bytes())
        pin = original['model_commit']
    result, components = document(group, pin, model)
    raw = compact(result)
    instant = datetime.now().astimezone().isoformat() if write else original['frozen_at']
    edit = compact(record(group, result, raw, model[0], pin, instant))
    require(max(len(raw), len(edit)) < 5_000_000, 'split prediction artifact before publishing')
    component_dir = census.OUT if len(components) < 5_000_000 else census.DATA
    path = Path(component_dir) / (tag + '-components.jsonl')
    for target, payload in ((held, raw), (graph, edit), (path, components)):
        save(target, payload, write)
        print(target.name, sha(payload), len(payload))
    print('rows', len(result['rows']), result['fallback'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('group', nargs='?', choices=admit.EXTENSIONS)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    require(args.check == (args.group is None) and not (args.check and args.write), 'choose check or panel')
    model = check()
    if args.check:
        print('verified L2 inherited backend', PRIOR, model[0]['graph_sha256'])
    else:
        publish(args.group, model, args.write)


if __name__ == '__main__':
    main()
