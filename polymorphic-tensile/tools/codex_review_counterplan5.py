#!/usr/bin/env python3
"""Usage: codex_review_counterplan5.py [EXT_REV] — check forecast structure, not profiling."""

import argparse
from collections import Counter
from hashlib import sha256
import math
import re

from codex_review_collector5 import FREEZE
from codex_review_freeze5 import BASE, GRAPH, PANEL, STOCK, parse, sha, unchanged
from codex_review_pub4 import PREFIX, ancestor, git, published
from codex_review_queue import require
from codex_review_score4 import Contrast


PLAN = 'graph/origami/counter-plan.json'
PINS = 'graph/origami/counter-pins.json'
EDIT = 'graph/edits/codex-origami-ext-counters.json'
MODEL = '371a329f7b6'
MAIN = '11dcdbbaeb1'
HASH = 'efda929ecbd026212344b22d870e0e5844e2a28b2c1b09880a7ba514e549b9f1'
FRAMES = {'gfx942:12': 'inc sk3 sk4 sk4_ws', 'gfx942:3': 'sk4 sk4_ws', 'gfx942:22': 'inc clamp slab',
          'gfx950:11': 'inc sk3 sk4 sk4_ws', 'gfx950:30': 'inc sk3', 'gfx950:9': 'inc clamp slab sk4 sk4_ws'}
IDENTITY = 'graph/origami/counter-identity.json'
LAYOUT = 'graph/origami/counter-layout.json'
ALTERNATE = 'f99265e0f24'


def frozen(target):
    main = published('codex-origami', MAIN)
    model = published('codex-origami-ext', MODEL)
    freeze = published('codex-origami-ext', FREEZE)
    require(ancestor(BASE, 'origin/polymorphic-tensile') and ancestor(model.rev, freeze.rev)
            and ancestor(freeze.rev, target.rev), 'unreachable forecast')
    unchanged(BASE, freeze.rev, [PREFIX + name for name in (
        GRAPH, 'graph/param-graph.json', 'tools/graph_core.py', 'graph/measurements.csv')])
    unchanged(FREEZE, target.rev, [PREFIX + PLAN, PREFIX + PINS])
    plan, pins, edit = (parse(freeze.text(path)) for path in (PLAN, PINS, EDIT))
    require(sha(freeze.rev, PLAN) == edit['predicted_delta']['plan_sha256'] == HASH
            and sha(freeze.rev, PINS) == plan['pins_sha256'] and plan['panel_sha256'] == sha(main.rev, PANEL)
            and plan['model'] == edit['model'] == MODEL and plan['adapter'] == MAIN
            and plan['constants'] == '72b4131eacc' and edit['measured_delta'] is None, 'bad registration')
    require(parse(target.text(EDIT))['predicted_delta'] == edit['predicted_delta'], 'moved predictions')
    require(plan['trees'] == [git('rev-parse', f'{model.rev}:{path}').decode().strip()
                              for path in ('shared/origami', 'bindings/python/rocm-origami')], 'model trees')
    constants = 'graph/origami/constants-ext.json'
    require(sha(plan['constants'], constants) == sha(MODEL, constants) == sha(FREEZE, constants), 'constants drift')
    require(set(pins['records']) == set(FRAMES) and set(plan['dispatches']) == {
        key + ':' + arm for key, arms in FRAMES.items() for arm in arms.split()}, 'incomplete plan')
    return pins, plan['dispatches'], edit['predicted_delta']['comparisons'], parse(main.text(PANEL))


def geometry(record, kernel, cell):
    tokens = record['args'].split()
    fields = dict(zip(tokens[::2], tokens[1::2], strict=True))
    require(2 * len(fields) == len(tokens) and record['common'] == '--rotating 512 --workspace 134217728', 'args')
    require([int(fields[tag]) for tag in ('-m', '-n', '-k', '--batch_count')] ==
            [cell[name] for name in ('M', 'N', 'K', 'batch')] and cell['batch'] == 1, 'shape')
    require(all(fields['--trans' + side] == cell['trans' + side] for side in ('A', 'B')), 'transpose')
    size = kernel['size']
    height, width = size['macroTile'][:2]
    require((height, width, size['depthU']) == (cell['MT0'], cell['MT1'], cell['DU']) and
            cell['M'] % height == cell['N'] % width == cell['K'] % cell['DU'] == 0, 'not a full tile')
    return cell['M'] * cell['N'] // (height * width)


