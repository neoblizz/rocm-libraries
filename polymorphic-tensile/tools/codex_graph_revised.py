#!/usr/bin/env python3
"""Usage: python3 tools/codex_graph_revised.py [--peer SHA] [--check | --write].

Reconstruct the revised graph-core ledger without executing its code. Fetch
the pinned graph-core, uso-col-parity and codex-col-parity objects first.
"""

import argparse
import hashlib
import json
import re
from collections import Counter
from statistics import mean, median, stdev

from codex_graph_audit import FIRST, estimate, physical_lines, records, text
from codex_graph_cap import REVISION, RUNS, SUMMARY, replay
from codex_graph_evidence import OUT, ROOT, check, collect, groups, interval, percent, publish, stream_regime, table
from codex_graph_external import BASE
from codex_graph_external_score import CELLS, contrast, score_rows, slots
from codex_graph_model import WIDTH, widths


REVISED = '33466f469a0'
LEDGER = 'graph/measurements.csv'
RING = 'c6ed3a616b3'
WORDS = {**WIDTH, 'fp8': 1, 'c64': 8, 'c128': 16}
E2_OUTPUT = {'S': 4, 'HHS': 2, 'HSS': 4, 'BBS': 2, 'BSS': 4, 'I8II': 4, 'D': 8}


def geometry(row, regime):
    problem = (row['arch'], *[int(row[key]) for key in ('M', 'N', 'K', 'batch')])
    check(problem == regime.problem, 'problem mismatch: ' + row['mid'])
    check(tuple(int(row[key]) for key in ('MT0', 'MT1', 'DU')) == regime.tile, 'incumbent tile')
    check(row['transA'] + row['transB'] == regime.layout, 'transpose mismatch')


def stream_geometry(row, regime):
    geometry(row, regime)
    actual = (WORDS[row['dtype']], WORDS[row['dtypeB'] or row['dtype']], int(row['bpe_d']))
    check(actual == widths(regime.dtype), 'operand width')
    check(int(row['ws_bpe'] or 4) == regime.ws_bytes and int(row['GSU_inc']) == regime.gsu, 'workspace/GSU')


def stream(row, item, flags):
    regime = item.regime
    stream_geometry(row, regime)
    ref = row['source'].split('; ')[1]
    check(ref in item.geometry.split(';'), 'wrong frozen line')
    if item.study == 'ws':
        match = re.search(r'grid=(\d+),parts=(\d+)', row['base_edit'] + row['edit'])
        queue = json.loads(text(BASE, 'data/codex_ws_plan.json'))[item.cell]['arms']['Q']
        check(match and tuple(map(int, match.groups())) == (regime.grid, queue['parts']), 'queue geometry')
    else:
        check(f'planned_grid={regime.grid}' in row['tags'].split(';'), 'planned static grid')
        if item.scope == 'intent':
            check(row['exclude'].startswith('intent'), 'unrealized grid in scored set')
        if item.scope == 'invalid':
            check(row['valid'] != 'yes', 'failed validation in scored set')
    if item.scope != 'test':
        flags.add(item.scope)


def phase_three(row, frame, flags):
    check(row['exclude'] and row['valid'] == 'yes', 'missing P3 holdout gate')
    edit = row['edit_id']
    action = {'p3_sk3': 'sk3', 'p3_sk4': 'queue', 'p3_sk4_ws': 'steal', 'p3_SQ': 'steal_increment'}[edit]
    source, plan = row['source'].rsplit('; ', 1)
    path, line = plan.split(':')
    probe = records(BASE, path)[int(line)]
    stream_geometry(row, stream_regime(probe, row['arch']))
    item = frame.pop((row['arch'], probe['cell'], action))
    check(item['source'] == plan and item['pin'] == row['solution'], 'P3 plan binding')
    if item['scope'] == 'intent':
        flags.add('P3-intent')
    if f"planned_grid={item['grid']}" not in row['tags'].split(';'):
        flags.add('P3-grid-tag')
    if abs(float(row['base_us']) - item['reference_us']) > 0.00051:
        flags.add('P3-reference')
    if edit != 'p3_sk3':
        check(f"grid={item['actual_grid']}," in row['base_edit'] + row['edit'], 'realized queue grid')
    if edit == 'p3_SQ':
        gate = item['noise_pct']
        if source.endswith(' (S)'):
            queue, steal = source.removesuffix(' (S)').split(' (Q); ')
            path, first = queue.rsplit(':', 1)
            other, last = steal.rsplit(':', 1)
            check(path == other and int(first) + 1 == int(last), 'nonadjacent Q and S references')
            source = f'{path}:{first}-{last}'
            anchor = float(records(BASE, path)[int(last)]['inc_mean_us'])
            anchors = [float(part.split('=')[1]) for part in row['tags'].split(';') if part.startswith('anchor_A_us=')]
            check(anchors == [anchor], 'S/Q forecast anchor')
        if source != item['evidence']:
            flags.add('P3-Q-uncited')
    else:
        check(source == item['evidence'], 'P3 source')
        path, line = source.split(':')
        gate = 100 * float(records(BASE, path)[int(line)]['floor_used'])
        if abs(gate - item['noise_pct']) > 0.00051:
            flags.add('P3-floor-not-guard')
        if 'guard_floor_pct=' in row['tags']:
            guard, = [float(part.split('=')[1]) for part in row['tags'].split(';') if part.startswith('guard_floor_pct=')]
            check(abs(guard - item['noise_pct']) <= 0.00051, 'P3 guard threshold')
    return item['observed_pct'], gate, item['noise_pct'], item['evidence']


