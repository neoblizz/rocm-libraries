#!/usr/bin/env python3
"""Usage: codex_review_transfer4.py MECH_REV — check immutable transfer support, controls and graph prices."""

import argparse
from collections import Counter
import json
from statistics import mean

from codex_review_graphrows import exact
from codex_review_id4 import DIRECTORY, IDS, RESULT, near, review, timeline
from codex_review_library import unique
from codex_review_mag import digest, dimensions
from codex_review_model4 import PRIOR, anchor, edited, evaluate, exposed, percent, split, split_time, stream
from codex_review_phase3 import keyed
from codex_review_pub4 import BASE, published
from codex_review_queue import ceildiv, require
from codex_review_support4 import archive


REPLAY = '4113a15d05a'
PRICES = 'a1f964b879e'
FROZEN = 'graph/edits/codex-mech-frozen.json'
LOCK = '313f66d8aa0c3dc4c7bc2edd6ef34d8c1c05ab2514fe9cfca24ec7fd82dca1ee'
RECEIPT = DIRECTORY + 'replay.json'
MACRO = ('MT0', 'MT1', 'DU')
SHAPE = ('M', 'N', 'K')
LABELS = {'0': ('f32', 4), '4': ('f16', 2), '7': ('bf16', 2), '11': ('fp8', 1), '13': ('fp8/bf8', 1)}
FIELDS = ('pred_pct', 'prior_pct', 'off_pct', 'pred_structure_pct')


def cite(base, relative, *keys):
    return keyed([row | {'ref': f'{relative}:{number}'} for number, row in base.csv(relative).items()], *keys)


def ratio(arm, base):
    return percent(1 + float(base) / 100, 1 + float(arm) / 100)


def rdna(shape, occupancy, parts, mode, starts, shift, params):
    ref = split(shape, occupancy, 1, starts=starts, shift=shift)
    edit = split(shape, occupancy, parts, coalesced=mode)
    private = params['rdna_private']
    base = split_time(ref, private)
    delta = percent(base, split_time(edit, private))
    replay = (edit['replay'] - ref['replay']) * 2 * shape[0] * shape[2]
    components = dict(REDUCTION_TRAFFIC=edit['post'], STRIDE_REPLAY=replay,
                      CHANNEL_CAMPING=edit['service'] - ref['service'] - replay,
                      IDLE_SERVICE=private * (edit['idle'] - ref['idle']))
    return dict(details=dict(base=ref, edit=edit), pred_pct=delta, pred_structure_pct=delta,
                prior_pct=percent(split_time(ref, .5), split_time(edit, .5)),
                off_pct=percent(ref['serial'], edit['serial']),
                terms_pp={key: 100 * amount / base for key, amount in components.items()})


def cdna(shape, sizes, peak, work, base, params):
    frac = params['cdna_private']
    device = anchor(shape, sizes, peak, work, params)
    ref = exposed(work, frac, 'dp')
    no_fix = (1 - frac) * work['avg_dp'] + frac * work['raw']
    fixed = exposed(work, frac, 'sk')
    rate = (base - params['dispatch_us']) / ref
    fill = rate * (no_fix - ref)
    partial = rate * (fixed - no_fix)
    serial = params['dispatch_us'] * work['parallel'] + params['peer_us'] * work['rounds']
    components = dict(EXPOSED_SPAN=fill + partial, SERIAL_HANDOFF=serial, SK_SETUP_COST=params['setup_us'])
    return dict(details=work | dict(raw_ratio=no_fix / ref, path_ratio=fixed / ref, structural_anchor_us=device,
                                   panel_us=rate, fill_us=fill, transfer_us=partial, handoff_us=serial,
                                   setup_us=params['setup_us']),
                pred_pct=percent(base, edited(work, base, params)),
                pred_structure_pct=percent(device, edited(work, device, params)),
                prior_pct=percent(base, edited(work, base, PRIOR)),
                off_pct=percent(base, edited(work, base, dict(params, cdna_private=1))),
                terms_pp={key: 100 * amount / base for key, amount in components.items()})


