#!/usr/bin/env python3
"""Usage: python3 tools/codex_mech_direct.py [--check]  # R10, private split slots required."""

import argparse
from statistics import median

from codex_mech import require
from codex_mech_graph import OUT, publish
from codex_mech_replay import RAW, local
from codex_mech_score import FREEZE, bind


def reconstruct():
    import graph_mag_split as original

    frozen, _, _ = bind()
    admitted = local()['cells']
    probes = original.load_probe()
    raw = RAW / 'graph-mag/split'
    pairs = {}
    for cell, geometry in original.set_rows().items():
        if not admitted[cell]['admitted_slots']:
            continue
        blocks = []
        for rep in range(4):
            source = f'time_{cell}_rep{rep}.txt'
            slots = original.parse_time(str(raw / source), geometry, rep, probes[cell])
            require(len(slots) == 12, 'missing slot')
            values = original.rep_times(slots)
            blocks.append(dict(source=source, **{arm: values[arm] for arm in ('uso1', 's2', 's4', 's8')}))
        pairs[cell] = dict(identity=admitted[cell], blocks=blocks)
    result = {}
    for row in frozen['predictions']:
        if row['cohort'] != 'split':
            continue
        blocks = pairs[row['cell']]['blocks']
        values = [100 * (block[row['arm']] / block['uso1'] - 1) for block in blocks]
        result[row['key']] = dict(pct=values, median_pct=median(values))
    require(len(pairs) == 5 and len(result) == 15, 'contrast support drift')
    return dict(forecast_commit=FREEZE, source='data/graph_mag_split_raw_manifest.txt:1',
                statistic='geometric mean of both slot means per repeat, then median of four direct ratios',
                pairs=pairs, contrasts=result)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    publish(OUT / 'direct.json', reconstruct(), parser.parse_args().check)
