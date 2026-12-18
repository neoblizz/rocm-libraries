#!/usr/bin/env python3
"""Usage: tools/tcov11/disk.py tools/cover11/cpu.sh python3 -B -m tcov11.forecast [--group L11] [--write]."""

import argparse
from collections import Counter
from datetime import datetime
import math

from cover11 import forecast as parent
from graph_origami.evidence import ROOT, git, parse, require, sha, verified
from perfwave9.panel import compact, save
from tcov11 import admit, census, plain, price, tariff


SOURCES = ('admit', 'forecast', 'price', 'wire', 'coverage', 'inventory', 'closure', 'fresh', 'proof', 'releases',
           'release', 'mixed', 'dense', 'serial', 'tariff', 'retirement', 'preflight')
REGIMES = {'x4t': 'explicit TN F8/B8 to BF16', 'x4e': 'Equality FNUZ, GA2 1 to 2',
           'x4m': 'mixed F8/Half or Half/F8, two Half MAC inputs, GA2 1 to 2',
           'x4p': 'Equality plain epilogue, Half/BF16/XFloat32 MAC, no side outputs'}


def validate(frame, rows, binding, methods):
    require(len(rows) == len(frame['rows']) and rows.keys() == {row['id'] for row in frame['rows']}, 'changed roster')
    for source in frame['rows']:
        item = rows[source['id']]
        require(all(source[key] == item[key] for key in ('uid', 'body', 'symbol', 'problem', 'ga', 'natural', 'parts'))
                and item['comparisons'] == {'gsu_strict': {'edit': 'ST'}}, 'wrong incumbent or endpoint')
        cycles = item['cycles']
        require(cycles.keys() == {'S', 'T'} and all(len(values) + 1 == len(methods) and all(
                math.isfinite(value) and value > 0 for value in values) for values in cycles.values()), 'endpoint drift')
        if 'Fp8' in methods or source['cell']['dtype'] == 'f32':
            require(all(values[0] == values[1] for values in cycles.values()), 'pressure outside Half MAC')
        if source.get('extension') == 'x4m':
            require(item['native_fallback'] == 'different_helper' and all(values[1] == values[2]
                    for values in cycles.values()), 'invalid mixed service transfer')
        ratios = [100 * (after / before - 1) for before, after in zip(cycles['S'], cycles['T'], strict=True)]
        require(item['delta_pct'] == {'gsu_strict': {'edit': [*ratios, 0.]}}, 'incorrect price ratio')
    require(sha(compact({case: item['packets_sha256'] for case, item in rows.items()})) == binding, 'changed ST pair')