def binding(row, shape, widths, kernel, reference, admitted, regime, inputs):
    fields = 'rows cols depth height width step left right'.split()
    remote = reference == 'inc'
    arch = 'gfx942' if remote else 'gfx1201'
    problem = '|'.join(map(str, [arch, *shape[:3], 1]))
    edit = 'add_node(StreamK)' if remote else ('add_node(USO,mode=1);add_node(SummationSplit,'
            f"g={regime['g']},GSUC={int(regime['GSUC'])},GA=2)")
    near(row, dict(arch=arch, problem=problem, kernel=kernel, reference=reference, admitted=admitted,
                   regime=regime, tile=dict(zip(fields, (*shape, *widths[:2]), strict=True)),
                   measured_pct=None, route='stream' if remote else 'split', edit=edit,
                   base_edit='add_node(USO,mode=1)' if reference == 'clamp' else ''))
    require(row['evidence'][:len(inputs)] == inputs, ('wrong sources', row['key']))
    require(problem not in ('gfx1201|1536|128|14592|1', 'gfx942|16|19456|4352|1', 'gfx942|16|9728|4352|1')
            and shape[3:] != ((16, 64, 16) if remote else (96, 128, 64)) and kernel not in ('K12', '10424'),
            'identification exposure')


def splits(base, rows, receipt, params):
    design, probes = [cite(base, f'data/graph_mag_split_{key}_gfx1201.csv', 'cell_id') for key in ('set', 'probe')]
    cells = cite(base, 'data/graph_mag_split_cells_gfx1201.csv', 'cell_id', 'arm')
    for (key,), plan in design.items():
        clamp = cells[key, 'uso1']
        packet = probes[key,]
        shape = dimensions(plan, SHAPE) + dimensions(packet, MACRO)
        occupancy = int(packet['occupancy'])
        groups = ceildiv(shape[0], shape[3]) * ceildiv(shape[1], shape[4])
        state = 'under' if groups < min(64, 32 * occupancy) else 'full'
        pin = receipt[key]
        if clamp['retained'] == '0':
            require(pin['admitted_slots'] == 0 and clamp['why'], key)
            continue
        require(pin['admitted_slots'] == 48 and pin['validated'] == 5 and pin['uid'] != '0uR2wNKBRGvK', key)
        for parts in (2, 4, 8):
            arm = 's' + str(parts)
            trial = cells[key, arm]
            row = rows['split', key, arm, 'clamp']
            exact(packet, pin=pin['index'], **{arm + '_iarg': parts, arm + '_grid': groups * parts})
            for record in (clamp, trial):
                exact(record, retained=1, reps_used='0 1 2 3', why='')
            require(row['identity'] == pin, key)
            regime = dict(occupancy=occupancy, g=parts, GSUC=False, WGM=8, GA=2, starts=1, shift=0, mapping=0,
                          layout='TN', dtype='f16', USO=1, stratum=state, workspace_bytes=4 * parts * shape[0] * shape[1])
            binding(row, shape, (2, 2), packet['pin'], 'clamp', True, regime,
                    [item['ref'] for item in (plan, packet, clamp, trial)])
            near(row, rdna(shape, occupancy, parts, False, 1, 0, params))
            yield row, ratio(trial['delta_pct'], clamp['delta_pct']), max(float(item['floor_pct'])
                                                                       for item in (trial, clamp))