def external(row, name, flags):
    edit = row['edit_id']
    square = edit == 'ccp_band_FA'
    label = 'square' if square else 'ring'
    blocks, raw = slots(label, name)
    path = raw.split(':')[0]
    check(text(RING, path) == text(BASE, path), 'CCP changed at merge')
    case = CELLS[name]
    check((case.index, case.rows, case.columns, case.depth, case.pin.height, case.pin.width, case.pin.depth) ==
          tuple(int(row[key]) for key in ('solution', 'M', 'N', 'K', 'MT0', 'MT1', 'DU')), 'CCP geometry')
    check(int.from_bytes(case.packet('A')[4:8], 'little') == (int(row['mapping']) << 29 | int(row['shift']) << 24
                                                              | int(row['SU']) << 16 | 1), 'CCP word')
    source = row['source'].split('@', 1)[1]
    check(source.startswith(RING + ':polymorphic-tensile/'), 'CCP source version')
    if square:
        index = int(re.search(r'#measurements\[(\d+)\]', source)[1])
        record = json.loads(text(RING, 'graph/edits/codex-col-parity-band.json'))['measurements'][index]
        check(record['cell'] == name and record['evidence'].startswith(raw + '-'), 'CCP band evidence')
        option, reference = 'C', 'A'
    else:
        line = int(source.rsplit(':', 1)[1])
        check(text(RING, 'notes/codex-col-parity.md').splitlines()[line - 1].split('|')[1] == name, 'CCP note')
        option, reference = edit.split('_')[-1]
    values = contrast(blocks, option, reference)
    null = stdev(contrast(blocks, 'N', 'A'))
    arm_sd = 'N/A' not in row['noise_kind'] or row['noise_kind'].startswith('treatment SD:')
    if arm_sd:
        flags.add('arm-sd-not-null')
    if null > 1:
        flags.add('noisy-null')
    if reference == 'C':
        flags.add('derived-C-anchor')
    return median(values), stdev(values) if arm_sd else null, null, raw


def process(row, name, evidence, flags):
    source = row['source'].split('@', 1)[1]
    line = int(source.rsplit(':', 1)[1])
    check(source == f'{REVISION[:11]}:polymorphic-tensile/{SUMMARY}:{line}', 'process source')
    summary = records(REVISION, SUMMARY)[line]
    check(summary['cell'] == name and evidence['pin'] == row['solution'], 'process key')
    check([int(row[key]) for key in ('M', 'N', 'K')] == evidence['shape'], 'process shape')
    check(int(summary['word_off'], 16) == (int(row['mapping']) << 29 | int(row['shift']) << 24
                                           | int(row['SU']) << 16 | 1), 'process word')
    estimates = evidence['measured_pct']
    if row['edit_id'] == 'ucp_ON':
        values = [float(item['on_vs_off_pct']) for item in records(REVISION, RUNS).values() if item['cell'] == name]
        if int(row['n']) != len(values):
            flags.add('pooled-ON-n')
        effect = median(values)
    else:
        use_cap = row['edit_id'].startswith('ucp_E1')
        effect = estimates['e1_vs_off_pct' if use_cap else 'col_vs_off_pct']
        if use_cap and not evidence['fires']:
            check(row['exclude'], 'replicate counted twice')
            flags.add('same-word')
    floor = float(summary['tol_pct'])
    if abs(floor - estimates['tol_pct']) > 0.00051:
        flags.add('rounded-process-floor')
    return effect, floor, estimates['tol_pct'], REVISION[:11] + ':' + evidence['evidence'][2]


