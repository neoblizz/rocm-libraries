#!/usr/bin/env python3
"""Usage: PYTHONPATH=polymorphic-tensile/tools:$BUILD/py python3 -B tools/demand/forecast.py PANEL GATE [--write]."""

from collections import Counter
from pathlib import Path
import struct
import sys

from acquire import checked
from attribution import decompose, projection
from graph_origami import backend, extensions
from graph_origami.evidence import GRAPH, encode, git, parse, publish, require, sha, verified
from metadata import CONSTANTS_COMMIT
from panel import STORE, build
from probe import pinned
from release import BASE
from validate import permit_binding


METHODS = ('reuse', 'traffic', 'all')
INPUTS = ('tools/graph_core.py', 'tools/graph_origami/backend.py', 'tools/graph_origami/extensions.py',
          'tools/graph_origami/panel.py', 'graph/origami/constants.json', 'graph/origami/mapping.json', GRAPH,
          'tools/demand/panel.py', 'tools/demand/release.py', 'tools/demand/protocol.py')


def capture_launch(packet, spec, recipe, cell):
    words = struct.unpack_from('<8I', bytes.fromhex(packet))
    control, order = words[1:3]
    require(words[0] == 1 and words[3] == spec[7]
            and tuple(cell[name] for name in ('M', 'N', 'batch', 'K')) == words[4:], 'packet problem')
    decoded = dict(GSU=control & 4095, GSUC=control >> 15 & 1, GSUWGMRR=control >> 14 & 1,
                   SU=control >> 16 & 255, shift=control >> 24 & 31, mapping=control >> 29,
                   WGM=order & 65535, xcc=order >> 16 & 63, group=order >> 22, grid=words[3])
    require(not control & 0x3000 and all(decoded[field] == cell[field] for field in
            ('GSU', 'GSUC', 'GSUWGMRR', 'SU', 'shift', 'mapping', 'WGM')), 'graph != packed words')
    size = recipe['size']
    group = size['workGroupMappingXCCGroup']
    require(decoded['xcc'] == size['workGroupMappingXCC'] and decoded['group'] == (304 if group == -1 else group),
            'serialized mapping != packed mapping')
    physical = dict(recipe, size=dict(size, workGroupMappingXCC=decoded['xcc'], workGroupMapping=decoded['WGM']))
    launch, flags = extensions.resolved_launch(cell, physical)
    require(not flags and launch['grid'] == decoded['grid'] and launch['parts'] == decoded['GSU'] == 1
            and launch['mapping'] == dict(wgm=decoded['WGM'], wgmxcc=decoded['xcc'], wgmxccsplitk=0,
                                          wgmxccchunk=decoded['group'] // decoded['xcc'] if decoded['xcc'] > 1 else 0),
            'native launch differs from captured assignment')
    return decoded, physical, launch


def endpoint(row, recipe, packet, cell, side, native, constants):
    decoded, physical, launch = capture_launch(packet, row['launch'], recipe, cell)
    api = backend.binding(native)
    spec = backend.arguments(physical, cell)
    inputs = backend.native(spec, revision=native)
    stock = api.compute_total_latency(*inputs)
    neutral = api.estimate_with_mechanisms(*inputs, api.mechanisms_t())
    require(stock == neutral.cycles == neutral.stock_cycles, 'disabled price drift')
    receipt = dict(packet=decoded, launch=launch, input_sha256=sha(encode(spec)), packet_sha256=sha(bytes.fromhex(packet)))
    if not backend.valid_cost(stock):
        return dict(receipt, refusal='stock_rejected')
    stock_launch = backend.launch(cell, physical, api.context_t(*inputs))
    costs = dict(stock=stock)
    for method in METHODS:
        options = extensions.options(api, launch, method)
        estimate = api.estimate_with_mechanisms(*inputs, options)
        require(estimate.stock_cycles == stock and backend.valid_cost(estimate.cycles), 'invalid extension price')
        costs['ext' if method == 'all' else method] = estimate.cycles
    details = extensions.observations(estimate, cell, 'all', launch)
    admitted = constants['admitted']
    curve = api.demand_curve_t()
    curve.low_bytes, curve.high_bytes = 152 << 10, 608 << 10
    for level, field in [('mall', 'mall'), ('hbm', 'dram')]:
        knots = admitted[level]
        setattr(curve, field + '_low', knots['b1'] if knots else 0.)
        setattr(curve, field + '_high', knots['b4'] if knots else 0.)
    curve.exposure = admitted['exposure'] or 0.
    options.demand = curve
    active = api.estimate_with_mechanisms(*inputs, options)
    costs['demand'] = active.cycles
    require(costs['ext'] == active.cycles and active.stock_cycles == stock
            and active.demand_bytes == row['demand_bytes'][side] and active.mall_excess == active.dram_excess == 0
            and extensions.observations(active, cell, 'all', launch) == details, 'demand identity drift')
    return dict(receipt, stock_launch=stock_launch, cycles=costs, observables=details,
                demand_bytes=active.demand_bytes, refusal=None)


def transition(row, kernel, identity, graph, native, constants):
    record = {key: row[key] for key in ('id', 'uid', 'index', 'symbol', 'text', 'problem', 'l2_label', 'stratum')}
    record.update(refusal=identity['refusal'], identity=identity.get('identity'))
    if record['refusal']:
        return record
    recipe = kernel['recipe']
    require(recipe['uid'] == row['uid'] and recipe['index'] == row['index'] and recipe['symbol_sha256'] == row['symbol']
            and kernel['abi']['text_sha256'] == row['text'], 'not the released kernel')
    before, after, *_ = backend.close(recipe, row['cell'], row['base'], row['edit'], graph, revision=native)
    record.update(mapping_sha256=kernel['mapping_sha256'])
    for side, packet, cell in zip(('off', 'on'), identity['packets'], (before, after), strict=True):
        result = endpoint(row, recipe, packet, cell, side, native, constants)
        record[side] = result
        if result['refusal']:
            record['refusal'] = result['refusal']
    if record['refusal']:
        return record
    return dict(record, **decompose(record['off']['cycles'], record['on']['cycles']))


def forecast(panel_revision, gate_revision):
    evidence = checked('gate', panel_revision, gate_revision)
    permit_binding('gate', panel_revision)
    panel = parse(pinned(STORE / 'panel.json', panel_revision))
    native = panel['native']
    rebuilt, candidates = build(native)
    require(encode(rebuilt) == encode(panel) and encode(candidates) == pinned(STORE / 'candidates.json', panel_revision),
            'panel reconstruction drift')
    original = pinned(STORE / 'constants.json', CONSTANTS_COMMIT)
    constants = parse(original)
    require(sha(original) == '0ffc8e2c33f8bf4d7d59daa6e4abfa1d9b192625bd4b295b609ec29315557afa'
            and constants['admitted'] == dict(mall=None, hbm=None, exposure=None), 'wrong demand calibration')
    hashes = {name: sha(verified(name, panel_revision)) for name in INPUTS}
    graph = parse(verified(GRAPH, BASE))
    rows = [transition(row, panel['kernels'][row['uid']], evidence[row['id']], graph, native, constants)
            for row in panel['rows']]
    counts = Counter('refused' if row['refusal'] else 'distinct' if row['ext_specific'] else 'same' for row in rows)
    require(counts['distinct'] + counts['same'] > 0, 'no valid incumbents')
    return dict(schema='demand/freeze/1', panel=panel_revision, panel_sha256=sha(encode(panel)),
                gate=gate_revision, gate_sha256=sha(pinned(STORE / 'gate.json', gate_revision)),
                model=native, trees={name: git('rev-parse', f'{native}:{name}') for name in backend.TREES},
                inputs=hashes, forecast_code_sha256=sha(Path(__file__).read_bytes()),
                mapping=panel_revision, mappings_sha256=panel['device']['mappings_sha256'],
                original_model=extensions.NATIVE, prior_sha256=extensions.constants()[1],
                constants=CONSTANTS_COMMIT, constants_sha256=sha(original),
                units='after - before cycles, 100 * difference / before; positive slower',
                primary='per UID', demand='identity only', counts=dict(counts), rows=rows)


if __name__ == '__main__':
    require(len(sys.argv) >= 3 and sys.argv[3:] in ([], ['--write']), __doc__)
    result = forecast(*sys.argv[1:3])
    table = projection(result)
    print(result['counts'])
    print('nonzero mechanism differences', Counter(key for row in result['rows'] if not row['refusal']
                                                  for key, value in row['contribution_pp'].items() if value))
    publish(STORE / 'forecast.json', encode(result), sys.argv[3:] == ['--write'])
    publish(STORE / 'attribution.json', encode(table), sys.argv[3:] == ['--write'])
