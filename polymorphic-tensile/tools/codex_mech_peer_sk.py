#!/usr/bin/env python3
"""Usage: python3 tools/codex_mech_peer_sk.py [--check]  # M3 structural comparison after both freezes."""

import argparse
import json
import math

from codex_mech import Tile, require
from codex_mech_cross_sk import DESIGN, PROBES, TARGET, project
from codex_mech_graph import OUT, ROOT, publish, source
from codex_mech_replay import STREAM, digest, exact, index, pinned, table
from codex_mech_score import loss, summarize
from codex_mech_sensitivity import scored


OURS = '2398682d9113dc693b9750fdbf8fc31d17bbba0c'
THEIRS = 'graph/edits/graph-mag2-sk-frozen.json'
PEER_SHA = '54e8d0c82d3a422451dff3f01803c7e1400329c3d2ca4d52429868504209a640'
SHEET = 'graph/eval/graph-mag2-sk-id-predictions.csv'
SHEET_SHA = '6990d946b324be3b4486bbc9bcedd4b7fefa2b3a5d9a8edf36ba08c295ed8aa2'


def frozen():
    pinned('tools/codex_mech_cross_sk.py', OURS)
    peer = source(THEIRS, DESIGN)
    require(digest(peer) == PEER_SHA and digest(source(SHEET, DESIGN)) == SHEET_SHA, 'incorrect peer freeze')
    peer = json.loads(peer)
    original = json.loads(pinned(TARGET.relative_to(ROOT).as_posix(), OURS))
    require(project(source(PROBES, DESIGN)) == original, 'projection changed')
    cells = index(peer['cells'], 'cell')
    require(len(cells) == 10, 'peer shipment')
    return original, cells, peer['design_constants']


def check_cell(record, peer):
    tile = Tile(**record['tile'])
    identity = record['identity']
    aliases = [row for row in table(STREAM.format('idset')) if row['kernel'] == record['kernel']]
    require(aliases and record['kernel'] != 'K12', 'unknown or reserved kernel')
    for alias in aliases:
        exact(alias, MT0=tile.height, MT1=tile.width, DU=tile.step,
              **{key: identity[key] for key in ('inc_index', 'inc_uid', 'sk3_index', 'sk3_uid')})
    reference = peer.get('problem', [int(peer[axis]) for axis in ('M', 'N', 'K') if axis in peer])
    require(peer['priced'] is True and peer['cell'] == int(record['cell']) and peer['kernel'] == record['kernel']
            and reference == [tile.rows, tile.cols, tile.depth], 'problem, kernel or cell mismatch')
    exact(peer['probe'], inc_uid=identity['inc_uid'], sk3_uid=identity['sk3_uid'],
          probe_final=identity['sk3_final'], probe_tiles=identity['sk3_tiles'], probe_skTiles=identity['sk3_skTiles'],
          probe_skSplit=identity['sk3_skSplit'], probe_reduction=identity['sk3_reduction'])
    if record.get('reason') != 'validation not passed':
        exact(peer['probe'], inc_valid='pass', sk3_valid='pass')
    else:
        exact(peer['probe'], inc_valid='skipped(size)', sk3_valid='skipped(size)')
    work = peer['structure']
    require(work['tiles'] == tile.tiles and work['iters'] == tile.iters and
            work['grid_used'] == int(identity['sk3_final']) and not work['degraded'], 'wrong schedule')
    return tile


def compare_counts(record, peer):
    tile = check_cell(record, peer)
    count = peer['structure']
    result = dict(cell=record['cell'], peer_inside=count['n_inside'], peer_bytes=count['fix_bytes'],
                  peer_segments=count['segs'], peer_depth=peer['depth'])
    if 'reason' in record:
        result['abstain'] = record['reason']
        if record['reason'].startswith('ambiguous'):
            grid = count['grid_used']
            step, extra = divmod(tile.tiles * tile.iters, grid)
            inside = sum((step * worker + min(extra, worker)) % tile.iters != 0 for worker in range(1, grid))
            result.update(if_global=inside, if_per_tile=grid - tile.tiles)
    else:
        actual = record['work']
        result.update(exact_cuts=actual['cuts'], transfer_pairs=actual['transfers'], bytes=actual['fix_bytes'],
                      max_segments=actual['peak_segments'], serial_peers=actual['rounds'],
                      extra_dispatch=actual['parallel'], structure_pct=record['pred_pct'],
                      peer_A_pct=peer['editsA_structure_pct'], peer_B_pct=peer['editsB_structure_pct'])
    return result


