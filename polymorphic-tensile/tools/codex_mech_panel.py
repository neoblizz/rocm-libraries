#!/usr/bin/env python3
"""Usage: python3 tools/codex_mech_panel.py  # audited contrast counts; no predictions or scores."""

from collections import Counter
from dataclasses import asdict
import json
import math
from statistics import median

from codex_mech import LOCAL, WHOLE, Tile, require
from codex_mech_graph import BASE, STREAM as SK_EDIT, USO, admitted_work, split_op
from codex_mech_local import PIN
from codex_mech_remote import PINS, bench
from codex_mech_replay import (SPLIT, STREAM, SUPPORTED, TRANSFER, digest, exact, index, number,
                               pinned, table)


REPLAY = '4113a15d05aecf6476efd4d39affc5aebca1a844'
MAPPING = {'bf16': (2, 2, 2, 1307.4), 'fp8': (1, 1, 1, 2614.9), 'f32': (4, 4, 4, 163.4),
           'f16/fp8': (2, 1, 1, 1307.4), 'fp8/bf8': (1, 1, 1, 2614.9)}
TYPES = {('7', '7', '7'): 'bf16', ('11', '11', '11'): 'fp8', ('0', '0', '0'): 'f32',
         ('4', '11', '11'): 'f16/fp8', ('13', '13', '11'): 'fp8/bf8'}
OPTIONS = {'optb': {'b4': 4, 'b8': 8, 'b16': 16, 'b8rt': 8}, 'optb4c': {'b4': 4, 'b4c': 4}}
LEGACY = 'bench/gfx1201/results/uso_col_{}_{}_gfx1201.csv'


def signature(tile):
    return tile.height, tile.width, tile.step


def problem(arch, tile):
    return '|'.join(map(str, [arch, tile.rows, tile.cols, tile.depth, 1]))


def integer(text):
    require(isinstance(text, str) and text.isascii() and text.isdigit() and str(int(text)) == text,
            'invalid unsigned integer')
    return int(text)


def geometry(row, fields):
    return tuple(integer(row[key]) for key in fields.split())


def rate(after, before):
    return 100 * (after - before) / (100 + before)


class Panel:
    def __init__(self):
        self.rows, self.outcomes, self.excluded, self.geometry = {}, {}, [], []

    def add(self, cohort, cell, arm, reference, tile, kernel, identity, evidence, regime, measured, noise):
        key = '/'.join([cohort, cell, arm, reference])
        remote = cohort in ('stream', 'p3')
        arch = 'gfx942' if remote else 'gfx1201'
        require(key not in self.rows and evidence and all(evidence), 'missing or duplicate binding')
        require(math.isfinite(measured) and measured > -100 and math.isfinite(noise) and noise >= 0,
                'bad label or noise')
        require(signature(tile) != signature(WHOLE if remote else LOCAL), 'reserved tile')
        if remote:
            require(kernel != 'K12' and reference == 'inc' and arm == 'sk3', 'reserved kernel or path')
            for field in ('inc', 'sk3'):
                uid = identity[field + '_uid']
                require(integer(identity[field + '_index']) != PINS[field][0] and bench.uid_ok(uid)
                        and uid != PINS[field][1], 'invalid or ID-only kernel')
            require(identity['inc_uid'] != identity['sk3_uid'] and identity['inc_index'] != identity['sk3_index'],
                    'two modes share a pin')
        elif cohort == 'split':
            require(type(identity['index']) is int and identity['index'] > 0 and identity['index'] != PIN
                    and bench.uid_ok(identity['uid']) and reference == 'clamp', 'split pin or reference')
        else:
            require(cohort == 'label' and kernel == '10613' and identity is None,
                    'unsupported or unbound measurement')
        self.rows[key] = dict(key=key, cohort=cohort, cell=cell, arm=arm, reference=reference,
                              problem=problem(arch, tile), arch=arch, kernel=kernel, tile=asdict(tile),
                              identity=identity, regime=regime, evidence=evidence,
                              admitted=cohort != 'label', base_edit=USO if reference == 'clamp' else '',
                              edit=SK_EDIT if remote else split_op(regime['g'], regime['GSUC']))
        self.outcomes[key] = dict(value=measured, noise=noise)

    def reject(self, cohort, key, reason, citation):
        self.excluded.append(dict(cohort=cohort, cell=key, reason=reason, evidence=citation))


