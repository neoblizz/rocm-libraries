#!/usr/bin/env python3
"""Usage: python3 tools/codex_mech_cross_score.py [--check [--raw]]  # M3 ID, no fitting."""

import argparse
import json
from math import isclose

from codex_mech import Services, Tile, require
from codex_mech_bounds import stream_bounds
from codex_mech_cross_sk import DESIGN, PROBES, TARGET
from codex_mech_forecast import stream
from codex_mech_graph import BASE, EDITS, MODEL, SCHEMA, STREAM, publish, source
from codex_mech_peer_sk import OURS, PEER_SHA, THEIRS, comparison, frozen, panels, replay_controls
from codex_mech_replay import RAW, digest, exact, index, number, parse, pinned, problem, stages, static
from codex_mech_score import DRAWS, FREEZE, SEED, loss


TIMING = 'cadbe20211fb4d621217bb5bfb1e544e33235c95'
RANKINGS = 'f2a9605eb733ba21725dbe5eac5da5ae1e3b0a73'
BRIDGE = 'b279c6bc647f3379ada8b36c25e9b6f034b35cc8'
COMPARE = 'b33ce02cbdaae1f90c7623a56bbae4b56cdb34f9'
CELLS = 'data/graph_mag2_sk_cells_gfx942.csv'
MANIFEST = 'data/graph_mag2_sk_raw_manifest.txt'
ROSTER = 'graph/eval/graph-mag2-split.csv'
RANKS = 'graph/eval/graph-mag2-sk-e-predictions.csv'
PINS = {CELLS: '95bce63d123f983d385577af07f0f57a636dfe2c7a4d28bd39530844e0e42978',
        MANIFEST: 'ff4e8f60624b99a7c81ef7c033d6ac9569a3a37c44a56dfab3b595be6dc5aec3',
        ROSTER: '12fc3ff3159a65500f0572dd3e1a9e68332bfd1546bb399a47a5361739f45110',
        RANKS: '44fe51c55cc166f97a994875bf83d0e5766c2d5669f8a8914ec0d92ce5035291'}


def read(path):
    raw = source(path, TIMING if path in (CELLS, MANIFEST) else RANKINGS)
    require(digest(raw) == PINS[path], 'peer evidence hash')
    return raw


def intersection():
    frame = index(parse(read(ROSTER)), 'mid')
    prices = index(parse(read(RANKS)), 'mid')
    require(len(frame) == 305 and len(prices) == 52 and prices.keys() == {
        key for key, row in frame.items() if row['family'] == 'streamk+ws'}, 'E roster mismatch')
    for key, item in prices.items():
        exact(item, **{field: frame[key][field] for field in ('case', 'family', 'arch', 'problem', 'solution',
                                                              'macro_key')})
    aliases = [key for key, row in frame.items() if row['macro_key'] == 'gfx942|fp8|16|64|16']
    require(len(aliases) == 4 and all(frame[key]['solution'] in ('1', 'ws-cell12') for key in aliases),
            'reserved aliases changed')
    clean = {key: row for key, row in frame.items() if key not in aliases}
    links = json.loads(pinned('graph/codex-mech/bridge.json', BRIDGE))['p3_mid']
    ids = {link['mid'] for link in links.values()}
    require(len(ids) == 7 and not ids.intersection(prices), 'new P3 intersection needs explicit binding')

    def counts(rows):
        return dict(rows=len(rows), problems=len({row['problem'] for row in rows.values()}),
                    sk_ws=len(rows.keys() & prices.keys()), matched_p3=sorted(ids.intersection(rows, prices)))

    return dict(peer_commit=RANKINGS, E=counts(frame), E_minus_K12=counts(clean), K12=aliases,
                p3_mids=sorted(ids), verdict='No exact E intersection. Never compare just by shape.')


