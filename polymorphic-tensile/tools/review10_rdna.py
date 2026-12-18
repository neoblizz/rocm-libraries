#!/usr/bin/env python3
"""Usage: python3 -B tools/review10_rdna.py [revision [library]] (offline registration)."""

from collections import defaultdict
import json
from math import ceil, isclose, log
from pathlib import Path
import sys

from review9_rdna import blob, close, digest, inspect, require


def forecast(commit, rows):
    seal = 'graph/edits/codex-gfx1201-10-freeze.json'
    manifest = json.loads(blob(commit, seal))
    path = manifest['predicted_delta']['predictions']
    registry = json.loads(blob(commit, 'orchestration/ledger/frozen.json'))
    for name in (seal, path):
        require(digest(blob(commit, name)) == registry['polymorphic-tensile/' + name]['sha256'], name)
    for name, expected in manifest['evidence'].items():
        require(digest(blob(commit, name)) == expected, name)
        if name.startswith('graph/origami/') or name == 'graph/graph-v2.json':
            require(digest(blob('117f0c31d76', name)) == expected, name)
    forecasts = list(map(json.loads, blob(commit, path).splitlines()))
    count = gains = 0
    for row, item in zip(rows, forecasts, strict=True):
        require((row['uid'], row['id']) == (item['uid'], item['id']) and item['calls'] == 1, row['id'])
        require(set(item['ends']) == set(item['arms']) and item['ends']['on']['word'] == row['words'][0]
                and item['ends']['strict']['word'] == row['words'][1], row['id'])
        for pair, values in item['contrasts'].items():
            after, before = [item['ends'][name]['cycles'] for name in pair.split('/')]
            require(after.keys() == before.keys() == {'stock', 'traffic', 'serial_l2'}
                    and values['log_ratio']['zero'] == 0, pair)
            for method in after:
                require(min(after[method], before[method]) > 0 and
                        isclose(log(after[method] / before[method]), values['log_ratio'][method], abs_tol=1e-12) and
                        isclose(after[method] - before[method], values['delta_cycles'][method], abs_tol=1e-9), pair)
            count += 1
        score = item['contrasts']['strict/on']['log_ratio']
        require(score['stock'] == score['traffic'] == 0, item['id'])
        gains += score['serial_l2'] < 0
    print('forecast', digest(blob(commit, path)), 'contrasts', count, 'strict gains', gains)
    return forecasts


def main(commit='d19955a9e48', directory=Path.home() / 'pt-build/gfx1201/release/Tensile/library/gfx1201'):
    aliases, rows = inspect(commit, directory, 10)
    archive = blob('117f0c31d76', 'graph/gfx1201-9/archive.json')
    audit = json.loads(blob(commit, 'graph/gfx1201-10/screen.json'))
    require(digest(archive) == audit['archive_sha256'], 'archive changed')
    blocked = {index for group in json.loads(archive).values() for index in group['indices']}
    close(aliases, blocked)
    strata = defaultdict(list)
    for row in rows:
        require(row['uid'] not in blocked, row['id'])
        rank = digest(('gfx1201-10/1217:replica:' + row['uid']).encode())
        strata[row['cohort'], row['sum']].append((rank, row['id']))
    selected = sorted(pair for group in strata.values() for pair in sorted(group)[:ceil(len(group)/3)])
    require(len(rows) == 264 and [key for _, key in selected] == audit['replicas'], 'replicas')
    print('archive overlap 0; replicas', len(selected), 'strata', len(strata))
    if commit != 'b148bf1764b':
        forecast(commit, rows)


if __name__ == '__main__':
    main(*sys.argv[1:])
