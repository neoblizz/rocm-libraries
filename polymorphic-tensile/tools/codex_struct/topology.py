#!/usr/bin/env python3
"""Usage: python3 tools/codex_struct/topology.py [--write] — CPU D0 replay and p3 control."""

import argparse
from contextlib import contextmanager
from importlib.util import module_from_spec, spec_from_file_location
from math import expm1, fsum, isclose
from pathlib import Path
from tempfile import TemporaryDirectory

from panel import CASES, EDITS, HERE, MAG, PANEL, ROOT, blob, digest, load, publish, read_pins, require


REGISTRATION = '29b3a5e09e49706fa380df0e61c76c03188fedf6'
STALE = '3bf087d08f21fc8fb98c3ec024991ea8950c7463'
TOPOLOGY = EDITS / 'codex-struct-topology.json'
CORE = 'tools/graph_core.py'
OVERLAY = 'graph/graph-v2.json'
PARAMS = 'graph/param-graph.json'
CONSTANTS = 'graph/graph-mag2-p3-constants.json'
FILL = 'perf:GRID_FILL->TIME'


def binding():
    for path in (PANEL, HERE / 'panel.py'):
        require(path.read_bytes() == blob(REGISTRATION, path.relative_to(ROOT)), 'changed registration')
    return read_pins()


@contextmanager
def snapshot():
    """Load only the pinned generator and its inputs; never build into the checkout."""
    with TemporaryDirectory() as temp:
        directory = Path(temp)
        hashes = {}
        for name in (CORE, PARAMS, OVERLAY, CONSTANTS, 'graph/graph-delta.json', 'graph/streamk-graph-edit.json'):
            raw = blob(MAG, name)
            hashes[name] = digest(raw)
            path = directory / name
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(raw)
        spec = spec_from_file_location('struct_mag_core', directory / CORE)
        model = module_from_spec(spec)
        spec.loader.exec_module(model)
        assert_fresh(model, directory)
        yield model, directory, hashes


def assert_fresh(model, directory):
    path = directory / 'rebuilt.json'
    model.build_graph(path)
    require(path.read_bytes() == (directory / OVERLAY).read_bytes(), 'stale or altered v2 model')
    source = load((directory / PARAMS).read_bytes())
    require(source['schema'] == 2 and len({edge['id'] for edge in source['edges']}) == len(source['edges']) == 4023,
            'not the schema-2 parameter graph')


def canonical(model, graph, case, pin, prices):
    base = case.cell(pin)
    actions = [case.trigger, case.trigger + ';' + case.edit]
    results = [model.predict(base, model.parse_edit(action), k=prices, graph=graph) for action in actions]
    for result in results:
        receipt = result['structured']
        require(not result['refusals'] and not receipt['partial'] and not receipt['unpriced'], 'unpriced action')
        total = fsum(item['dlog'] for item in receipt['priced_terms'])
        require(isclose(total, result['dlog'], abs_tol=1e-13), 'lost contribution')
    reference, edit = results
    return dict(reference_pct=reference['delta_pct'], edit_pct=edit['delta_pct'],
                recovery_pct=100 * expm1(edit['dlog'] - reference['dlog']),
                fill=FILL in edit['structured']['mechanism_edge_ids'], cuts=sorted(edit['cut_terms']))


def document():
    pins = binding()
    with snapshot() as (model, folder, hashes):
        archived = blob(STALE, OVERLAY)
        old_path = folder / 'stale.json'
        old_path.write_bytes(archived)
        old = model.Graph(old_path)
        current = model.Graph()
        rebuilt = model.Graph(folder / 'rebuilt.json')
        prices = {name: record['value'] for name, record in model.PRIOR_CONSTANTS.items()}
        prices.update(load((folder / CONSTANTS).read_bytes())['p3_constants'])
        old_ids = {edge['id'] for edge in old.v2['edges']}
        live = {edge['id'] for edge in current.v2['edges']}
        require(FILL in live - old_ids and not old_ids - live, 'unexpected topology change')
        rows = {}
        for case in CASES:
            before, after, fresh, compiled = [canonical(model, view, case, pins[case.index], prices)
                                               for view in (old, current, rebuilt, None)]
            require(after == fresh == compiled and not after['cuts'], 'rebuild vs compiled mismatch')
            moved = before['edit_pct'] != after['edit_pct']
            require(moved == after['fill'] and not before['fill'], 'unexpected change outside GRID_FILL')
            rows[case.name] = dict(index=case.index, role=case.role, problem=list(case.problem),
                                   reference=case.trigger, edit=case.edit, stale=before, published=after,
                                   change_pp=after['edit_pct'] - before['edit_pct'])
        return dict(schema='codex-struct/topology/1', stale=STALE, stale_sha256=digest(archived),
                    repaired=MAG, inputs=hashes, panel_sha256=digest(PANEL.read_bytes()),
                    operation='restore generator-defined closure; reject nonidentical rebuilds',
                    added_nodes=sorted({node['id'] for node in current.v2['nodes']} -
                                       {node['id'] for node in old.v2['nodes']}),
                    added_edges=sorted(live - old_ids), graph_path=model.MECH_EDGES['GRID_FILL'],
                    regime='p3 constants held fixed; edit_pct and reference_pct vs shipped; recovery_pct vs reference',
                    measured_delta=None, evidence='CPU consistency, not physical performance', predictions=rows)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    record = document()
    publish(TOPOLOGY, record, args.write)
    print(record['added_nodes'], record['added_edges'])
    print('affected', [name for name, row in record['predictions'].items() if row['change_pp']])
    print('D4', record['predictions']['D4'])