def endpoint(arm, item, pin, base, cell, size, tiles):
    stream = arm.startswith('sk')
    dynamic = arm.startswith('sk4')
    steal = arm == 'sk4_ws'
    require(pin['valid'] == 'pass' and pin['index'].isdigit() and re.fullmatch('0u[0-9A-Za-z]+', pin['uid']), 'pin')
    require('_WGMXCC1_' in pin['name'] and item['packed']['xcc'] == 1, 'scoped mapping')
    require(f"_MT{cell['MT0']}x{cell['MT1']}x{cell['DU']}_" in pin['symbol'], 'tile')
    if stream:
        start = set(base['name'].split('_'))
        finish = set(pin['name'].split('_'))
        expected = {'GSU0', 'PXCCM0', 'SKFTR0', 'TPSSK', 'WADWQ' if dynamic else 'WASG', f'WQS{int(steal)}'}
        require(start - finish == {'TPSN', 'GSU' + str(size['globalSplitU']).replace('-', 'n')}
                and finish - start == expected and pin['uid'] != base['uid'], 'not an incumbent edit')
        require(pin['effective'] == ('DynamicWorkQueue' if dynamic else 'StaticGrid') and pin['dpOnly'] == 'no'
                and int(pin['tiles']) == tiles and int(pin['final']) == item['grid'], 'wrong SK path')
        work = int(pin['totalItems']) if dynamic else int(pin['final'])
        require(work % tiles == 0 and (not dynamic or int(pin['numQueues']) == 8), 'unequal cuts')
        parts = work // tiles
        parallel = pin['reduction'] == 'parallel(DP)'
    else:
        require(pin == base and item['packed']['gsu'] == cell['GSU'], 'not DP incumbent')
        parts = cell['GSU']
        parallel = parts > 1
        require(item['grid'] == parts * tiles, 'DP size')
    grid = item['grid']
    require((cell['K'] // cell['DU']) % parts == 0, 'ragged split')
    predicted = item['predicted']
    require(bool(item['helper']) == parallel, 'PostGSU')
    if parallel:
        helper = item['helper']
        require(helper['grid'] * helper['wg'] * helper['vw'] == cell['M'] * cell['N'] and
                helper['read_bytes'] * 2 == predicted['partial_bytes'], 'helper geometry or bytes')
    writes = tiles * (parts - int(not dynamic and not parallel)) if parts > 1 else 0
    tickets = (tiles * parts + grid * (1 + steal)) if dynamic else 0
    arrivals = writes if dynamic else 0
    require(tickets % 8 == 0 and predicted['ticket_count'] == tickets and predicted['arrivals'] == arrivals
            and predicted['atomics'] == tickets + arrivals and predicted['stolen_items'] == 0
            and math.isclose(predicted['queue_cycles'], tickets / 8 * .458401133078125 * 2100 / 38), 'queue')
    require(predicted['partial_reads'] == predicted['partial_writes'] == writes and
            predicted['partial_bytes'] == 2 * writes * cell['MT0'] * cell['MT1'] * size['workspaceSizePerElemC'], 'fixup')
    require(predicted['waves'] == grid * item['wg'] // 64 and predicted['mfma'] * math.prod(
        size['matrixInstruction'][:4]) == cell['M'] * cell['N'] * cell['K'], 'instruction or wave count')
    require(predicted['busy_cycles_sum'] == item['cycles'] - 9900 - 3520 * parallel > 0 and
            predicted['l2_hit'] == 1 - predicted['fabric_read_bytes'] / predicted['l2_read_bytes'], 'busy or hit units')
    return stream and parts > 1 and item['effective_su'] > 0


def audit(target):
    pins, dispatches, comparisons, panel = frozen(target)
    suppressed, prior, pairs = {}, set(), {}
    for key, record in pins['records'].items():
        uid = record['incumbent']
        rows = [row for row in panel['rows'] if row['uid'] == uid]
        require(rows and all(row['cohort'] == 'E' for row in rows), 'not an E diagnostic')
        prior.update(row['id'] for row in rows)
        cell, kernel = rows[0]['cell'], panel['kernels'][uid]
        tiles = geometry(record, kernel, cell)
        base = record['pins']['inc']
        require(base['uid'] == uid and record['arms'] == FRAMES[key].split(), 'wrong pin or arms')
        for arm in record['arms']:
            label = f'{key}:{arm}'
            item = dispatches[label]
            pin = record['pins'][item['pin']]
            if endpoint(arm, item, pin, base, cell, kernel['size'], tiles):
                suppressed[label] = item['effective_su']
            source = key + ':' + {'sk4_ws': 'sk4', 'slab': 'clamp'}.get(arm, 'inc')
            if source not in dispatches or source == label:
                continue
            before = dispatches[source]
            pairs[label] = dict(before=source, delta_cycles=item['cycles'] - before['cycles'],
                                latency_pct=100 * (item['cycles'] / before['cycles'] - 1),
                                busy_pct=100 * (item['predicted']['busy_cycles_sum'] /
                                                before['predicted']['busy_cycles_sum'] - 1))
    require(len(pairs) == 14 and pairs == comparisons and len(suppressed) == 7, 'contrasts or partial stagger')
    print(len(dispatches), 'endpoints', len(pairs), 'pairs', len(prior), 'overlapping E rows; SU before partial', suppressed)
    ledger = {row['mid']: row for row in target.csv('graph/measurements.csv').values()}
    stock = parse(published('codex-origami', MAIN).text(STOCK))['rows']
    keys, support = set(), Counter()
    for case, row in zip(panel['rows'], stock, strict=True):
        if case['cell']['arch'] != 'gfx950':
            continue
        keys.add(case['uid'])
        require(case['id'] == row['id'] and case['cohort'] == 'E' and not case['cell'].get('uso')
                and ledger[case['id']]['source'].startswith('data/feature_enable_p2_measured_gfx950.csv:'), '950 scope')
        state = 'null' if row['delta_cycles'] is None else 'move' if row['delta_cycles'] else 'tie'
        support[state, row.get('grid_compatible')] += 1
    print('gfx950 E with no explicit on mode:', len(keys), 'UIDs', dict(support))


def stock_mismatches():
    rows = parse(published('codex-origami', 'e9856fc6182').text('graph/origami/stock-scores.json'))['rows']
    comparison = Counter()
    for row in rows:
        forecast = row['prices']['stock']
        if row['cohort'] != 'E' or row['arch'] == 'gfx1201' or forecast is None or row['grid_match']:
            continue
        model, zero = Contrast(row['id'], row['problem'], forecast, row['observed']).losses()
        comparison['better' if model < zero else 'worse' if model > zero else 'tie'] += 1
    print('stock vs zero on mismatched CDNA grids', dict(comparison))


def layouts(target):
    pins, primary, _, _ = frozen(target)
    layout = parse(target.text(LAYOUT))
    identity = parse(target.text(IDENTITY))
    evidence = parse(target.text('graph/edits/codex-origami-ext-layout.json'))
    require(layout['identity_sha256'] == sha('e55fea68500', IDENTITY) == sha(target.rev, IDENTITY)
            and identity['plan_sha256'] == layout['plan_sha256'] == HASH and
            sha(ALTERNATE, LAYOUT) == sha(target.rev, LAYOUT) == evidence['predicted_delta']['projection_sha256'],
            'unbound sensitivity')
    require(layout['metadata'].keys() == primary.keys(), 'missing layout')
    expected = {key for key in primary if key.startswith(('gfx942:22:', 'gfx942:3:'))}
    require(len(expected) == 5 and layout['changes'].keys() == expected, 'refused endpoints')
    for key, entry in primary.items():
        group = key.rsplit(':', 1)[0]
        arch = key.split(':')[0]
        record = pins['records'][group]
        pin = record['pins'][entry['pin']]
        device = identity['devices'][arch]
        data = device['cases'][key]
        info = layout['metadata'][key]
        require(pin['uid'] == info['uid'] and pin['index'] == str(info['index']) and
                data['main']['symbol_sha256'] == sha256(pin['symbol'].encode()).hexdigest() and
                data['main']['object'] in device['objects'] and info['library'] in device['objects'] and
                info['library'] == data['main']['object'].removesuffix('.co') + '.dat.zlib', 'scoped identity')
        packed = entry['packed']
        params = record['args'].split()
        args = dict(zip(params[::2], params[1::2], strict=True))
        first = ((packed['gsu'] or 0) | int(info['globalSplitUCoalesced']) << 15
                 | int(info['globalSplitUWorkGroupMappingRoundRobin']) << 14 | packed['su'] << 16
                 | packed['shift'] << 24 | packed['mapping'] << 29)
        units = 304 if arch == 'gfx942' else 256
        second = packed['wgm'] | (1 << 16) | units << 22
        header = [1, first, second, entry['grid'], *(int(args[flag]) for flag in ('-m', '-n', '--batch_count', '-k'))]
        require(header == data['header'] and info['workGroupMappingXCCGroup'] == -1 and
                info['workGroupMappingXCC'] == (8 if key in expected else 1), 'packed expectation')
        if key not in expected:
            continue
        change = layout['changes'][key]
        header[2] += 7 << 16
        projected = change['projection']
        require(header == change['header'] and projected['packed'] == dict(packed, xcc=8) and
                all(projected[field] == entry[field] for field in ('pin', 'edit', 'environment', 'grid', 'wg', 'closure'))
                and projected['cycles'] - entry['cycles'] == change['delta_cycles'] and
                projected['predicted']['fabric_read_bytes'] - entry['predicted']['fabric_read_bytes'] ==
                change['delta_fabric_bytes'], 'post-acquisition projection')
        print(key, 'name vs serialized word1', second, header[2], 'modeled byte gap', change['delta_fabric_bytes'])
    return identity['devices'], layout


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision', nargs='?', default=FREEZE)
    snapshot = published('codex-origami-ext', parser.parse_args().revision)
    audit(snapshot)
    stock_mismatches()
    if ancestor(ALTERNATE, snapshot.rev):
        layouts(snapshot)