def peer_price(tile, struct, constants, anchor):
    """Independent projection of graph_mag2_sk.py:delta2 at its published constants. No fitting."""
    require(anchor > 0 and math.isfinite(anchor) and struct['degraded'] is False, 'bad anchor or schedule')
    def active(groups):
        return max(constants['sat_rho'], min(groups, 304) / 304)
    grid = struct['grid_used']
    waves, extra = divmod(tile.tiles, 304)
    baseline = tile.iters * (waves + (active(extra) if extra else 0))
    work = max(.05 * anchor, anchor - constants['t_fixed_us'])
    if struct['whole'] and struct['sk_path'] == struct['dp_path']:
        edited = work
    else:
        require(not struct['whole'], 'unexpected whole path')
        span = struct['sk_path'] * active(grid) + constants['fix_gamma'] * struct['fix']
        floor = struct['traffic_sk'] / struct['bw_tier_Bpus']
        if constants['eta_dram'] > 0:
            size = tile.depth * (tile.rows * tile.left + tile.cols * tile.right)
            floor = max(floor, size / (5.3e6 * constants['eta_dram']))
        depth = math.ceil(math.log2(grid / tile.tiles)) if grid > tile.tiles else 0
        edited = max(work * span / baseline, floor) + depth * constants['split_us']
    edited += constants['sk_tile_us'] * struct['segs']
    return max(-99., 100 * (edited - work + constants['sk_fixed_us']) / anchor)


def replay_controls(tile, peer, constants):
    for variant, params in constants.items():
        controls = peer['anchored_pct_at'][variant]
        require(len(controls) == 6 and controls['1x_t_est_plus_t_fixed'] == peer[f'edits{variant}_structure_pct'],
                'incomplete control grid')
        for key, expected in controls.items():
            multiplier = float(key.split('x')[0])
            anchors = [multiplier * (peer['t_est_us'] + rounding + params['t_fixed_us'])
                       for rounding in (-.000051, 0, .000051)]
            prices = [peer_price(tile, peer['structure'], params, anchor) for anchor in anchors]
            require(min(prices) - .000001 <= expected <= max(prices) + .000001, 'peer anchor rule drift')


def comparison(record, peer, constants, anchor, observed, prices):
    tile = check_cell(record, peer)
    require('reason' not in record and peer['stratum'] in ('S', 'P', 'W', 'C')
            and peer['stratum'] == record['regime']['stratum'], 'unadmitted or unmatched stratum')
    result = dict(ours=prices, **{name: peer_price(tile, peer['structure'], params, anchor)
                                for name, params in constants.items()}, zero=0.)
    return dict(key='sk/' + record['cell'], stratum=peer['stratum'], kernel=record['kernel'],
                problem='|'.join(map(str, ['gfx942', tile.rows, tile.cols, tile.depth, 1])),
                anchor_us=anchor, measured_pct=observed, predictions=result,
                losses={method: loss(value, observed) for method, value in result.items()})


def panels(rows):
    subsets = dict(SP=[row for row in rows if row['stratum'] in ('S', 'P')],
                   S=[row for row in rows if row['stratum'] == 'S'],
                   P=[row for row in rows if row['stratum'] == 'P'],
                   WC=[row for row in rows if row['stratum'] in ('W', 'C')])
    return {name: summarize(group, ['ours', 'A', 'B', 'zero'], ['A', 'B', 'zero'])
            for name, group in subsets.items() if group}


def contrasts():
    own, peer, constants = frozen()
    cases = {int(row['cell']): row for row in own['predictions'] + own['excluded']}
    require(cases.keys() == peer.keys(), 'different cells')
    schedules = []
    for cell, row in peer.items():
        schedules.append(compare_counts(cases[cell], row))
        if 'reason' not in cases[cell]:
            replay_controls(Tile(**cases[cell]['tile']), row, constants)
    historical = index(json.loads(pinned('graph/edits/graph-mag-sk-frozen.json'))['cells'], 'cell')
    rows = []
    for entry in scored().values():
        if entry['cohort'] != 'stream':
            continue
        row = comparison(entry, historical[int(entry['cell'])], constants, entry['regime']['anchor_us'],
                         entry['measured_pct'], entry['pred_pct'])
        rows.append(dict(**row, evidence=entry['evidence']))
    require(len(rows) == 21, 'not the validated historical intersection')
    return dict(our_projection=OURS, peer_freeze=DESIGN, peer_forecast=THEIRS, model_sha256=PEER_SHA,
                geometric_comparison=schedules, historical_basis='same acquisition, 21 pass/pass only; '
                'peer design constants A and B fit on the 30 historical cells (including validation skips); '
                'not a mutual holdout. No variant selection or refit.', historical=rows, panels=panels(rows))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    report = contrasts()
    publish(OUT / 'peer-sk-design.json', report, parser.parse_args().check)
    for name, panel in report['panels'].items():
        print(name, panel['scores'])