def split_panel(panel, receipt):
    design, probes, cells = [table(SPLIT.format(name)) for name in ('set', 'probe', 'cells')]
    names = index(design, 'cell_id')
    verified = index(probes, 'cell_id')
    rows = index(cells, 'cell_id', 'arm')
    require(len(names) == 7 and names.keys() == verified.keys() == receipt.keys() and len(rows) == 28,
            'split support')
    for key, shape in names.items():
        probe = verified[key]
        packet = receipt[key]
        exact(probe, complete=1, why='', pin=packet['index'], map=0, wgm=8)
        require(packet['symbol'] == digest(probe['kernel'].encode()) and packet['validated'] == 5,
                'split gate or symbol')
        tile = Tile(*geometry(shape, 'M N K'), *geometry(probe, 'MT0 MT1 DU'), 2, 2)
        exact(shape, layout='TN', dtype='f16', cell_id=f'sp-f16-{tile.rows}x{tile.cols}x{tile.depth}')
        base = rows[key, 'uso1']
        for arm in ('uso1', 's2', 's4', 's8'):
            exact(rows[key, arm], M=tile.rows, N=tile.cols, K=tile.depth, retained=base['retained'], why=base['why'])
        if base['retained'] != '1':
            require(packet['admitted_slots'] == 0 and base['why'], 'missing exclusion')
            panel.reject('split', key, base['why'], base['citation'])
            continue
        require(packet['admitted_slots'] == 48, 'split timing not bound')
        occupancy = integer(probe['occupancy'])
        for arm, parts in [('uso1', 1), ('s2', 2), ('s4', 4), ('s8', 8)]:
            row = rows[key, arm]
            exact(row, G=parts, reps_used='0 1 2 3', prov=probe['prov'], why='')
            require(probe[arm + '_triple'] == '0/0/0' and integer(probe[arm + '_iarg']) == parts
                    and integer(probe[arm + '_grid']) == tile.tiles * parts
                    and probe[arm + '_post'] == ('' if parts == 1 else
                                                f'Cijk_SH_BiasS_HAS_ScaleAB_ScaleCD_ScaleAlphaVec_PostGSU{parts}_VW4'),
                    'incorrect runtime split or post')
            deltas = [number(row[f'd_rep{rep}'], -100) for rep in range(4)]
            times = [number(row[f't_rep{rep}']) for rep in range(4)]
            require(abs(median(deltas) - number(row['delta_pct'], -100)) <= .000101
                    and abs(sum(times) / 4 - number(row['t_arm_us'])) <= .000101, 'split reduction')
            if parts == 1:
                continue
            regime = dict(dtype='f16', layout='TN', occupancy=occupancy, g=parts, GSUC=False, GA=2, WGM=8,
                          starts=1, shift=0, mapping=0, USO=1, workspace_bytes=4 * parts * tile.rows * tile.cols,
                          stratum='under' if tile.tiles < min(64, 32 * occupancy) else 'full')
            panel.add('split', key, arm, 'clamp', tile, probe['pin'], packet,
                      [shape['citation'], probe['citation'], base['citation'], row['citation']], regime,
                      rate(float(row['delta_pct']), float(base['delta_pct'])),
                      max(float(base['floor_pct']), float(row['floor_pct'])))