def labels(base, rows, params):
    all_rows = cite(base, 'graph/measurements.csv', 'mid')
    controls = {row['source']: row for row in all_rows.values() if row['edit_id'] == 'optb_run_uso1'}
    require(len(controls) == 4, 'legacy sources')
    for (mid,), trial in all_rows.items():
        if trial['case'] != 'option_b':
            continue
        clamp = controls[trial['source']]
        arm = trial['edit_id'].split('_')[-1]
        parts = {'b4': 4, 'b4c': 4, 'b8': 8, 'b8rt': 8, 'b16': 16}[arm]
        shape = dimensions(trial, SHAPE + MACRO)
        exact(trial, solution=10613, n=2, valid='yes', exclude='', problem_key=clamp['problem_key'])
        for name, starts, shift in [('clamp', 1, 0), ('on', 32, 1)]:
            row = rows['label', mid, arm, name]
            require(row['identity'] is None, 'legacy UID fabricated')
            regime = dict(g=parts, GSUC=arm == 'b4c', starts=starts, shift=shift, trigger_mid=clamp['mid'],
                          scoped_index=729, stratum='label-only', occupancy=2, WGM=8, GA=2, mapping=0, USO=1)
            binding(row, shape, (2, 2), '10613', name, False, regime,
                    [trial['ref'], clamp['ref'], trial['source']])
            near(row, rdna(shape, 2, parts, arm == 'b4c', starts, shift, params))
            measured = ratio(trial['meas_pct'], clamp['meas_pct']) if name == 'clamp' else float(trial['meas_pct'])
            yield row, measured, max(float(item['noise_pct']) for item in (trial, clamp))


def remote(base, rows, receipt, params, cohort):
    transfer = cohort == 'p3'
    source = cite(base, 'data/feature_enable_p3_frozen_gfx942.csv', 'cell')
    design = source if transfer else cite(base, 'data/graph_mag_sk_idset_gfx942.csv', 'cell')
    trials = (cite(base, 'data/feature_enable_p3_measured_gfx942.csv', 'cell', 'arm') if transfer
              else cite(base, 'data/graph_mag_sk_cells_gfx942.csv', 'cell'))
    peaks = json.loads(base.text('graph/graph-v2.json'))['arch']['gfx942']['peak_tflops']
    for (cell,), probe in design.items():
        if transfer:
            trial = trials.get((cell, 'sk3'))
            if (trial is None or trial['inc_valid'] != 'pass' or trial['edit_valid'] != 'pass' or cell == '12'
                    or probe['gsu_eff'] != '1' or int(trial['edit_final']) > 304):
                continue
        else:
            if probe['inc_valid'] != 'pass' or probe['sk3_valid'] != 'pass':
                require(not receipt[cell]['validated'] and not receipt[cell]['admitted_slots'], cell)
                continue
            trial = trials[cell,]
        key = cell if transfer else probe['src_cell']
        logic = source[key,]
        shape = dimensions(probe, SHAPE) + dimensions(logic, ('mt0', 'mt1', 'depthu'))
        sizes = tuple(LABELS[logic['pt_' + name]][1] for name in ('DataTypeA', 'DataTypeB', 'DestDataType'))
        dtype = LABELS[logic['pt_DataTypeA']][0]
        peak = peaks[dtype.split('/')[0]]
        layout = ''.join('T' if logic['pt_Transpose' + axis] == 'True' else 'N' for axis in 'AB')
        item = receipt[cell]
        grid, packed, factor = dimensions(item, ('sk3_final', 'sk3_skTiles', 'sk3_skSplit'))
        reduction = item['sk3_reduction']
        require(factor == (packed if reduction == 'parallel(DP)' else 1), 'bad factor')
        work = stream(shape, sizes, grid, packed, reduction)
        require(item['validated'] is True and item['admitted_slots'] == 24, 'invalid ID')
        require(not {item['inc_uid'], item['sk3_uid']}.intersection(IDS) and
                not {item['inc_index'], item['sk3_index']}.intersection(('32', '33')), 'reserved UID or slot')
        if transfer:
            exact(trial, edit_final=grid, edit_selected=grid, edit_skTiles=packed, edit_uid=item['sk3_uid'],
                  edit_effective='StaticGrid', edit_dpOnly='no', edit_launched_ok=1, n_inc=12, n_edit=12)
            inc, edit = item['inc_us'], item['sk3_us']
            require(len(inc) == len(edit) == 12 and min(inc + edit) > 0, 'P3 partial')
            exact(trial, inc_mean_us=round(mean(inc), 3), edit_mean_us=round(mean(edit), 3),
                  meas_delta_mean=round(mean(edit) / mean(inc) - 1, 4))
            baseline, result, noise = float(trial['inc_mean_us']), 100 * float(trial['meas_delta_mean']), 100 * float(trial['floor_used'])
        else:
            exact(probe, grid=grid, probe_skTiles=packed, probe_skSplit=factor, probe_reduction=reduction,
                  inc_index=item['inc_index'], inc_uid=item['inc_uid'], sk3_index=item['sk3_index'],
                  sk3_uid=item['sk3_uid'], GSU_inc=1, kernel='K' + key, **dict(zip(MACRO, shape[3:], strict=True)))
            exact(trial, n_timings=24, n_expected=24, retained=1, why='', inc_uid=item['inc_uid'], sk3_uid=item['sk3_uid'])
            baseline, result, noise = map(float, (trial['base_us'], trial['meas_pct'], trial['noise_pct']))
        row = rows[cohort, cell, 'sk3', 'inc']
        require(row['identity'] == {name: value for name, value in item.items() if not name.endswith('_us')}, cell)
        workspace = 4 * grid * shape[3] * shape[4] if work['transfers'] else 0
        require(workspace == int((trial['edit_required'] if transfer else probe['probe_workspace']).split()[0]), cell)
        regime = dict(grid=grid, packed=packed, factor=factor, reduction=reduction, layout=layout, GSU_inc=1,
                      SKFTR=0, WA='static', granularity=1, workspace_bytes=workspace, anchor_us=baseline,
                      stratum='transfer' if transfer else probe['stratum'])
        binding(row, shape, sizes, 'K' + key, 'inc', True, regime, [probe['ref'], trial['ref']])
        near(row, cdna(shape, sizes, peak, work, baseline, params))
        yield row, result, noise