def document(pin, group):
    extension, _, definition = admit.PANELS[group]
    sources = SOURCES + (('plain', 'controls') if extension == 'x4p' else ())
    wrappers = {name + '.py': sha(verified('tools/tcov11/' + name + '.py', pin)) for name in sources}
    admission = verified(admit.target(group), pin)
    audit = parse(admission)
    frame, packets, binding, _ = admit.registration(audit['peer'], group, audit['builder'])
    history, checks = frame['history'], audit['checks']
    if group != 'L11':
        require(checks['selector'] == admit.preflight.run(frame) and not checks['selector']['refused']
                and checks['terminal_sha256'] == admit.retirement.TERMINAL, 'unverified selector or terminal')
    require(all(audit[key] == value for key, value in binding.items()) and not any(checks['hits'].values())
            and checks['bodies'] == len(frame['rows']) and checks['joint_sha256'] == history['closure_sha256']
            and all(history[key] == checks[key] for key in ('proof_ledgers', 'predecessors', 'trimmed', 'extra_proofs'))
            and checks['proofs_sha256'] == history['proof_ledger_sha256'] ==
            sha(verified(census.OUT / (extension + '-exclusions.json'), pin))
            and wrappers[definition + '.py'] == frame['prerequisite']['price_sha256'], 'wrong admission or price')
    previous, model, profile = parent.check()
    operations = [item for item in previous['ops'] if item.get('name') != 'Fp+M']
    operations.append(dict(op='hold incumbent and USO1; toggle resolved GSU', binding=REGIMES[extension]))
    if 'calibration' in binding:
        rates, receipt = price.calibration()
        require(receipt == binding['calibration'], 'unbound calibration')
        methods = price.METHODS
        operations.extend([dict(op='rewire L2 miss pressure into F0 clock only', name='Fp-reuse', fitted=False),
                           dict(op='use the frozen exposed FP8 array clock only', name='Fp8', base='Fp-reuse',
                                profile=receipt['profile'], sha256=receipt['sha256'], fitted=False)])
    else:
        methods = tariff.METHODS
    if extension == 'x4t':
        rows, components = price.prices(frame, packets, model, profile, rates)
        paths = parent.graph_paths(previous, methods, 'L4')
    elif extension == 'x4p':
        rows, components = plain.prices(frame, packets, model, profile)
        paths = plain.paths(previous)
    else:
        rows, components = tariff.prices(frame, packets, model, profile)
        paths = tariff.paths(previous, extension)
    validate(frame, rows, checks['binding'], methods)
    rule = ('D27a: descriptive only; no verdict' if admit.descriptive(group, frame['rows']) else
            'paired bootstrap over bodies; upper 95% endpoint strictly below zero')
    result = dict(schema='cover11/held/1', **binding, parent=parent.PRIOR, tranche=group, methods=methods,
                  primary=dict(admit.primary(group), metric='median absolute log-ratio error difference',
                               rule=rule),
                  secondaries=frame['secondary'],
                  regime='gfx942 MI300X 304 CU 750 W; static, protected ST; ' + REGIMES[extension],
                  units='100 * (T / S - 1), percent. Positive means slower. Cycles exclude zero.',
                  ops=operations, graph_paths=paths,
                  **{key: previous[key] for key in parent.INHERIT}, inherited=previous['inherited'],
                  wrapper=wrappers, refill=profile, disjoint_sha256=sha(admission), coverage=audit['checks'],
                  components_sha256=sha(components), rows=rows,
                  fallback=Counter(row['native_fallback'] or 'inline' for row in rows.values()))
    return result, components, previous


def publish(group, write):
    tag = group.lower()
    held = census.OUT / ('held-' + tag + '.json')
    edit = ROOT / 'graph/edits' / ('codex-tcov11-' + tag + '-forecast.json')
    if write:
        require(not edit.exists() and not held.exists(), group + ' already forecast')
        pin = git('rev-parse', 'HEAD')
        git('merge-base', '--is-ancestor', pin, 'origin/pt/codex-tcov11')
    else:
        original = parse(edit.read_bytes())
        pin = original['model_commit']
    result, components, previous = document(pin, group)
    raw = compact(result)
    instant = datetime.now().astimezone().isoformat() if write else original['frozen_at']
    graph = parent.record(group, result, raw, previous, pin, instant)
    graph.update(id=edit.stem, predicted_delta=str(held.relative_to(ROOT)) + ':rows[case].delta_pct.gsu_strict.edit')
    if 'calibration' in result:
        graph['evidence']['calibration'] = result['calibration']['sha256']
    graph['evidence']['case_to_ST_sha256'] = result['coverage']['binding']
    require(max(len(raw), len(compact(graph))) < 5_000_000, 'prediction needs splitting')
    component_path = (census.OUT if len(components) < 5_000_000 else census.DATA) / (tag + '-components.jsonl')
    for path, payload in [(held, raw), (edit, compact(graph)), (component_path, components)]:
        save(path, payload, write)
        print(path.name, len(payload), sha(payload))
    print(len(result['rows']), result['methods'], result['fallback'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--group', choices=admit.PANELS, default='L11')
    args = parser.parse_args()
    publish(args.group, args.write)