def stream_regime(tile, identity, dtype, layout, workspace, stratum):
    grid, packed, factor, total = geometry(identity, 'sk3_final sk3_skTiles sk3_skSplit sk3_tiles')
    reduction = identity['sk3_reduction']
    require(tile.tiles == total and layout in ('NT', 'TN', 'NN'), 'stream problem')
    work = admitted_work(tile, grid, packed, factor, reduction)
    expected = 0 if not work['transfers'] else grid * tile.partial
    amount = integer(workspace.split()[0])
    require(amount == expected, 'unexpected workspace')
    return dict(dtype=dtype, layout=layout, grid=grid, packed=packed, factor=factor, GSU_inc=1, WA='static',
                reduction=reduction, SKFTR=0, granularity=1, workspace_bytes=amount, stratum=stratum), work


def stream_panel(panel, receipt):
    design, cells = [index(table(STREAM.format(name)), 'cell') for name in ('idset', 'cells')]
    require(len(design) == 30 and design.keys() == cells.keys() == receipt.keys(), 'SK support')
    for key, probe in design.items():
        row, item = cells[key], receipt[key]
        dtype = probe['dtype']
        tile = Tile(*geometry(probe, 'M N K MT0 MT1 DU'), *MAPPING[dtype][:2])
        exact(row, kernel=probe['kernel'], stratum=probe['stratum'], M=tile.rows, N=tile.cols, K=tile.depth,
              retained=1, why='', n_timings=24, n_expected=24, prov=probe['probe_prov'], run='time1',
              inc_uid=item['inc_uid'], sk3_uid=item['sk3_uid'])
        exact(probe, probe_complete=1, probe_why='', GSU_inc=1, tiles=tile.tiles, iters=tile.iters,
              grid=item['sk3_final'], probe_final=item['sk3_final'], probe_tiles=item['sk3_tiles'],
              probe_skSplit=item['sk3_skSplit'], probe_skTiles=item['sk3_skTiles'],
              probe_reduction=item['sk3_reduction'], **{field: item[field] for field in
                                                       ('inc_index', 'inc_uid', 'sk3_index', 'sk3_uid')})
        regime, work = stream_regime(tile, item, dtype, probe['transA'] + probe['transB'],
                                     probe['probe_workspace'], probe['stratum'])
        panel.geometry.append(dict(cell=key, source=probe['citation'], admitted=item['validated'],
                                   **{field: work[field] for field in ('cuts', 'transfers', 'fix_bytes')}))
        if not item['validated']:
            exact(probe, inc_valid='skipped(size)', sk3_valid='skipped(size)')
            panel.reject('stream', key, 'validation skipped(size)', probe['citation'])
            continue
        exact(probe, inc_valid='pass', sk3_valid='pass')
        require(item['validated'] is True and item['admitted_slots'] == 24, 'SK admission')
        regime['anchor_us'] = number(row['base_us'])
        panel.add('stream', key, 'sk3', 'inc', tile, probe['kernel'], item,
                  [probe['citation'], row['citation']], regime, number(row['meas_pct'], -100), number(row['noise_pct']))


def exclusion(phase, probe, row):
    if not row['arm']:
        return 'not measured'
    if row['inc_valid'] != 'pass' or row['edit_valid'] != 'pass':
        return 'validation ' + row['inc_valid'] + '/' + row['edit_valid']
    if probe['cell'] == '12':
        return 'reserved K12'
    if probe['gsu_eff'] != '1':
        return 'incumbent split'
    if integer(row['edit_final']) > 304:
        return 'grid > CU'
    if phase == 2:
        return 'slot UID/index unavailable'
    return None