def audit(plan, ledger):
    """Verify both validation outputs and every timed slot, including the non-scoring roster."""
    import graph_mag_sk as original

    root = RAW / 'graph-mag-2/sk'
    metadata = json.loads(source(THEIRS, DESIGN))
    require(digest(pinned('tools/graph_mag_sk.py')) == metadata['inputs']['graph_mag_sk']['sha256'],
            'different archival reader')
    pinned('bench/remote/fe2_run.py')
    names = ['cells_sk2.txt', 'probe1.out', 'time1.out']
    names += [str(path.relative_to(root)) for run in ('probe1', 'time1') for path in (root / run).rglob('*')
              if path.is_file()]
    hashes = {name: digest((root / name).read_bytes()) for name in sorted(names)}
    manifest = ''.join(f'{value}  {key}\n' for key, value in hashes.items()).encode()
    require(manifest == read(MANIFEST) and len(hashes) == 27 and hashes['cells_sk2.txt'] == metadata[
        'cells_file_sha256'] and hashes['probe1/meta.csv'] == metadata['probe_meta_sha256'], 'manifest mismatch')
    probes, _ = original.read_run(str(root), 'probe1', plan)
    timings, slots = original.read_run(str(root), 'time1', plan)
    for pos, (row, probe, timed, result) in enumerate(zip(plan, probes, timings, ledger, strict=True)):
        key = row['cell']
        require(not original.probe_problems(row, probe) and not original.timed_problems(probe, timed)
                and static(probe) == static(timed), 'raw admission: ' + key)
        requested = problem(probe['args'], probe, row)
        valid = probe['inc_valid'] == probe['sk3_valid'] == 'pass'
        stages((root / f'probe1/logs/cell{key}.log').read_text(), probe, requested, ['inc', 'sk3'], valid)
        preamble, marker, tail = (root / f'time1/logs/cell{key}.log').read_text().partition('## time ')
        stages(preamble, timed, requested, ['inc', 'sk3'], False)
        series = original.slots(row, timed, slots[pos * 24:(pos + 1) * 24], (marker + tail).splitlines())
        values = original.contrast(series)
        require(100 * values['ref_null'] <= original.AA_MAX, 'high A/A')
        exact(result, cell=key, base_us=round(values['base_us'], 4), meas_pct=round(100 * values['mean_d'], 4),
              min_pct=round(100 * values['min_d'], 4), aa_null_pct=round(100 * values['ref_null'], 4),
              sk_null_pct=round(100 * values['edit_null'], 4),
              noise_pct=round(max(original.MIN_FLOOR, 100 * values['ref_null']), 4))


def admit(record, probe, row):
    identity = record['identity']
    tile = Tile(**record['tile'])
    exact(probe, cell=record['cell'], kernel=record['kernel'], probe_complete=1, probe_why='', GSU_inc=1,
          M=tile.rows, N=tile.cols, K=tile.depth, MT0=tile.height, MT1=tile.width, DU=tile.step,
          probe_reduction=identity['sk3_reduction'], probe_final=identity['sk3_final'],
          probe_skTiles=identity['sk3_skTiles'], probe_skSplit=identity['sk3_skSplit'],
          probe_tiles=identity['sk3_tiles'], **{field: identity[field] for field in
                                               ('inc_index', 'inc_uid', 'sk3_index', 'sk3_uid')})
    exact(row, retained=1, why='', run='time1', n_timings=24, n_expected=24, prov=probe['probe_prov'],
          **{key: probe[key] for key in ('cell', 'kernel', 'M', 'N', 'K', 'stratum', 'declared', 'inc_uid',
                                          'sk3_uid')})
    status = 'skipped(size)' if record.get('reason') == 'validation not passed' else 'pass'
    exact(probe, inc_valid=status, sk3_valid=status)
    for field in ('base_us', 'min_pct', 'meas_pct'):
        number(row[field], 0 if field == 'base_us' else -100)
    nulls = [number(row[key], -1) for key in ('aa_null_pct', 'sk_null_pct')]
    require(min(nulls) >= 0 and nulls[0] <= 5 and max(1., nulls[0]) == number(row['noise_pct']), 'invalid noise')
    return nulls


def price(record, peer, constants, params, anchor, delta):
    require('reason' not in record and record['measured_pct'] is None and record['edit'] == STREAM
            and record['base_edit'] == '' and record['arm'] == 'sk3', 'not a frozen admitted edit')
    tile = Tile(**record['tile'])
    regime = dict(record['regime'], anchor_us=anchor)
    detail = stream(tile, regime, params)
    pred = 100 * (record['slope'] - 1 + record['intercept_us'] / anchor)
    require(isclose(pred, detail['pred_pct'], abs_tol=1e-10) and record['pred_pct'] == detail['pred_structure_pct']
            and all(detail['details'][key] == value for key, value in record['work'].items()), 'unfrozen price')
    replay_controls(tile, peer, constants)
    row = comparison(record, peer, constants, anchor, delta, pred)
    structure = dict(ours=record['pred_pct'], A=peer['editsA_structure_pct'], B=peer['editsB_structure_pct'], zero=0.)
    return dict(**row, regime=regime, details=detail['details'], terms_pp=detail['terms_pp'],
                pred_anchored_pct=pred, pred_structure_pct=record['pred_pct'], meas_pct=delta,
                structure=structure, structure_losses={name: loss(value, delta) for name, value in structure.items()})


