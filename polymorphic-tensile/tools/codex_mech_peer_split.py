#!/usr/bin/env python3
"""Usage: python3 tools/codex_mech_peer_split.py [--check]  # match frozen M2 forecasts, no timings."""

import argparse
import json
from math import expm1, isfinite, log1p
import re

from codex_mech import LOCAL, Tile, require
from codex_mech_cross_split import ARMS, DESIGN, PROBES, SHA, TARGET, idle_cut, project, roster
from codex_mech_graph import OUT, ROOT, USO, publish, source, split_op
from codex_mech_local import PIN
from codex_mech_panel import geometry, integer, rate, signature
from codex_mech_replay import digest, index, parse, pinned
from codex_mech_sensitivity import scored


OURS = '5e8aad9d9e8df654a7646f8d49be4b1f5461ddff'
THEIRS = 'graph/edits/graph-mag2-m2-frozen.json'
PEER_SHA = 'beef742a68a906876a943d937944d04b8e2e150f1e2518018bc79cd2594f97bb'
M1 = 'c7fa8405e8d572620dc315fd96094f3f17ffbd8f'
M1_PROBES = 'data/graph_mag2_m1_probe_gfx1201.csv'
M1_SHA = 'e3cfdfaf7483773c105968f12209c975c4e3fd423f741d3de4deb208cfa6cf0a'
METHODS = ('fill_wgp', 'fill_cu', 'nofill')


def disjoint(rows):
    aliases = {integer(row['pin']) for row in rows}
    geometry_keys = {geometry(row, 'MT0 MT1 DU') for row in rows}
    require(PIN not in aliases and signature(LOCAL) not in geometry_keys, 'peer ID overlaps ours')
    return dict(probes=len(rows), pins=sorted(aliases), reserved_pin=PIN, reserved_tile=list(signature(LOCAL)), matches=0)


def frozen():
    pinned('tools/codex_mech_cross_split.py', OURS)
    ours = json.loads(pinned(TARGET.relative_to(ROOT).as_posix(), OURS))
    require(ours == project(), 'changed M2 projection')
    raw = source(THEIRS, DESIGN)
    require(digest(raw) == PEER_SHA, 'peer M2 freeze changed')
    peer = json.loads(raw)
    require(peer['primary'] == 'fill_wgp' and peer['edit']['measured_edits'] == {
        arm: (USO if parts == 1 else split_op(parts)) for arm, parts in ARMS.items()}, 'wrong peers or edits')
    for item in peer['inputs'].values():
        require(digest(source(item['path'], DESIGN)) == item['sha256'], 'peer input not frozen')
    return ours, peer


def fill_log(prices, paths):
    require(prices.keys() == set(METHODS) and all(type(value) in (float, int) and isfinite(value) and value > -100
                                                  for value in prices.values()), 'invalid M2 price')
    terms = {term['mechanism']: term for term in paths}
    require(len(terms) == len(paths) and all(term['edge_ids'] and f'perf:{key}->TIME' in term['edge_ids']
                                            for key, term in terms.items()), 'malformed term path')
    value = prices['fill_wgp']
    total = sum(term['dlog'] for term in terms.values())
    require(abs(total - log1p(value / 100)) <= len(terms) * .00000051 + .000051 / (100 + value),
            'unreconciled WGP price')
    return terms['GRID_FILL']['dlog'] if 'GRID_FILL' in terms else 0.


def compare(record, probe, cell):
    tile = Tile(**record['tile'])
    size = re.findall(r'_WG(\d+)_(\d+)_(\d+)_', probe['kernel'])
    widths = re.findall(r'_WS(32|64)_', probe['kernel'])
    require(len(size) == len(widths) == 1, 'unknown wave geometry')
    width, height, depth = map(int, size[0])
    waves, remainder = divmod(width * height * depth, int(widths[0]))
    require(not remainder and waves == cell['wg_waves'] and waves > 0, 'WGP cover mismatch')
    require(cell['cell_id'] == probe['cell_id'] == record['cell'] and
            cell['kernel_key'] == f'MT{tile.height}x{tile.width}x{tile.step}' and
            probe['uid'] == record['identity']['uid'] and probe['solname_sha'] == record['identity']['solname_sha'] and
            digest(probe['kernel'].encode()) == record['identity']['symbol'] and
            cell['pin'] == record['identity']['index'] == integer(probe['pin']) and
            cell['resident'] == 32 * record['regime']['occupancy'] and cell['base_grid'] == tile.tiles and
            cell['paths'].keys() == cell['arms'].keys() == ARMS.keys(), 'different kernel or launch')
    arm = record['arm']
    terms = {key: fill_log(cell['arms'][key], cell['paths'][key]) for key in (arm, 'uso1')}
    isolated_log = terms[arm] - terms['uso1']
    forecasts = {name: rate(cell['arms'][arm][name], cell['arms']['uso1'][name]) for name in METHODS}
    isolated_cut = 100 * expm1(log1p(forecasts['fill_wgp'] / 100) - isolated_log)
    forecasts.update(ours=record['pred_pct'], off=record['off_pct'], wgp_cut=isolated_cut, zero=0.)
    require(isolated_log <= 0 and record['credit']['full_effect_pp'] <= 0, 'fill should not penalize')
    return dict(key=record['key'], pin=record['kernel'], grid=tile.tiles, waves=waves, slots=record['details'][
        'base']['slots'], stratum=record['regime']['stratum'], predictions=forecasts,
                ours_fill_pp=record['credit']['full_effect_pp'], peer_fill_pp=forecasts['fill_wgp'] - isolated_cut,
                gap_pp=record['pred_pct'] - forecasts['fill_wgp'], peer_log_fill=isolated_log)


def contrast():
    ours, peer = frozen()
    probes = roster(PROBES)
    earlier = source(M1_PROBES, M1)
    require(digest(earlier) == M1_SHA, 'M1 probe identity changed')
    cases = index(peer['cells'], 'cell_id')
    require(len(cases) == 11 and cases.keys() == {row['cell'] for row in ours['predictions']}, 'unequal designs')
    contrasts = [compare(row, probes[row['cell']], cases[row['cell']]) for row in ours['predictions']]
    old = {row['key']: idle_cut(row, ours['constants']['rdna_private']) for row in scored().values()
           if row['cohort'] == 'split' and row['regime']['stratum'] == 'under'}
    return dict(our_projection=OURS, peer_freeze=DESIGN, peer_sha256=PEER_SHA, probe_sha256=SHA,
                m1_commit=M1, m1_sha256=M1_SHA, M1=disjoint(parse(earlier)), M2=disjoint(list(probes.values())),
                units='latency % vs USO1 on same pin; credit pp vs fixed-coefficient cut, not refit',
                peer_cut='subtract isolated GRID_FILL dlog(edit)-dlog(clamp), published six decimal precision',
                historical_under=old, contrasts=contrasts)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    report = contrast()
    publish(OUT / 'peer-split-design.json', report, parser.parse_args().check)
    for row in report['contrasts']:
        prices = row['predictions']
        print(row['key'], row['grid'], *(f'{value:+.2f}' for value in
              [prices['ours'], prices['fill_wgp'], row['ours_fill_pp'], row['peer_fill_pp']]))
