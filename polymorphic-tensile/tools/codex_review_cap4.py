#!/usr/bin/env python3
"""Usage: codex_review_cap4.py MAG_REV [--library DIR] — pin M4 to E, packet decoder and compiled identity."""

import argparse
from datetime import datetime
from pathlib import Path

from codex_review_corefolds import cell_of, load
from codex_review_corev3 import identifiers
from codex_review_cross4 import read
from codex_review_efreeze4 import FREEZE as E_FREEZE, LOCK as E_LOCK, MODEL, PRICES
from codex_review_escore4 import CAP, RESULT
from codex_review_fill_trials4 import ratio
from codex_review_graphrows import exact
from codex_review_id4 import near, timeline
from codex_review_identity4 import LIBRARY, geometry
from codex_review_library import encoded
from codex_review_mag import digest
from codex_review_mall_trials4 import commit_time
from codex_review_phase3 import keyed
from codex_review_pub4 import ancestor, published
from codex_review_queue import require
from codex_review_r2pins import metadata
from codex_review_structure4 import verify


PLAN = '608cbe8c748'
FREEZE = 'c74d64f235c'
SET = 'data/graph_mag2_m4_set_gfx1201.csv'
ARGS = 'data/graph_mag2_m4_args_gfx1201.csv'
HARNESS = 'bench/gfx1201/uso_col_parity_ab.sh'
FROZEN = 'graph/edits/graph-mag2-m4-frozen.json'
LOCK = '7341bed1ff15da6da2ba68820e9450bf82ef944dbd49ae50efe1ad2dbe678922'
PIN = 10555
WORDS = {'OFF': (32, 2, 1), 'COL': (32, 2, 0), 'E1': (2, 2, 0), 'OFFc': (32, 2, 1)}
ARMS = dict(zip('ACFN', WORDS, strict=True))
EDITS = {'C/A': 'add_node(USO,mode=2)', 'F/A': 'add_node(USO,mode=2);set(StaggerU=2)'}
SLOTS = 'OFF COL E1 E1 COL OFF nA nB'.split()
ROLES = SLOTS[:6] + ['OFF', 'OFFc']


def plan(target):
    require(ancestor(E_FREEZE, RESULT), 'not frozen before E score')
    timeline(target, ((PLAN, (SET, ARGS)), (FREEZE, (FROZEN,))), start=RESULT)
    source = published('graph-mag-2', FREEZE)
    receipt = read(source, FROZEN)
    require(digest(source, FROZEN) == LOCK and digest(target, PRICES) == E_LOCK, 'freeze digest')
    for name, path in [('set', SET), ('args_probe', ARGS), ('harness', HARNESS), ('p3_E_freeze', PRICES)]:
        near(receipt['inputs'][name], dict(path=path, sha256=digest(target, path)))
    near(receipt['inputs'], dict(p3_E_freeze=dict(commit=E_FREEZE),
                                harness=dict(mode='ab', repeats=4, slots=SLOTS, slot_arms=ROLES,
                                             adaptive_measure_ms=[150, 800])))
    roster = {row['name']: row for row in source.csv(SET).values()}
    require(len(roster) == len(source.csv(SET)) == len(CAP) and
            set(roster) == {'cap' + 'x'.join(shape[1:4]) for shape in CAP}, 'M4 support')
    for cell, row in roster.items():
        rows, cols, depth = cell[3:].split('x')
        exact(row, N_out=rows, tokens=cols, K=depth, solution_index=PIN, a_type='f16_r', b_type='f16_r', d_type='f16_r')
    require(commit_time(PLAN) <= datetime.fromisoformat(receipt['freeze_ts']) <= commit_time(FREEZE), 'freeze order')
    return source, roster, receipt


