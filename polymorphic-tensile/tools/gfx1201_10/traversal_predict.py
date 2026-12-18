#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand:$HOME/pt-data/codex-gfx1201-10/native/py python3 -B -m gfx1201_10.traversal_predict [--write]."""

import argparse
from collections import Counter

from codex_review_library import read
from detaxis.packet import uid_number
from gfx1201_9.panel import LIB, json_lines, read_lines
from gfx1201_9.predict import regime, transition
from gfx1201_10.panel import SESSION
from gfx1201_10.predict import METHODS, NATIVE, endpoint
from gfx1201_10.traversal import BASE, CASES, INVENTORY, PRICES, RULE, replicas
from graph_core import ceil_div, correctness, wgm_tile
from graph_origami import backend, extensions
from graph_origami.evidence import GRAPH, ROOT, encode, parse, publish, require, sha, unique, verified
from graph_origami.panel import local_kernel


PAIR = 'wgm1/on'
EDIT = 'set(WorkGroupMapping=1)'
ORIGINAL = 0x08010008
EDITED = 0x08010001
CYCLES = 3
PRIMARY = dict(contrast=PAIR, estimator='serial_l2', reference='zero', n=240,
               population='240 multi-start primaries, fixed before timing. 24 single-start secondary, not WGM nulls.',
               statistic='median |prediction - observed| minus median |observed|, log latency wgm1/on',
               interval='paired percentile 95%, default_rng(1217), 10000 draws of 240 bodies with replacement',
               pass_iff='all planned jobs accepted and upper bound < 0; no pooling, no retries')


def predict(row, record, graph):
    incumbent, size, support = local_kernel(record), record['sizeMapping'], record['internalArgsSupport']
    require(row['uid'] == incumbent['uid'] and uid_number(row['uid']) == record['solutionUid']
            and row['solution_index'] == incumbent['index'] and incumbent['symbol_sha256'] == row['symbol']
            and row['logic_index'] == record['libraryLogicIndex'] and row['size_sha256'] == sha(encode(size)),
            'different incumbent')
    require(support['version'] == 3 and support['wgm'] and support['useUniversalArgs'] and not support['useSFC']
            and size['workGroupMapping'] == 8 and size['workGroupMappingXCC'] == 1
            and size['workGroupMappingXCCGroup'] == -1, 'unsupported traversal word')
    before, after, _, trace = backend.close(incumbent, regime(row), '', EDIT, graph, revision=NATIVE)
    require(before['WGM'] == 8 and after['WGM'] == 1 and before['GA'] == 2 and before['GSU'] == 1
            and all(before.get(key) == after.get(key) for key in ('MT0', 'MT1', 'DU', 'PGR', 'GA', 'GSU',
                'GSUC', 'GSUWGMRR', 'SU', 'shift', 'mapping', 'occupancy', 'layoutA')), 'not traversal only')
    ends = {}
    for tag, cell in (('on', before), ('wgm1', after)):
        word = 1 | cell['SU'] << 16 | cell['shift'] << 24 | cell['mapping'] << 29
        traversal = (32 << 22) | (size['workGroupMappingXCC'] << 16) | cell['WGM']
        verdict = correctness(cell)
        axes = [axis for axis in ('rows', 'cols') if verdict[axis[:-1].upper() + '_UNIFORM']]
        effective = backend.resolved_stagger(cell)
        require(word == row['words'][0] and effective == row['effective'] and verdict['ACCUMULATION'] == 'single'
                and axes == row['prediction']['axis_su_on'] and traversal == (ORIGINAL if tag == 'on' else EDITED),
                'word, rotations or axis changed')
        priced = endpoint(incumbent, cell)
        require(priced['grid'] == row['grid'] and not priced['flags'], 'unsupported launch')
        ends[tag] = dict(word=word, traversal=traversal, axes=axes, effective=effective, **priced)
    tiles = ceil_div(row['M'], before['MT0']), ceil_div(row['N'], before['MT1'])
    order = [[wgm_tile(index, *tiles, mapping) for index in range(row['grid'])] for mapping in (8, 1)]
    require(order[0] != order[1] and len(set(order[0])) == row['grid'] and set(order[0]) == set(order[1]),
            'not a nonidentity permutation')
    return dict(id=row['id'], uid=row['uid'], arms=list(ends), ends=ends, calls=1, cycles=CYCLES,
                traversal=ORIGINAL, recipe_sha256=sha(encode(incumbent)), graph_trace=[edge for edge, _ in trace],
                dispatch_sha256=[sha(encode(sequence)) for sequence in order],
                contrasts={PAIR: transition(ends, PAIR, METHODS)})