def run(raw):
    pinned('tools/codex_mech_peer_sk.py', COMPARE)
    pinned('tools/codex_mech_forecast.py', FREEZE)
    pinned('tools/codex_mech.py', MODEL)
    own, peer, constants = frozen()
    params = Services(**own['constants'])
    cases = index(own['predictions'] + own['excluded'], 'cell')
    plan, ledger = parse(source(PROBES, DESIGN)), parse(read(CELLS))
    require(index(plan, 'cell').keys() == index(ledger, 'cell').keys() == cases.keys(), 'changed support')
    if raw:
        audit(plan, ledger)
    historical = parse(pinned('data/graph_mag_sk_idset_gfx942.csv'))
    seen = {(row['M'], row['N'], row['K']) for row in historical}
    rows, excluded = [], {}
    for line, (probe, measured) in enumerate(zip(plan, ledger, strict=True), 2):
        key = probe['cell']
        record = cases[key]
        nulls = admit(record, probe, measured)
        if 'reason' in record:
            excluded[key] = record['reason']
            continue
        require((probe['M'], probe['N'], probe['K']) not in seen, 'problem in peer training')
        result = price(record, peer[int(key)], constants, params, number(measured['base_us']),
                       number(measured['meas_pct'], -100))
        margin = max(1., *nulls)
        rows.append(dict(**result, mid='m3/' + key, cell=key, tile=record['tile'], identity=record['identity'],
                         slots=24, validation='pass/pass', arm_nulls_pct=nulls, both_clean=margin <= 5,
                         check_margin_pp=margin, consistency=stream_bounds(dict(result, tile=record['tile']),
                                                                          margin, params),
                         evidence=[record['evidence'], f'{CELLS}:{line}', f'{MANIFEST}:probe1/logs/cell{key}.log',
                                   f'{MANIFEST}:time1/logs/cell{key}.log']))
    require([row['cell'] for row in rows] == ['203', '204', '205', '207', '208', '209'], 'incomplete test')
    diagnostic = [dict(row, losses=row['structure_losses']) for row in rows]
    route = dict(edit_id='sk3', edit=STREAM, base_edit='', node_ids=own['nodes'], edge_ids=own['edges'],
                 n=len(rows), predictions=rows)
    return dict(schema=SCHEMA, id='codex-mech-cross-score', session='codex-mech', base=BASE, model_commit=MODEL,
                forecast_commit=OURS, forecast_sha256=digest(TARGET.read_bytes()), status='peer ID comparison only',
                peer_freeze=DESIGN, peer_sha256=PEER_SHA, timing_commit=TIMING, input_sha256=PINS,
                raw_check='27 manifest hashes; 10 x 24 slots; nine pass/pass, six priced; --check --raw to replay',
                fold='New problems for both, not new kernels for A/B. Their design fit included validation skips.',
                units='Latency change in %, positive slower. Both noise nulls in %. Consistency check is post hoc.',
                seed=SEED, draws=DRAWS, score='paired difference of per-problem median absolute log errors',
                overlay='graph/edits/codex-mech-frozen.json:overlay', constants=own['constants'],
                excluded=excluded, edits=[route], panels=panels(rows), structure_panels=panels(diagnostic),
                both_clean_keys=[row['key'] for row in rows if row['both_clean']],
                both_clean_panels='identical' if all(row['both_clean'] for row in rows) else
                panels([row for row in rows if row['both_clean']]), peer_E=intersection(), decision='no enablement')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--raw', action='store_true', help='require private raw archives also for --check')
    args = parser.parse_args()
    report = run(not args.check or args.raw)
    publish(EDITS / 'codex-mech-cross-score.json', report, args.check)
    for name, frame in report['panels'].items():
        print(name, frame['scores'], {key: item['ours']['verdict'] for key, item in frame['against'].items()})