def rebuild(target):
    base = archive()
    timeline(target, ((REPLAY, (RECEIPT,)), (PRICES, (FROZEN,))), start=RESULT)
    require(digest(target, FROZEN) == LOCK, 'forecast bytes changed')
    frozen = json.loads(target.text(FROZEN), object_pairs_hook=unique)
    replay = json.loads(target.text(RECEIPT), object_pairs_hook=unique)
    params = evaluate(target, review(target))
    near(frozen, dict(constants=params, prior=PRIOR, base=BASE, status='retrodiction'))
    require(replay['archive_commit'] == BASE, 'wrong source')
    for family in ('split', 'stream'):
        require(digest(base, replay[family]['manifest']) == replay[family]['sha256'], 'manifest drift')
    rows = keyed(frozen['predictions'], 'cohort', 'cell', 'arm', 'reference')
    routes = frozen['routes']
    edges = keyed(json.loads(base.text('graph/graph-v2.json'))['edges'] + frozen['overlay']['edges'], 'id')
    for key, row in rows.items():
        require(row['key'] == '/'.join(key) and routes[row['route']]['edge_ids'] == row['paths'] and
                all((name,) in edges for name in row['paths']) and all('perf:' + term + '->TIME' in row['paths']
                for term in row['terms_pp']), 'route not bound')
        near(sum(row['terms_pp'].values()), row['pred_pct'], 'edge sum')
    result = {}
    for generator in (splits(base, rows, replay['split']['cells'], params), labels(base, rows, params),
                      remote(base, rows, replay['stream']['cells'], params, 'stream'),
                      remote(base, rows, replay['transfer']['cells'], params, 'p3')):
        for row, delta, noise in generator:
            require(row['key'] not in result and delta > -100 and noise >= 0, 'invalid contrast')
            result[row['key']] = row | dict(delta=delta, noise=noise)
    counts = Counter(row['cohort'] for row in result.values())
    require(len(rows) == len(result) and counts == dict(split=15, stream=21, p3=7, label=24), 'coverage')
    print('reconstructed all prices incl. controls and references', dict(counts))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    rebuild(published('codex-mech', parser.parse_args().revision))