def transfer(panel, receipt, phase):
    design = index(table(TRANSFER.format(phase, 'frozen')), 'cell')
    attempts = table(TRANSFER.format(phase, 'measured'))
    actions = index([row for row in attempts if row['arm'] in ('sk3', '')], 'cell')
    require(len(design) == (45 if phase == 2 else 14) and design.keys() == actions.keys(), 'transfer roster')
    require(tuple(receipt) == SUPPORTED, 'transfer receipt')
    for key, probe in design.items():
        row = actions[key]
        why = exclusion(phase, probe, row)
        if why:
            panel.reject(f'p{phase}', key, why, row['citation'])
            continue
        item = receipt[key]
        require(item['source'] == row['citation'] and item['validated'] is True and item['admitted_slots'] == 24,
                'missing P3 receipt')
        dtype = TYPES[tuple(probe['pt_' + field] for field in ('DataTypeA', 'DataTypeB', 'DestDataType'))]
        tile = Tile(*geometry(probe, 'M N K mt0 mt1 depthu'), *MAPPING[dtype][:2])
        exact(probe, B=1, cu=304, gsu_eff=1, tiles=tile.tiles, iters=tile.iters, pt_ComputeDataType=0, ws_bpe=4)
        exact(row, M=tile.rows, N=tile.cols, K=tile.depth, B=1, gsu_eff=1, arm='sk3', inc_valid='pass',
              edit_valid='pass', edit_uid=item['sk3_uid'], edit_summary_ok=1, edit_probe_ok=1, edit_sk_ran=1,
              edit_tiles=tile.tiles, edit_final=item['sk3_final'], sk_grid=item['sk3_final'],
              edit_selected=item['sk3_final'], edit_skTiles=item['sk3_skTiles'], edit_effective='StaticGrid',
              edit_changedBy='none', edit_dpOnly='no', edit_partials='yes', edit_n_summaries=1,
              edit_isDynamic='no', edit_launched_ok=1, slot_problems='', binding_problems='', blocks=6,
              n_inc=12, n_edit=12, identity_binding='compiled', solution=probe['solution'], file=probe['file'])
        require(len(item['inc_us']) == len(item['sk3_us']) == 12 and len(row['block_deltas'].split()) == 6,
                'incomplete P3 repeats')
        layout = ''.join({'True': 'T', 'False': 'N'}[probe['pt_Transpose' + side]] for side in ('A', 'B'))
        regime, _ = stream_regime(tile, item, dtype, layout, row['edit_required'], 'transfer')
        regime['anchor_us'] = number(row['inc_mean_us'])
        regime['logic_solution'] = integer(probe['solution'])
        identity = {field: value for field, value in item.items() if field not in ('inc_us', 'sk3_us')}
        panel.add('p3', key, 'sk3', 'inc', tile, 'K' + key, identity,
                  [probe['citation'], row['citation']], regime, 100 * number(row['meas_delta_mean'], -1),
                  100 * number(row['floor_used']))