def packets(source, roster, receipt, library):
    record = metadata(library, {PIN})[PIN]
    mapping, problem = record['sizeMapping'], record['problemType']
    require(problem['transA'] and not problem['transB'] and
            all(problem[field + 'Type'] == 'Half' for field in 'abcd'), 'not f16 TN')
    require((mapping['staggerU'], mapping['staggerStrideShift'], mapping['staggerUMapping']) == WORDS['OFF'] and
            mapping['globalSplitU'] in (-1, 1), 'packet origin')
    args = keyed(source.csv(ARGS).values(), 'cell', 'arm')
    require(set(args) == {(name, arm) for name in roster for arm in WORDS}, 'arg coverage')
    require(receipt['inputs']['args_probe']['kernel_by_cell'] == {name: record['kernelName'] for name in roster},
            'kernel pin')
    for name in roster:
        for label, arm in ARMS.items():
            words = WORDS[arm]
            count, shift, mapping_id = words
            word = 1 | (count << 16) | (shift << 24) | (mapping_id << 29)
            exact(args[name, arm], solution_index=PIN, kernel=record['kernelName'], internalArg0=f'0x{word:08x}',
                  StaggerU=count, strideShift=shift, StaggerUMapping=mapping_id)
            near(receipt['arms'][label], dict(harness_arm=arm, word=f'0x{word:08x}'))
    print('packet probes', len(args), 'index', PIN, 'compiled UID', record['solutionUid'], encoded(record['solutionUid']))
    return record


def replay(source, roster, receipt, record):
    measured = identifiers(source, 'measurements')
    prices = identifiers(source, PRICES[6:-4])
    require(set(roster) == set(receipt['predictions']) == set(receipt['mechanism_paths']), 'M4 output cells')
    with load(source) as graph:
        known = {edge['id'] for edge in read(source, 'graph/graph-v2.json')['edges']}
        constants = {name: data['value'] for name, data in graph.PRIOR_CONSTANTS.items()} | read(source, MODEL)['p3_constants']
        for name, row in roster.items():
            shape = '|'.join(['gfx1201', row['N_out'], row['tokens'], row['K'], '1'])
            values, paths = receipt['predictions'][name], receipt['mechanism_paths'][name]
            require(values['problem'] == shape, 'problem')
            for contrast, action in EDITS.items():
                mids = [mid for mid, price in prices.items() if price['problem'] == shape and
                        price['solution'] == str(PIN) and measured[mid]['edit'] == action]
                require(mids and mids == values[contrast]['mids'], 'frozen MID set')
                for mid in mids:
                    observed, price = measured[mid], prices[mid]
                    exact(observed, base_edit='', solution=PIN, dtype='f16', transA='T', transB='N', **geometry(record))
                    base, _, refused = graph.apply_edit(cell_of(observed, False), [])
                    result = graph.predict(base, graph.parse_edit(action), k=constants)
                    require(not refused and not result['refusals'], 'cap path refused')
                    verify(result, known)
                    delta = round(result['delta_pct'], 6)
                    exact(price, p3_gated_abstain=1, p3_structure_pct=f'{delta:.6f}', p3_anchored_pct=f'{delta:.6f}',
                          p3_gated_structure_pct='0.000000', p3_gated_anchored_pct='0.000000')
                    near(values[contrast], dict(p3_anchored_pct=delta, p3_structure_pct=delta, p3_gated_pct=0.,
                                                p3_gated_abstain=1, gate_reason=price['p3_gate_reason']))
                    terms = result['structured']
                    real = [dict(mechanism=term['mechanism'], dlog=round(term['dlog'], 8)) for term in terms['priced_terms']]
                    end = dict(S=32, D_g=16) if contrast == 'C/A' else dict(S=2, D_g=2)
                    near(result, dict(state_base=dict(S=2, D_g=2), state_edit=end))
                    near(paths[contrast], dict(state_base=dict(S=2, D_g=2), state_edit=end, priced_terms=real,
                                               mechanism_edge_ids=terms['mechanism_edge_ids'], partial=False, unpriced=False))
            column, capped = (values[key]['p3_anchored_pct'] for key in EDITS)
            relative = round(ratio(capped, column), 6)
            near(values['F/C'], dict(p3_anchored_pct=relative))
            require(capped == 0 and 0 < relative < .5 and -.5 < column < 0, 'direction/floor')
            print(name, 'C/A F/A F/C %', column, capped, relative, 'mids', [len(values[key]['mids']) for key in EDITS])


def check(target, library):
    source, roster, receipt = plan(target)
    record = packets(source, roster, receipt, library)
    replay(source, roster, receipt, record)
    return roster, receipt, record


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('graph')
    parser.add_argument('--library', type=Path, default=LIBRARY)
    options = parser.parse_args()
    check(published('graph-mag-2', options.graph), options.library)
