#!/usr/bin/env python3
"""Usage: codex_review_struct_prices4.py STRUCT_REV [--native] — replay frozen physical services from the registered panel."""

import argparse
from collections import Counter, defaultdict
import math
from statistics import median
import subprocess
import sys

from codex_review_cross4 import read
from codex_review_fill_guard4 import snapshot
from codex_review_id4 import near, timeline
from codex_review_mag import digest
from codex_review_pub4 import published
from codex_review_queue import ceildiv, require
from codex_review_struct_panel4 import BASE, MAG, PANEL, PANEL_SHA, RESTORE, TOPOLOGY, V2, registration
from codex_review_window import remap


PRIOR = '00d4a3b0861'
PROPOSAL = 'graph/edits/codex-struct-priors.json'
PRIOR_SHA = '7817c8c26d97dd032c46edeafb9d2a6869ef6f029655af21a027dd9ffbf23e70'
MODELS = ('codex_struct/panel', 'codex_struct/topology', 'codex_struct/model', 'codex_struct/identify')
COHORT, LOSS = 'COHORT_FLOOR', 'B_PHASE_LOSS'
HOT, COLD, IDLE, POST = 'HOT_GRID_SERVICE', 'COLD_STREAM_FLOOR', 'PRIVATE_SLOT_DEFICIT', 'PARTIAL_PASS'
CUTS = dict(no_reuse=LOSS, no_cold=COLD, no_idle=IDLE, no_post=POST)
SLOTS = dict(wgp_only=32, cu_only=64)
DRAM, FABRIC, PEAK = 640_000, 64 * 64 * 2970, 194_700_000
PRICES = dict(reuse=DRAM / FABRIC, idle=.5, post=(1 + DRAM / FABRIC) / 2)


