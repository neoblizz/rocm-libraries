#!/usr/bin/env python3
"""Usage: python3 tools/codex_mech_cross_sk.py [--check]  # frozen M3 geometry only, no peer prices."""

import argparse
from dataclasses import asdict
import json

from codex_mech import Services, Tile, mix, require, structural_anchor
from codex_mech_forecast import REMOTE_EDGES, stream
from codex_mech_graph import BASE, EDITS, MODEL, SCHEMA, STREAM, publish, source
from codex_mech_panel import MAPPING, geometry, stream_regime
from codex_mech_replay import STREAM as HISTORICAL, digest, exact, index, parse, pinned, table
from codex_mech_score import FREEZE


DESIGN = '3ad736bf4c1c521e40dc945639f0a64ab47f6881'
PROBES = 'data/graph_mag2_sk_idset_gfx942.csv'
DIGEST = '0035c9433f4c3f2e0e406644a6651089d1b1e411f0af2486d4bb0814aa9ae2da'
TARGET = EDITS / 'codex-mech-cross-sk.json'


def project(probes):
    require(digest(probes) == DIGEST, 'incorrect peer design')
    original = json.loads(pinned('graph/edits/codex-mech-frozen.json', FREEZE))
    params = Services(**original['constants'])
    basis = {row['kernel']: row for row in table(HISTORICAL.format('idset'))}
    rows = index(parse(probes), 'cell')
    require(list(rows) == [str(cell) for cell in range(201, 211)], 'support drift')
    forecasts, excluded = [], []
    for line, (key, row) in enumerate(rows.items(), 2):
        unique = basis[row['kernel']]
        exact(row, **{field: unique[field] for field in ('src_cell', 'inc_index', 'inc_uid', 'sk3_index',
                                                        'sk3_uid', 'dtype', 'transA', 'transB', 'MT0', 'MT1', 'DU')})
        dtype = row['dtype']
        left, right, dest, peak = MAPPING[dtype]
        tile = Tile(*geometry(row, 'M N K MT0 MT1 DU'), left, right)
        exact(row, probe_complete=1, probe_why='', GSU_inc=1, grid=row['probe_final'], tiles=tile.tiles,
              probe_tiles=tile.tiles, iters=tile.iters)
        identity = dict(inc_index=row['inc_index'], inc_uid=row['inc_uid'], sk3_index=row['sk3_index'],
                        sk3_uid=row['sk3_uid'], sk3_final=row['probe_final'], sk3_reduction=row['probe_reduction'],
                        sk3_skTiles=row['probe_skTiles'], sk3_skSplit=row['probe_skSplit'], sk3_tiles=row['tiles'])
        entry = dict(cell=key, arm='sk3', kernel=row['kernel'], identity=identity, tile=asdict(tile),
                     paths=REMOTE_EDGES, edit=STREAM, base_edit='', measured_pct=None, evidence=f'{PROBES}:{line}')
        if row['inc_valid'] != 'pass' or row['sk3_valid'] != 'pass':
            excluded.append(dict(**entry, reason='validation not passed'))
            continue
        try:
            regime, work = stream_regime(tile, identity, dtype, row['transA'] + row['transB'],
                                         row['probe_workspace'], row['stratum'])
        except ValueError as exc:
            if str(exc) != 'ambiguous per-tile extra iterations':
                raise
            excluded.append(dict(**entry, reason=str(exc)))
            continue
        scenario = structural_anchor(tile, work, peak, dest, params)
        price = stream(tile, dict(regime, anchor_us=scenario), params)
        slope = (mix(work['avg_sk'], work['longest'], params.cdna_private)
                 / mix(work['avg_dp'], work['longest_dp'], params.cdna_private))
        intercept = (params.dispatch_us * (1 + work['parallel'] - slope) + params.setup_us
                     + params.peer_us * work['rounds'])
        forecasts.append(dict(**entry, regime=regime, work=work, structure_anchor_us=scenario,
                              pred_pct=price['pred_pct'], slope=slope, intercept_us=intercept))
    return dict(schema=SCHEMA, id='codex-mech-cross-sk', model_commit=MODEL, base=BASE, forecast_commit=FREEZE,
                status='external design replay before reading peer outcomes or prices; not a new device run',
                peer_design=DESIGN, design_sha256=DIGEST, edit=STREAM, edges=REMOTE_EDGES,
                nodes=original['routes']['stream']['node_ids'], constants=asdict(params),
                units='pred_pct is structural; anchored percent = 100*(slope-1 + intercept_us/incumbent_us)',
                predictions=forecasts, excluded=excluded)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    publish(TARGET, project(source(PROBES, DESIGN)), parser.parse_args().check)
