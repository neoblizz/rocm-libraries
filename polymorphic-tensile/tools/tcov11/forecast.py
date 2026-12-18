#!/usr/bin/env python3
"""Usage: tools/tcov11/disk.py tools/cover11/cpu.sh python3 -B -m tcov11.forecast [--write]. No labels."""

import argparse
from collections import Counter
from datetime import datetime
import math

from cover11 import forecast as parent
from graph_origami.evidence import ROOT, git, parse, require, sha, verified
from perfwave9.panel import compact, save
from tcov11 import admit, census, price


HELD = census.OUT / 'held-l11.json'
EDIT = ROOT / 'graph/edits/codex-tcov11-l11-forecast.json'
COMPONENTS = 'l11-components.jsonl'
SOURCES = ('admit', 'forecast', 'price', 'wire', 'coverage', 'inventory', 'closure', 'fresh', 'proof', 'releases')


def validate(frame, rows, binding):
    require(len(rows) == len(frame['rows']) and rows.keys() == {row['id'] for row in frame['rows']}, 'changed roster')
    for source in frame['rows']:
        item = rows[source['id']]
        require(all(source[key] == item[key] for key in ('uid', 'body', 'symbol', 'problem', 'ga', 'natural', 'parts'))
                and item['comparisons'] == {'gsu_strict': {'edit': 'ST'}}, 'wrong incumbent or endpoint')
        cycles = item['cycles']
        require(cycles.keys() == {'S', 'T'} and all(len(values) == 6 and values[0] == values[1] and all(
                math.isfinite(value) and value > 0 for value in values) for values in cycles.values()), 'endpoint drift')
        ratios = [100 * (after / before - 1) for before, after in zip(cycles['S'], cycles['T'], strict=True)]
        require(item['delta_pct'] == {'gsu_strict': {'edit': [*ratios, 0.]}}, 'incorrect price ratio')
    require(sha(compact({case: item['packets_sha256'] for case, item in rows.items()})) == binding, 'changed ST pair')


def document(pin):
    wrappers = {name + '.py': sha(verified('tools/tcov11/' + name + '.py', pin)) for name in SOURCES}
    admission = verified(admit.TARGET, pin)
    audit = parse(admission)
    frame, packets, binding, _ = admit.registration(audit['peer'])
    history, checks = frame['history'], audit['checks']
    require(all(audit[key] == value for key, value in binding.items()) and not any(checks['hits'].values())
            and checks['bodies'] == len(frame['rows']) and checks['joint_sha256'] == history['closure_sha256']
            and all(history[key] == checks[key] for key in ('proof_ledgers', 'predecessors', 'trimmed', 'extra_proofs'))
            and checks['proofs_sha256'] == history['proof_ledger_sha256'] == sha(verified(admit.coverage.TARGET, pin))
            and wrappers['price.py'] == frame['prerequisite']['price_sha256'], 'wrong admission or price')
    previous, model, profile = parent.check()
    rates, receipt = price.calibration()
    require(receipt == binding['calibration'], 'unbound calibration')
    rows, components = price.prices(frame, packets, model, profile, rates)
    validate(frame, rows, checks['binding'])
    operations = [item for item in previous['ops'] if item.get('name') != 'Fp+M']
    operations.extend([dict(op='bind the explicit TN pair on the same scalar ABI; hold USO1; toggle resolved GSU'),
                       dict(op='rewire L2 miss pressure into F0 clock only', name='Fp-reuse', fitted=False),
                       dict(op='use the frozen exposed FP8 array clock only', name='Fp8', base='Fp-reuse',
                            profile=receipt['profile'], sha256=receipt['sha256'], fitted=False)])
    result = dict(schema='cover11/held/1', **binding, parent=parent.PRIOR, tranche='L11', methods=price.METHODS,
                  primary=dict(admit.PRIMARY, metric='median absolute log-ratio error difference',
                               rule='paired bootstrap over bodies; upper 95% endpoint strictly below zero'),
                  secondaries=frame['secondary'],
                  regime='gfx942 MI300X 304 CU 750 W; explicit TN F8/B8 to BF16, static GA2/GA3, protected ST',
                  units='100 * (T / S - 1), percent. Positive means slower. Cycles exclude zero.',
                  ops=operations, graph_paths=parent.graph_paths(previous, price.METHODS, 'L4'),
                  **{key: previous[key] for key in parent.INHERIT}, inherited=previous['inherited'],
                  wrapper=wrappers, refill=profile, disjoint_sha256=sha(admission), coverage=audit['checks'],
                  components_sha256=sha(components), rows=rows,
                  fallback=Counter(row['native_fallback'] or 'inline' for row in rows.values()))
    return result, components, previous


def publish(write):
    if write:
        require(not EDIT.exists() and not HELD.exists(), 'L11 already forecast')
        pin = git('rev-parse', 'HEAD')
        git('merge-base', '--is-ancestor', pin, 'origin/pt/codex-tcov11')
    else:
        original = parse(EDIT.read_bytes())
        pin = original['model_commit']
    result, components, previous = document(pin)
    raw = compact(result)
    instant = datetime.now().astimezone().isoformat() if write else original['frozen_at']
    graph = parent.record('L11', result, raw, previous, pin, instant)
    graph.update(id=EDIT.stem, predicted_delta='graph/codex-tcov11/held-l11.json:rows[case].delta_pct.gsu_strict.edit')
    graph['evidence']['calibration'] = result['calibration']['sha256']
    graph['evidence']['case_to_ST_sha256'] = result['coverage']['binding']
    require(max(len(raw), len(compact(graph))) < 5_000_000, 'prediction needs splitting')
    component_path = (census.OUT if len(components) < 5_000_000 else census.DATA) / COMPONENTS
    for path, payload in [(HELD, raw), (EDIT, compact(graph)), (component_path, components)]:
        save(path, payload, write)
        print(path.name, len(payload), sha(payload))
    print(len(result['rows']), result['methods'], result['fallback'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    publish(parser.parse_args().write)
