#!/usr/bin/env python3
"""Usage: python3 tools/codex_mech_cross_split.py [--check]  # M2 geometry only, vs own USO1."""

import argparse
from dataclasses import asdict
import json
from math import isclose

from codex_mech import LOCAL, Services, Tile, require
from codex_mech_forecast import forecast
from codex_mech_graph import BASE, EDITS, MODEL, SCHEMA, USO, publish, source, split_op
from codex_mech_local import PIN
from codex_mech_panel import bench, geometry, integer, problem, signature
from codex_mech_replay import digest, exact, index, number, parse, pinned
from codex_mech_score import FREEZE


DESIGN = 'ad8d825786cf8e5425d46f486f18c4b6ec183098'
SET = 'data/graph_mag2_m2_set_gfx1201.csv'
PROBES = 'data/graph_mag2_m2_probe_gfx1201.csv'
SHA = {SET: 'f8fb26acd8b24c1681f3f074ebcfb420f4ca07c05ac002cdaf24b1f5b3e28f50',
       PROBES: '6048b55f4937305b63c8949ecad40ec463fa27864ea142466a6d6c348f4431a6'}
TARGET = EDITS / 'codex-mech-cross-split.json'
ARMS = dict(uso1=1, s2=2, s4=4, s8=8)


def roster(path):
    raw = source(path, DESIGN)
    require(digest(raw) == SHA[path], 'M2 design changed')
    return index(parse(raw), 'cell_id')


def geometry_check(shape, probe):
    tile = Tile(*geometry(shape, 'M N K'), *geometry(probe, 'MT0 MT1 DU'), 2, 2)
    exact(shape, dtype='f16', layout='TN', cell_id=f'm2-f16-{tile.rows}x{tile.cols}x{tile.depth}')
    exact(probe, cell_id=shape['cell_id'], complete=1, why='', e_kernel=0, admitted=1, map=0, wgm=8)
    pin = integer(probe['pin'])
    require(pin > 0 and pin != PIN and signature(tile) != signature(LOCAL), 'reserved or missing kernel')
    require(bench.uid_ok(probe['uid']) and '_GSUAMB_' in probe['kernel'] and
            f'_MT{tile.height}x{tile.width}x{tile.step}_' in probe['kernel'], 'pin or kernel signature')
    for arm, parts in ARMS.items():
        post = '' if parts == 1 else f'Cijk_SH_BiasS_HAS_ScaleAB_ScaleCD_ScaleAlphaVec_PostGSU{parts}_VW4'
        exact(probe, **{arm + '_grid': parts * tile.tiles, arm + '_post': post, arm + '_iarg': parts,
                        arm + '_triple': '0/0/0'})
        require(0 <= number(probe[arm + '_norm_error'], -1) < .01, 'invalid probe norm')
    return tile, dict(index=pin, uid=probe['uid'], symbol=digest(probe['kernel'].encode()),
                      solname_sha=probe['solname_sha'])


def idle_cut(price, private):
    base = price['details']['base']
    share = private * base['idle'] / (base['serial'] + private * base['idle'])
    direct = price['terms_pp']['IDLE_SERVICE']
    mediated = -share * price['off_pct']
    net = price['pred_pct'] - price['off_pct']
    require(isclose(direct + mediated, net, abs_tol=1e-10) and net <= 1e-10, 'incorrect fill credit')
    return dict(held_denominator_pp=direct, through_reference_pp=mediated, full_effect_pp=net)


def project():
    pinned('tools/codex_mech.py', MODEL)
    pinned('tools/codex_mech_forecast.py', FREEZE)
    frozen = json.loads(pinned('graph/edits/codex-mech-frozen.json', FREEZE))
    params = Services(**frozen['constants'])
    shapes, probes = roster(SET), roster(PROBES)
    require(len(shapes) == 16 and list(shapes) == list(probes), 'M2 roster mismatch')
    records, excluded = [], []
    for line, (key, shape) in enumerate(shapes.items(), 2):
        probe = probes[key]
        evidence = [f'{path}:{line}' for path in (SET, PROBES)]
        if probe['admitted'] != '1':
            exact(probe, admitted=0, complete=1, e_kernel=1, why='pin shares a kernel key with E')
            excluded.append(dict(cell=key, reason=probe['why'], evidence=evidence))
            continue
        tile, identity = geometry_check(shape, probe)
        occupancy = integer(probe['occupancy'])
        for arm, parts in ARMS.items():
            if parts == 1:
                continue
            regime = dict(dtype='f16', layout='TN', occupancy=occupancy, g=parts, GSUC=False, GA=2, WGM=8,
                          starts=1, shift=0, mapping=0, USO=1, workspace_bytes=4 * parts * tile.rows * tile.cols,
                          stratum='under' if tile.tiles < min(64, 32 * occupancy) else 'full')
            inputs = dict(key=f'm2/{key}/{arm}/clamp', cell=key, cohort='split', arm=arm, reference='clamp',
                          edit=split_op(parts), base_edit=USO, tile=asdict(tile), problem=problem('gfx1201', tile),
                          regime=regime, arch='gfx1201', kernel=probe['pin'], identity=identity, evidence=evidence)
            price = forecast(inputs, params)
            records.append(dict(**price, credit=idle_cut(price, params.rdna_private)))
    require(len(index(records, 'key')) == 33 and len(excluded) == 5, 'unexpected M2 support')
    return dict(schema=SCHEMA, session='codex-mech', id='codex-mech-cross-split', base=BASE, model_commit=MODEL,
                forecast_commit=FREEZE, peer_design=DESIGN, sha256=SHA, constants=frozen['constants'],
                status='external projection before reading peer prices or outcomes; not a new timing run',
                units='latency % vs same USO1, positive slower; full effect = pred minus idle-edge ablation in pp',
                routes={name: frozen['routes'][name] for name in ('split', 'clamp')}, predictions=records,
                excluded=excluded, admission='score only validated complete repeats with slot UID/index and path')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    report = project()
    publish(TARGET, report, parser.parse_args().check)
    print('underfilled', sum(row['regime']['stratum'] == 'under' for row in report['predictions']))
