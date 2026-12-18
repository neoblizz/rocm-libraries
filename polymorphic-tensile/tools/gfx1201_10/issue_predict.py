#!/usr/bin/env python3
"""Usage: tools/gfx1201_10/issue.sh [--build] [--write]. S18 branch issue only; no timing inputs."""

import argparse
from collections import Counter
from pathlib import Path
from statistics import median

from codex_review_library import read
from gfx1201_9.panel import LIB, json_lines, read_lines
from gfx1201_9.predict import regime, transition
from gfx1201_10.issue_decode import WINDOWS
from gfx1201_10.panel import SESSION
from gfx1201_10.predict import METHODS, NATIVE
from gfx1201_10.single import BASE, CASES, COUNT, INVENTORY, PRICES, RULE
from gfx1201_10.traversal import RULE as EARLIER
from gfx1201_10.traversal_predict import EDIT, PAIR, predict
from graph_origami import backend, extensions
from graph_origami.evidence import GRAPH, ROOT, encode, parse, publish, require, sha, unique, verified
from graph_origami.panel import local_kernel


SEED = 1217
DRAWS = 10000
PRIMARY = dict(contrast=PAIR, population='All 96 registered single-start primaries', n=COUNT,
               estimator='issue', reference='zero', seed=SEED, draws=DRAWS,
               statistic='median |issue - label| minus median |label|; paired log latency WGM1 / WGM8',
               interval='paired body resampling with replacement; default_rng integers; percentile 2.5,97.5',
               pass_iff='all 192 planned jobs admitted and upper limit below zero; no retries, no pooling')


def estimate(row, record, proof, graph):
    import _wgm_issue

    require((row['id'], row['uid'], row['code']) == (proof['id'], proof['uid'], proof['code']) and
            row['effective'] == 0 and row['starts'] == 1, 'not a single-start proof')
    price = predict(row, record, graph)
    kernel = local_kernel(record)
    before, after, _, _ = backend.close(kernel, regime(row), '', EDIT, graph, revision=NATIVE)
    for tag, cell in [('on', before), ('wgm1', after)]:
        endpoint = price['ends'][tag]
        args = backend.native(backend.arguments(kernel, cell), revision=NATIVE)
        stock, total, rounds, waves, simds, valu, batches = _wgm_issue.estimate(*args, proof['valu_slots'])
        slots = proof['valu_slots'] if cell['WGM'] == 8 else 0
        require(stock == endpoint['cycles']['stock'] and backend.valid_cost(total) and row['threads'] == waves * 32
                and batches == (waves + simds - 1) // simds and total == stock + rounds * batches * slots * valu,
                'native price disagreement')
        endpoint['issue'] = dict(slots=slots, rounds=rounds, waves=waves, simds=simds, batches=batches,
                                 valu_cycles=valu, additive=total - stock)
        endpoint['cycles']['issue'] = total
    price['contrasts'][PAIR] = transition(price['ends'], PAIR, (*METHODS, 'issue'))
    require(price['contrasts'][PAIR]['log_ratio']['issue'] < 0 and
            price['contrasts'][PAIR]['log_ratio']['stock'] == 0, 'unexpected traversal dependency')
    price['window'] = proof['window']
    return price


def prices():
    graph = parse(verified(GRAPH, BASE))
    inventory = parse(INVENTORY.read_bytes())
    require(sha(CASES.read_bytes()) == inventory['sample_sha256'] and inventory['sampled_codes'] == COUNT and
            not any(inventory['exposure']['hits'].values()), 'wrong draw')
    require(extensions.constants()[1] == sha(verified('graph/origami/constants-ext.json', BASE)), 'phase constants')
    records = {}
    for info in inventory['tables'].values():
        library = LIB / info['release']
        require(sha(library.read_bytes()) == info['release_sha256'], 'changed release')
        records.update(unique((item['index'], item) for item in read(library)['solutions']))
    return [estimate(row, records[row['solution_index']], proof, graph)
            for row, proof in zip(read_lines(CASES), read_lines(WINDOWS), strict=True)]


def freeze(forecasts):
    prior = parse(verified(EARLIER, BASE))
    protocol = prior['protocol']
    protocol.update(order='all 96 primaries in panel order, then all 96 in UID-hash order; no substitutions',
                    between='first 32 in that hash order: median absolute log ratio difference; all 96 confirm',
                    two_run='same sign above both floors for sub-3% effects; also report both at all sizes')
    values = [row['contrasts'][PAIR]['log_ratio']['issue'] for row in forecasts]
    require(len(values) == COUNT and len(set(values)) > 1, 'constant prediction')
    paths = [CASES, INVENTORY, WINDOWS, PRICES, ROOT / GRAPH, ROOT / 'graph/origami/constants.json',
             ROOT / 'graph/origami/constants-ext.json', EARLIER, Path(__file__)]
    paths += [Path(__file__).parent / name for name in ('issue.sh', 'issue/estimate.cpp', 'issue/CMakeLists.txt',
                                                        'issue_decode.py', 'single.py', 'traversal_predict.py')]
    return dict(session=SESSION, edit_ops=[EDIT, 'add_perf_edge(WGM_POSITIVE_VALU->SETUP_ISSUE)'],
                nodes=['WorkGroupMapping', 'WGM_POSITIVE_VALU', 'WAVES_PER_WORKGROUP', 'SIMDS_PER_CU',
                       'ISSUE_BATCHES', 'NUM_TIMESTEPS', 'SETUP_ISSUE', 'TIME'],
                edges=['codegen:WorkGroupMapping->WGM_POSITIVE_VALU',
                       'der:WAVES_PER_WORKGROUP,SIMDS_PER_CU->ISSUE_BATCHES',
                       'perf:WGM_POSITIVE_VALU,ISSUE_BATCHES,NUM_TIMESTEPS->SETUP_ISSUE',
                       'perf:SETUP_ISSUE->TIME'],
                regime=dict(prior['regime'], population='96 fresh single-start bodies; effective stagger zero'),
                predicted_delta=dict(native=NATIVE, path='WGM predicate -> positive-path VALU slots -> per-step '
                                     'vector issue -> stock total + issue; edited minus natural on same body',
                                     formula='issue = steps * ceil(waves / SIMD_per_CU) * VALU_clocks * positive_slots',
                                     units='cycles and ln(after/before), positive slower',
                                     assumptions='unit vector slots, fully exposed; no scalar, wait or reciprocal '
                                     'latency adjustment; no fit, no serial-L2 in issue, no cache attribution',
                                     predictions=str(PRICES.relative_to(ROOT)), median=median(values),
                                     minimum=min(values), maximum=max(values)),
                primary=PRIMARY, secondary=dict(comparators=['stock', 'traffic', 'serial_l2', 'flat_issue'],
                    flat_issue=median(values), meaning='unlabeled forecast median broadcast to every body; '
                    'compare paired errors to distinguish a common sign from useful body dependence',
                    stock_exact_zero=[row['id'] for row in forecasts]), protocol=protocol,
                evidence={str(path.relative_to(ROOT)): sha(path.read_bytes()) for path in paths},
                measured_delta=None, enable=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    forecasts = prices()
    publish(PRICES, json_lines(forecasts), args.write)
    record = freeze(forecasts)
    publish(RULE, encode(record), args.write)
    print('issue forecasts', {name: record['predicted_delta'][name] for name in ('minimum', 'median', 'maximum')})
    print('issue slots', Counter(row['ends']['on']['issue']['slots'] for row in forecasts))