def cost(peer, row, by_case, flags):
    path, line = row['source'].rsplit(':', 1)
    name = text(peer, path).splitlines()[int(line) - 1].split('|')[1]
    observed = by_case[name]
    geometry(row, observed.regime)
    path, ranges = observed.source.rsplit(':', 1)
    calls = [records(peer, path)[line] for line in physical_lines(ranges)]
    nulls = []
    for frame in groups(calls, 'repeat').values():
        slots_by_arm = groups(frame, 'arm')
        times = [mean(median(float(call[f'us{index}']) for index in range(1, 8))
                      for call in slots_by_arm[arm,] if call['task'] == 'gemm') for arm in ('null', 'on')]
        nulls.append(percent(*times))
    check(len(nulls) == observed.count == 12, 'cost window')
    bound = max(map(abs, interval(nulls)))
    if bound > 1:
        flags.add('cost-null-outside')
    return observed.delta_pct, bound, bound, observed.source


def e2_width(row, source, flags):
    inputs = WORDS[row['dtype']]
    output = int(row['bpe_d'] or (2 if inputs == 2 else 4))
    target = E2_OUTPUT[source['dtype']]
    if output == target:
        return
    flags.add('E2-output')
    rows, cols, depth = [int(row[key]) for key in ('M', 'N', 'K')]
    panel = (rows + cols) * depth * inputs
    ratio = (panel + target * rows * cols) / (panel + output * rows * cols)
    corrected = float(row['rho']) * ratio
    check(min(abs(corrected - boundary) for boundary in (0.6, 2)) > 0.000051 * ratio, 'ambiguous rounded band')
    band = 'memory' if corrected >= 2 else 'transition' if corrected >= 0.6 else 'compute'
    if band != row['rho_band']:
        flags.add('E2-rho-' + band)


def audit(peer):
    independent = collect()
    direct = {item.source: item for item in independent if item.case == 'stream'}
    costs = {item.cell: item for item in independent if item.study == 'strip-cost' and item.edit == 'strip+withA'}
    pitch = {(item.cell, item.edit): item for item in independent if item.study == 'pitch-cost'}
    caps = {cell['id'].removeprefix('cx.cap.'): cell for cell in replay()}
    p3 = {(item['arch'], item['cell'], item['option']): item for item in score_rows() if item['panel'] == 'p3'}
    for line, row in records(peer, LEDGER).items():
        flags = set()
        edit = row['edit_id']
        raw = row['source'].split('; ')[0]
        tolerance = 0.00051
        if edit.startswith('p3_'):
            effect, floor, gate, raw = phase_three(row, p3, flags)
        elif edit.startswith(('ccp_', 'ucp_')):
            name, = [part[5:] for part in row['tags'].split(';') if part.startswith('cell=')]
            if edit.startswith('ccp_'):
                effect, floor, gate, raw = external(row, name, flags)
            else:
                effect, floor, gate, raw = process(row, name, caps[name], flags)
        elif edit == 'remap_strip_percall':
            effect, floor, gate, raw = cost(peer, row, costs, flags)
            tolerance = 0.00501
        elif edit.startswith('remap_pitch_percall'):
            path, note_line = raw.rsplit(':', 1)
            name = text(peer, path).splitlines()[int(note_line) - 1].split('|')[1]
            item = pitch[name, 'pitch+with' + edit.removeprefix('remap_pitch_percall')]
            geometry(row, item.regime)
            check(row['exclude'] and not row['noise_pct'] and item.noise_pct is None, 'unverified pack price')
            effect, floor, gate, raw = item.delta_pct, None, None, item.source
            flags.add('unvalidated-combined')
            tolerance = 0.00501
        else:
            path, ranges = raw.rsplit(':', 1)
            samples = [records(peer, path)[index] for index in physical_lines(ranges)]
            effect, floor = estimate(row, samples, flags)
            gate = floor
            if raw in direct:
                stream(row, direct[raw], flags)
            if 'null-fail' in flags and 'null_failed' not in row['tags']:
                flags.add('untagged-null-fail')
            if edit == 'e2_su0':
                e2_width(row, samples[0], flags)
            if floor is None:
                if row['noise_pct']:
                    check('proxy' in row['noise_kind'], 'missing noise without proxy label')
                    flags.add('fixed-floor')
                else:
                    flags.add('no-null')
        error = abs(effect - float(row['meas_pct']))
        if error > tolerance:
            flags.add('delta-mismatch')
        if floor is not None and abs(floor - float(row['noise_pct'])) > 0.00051:
            flags.add('noise-mismatch')
        yield dict(peer=peer[:11], line=line, mid=row['mid'], prior_mid=row['mid_a5dd3377f7b'], edit=edit,
                   reconstructed_pct=effect, peer_pct=float(row['meas_pct']), error_pp=error,
                   reconstructed_noise=floor, source_control=gate, peer_noise=row['noise_pct'],
                   flags=';'.join(sorted(flags)), evidence=raw)
    check(not p3 or peer == '11a5b57e9ee' and len(p3) == 92, 'partial P3 ledger')


