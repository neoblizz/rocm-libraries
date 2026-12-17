#!/usr/bin/env python3
"""Usage: codex_review_terms5.py [MAIN_REV] — frozen S4 forecast audit, no outcomes or timing."""

import argparse
from collections import Counter
from math import isclose, isfinite
import struct

from codex_review_freeze5 import parse, sha
from codex_review_frun5 import PREDICT, PRICES
from codex_review_pub4 import ancestor, published
from codex_review_queue import require
from codex_review_switched5 import ARCHIVE, NATIVE


OBSERVER = '4b14d9fe2a0'
TERMS = 'graph/origami/binding-terms.json'
TRACE = ('l2_miss_bytes', 'mall_read_bytes', 'dram_read_bytes', 'concentration')
TILE = ('L_main', 'L_mainloop', 'L_prologue', 'L_pgr_stall', 'L_tile_total')


def same(left, right, field):
    require(type(left) in (int, float) and type(right) in (int, float) and isfinite(left) and isfinite(right)
            and struct.pack('>d', left) == struct.pack('>d', right), 'bit mismatch: ' + field)


def endpoint(term, prediction, method):
    reference = prediction['costs'][method]
    if reference is None:
        require(term == {'refusal': prediction['refusals'][method]}, 'refusal drift')
        return False
    same(term['cycles'], reference, 'cycles')
    levels = ('l2', 'mall', 'dram')
    winner = max(term[name] for name in levels)
    memory = '+'.join(name for name in levels if term[name] == winner)
    require(memory == term['memory_max'] and term['additive'] is (term['pgr'] <= 1), 'level or overlap')
    expected = 'compute' if term['compute'] > winner else memory
    if term['compute'] == winner or term['additive']:
        expected = 'compute+' + memory
    require(term['binding'] == (expected if term['main_iters'] else 'no_main'), 'wrong binding')
    if method != 'stock':
        trace = prediction['observables'][method]
        for name in TRACE:
            same(term[name], trace[name], name)
        require(term['warm'] is prediction['launch']['warm']
                and term['l2_resident'] is (trace['l2_miss_bytes'] == 0), 'residency')
    return True


def audit(target):
    frozen = published('codex-origami', PRICES)
    document = parse(target.text(TERMS))
    receipt = document['receipt']
    require(ancestor(frozen.rev, OBSERVER) and ancestor(OBSERVER, target.rev)
            and receipt['freeze'] == frozen.rev and receipt['native_revision'] == published('codex-origami-ext', NATIVE).rev
            and sha(target.rev, TERMS) == '5efce1e45241c99e2283330414490204f82b817be160cae70de1ac5ae88b4538',
            'observer history or archive changed')
    for name, digest in receipt['observer_sha256'].items():
        require(sha(OBSERVER, 'tools/graph_origami/' + name) == digest, 'observer provenance')
    inputs = {'historical': ARCHIVE, 'fresh': PREDICT}
    require(receipt['input_sha256'] == {name: sha(frozen.rev, path) for name, path in inputs.items()}, 'input bytes')
    observations = [row for path in inputs.values() for row in parse(frozen.text(path))['rows']]
    totals, local = Counter(), Counter()
    for row, prediction in zip(document['rows'], observations, strict=True):
        require(all(row[name] == prediction[name] for name in ('id', 'uid', 'cohort', 'family', 'refusal')), 'join')
        if 'before' not in prediction:
            require(row['before'] is None and row['after'] is None and row['delta'] is None and row['refusal'],
                    'excluded case got terms')
            totals['excluded'] += 1
            continue
        for method in ('stock', 'traffic', 'all'):
            valid = [endpoint(row[side][method], prediction[side], method) for side in ('before', 'after')]
            totals[method + '_finite'] += sum(valid)
            delta = row['delta'][method]
            if not all(valid):
                require(delta is None and prediction['delta_cycles'][method] is None, 'unpaired estimate')
                continue
            same(delta['cycles'], prediction['delta_cycles'][method], 'signed price')
            for field in ('cycles', *TILE, *(() if method == 'stock' else TRACE)):
                same(delta[field], row['after'][method][field] - row['before'][method][field], field)
            if method != 'traffic' or row['arch'] != 'gfx1201':
                continue
            before, after = (row[side][method] for side in ('before', 'after'))
            if row['cohort'] == 'E' and not delta['cycles']:
                if before['l2_resident'] and after['l2_resident']:
                    local['resident'] += 1
                elif not delta['concentration']:
                    local['other_same_C'] += 1
                else:
                    require(before['memory_max'] == after['memory_max'] == 'l2' and
                            before['binding'] == after['binding'], 'movement not masked by L2')
                    local[before['binding']] += 1
            if row['cohort'] == 'F' and delta['cycles']:
                require(before['binding'] == after['binding'] == 'compute' and delta['L_main'] == delta['L_mainloop'] == 0,
                        'moving main loop')
                rounds = prediction['before']['observables'][method]['rounds']
                require(rounds == prediction['after']['observables'][method]['rounds'] and
                        isclose(rounds * delta['L_tile_total'], delta['cycles'], abs_tol=1e-8) and
                        isclose(rounds * delta['L_prologue'], delta['cycles'], abs_tol=1e-8), 'unexplained price')
                print(row['id'], before['memory_max'], 'to', after['memory_max'], 'main', before['L_main'],
                      'prologue delta', delta['L_prologue'], 'rounds', rounds, 'delta cycles', delta['cycles'])
            if row['cohort'] == 'M4':
                print(row['id'], before['binding'], after['binding'], 'miss,dram,C',
                      *(delta[field] for field in ('l2_miss_bytes', 'dram_read_bytes', 'concentration')))
    print('compared', len(document['rows']), 'rows', dict(totals), 'local E ties', dict(local))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision', nargs='?', default=OBSERVER)
    audit(published('codex-origami', parser.parse_args().revision))