def option_labels(panel):
    all_rows = index(table('graph/measurements.csv'), 'mid')
    rows = index([row for row in all_rows.values() if row['edit_id'].startswith('optb_')], 'source', 'edit_id')
    require(len(rows) == 16, 'legacy coverage')
    metadata = next(row for row in table('data/graph_mag_probe_gfx1201.csv') if row['pin'] == '10613')
    exact(metadata, occupancy=2, MT0=64, MT1=64, DU=64, su_OFF=32, shift_OFF=1, map_OFF=0, wgm=8)
    runtime = index(table(LEGACY.format('optb', 'rtgate')), 'shape', 'arm', 'check', 'rep')
    require(len(runtime) == 24 and all(row['result'] == 'pass' for row in runtime.values()), 'runtime gate')
    for run, parts in OPTIONS.items():
        calls = table(LEGACY.format(run, 'ab_summary'))
        gates = index(table(LEGACY.format(run, 'gate_summary')), 'shape', 'arm', 'clause')
        index(calls, 'shape', 'rep')
        for shape in sorted({entry['shape'] for entry in calls}):
            pair = [entry for entry in calls if entry['shape'] == shape and entry['strict'] == '1']
            require(len(pair) == 2, 'not two strict repeats')
            for entry in pair:
                exact(entry, whole=1, solution_index=729, tokens=128)
            first, last = [integer(entry['citation'].rsplit(':', 1)[1]) for entry in pair]
            cite = pair[0]['citation'] + ('-' if last == first + 1 else ',') + str(last)
            base = rows.pop((cite, 'optb_run_uso1'))
            for arm, factor in [('uso1', 1), *parts.items()]:
                row = base if arm == 'uso1' else rows.pop((cite, 'optb_' + arm))
                expected = USO if arm == 'uso1' else split_op(factor, arm == 'b4c')
                exact(row, shape=shape, valid='yes', exclude='', solution=10613, n=2, N=128, batch=1,
                      MT0=64, MT1=64, DU=64, PGR=2, WGM=8, SU=32, shift=1, mapping=0, edit=expected,
                      base_edit='', arch='gfx1201', dtype='f16', transA='T', transB='N', problem_key=base['problem_key'])
                require(('runtime_gsu' in row['tags'].split(';')) == (arm == 'b8rt') and
                        round(median(float(entry[arm + '_mean_pct']) for entry in pair), 3) == float(row['meas_pct']),
                        'wrong route or legacy reduction')
                for axis in ('row', 'col'):
                    if arm != 'b8rt':
                        exact(gates[shape, arm, axis], solution_index=729, algo=729, reps=3, complete=1,
                              uniform_all_reps=1, run_to_run_identical=1, kernel_mt='MT64x64x64')
                    else:
                        for repeat in ('1', '2', '3'):
                            exact(runtime[shape, arm, 'column' if axis == 'col' else axis, repeat], result='pass')
                if arm == 'uso1':
                    continue
                tile = Tile(*geometry(row, 'M N K MT0 MT1 DU'), 2, 2)
                for reference in ('clamp', 'on'):
                    regime = dict(dtype='f16', layout='TN', occupancy=2, g=factor, GSUC=arm == 'b4c', GA=2,
                                  WGM=8, starts=1 if reference == 'clamp' else 32,
                                  shift=0 if reference == 'clamp' else 1, mapping=0, USO=1,
                                  stratum='label-only', acquisition=run, trigger_mid=base['mid'], scoped_index=729,
                                  workspace_bytes=4 * factor * tile.rows * tile.cols)
                    value = number(row['meas_pct'], -100)
                    panel.add('label', row['mid'], arm, reference, tile, '10613', None,
                              [row['citation'], base['citation'], cite, metadata['citation']], regime,
                              rate(value, number(base['meas_pct'], -100)) if reference == 'clamp' else value,
                              max(number(row['noise_pct']), number(base['noise_pct'])))
                panel.reject('option_b', row['mid'], 'label only; no slot UID', row['citation'])
    require(not rows, 'unmatched label')


def build():
    archived = json.loads(pinned('graph/codex-mech/replay.json', REPLAY))
    require(archived['archive_commit'] == BASE, 'wrong archive')
    for family in ('split', 'stream'):
        section = archived[family]
        require(digest(pinned(section['manifest'])) == section['sha256'], 'manifest mismatch')
    panel = Panel()
    split_panel(panel, archived['split']['cells'])
    stream_panel(panel, archived['stream']['cells'])
    for phase in (2, 3):
        transfer(panel, archived['transfer']['cells'], phase)
    option_labels(panel)
    require(Counter(row['cohort'] for row in panel.rows.values()) == dict(split=15, stream=21, p3=7, label=24),
            'lost contrasts')
    require(Counter(row['cohort'] for row in panel.excluded) == dict(split=2, stream=9, p2=45, p3=7, option_b=12),
            'lost exclusions')
    require([sum(row[key] for row in panel.geometry) for key in ('cuts', 'transfers', 'fix_bytes')]
            == [2994, 3146, 667828224], 'schedule replay')
    return panel


if __name__ == '__main__':
    frame = build()
    print(Counter((row['cohort'], row['regime']['stratum']) for row in frame.rows.values()))
    print(Counter(row['reason'] for row in frame.excluded))
