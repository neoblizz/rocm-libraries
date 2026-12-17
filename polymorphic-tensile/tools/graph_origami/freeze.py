"""Usage: tools/origami_eval.py freeze [--write]. No outcome or previous-price reader."""

from collections import Counter
import json
from pathlib import Path
import subprocess

from graph_origami.backend import PANEL_REV, TREES, binding, predict
from graph_origami.evidence import BASE, GRAPH, OUT, ROOT, git, parse, publish, require, sha, verified


CODE = ('tools/graph_origami/backend.py', 'tools/graph_origami/evidence.py',
        'tools/graph_origami/panel.py', 'tools/graph_origami/build.sh', 'tools/graph_core.py',
        'tools/graph_origami/freeze.py', 'graph/origami/constants.json', 'graph/origami/panel.json', GRAPH)
STOCK = OUT / 'stock.json'


def inputs():
    panel = parse(verified('graph/origami/panel.json', PANEL_REV))
    require(panel['revision'] == BASE and panel['calibration'] == [], 'unexpected calibration')
    graph = parse(verified(GRAPH))
    return panel, graph


def receipt(revision, replay=False):
    require(git('rev-parse', f'{revision}^{{commit}}') == revision, 'use a complete model SHA')
    digests = {}
    for name in CODE:
        if replay and name.startswith('tools/graph_origami/'):
            original = subprocess.check_output(['git', 'show', f'{revision}:polymorphic-tensile/{name}'], cwd=ROOT)
            if original != (ROOT / name).read_bytes():
                print('Replaying with updated', name, '(all forecast bytes must still match)')
            digests[name] = sha(original)
        else:
            digests[name] = sha(verified(name, revision))
    return dict(model_commit=revision,
                model_sha256=digests,
                stock_trees={name: git('rev-parse', f'{BASE}:{name}') for name in TREES},
                panel_commit=git('rev-parse', PANEL_REV), calibration=[],
                mode='estimation', source_revision=BASE, units='cycles',
                unsupported='null; fallback ledger only uses zero',
                loco='no fit; same row evaluated independently of all other rows')


def forecast(row, kernels, graph):
    identity = dict(id=row['id'], uid=row['uid'], cohort=row['cohort'], family=row['family'],
                    floor_source=row['floor_source'])
    if row['refusal']:
        return dict(identity, refusal=row['refusal'], delta_pct=None, delta_cycles=None, compatible=False)
    kernel = kernels[row['uid']]
    require(kernel['uid'] == row['uid'] and kernel['index'] == row['source_index'], 'wrong binding')
    prediction = predict(row['edit'], kernel, row['cell'], base_edit=row['base'], graph=graph)
    return identity | prediction


def freeze_bytes(metadata, rows):
    """One row per line for review; no rounding before scoring."""
    def line(value):
        return json.dumps(value, allow_nan=False, sort_keys=True, separators=(',', ':'))

    return ('{\n"receipt":' + line(metadata) + ',\n"rows":[\n' +
            ',\n'.join(line(row) for row in rows) + '\n]}\n').encode()


def freeze(write):
    panel, graph = inputs()
    previous = None if write else parse(STOCK.read_bytes())['receipt']
    revision = previous['model_commit'] if previous else git('rev-parse', 'HEAD')
    metadata = receipt(revision, replay=not write)
    binding_file = Path(binding()._pyorigami.__file__)
    binary_sha = sha(binding_file.read_bytes())
    metadata['original_binding_sha256'] = previous['original_binding_sha256'] if previous else binary_sha
    if binary_sha != metadata['original_binding_sha256']:
        print('Different local build; requiring identical tree pins and all forecast bytes.')
    rows = [forecast(row, panel['kernels'], graph) for row in panel['rows']]
    publish(STOCK, freeze_bytes(metadata, rows), write)
    print('stock', Counter((row['cohort'], row['refusal'] or 'finite') for row in rows))
