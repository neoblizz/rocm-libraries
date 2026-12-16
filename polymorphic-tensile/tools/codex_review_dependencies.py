#!/usr/bin/env python3
"""Usage: codex_review_dependencies.py 9e95e691a6b. Fixed sensitivity witnesses for display-graph dependencies."""

import argparse
import json

from codex_review_folds import contrast, indexed, predict, rdna
from codex_review_graphrows import Snapshot
from codex_review_library import unique
from codex_review_queue import require


PATH = 'graph/edits/codex-graph-recovery.json'
COLUMN = 'r2-col/f8/f8->f32:llama3-8b-kv:512/column'
STATIC = 'p2-gfx942/11/sk3'
CONTRASTS = {
    COLUMN: {'Extent': {'cols': '256'}, 'CU': {'cu': '32'}, 'MacroTile0': {'mt': '128x64x128'},
             'MacroTile1': {'mt': '64x128x128'}, 'GlobalSplitU': {'gsu': '2'}},
    STATIC: {'Extent': {'cols': '1024'}, 'K': {'depth': '12800'}, 'DepthU': {'mt': '16x64x128'},
             'MacroTile0': {'mt': '32x64x256'}, 'MacroTile1': {'mt': '16x128x256'},
             'Dtype': {'dtype': 'f16/f16->f16'}}}


def affects(edges, source):
    reached = {source}
    while True:
        next_nodes = {edge['target'] for edge in edges if edge['source'] in reached}
        if next_nodes <= reached:
            return 'Latency' in reached
        reached.update(next_nodes)


def sensitivity(snapshot, graph, edges):
    data = indexed(snapshot, 'measurements', 'study cell edit')
    published = indexed(snapshot, 'predictions', 'key')
    missing = []
    for key, changes in CONTRASTS.items():
        row = data[key]
        edit, = (entry for entry in graph['edits'] if key in entry['row_keys'])
        links = [edges[label] for label in edit['edge_ids']]
        reference = predict(contrast(row), .5)
        require(abs(reference - float(published[key]['no_fit_pct'])) < 5.1e-9, key)
        for node, fields in changes.items():
            value = predict(contrast(dict(row, **fields)), .5)
            connected = affects(links, node)
            if abs(value - reference) > 1e-8 and not connected:
                missing.append((edit['id'], node))
            print(edit['id'], node, 'in path', connected, 'prior', round(reference, 5), 'counterfactual', round(value, 5))
    print('sensitive but unlinked:', len(missing))
    return len(missing)


def sign(edges):
    row = dict(arch='gfx1201', cu='64', rows='64', cols='16', depth='1016', dtype='f16', mt='16x16x8',
               layout='TN', batch='1', gsu='1', ws_bytes='4', mapping='0', shift='4', stagger='4')
    pressure = {arm: rdna(row, arm)[0] for arm in ('original', 'clamp', 'panel')}
    require(pressure['original'] == pressure['panel'] > pressure['clamp'] == 0, 'aligned sign witness')
    print('component pressure', pressure, 'display signs', {name: edges[name]['sign'] for name in ('pairs', 'pitchA')})
    return sum(edges[name]['sign'] == '-' for name in ('pairs', 'pitchA'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    snapshot = Snapshot(parser.parse_args().revision)
    graph = json.loads(snapshot.text(PATH), object_pairs_hook=unique)
    edges = {edge['id']: edge for edge in graph['edges']}
    require(len(edges) == len(graph['edges']), 'duplicate edges')
    gaps = sensitivity(snapshot, graph, edges)
    return bool(sign(edges) + gaps)


if __name__ == '__main__':
    raise SystemExit(main())