def cap(row, pin, edited):
    height, width, step = (pin[key] for key in ('height', 'width', 'step'))
    across, down = row['rows'] // height, row['cols'] // width
    require(down == 2 and pin['shift'] == 2 and row['parts'] == 1, 'not a band')
    groups = 32 * pin['occupancy']
    extent = min(2 if edited else 32, 1 << ((row['depth'] // (4 * step)).bit_length() - 1))
    order = [remap(horizontal, vertical, across, down, 8) for vertical in range(down) for horizontal in range(across)]
    remainder = len(order) % groups
    require(remainder == (32 if row['name'] == 'D1' else 0) and len(set(order)) == across * down,
            'unexpected partial cohort')
    summary = set()
    for offset in range(0, len(order), groups):
        cohort = order[offset:offset + groups]
        operands = [{(pair[axis], 4 * step * (pair[0] % extent)) for pair in cohort} for axis in (0, 1)]
        unique = [len({pair[axis] for pair in cohort}) for axis in (0, 1)]
        require(unique[0] == len(operands[0]), 'A issued from more than one phase')
        if len(cohort) == groups:
            summary.add((*unique, len(operands[1])))
        else:
            require((*unique, len(operands[1])) == (16, 2, 4 if edited else 32), 'wrong D1 tail')
    require(len(summary) == 1, 'later cohorts differ')
    distinct_left, distinct_right, phases = summary.pop()
    ideal = (height * distinct_left + width * distinct_right) * step * 2
    extra = (phases - distinct_right) * width * step * 2
    pressure = min(1., row['depth'] * row['cols'] / (4 << 20))
    regime = dict(groups=groups, effective_su=extent, b_phases=phases, ideal_bytes=ideal, excess_bytes=extra,
                  pressure=pressure)
    costs = {COHORT: max(ideal / DRAM, groups * height * width * step * 2 / PEAK), LOSS: extra / DRAM * pressure}
    return dict(word=0x02020001 if edited else 0x02200001, regime=regime, units_us=costs)


def split(row, pin, edited, override=None):
    rows, cols, depth = (row[key] for key in ('rows', 'cols', 'depth'))
    height, width = pin['height'], pin['width']
    tiles = ceildiv(rows, height) * ceildiv(cols, width)
    parts = row['parts'] if edited else 1
    groups = tiles * parts
    service = min(64, 32 * pin['occupancy']) if override is None else override
    issued = tiles * height * width * 2 * depth
    panels = tiles * (height + width) * 2 * depth
    hot = max(issued / PEAK, panels / FABRIC)
    footprint = 2 * ((rows + cols) * depth + rows * cols)
    cold = footprint > (64 << 20)
    store = parts * rows * cols * 4 if edited else 0
    regime = dict(groups=groups, slots=service, footprint_bytes=footprint, cold=cold,
                  workspace_bytes=store, issued_flop=issued, panel_bytes=panels)
    unit = {HOT: hot, COLD: max(0., footprint / DRAM - hot) if cold else 0.,
            IDLE: hot * max(service - groups, 0) / groups, POST: 2 * store / DRAM}
    return dict(word=parts, regime=regime, units_us=unit)


def arms(row, pin, override=None):
    if row['family'] == 'cap':
        return [cap(row, pin, edited) for edited in (False, True)]
    return [split(row, pin, edited, override) for edited in (False, True)]


def price(levels, rates, omit=None):
    weights = {LOSS: rates['reuse'], IDLE: rates['idle'], POST: rates['post']}
    costs = [{key: value * (0 if key == omit else weights.get(key, 1)) for key, value in arm['units_us'].items()}
             for arm in levels]
    before, after = costs
    total = sum(before.values())
    require(total > 0 and sum(after.values()) > 0, 'nonpositive service')
    signed = {key: (after[key] - before[key]) * 100 / total for key in before}
    delta = math.fsum(signed.values())
    near(delta, 100 * (sum(after.values()) / total - 1))
    return dict(delta_pct=delta, contributions_pp=signed)


def forecast(row, pin, rates, external):
    levels = arms(row, pin)
    result = price(levels, rates)
    controls = {label: price(levels, rates, key)['delta_pct'] for label, key in CUTS.items()}
    controls.update({label: price(arms(row, pin, count), rates)['delta_pct'] for label, count in SLOTS.items()})
    return result | dict(controls_pct=controls | {'p3': external})


def paths(mag, proposal):
    base, overlay, extension = read(mag, BASE), read(mag, V2), proposal['overlay']
    near(overlay['arch']['gfx1201'], dict(cu=64, dram_gbs=640., cu_fill_bytes_per_clk=64, clock_ghz=2.97,
                                          fill_slots=32, mall_mb=64, l2_mb=8, peak_tflops={'f16': 194.7}))
    added = {entry['id'] for entry in extension['nodes']}
    known = {node['id'] for node in overlay['nodes']} | set(base['nodes'])
    require(len(added) == len(extension['nodes']) and not (added & known) and
            added == {COHORT, LOSS, HOT, COLD, IDLE, POST}, 'mechanism IDs')
    inherited = {edge['id'] for edge in overlay['edges']}
    require(set(extension['replaces_in_projection_only']) <= inherited, 'unbound replacement')
    additions = {}
    for edge in extension['edges']:
        key, parent, child = (edge[name] for name in ('id', 'source', 'target'))
        kind = 'der' if edge['type'] == 'derivation' else 'perf'
        require(key == f'{kind}:{parent}->{child}' and key not in inherited | additions.keys()
                and {parent, child} <= known | added, ('edge', key))
        if kind == 'perf':
            near(edge, dict(sign='-' if child == IDLE else '+', confidence='low',
                            regime=dict(arch='gfx1201', dtype='f16', transpose='TN', batch=1, WGM=8)))
            require(edge['magnitude']['form'], 'unnamed magnitude')
        additions[key] = edge
    for node in added:
        require('perf:' + node + '->TIME' in additions, node)
    for key, value in PRICES.items():
        near(extension['constants_prior']['struct_' + key], dict(value=value))
    print('overlay: nodes and new edges', len(added), len(additions), 'replaced in projection only',
          len(extension['replaces_in_projection_only']))
    return inherited, additions


def evidence(source):
    pins, cases, _ = registration(source)
    timeline(source, ((PRIOR, (PROPOSAL,)),), start=RESTORE)
    mag = published('graph-mag-2', MAG)
    original = published('codex-struct', PRIOR)
    require(digest(source, PROPOSAL) == PRIOR_SHA, 'changed prior')
    proposal, control = read(source, PROPOSAL), read(source, TOPOLOGY)
    near(proposal, dict(schema='codex-struct/prior/1', graph_schema='polymorphic-tensile/graph-v2/3',
                        source_sha256=digest(original, 'tools/codex_struct/model.py'), constants=PRICES,
                        underlying_model=mag.rev, registration_sha256=PANEL_SHA, inputs=control['inputs']))
    require(list(proposal['predictions']) == list(cases), 'changed case order')
    return pins, cases, proposal, control['predictions']


def audit(source):
    pins, cases, proposal, controls = evidence(source)
    existing, added = paths(published('graph-mag-2', MAG), proposal)
    distinctions = defaultdict(list)
    outcomes = {}
    active = set()
    regimes = Counter()
    for label, row in cases.items():
        pin = pins[row['index']]
        saved = proposal['predictions'][label]
        original = controls[label]
        predicted = forecast(row, pin, PRICES, original['published']['recovery_pct'])
        levels = arms(row, pin)
        near(saved, dict(role=row['role'], family=row['family'], uid=pin['uid'], index=row['index'],
                         problem=[row['rows'], row['cols'], row['depth'], 1], measured_delta=None, arms=levels,
                         trigger=original['reference'], edit=original['edit'], prediction=predicted), label)
        links = set(saved['edge_ids'])
        terms = levels[0]['units_us'].keys()
        require(len(links) == len(saved['edge_ids']) and links <= existing | added.keys(), 'unknown or repeated path')
        expected = {key for key, edge in added.items() if edge['target'] in terms or edge['source'] in terms}
        require(links & added.keys() == expected, 'not all invoiced edges present')
        active.update(expected)
        outcomes[label] = predicted
        if row['role'] == 'test':
            for name, value in predicted['controls_pct'].items():
                if not math.isclose(value, predicted['delta_pct'], abs_tol=1e-10):
                    distinctions[name].append(label)
            facts = levels[0]['regime']
            regimes[row['family'], facts.get('slots'), facts.get('cold'), facts.get('groups')] += 1
        if row['family'] == 'cap':
            require(predicted['controls_pct']['no_reuse'] == 0. and predicted['delta_pct'] < 0, 'cap sign')
        if row['family'] == 'full':
            require(predicted['controls_pct']['no_post'] == 0. and predicted['delta_pct'] > 0, 'full sign')
        if row['role'] != 'design':
            print(label, 'prior, P3', *(round(value, 5) for value in
                  (predicted['delta_pct'], predicted['controls_pct']['p3'])))
    require(active == added.keys(), 'unused proposal edge')
    print('test family, private slots, cold, groups', dict(regimes))
    print('partial cohort D1 only: 32/64 groups, 16 distinct M tiles, C/F B phases 32/4 vs full 64/4')
    for name, labels in distinctions.items():
        print(name, 'separating tests, pins', len(labels), len({cases[label]['index'] for label in labels}),
              labels if len(labels) < 11 else '')
    for short, long in (('K1s', 'K1l'), ('K2s', 'K2l'), ('K3s', 'K3l'), ('D4', 'D5')):
        left, right = outcomes[short], outcomes[long]
        gap = left['delta_pct'] - right['delta_pct']
        cut = left['controls_pct']['no_cold'] - right['controls_pct']['no_cold']
        require(gap < 0 < cut and all(outcomes[label]['contributions_pp'][COLD] == 0 for label in (short, long)),
                ('ordering or common service', short))
        print(short, long, 'short minus long, no cold', round(gap, 7), round(cut, 7))
    links = set(proposal['predictions']['IC']['edge_ids'])
    print('cap residency receipts name', [key for key in sorted(links) if 'archCaps.' in key])


def native():
    original = published('codex-struct', PRIOR)
    files = (PANEL, PROPOSAL, TOPOLOGY)
    with snapshot(original, files, (*MODELS, 'codex_struct/test_struct')) as (root, env):
        env.pop('PYTHONPATH', None)
        for program in ('test_struct', 'model'):
            proc = subprocess.run([sys.executable, '-B', 'tools/codex_struct/' + program + '.py'], env=env,
                                  cwd=root, capture_output=True, timeout=60)
            require(proc.returncode == 0, ('positive control', program, proc.stderr.splitlines()[-1:]))
            if program == 'model':
                require(PRIOR_SHA.encode() in proc.stdout, 'not original release')
            else:
                require(b'Ran 11 tests' in proc.stderr, 'test count')
        print('native tests: 11; exact replay')
        source = '''
from identify import estimate
from model import PRIORS
from panel import load
trials = {key: [[[1., 1.], [1., 1.]] for _ in range(7)] for key in ('IF', 'IU')}
trials['IC'] = [[[1. - width, 1. + width], [.98, .98]] for width in [0.]*4 + [.06]*3]
decision = estimate(trials, load(PRIORS.read_bytes()))[1]['reuse']
print(decision['identified'], decision['physical'], decision['observed']['null_pct'][0])
'''
        proc = subprocess.run([sys.executable, '-B', '-c', source], env=env, cwd=root / 'tools/codex_struct',
                              capture_output=True, timeout=20)
        require(proc.returncode == 0 and proc.stdout == b'True True 0.0\n', 'unexpected synthetic decision')
        floors = [0.] * 4 + [12.] * 3
        deleted = Counter(median(floors[:index] + floors[index + 1:]) for index in range(7))
        print('synthetic IC delta -2 pp identified; full null 0; leave-one-out nulls', dict(deleted))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('--native', action='store_true', help='run frozen CPU tests, prior checker and synthetic ID control')
    options = parser.parse_args()
    audit(published('codex-struct', options.revision))
    if options.native:
        native()
