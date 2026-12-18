#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:BUILD/py python3 -B -m add11.adopt [--write] (masked CPU replay only)."""

import argparse
from collections import Counter

from eval10 import panel
from ga3_10 import score
from graph_origami import gsu
from graph_origami.evidence import ROOT, encode, parse, publish, require, sha, unique, verified
from graph_origami.score import spearman
from perfwave9 import protocol
from perfwave9.panel import compact


BASE = '268675db651c93441d66d8cce1babe4f32e12e74'
RECORD = ROOT / 'graph/edits/codex-add11-p1-adopt.json'
COMPARISON = 'Fp minus F0'


def check_panel(name):
    prefix = name.lower()
    frame = panel.plan(name)
    packets = verified(panel.OUT / f'{prefix}-packets.tsv', BASE)
    bound = protocol.bind(frame, packets.decode('ascii'), resolve=gsu.strict)
    path = f'graph/edits/codex-ga3-10-{prefix}.json'
    prior = parse(verified(path, BASE))
    frozen = verified(f'graph/ga3-10/held-{prefix}.json', BASE)
    require(sha(frozen) == prior['evidence']['forecast'], 'unbound prices')
    held = parse(frozen)
    slot = held['methods'].index('Fp')
    raw = verified(f'graph/ga3-10/{prefix}-observed.jsonl', BASE)
    observations = unique((item['case'], item) for item in map(parse, raw.splitlines()))
    require(observations.keys() == bound.keys() == held['rows'].keys(), 'coverage drift')
    counts, proof, primary, subset = Counter(), [], [], []
    for row in frame['rows']:
        case = row['id']
        item, price = observations[case], held['rows'][case]
        require(row['uid'] == item['uid'] == price['uid'] and row['body'] == item['body'] == price['body']
                and sha(compact(bound[case])) == price['packets_sha256'], 'changed body or packet')
        if row['ga'] == 3:
            result = gsu.predict(row, frame['kernels'][row['uid']], bound[case], power_cap_w=750)
            for arm, side in [('S', 'before'), ('T', 'after')]:
                require(result[side]['cycles'] == price['cycles'][arm][slot], 'endpoint drift: ' + case)
            require(result['delta_pct'] == price['delta_pct']['gsu_strict']['edit'][slot] == item['delta_pct']['Fp'],
                    'delta drift: ' + case)
            item['delta_pct']['Fp'] = result['delta_pct']
            counts[f"{row['natural']}->{row['parts']}"] += 1
            proof.append(sha(compact(result)))
            if name == 'G' and row['parts'] in (4, 8):
                continue
            subset.append(item)
        else:
            require(name in ('L', 'L2') and row['ga'] == 2, 'unexpected non-GA3 price')
        primary.append(item)
    tests = prior['tests']
    original = tests['overall']
    contrast = score.paired(primary, tests['seed'], [('Fp', 'F0')])[COMPARISON]
    require(len(primary) == original['n'] and contrast == original['paired'][COMPARISON], 'paired replay drift')
    require(score.performance(primary, 'Fp') == original['methods']['Fp'], 'magnitude or sign drift')
    values = [item['delta_pct']['Fp'] for item in subset]
    return dict(evidence=path, endpoints=2 * len(proof), matched_edits=counts, joint_prices_sha256=sha(compact(proof)),
                observed_sha256=sha(raw), forecast_sha256=sha(frozen), methods='Fp minus F0', seed=tests['seed'],
                original_population=len(primary), preserved_ga2=len(primary) - len(subset), replay=contrast,
                ga3=dict(n=len(subset), performance=score.performance(subset, 'Fp'),
                         spearman=spearman(values, [item['observed'] for item in subset]),
                         median_abs_log_zero=score.performance(subset, 'zero')['median_abs_log_error']))


def replay():
    panels = {name: check_panel(name) for name in ('E', 'G', 'L', 'L2')}
    require(sum(item['endpoints'] for item in panels.values()) == 8384, 'incomplete GA3 replay')
    _, _, graph, profile = gsu.inputs()
    return dict(schema='add11/adoption/1', regime=gsu.REGIME, structural_changes=[], default='Fp',
                ops=['rewire GA3 arithmetic rate to the pressure x grid profile; retain native reduction'],
                nodes=['GlobalSplitU', 'GRID_FILL', 'REDUCTION_TRAFFIC', 'TIME'],
                edges=['perf:GRID_FILL->TIME', 'perf:REDUCTION_TRAFFIC->TIME'], path=gsu.PATH,
                predicted_delta='graph/ga3-10/held-{e,g,l,l2}.json:rows[case].delta_pct.gsu_strict.edit[Fp]; T-S, % of S',
                measured_delta='graph/ga3-10/{e,g,l,l2}-observed.jsonl:observed; no new timing',
                evidence=panels, graph_sha256=graph, profile_sha256=profile, product=gsu.PRODUCT,
                limits='Exploratory E, G primary excludes forced 4/8, mixed L/L2 preserve GA2. Strongest evidence on '
                       'GA3 removals, not a universal magnitude ordering. Not a causal clock delta or enablement gate.',
                deployment=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    record = replay()
    publish(RECORD, encode(record), args.write)
    for group, check in record['evidence'].items():
        print(group, check['endpoints'], check['replay']['difference'], check['replay']['interval95'])