def validate_ids(peer, rows):
    check(len(rows) == len({row['mid'] for row in rows}), 'duplicate ID')
    fields = 'source case edit_id edit base_edit arch dtype M N K batch solution shape'.split()
    for row in records(peer, LEDGER).values():
        key = '|'.join(row[field] for field in fields)
        check('m' + hashlib.sha1(key.encode()).hexdigest()[:10] == row['mid'], 'content ID')
    legacy = {item['mid'] for item in records(FIRST, LEDGER).values()}
    retained = [row['prior_mid'] for row in rows if row['prior_mid']]
    check(len(set(retained)) == len(retained) and legacy - set(retained) == {'m0355', 'm0359'}, 'legacy linkage')


def repeat_bound(peer):
    """Point-score ceiling for the same edit and logical launch features across two acquisitions."""
    fields = ('case edit_id edit base_edit arch dtype transA transB M N K batch solution MT0 MT1 DU PGR WGM '
              'SU shift mapping GSU_inc SU_eff_override layoutA dtypeB bpe_d ws_bpe occupancy rho S_base D_g_base').split()
    prices = {row['key']: float(row['predicted_pct']) for row in
              records('1106cdc70c9', 'graph/codex/predictions.csv').values()}
    ledger = {row['source']: (line, row) for line, row in records(peer, LEDGER).items() if row['edit_id'] == 'uso1'}
    controls = {(row.study, row.cell): row for row in collect() if row.edit == 'clamp' and row.study in ('r2', 'r2-col')}
    pairs = []
    for (study, name), column in controls.items():
        if study != 'r2-col':
            continue
        first = controls['r2', name]
        check(first.pin == column.pin and first.regime == column.regime and first.geometry == column.geometry,
              'independent input drift')
        check(prices[first.key] == prices[column.key], 'unequal frozen prediction')
        lines, samples = zip(*(ledger[item.source] for item in (first, column)))
        check(all(samples[0][key] == samples[1][key] for key in fields), 'different peer regime')
        check(all((float(sample['meas_pct']), float(sample['noise_pct'])) == (item.delta_pct, item.noise_pct)
                  for item, sample in zip((first, column), samples)), 'unmatched peer observation')
        gap = abs(first.delta_pct - column.delta_pct)
        floors = [first.noise_pct, column.noise_pct]
        pairs.append(dict(id='cx.repeat.' + name, pin=first.pin, peer_lines=lines, geometry=first.geometry,
                          row_keys=[first.key, column.key], evidence=[first.source, column.source],
                          predicted_pct=prices[first.key], measured_pct=[first.delta_pct, column.delta_pct],
                          floors_pp=floors, max_error_at_least_pp=round(gap / 2, 6), disjoint_1pp=gap > 2,
                          disjoint_floor=gap > sum(floors), disjoint_wide=gap > sum(max(1, 3 * floor) for floor in floors)))
    check(len(pairs) == 23, 'partial paired acquisition')
    ceilings = {name: 2 * len(pairs) - sum(pair['disjoint_' + name] for pair in pairs)
                for name in ('1pp', 'floor', 'wide')}
    return dict(schema_version='codex.delta/1:extension/1', id='cx.repeat', session='codex-graph',
                base='graph/edits/codex-graph-recovery.json', ops=[dict(op='remove_node', node='StaggerU', via='clamp')],
                node_ids=['USO', 'StaggerU', 'K_START_SPREAD', 'Coincidence', 'Reuse', 'Latency'],
                edge_ids=['clamp', 'mask', 'pairs', 'pressure', 'reuse', 'rtime'],
                regime='R2 and R2-column matched control pairs',
                predicted_delta='1106cdc70c9:graph/codex/predictions.csv, removal fold, identical inputs and prices',
                measured_delta='pairs.measured_pct: control ON/OFF latency percent, R2 then R2-column',
                evidence='pairs.evidence', peer=peer, peer_table=LEDGER, peer_fields=fields,
                scope='retrospective compatibility, not replication of a complete execution environment',
                max_hits_out_of_46=ceilings, pairs=pairs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--peer', default=REVISED)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--check', action='store_true')
    mode.add_argument('--write', action='store_true')
    args = parser.parse_args()
    rows = list(audit(args.peer))
    validate_ids(args.peer, rows)
    flags = Counter(flag for row in rows for flag in row['flags'].split(';') if flag)
    print(len(rows), 'rows,', sum(bool(row['prior_mid']) for row in rows), 'legacy links;', flags)
    check(not (flags['delta-mismatch'] or flags['noise-mismatch']), 'source mismatch')
    if args.check or args.write:
        publish(OUT / 'core-revised.csv', table(rows), args.check)
        report = repeat_bound(args.peer)
        publish(ROOT / 'graph/edits/codex-graph-repeat.json', json.dumps(report, indent=2) + '\n', args.check)
        print('Repeat ceiling:', report['max_hits_out_of_46'])


if __name__ == '__main__':
    main()