def prices():
    graph = parse(verified(GRAPH, BASE))
    census = parse(INVENTORY.read_bytes())
    rows = read_lines(CASES)
    require(sha(CASES.read_bytes()) == census['sample_sha256'] and len(rows) == 264 and
            not any(census['exposure']['hits'].values()) and replicas(rows) == census['replicas'] and
            Counter(row['cohort'] for row in rows) == {'multi': 240, 'single': 24}, 'panel drift')
    require(extensions.constants()[1] == sha(verified('graph/origami/constants-ext.json', BASE)), 'phase constants')
    records = {}
    for info in census['tables'].values():
        library = LIB / info['release']
        require(sha(library.read_bytes()) == info['release_sha256'], 'changed device manifest')
        records.update(unique((item['index'], item) for item in read(library)['solutions']))
    return [predict(row, records[row['solution_index']], graph) for row in rows]


def freeze(forecasts):
    previous = parse(verified('graph/edits/codex-gfx1201-10-freeze.json', BASE))
    paths = [CASES, INVENTORY, PRICES, ROOT / GRAPH, ROOT / 'graph/origami/constants.json',
             ROOT / 'graph/origami/constants-ext.json']
    eligible = [entry for entry, case in zip(forecasts, read_lines(CASES), strict=True) if case['cohort'] == 'multi']
    reference = {entry['id']: entry['contrasts'][PAIR]['log_ratio'] for entry in eligible}
    protocol = {key: previous['protocol'][key] for key in ('within', 'gain', 'enable', 'floor', 'score')}
    protocol.update(order='264 primary jobs then all hash-sorted replicas, no substitutions',
                    between='median absolute replica minus primary log ratio among paired multi-start bodies',
                    abba='on, wgm1, on clone; three cycles of six mirrored blocks; median over 18 log ratios',
                    replay='4 checked warmups then 1 checked timed call per slot; verify all D bytes outside events',
                    correctness='exact, duplicate rows/columns, mixed; two poisons; wgm1 == on on every fill')
    return dict(session=SESSION, edit_ops=[EDIT],
                nodes=['WorkGroupMapping', 'CONCURRENCY_WINDOW', 'SHARED_OPERAND_REUSE', 'K_START_SPREAD',
                       'CHANNEL_DIVERSITY', 'CHANNEL_CAMPING', 'L2_SERVICE', 'LOWER_SERVICE', 'TIME'],
                edges=['der:WorkGroupMapping->CONCURRENCY_WINDOW', 'perf:WorkGroupMapping->SHARED_OPERAND_REUSE',
                       'gd:5:WorkGroupMapping->K_START_SPREAD', 'der:K_START_SPREAD->CHANNEL_DIVERSITY',
                       'perf:CHANNEL_DIVERSITY->CHANNEL_CAMPING', 'perf:CHANNEL_CAMPING->TIME',
                       'perf:SHARED_OPERAND_REUSE->TIME', 'perf:L2_SERVICE+LOWER_SERVICE->TIME'],
                regime=dict(arch='gfx1201', GSU=1, LSU=1, batch=1, work_assignment='StaticGrid',
                            schedule='v3 WGM 8 -> 1; XCC=1 group=32; natural stagger and other bytes unchanged',
                            population='fresh exact incumbent, no OFF mismatch; 240 multi-start, 24 single-start'),
                predicted_delta=dict(native=NATIVE, definition='cycles after minus before; score ln(after/before)',
                                     path='WGM -> tile order -> reuse and phase -> L2 + max(MALL, DRAM) -> total cycles',
                                     predictions=str(PRICES.relative_to(ROOT)),
                                     nonzero={key: sum(row[key] != 0 for row in reference.values()) for key in METHODS}),
                primary=PRIMARY, secondary=dict(comparators=['stock', 'traffic'], population=['single', 'all'],
                                               stock_exact_zero=[key for key, values in reference.items()
                                                                 if values['stock'] == 0]),
                measured_delta=None, protocol=protocol,
                evidence={str(path.relative_to(ROOT)): sha(path.read_bytes()) for path in paths})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    write = parser.parse_args().write
    forecasts = prices()
    publish(PRICES, json_lines(forecasts), write)
    record = freeze(forecasts)
    publish(RULE, encode(record), write)
    print('nonzero in primary', record['predicted_delta']['nonzero'])
