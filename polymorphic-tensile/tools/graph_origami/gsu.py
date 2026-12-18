"""Usage: tools/origami_eval.py gsu --plan FILE --packets TSV --case ID --power-cap-w 750 [--kernels FILE]."""

from functools import lru_cache
import struct

from graph_origami import backend, bridge, extensions
from graph_origami.evidence import GRAPH, encode, parse, require, sha, verified
from perfwave9 import forecast, protocol


PRODUCT = 'aae621c0749115cd162dd157a619ea5cc441b9c3'
FREEZE = '8d626dcf891d90c11c74d9729397c5d671bde838'
PROFILE = 'graph/busyrate9/array-rates.json'
REGIME = 'warm static gfx942 GA3, 304 CUs, 750 W, batch 1, protected S->T; magnitude only'
PATH = 'GSU -> GRID_FILL and warm L2 misses / padded MFMA work -> compute clock before overlap + native reduction -> TIME'


@lru_cache(maxsize=1)
def inputs():
    graph = verified(GRAPH, FREEZE)
    profile = verified(PROFILE, FREEZE)
    rates = parse(profile)['profiles']
    require([row['pressure'] for row in rates] == [0, .5, 1, 4], 'wrong pressure knots')
    return parse(graph), [row['ghz'] for row in rates], sha(graph), sha(profile)


def strict(row, kernel):
    return {arm: protocol.endpoint(row, kernel, arm) for arm in 'ST'}


def validate(row, kernel, arms, power_cap_w):
    recipe = kernel['recipe']
    cell = row['cell']
    require(power_cap_w == 750 and row['arch'] == cell['arch'] == recipe['arch'] == 'gfx942'
            and kernel['static'] is True and cell['batch'] == 1 and row['ga'] == recipe['size']['globalAccumulation'] == 3
            and {row['natural'], row['parts']} in ({1, 2}, {1, 4}, {1, 8}), 'outside GA3 regime')
    require(row['uid'] == recipe['uid'] and row['index'] == recipe['index'] and row['body'] == kernel['abi']['body']
            and row['symbol'] == recipe['symbol_sha256'] and row['release'] == kernel['release'], 'incumbent mismatch')
    require(set(arms) == {'S', 'T'}, 'need exactly S and T')
    for arm, expected in strict(row, kernel).items():
        item = arms[arm]
        require({key: value for key, value in item.items() if key != 'launches'} == expected
                and expected['mask'] == 3 and expected['mode'] == 1 and not expected['effective']
                and len(item['launches']) == 1, 'not the protected split edit')
        main, = item['launches']
        protocol.validate(row, kernel, arm, item, main, None)
        require(sha(struct.pack(f"<{len(main['raw'])}I", *main['raw'])) == main['sha'], 'packet digest')


def endpoint(row, recipe, item, graph, rates):
    cell, _ = forecast.graph_input(row, recipe, item, graph, PRODUCT)
    launch, _ = extensions.resolved_launch(cell, recipe)
    launch['warm'] = True
    main, = item['launches']
    require(cell['uso'] == 1 and launch['grid'] == main['groups'] and launch['parts'] == main['raw'][1] & 0x3fff,
            'graph vs serialized launch')
    api = backend.binding(PRODUCT)
    spec = backend.arguments(recipe, cell)
    result = api.estimate_with_pressure_clocks(*backend.native(spec, revision=PRODUCT),
                                               extensions.options(api, launch, 'all'), rates)
    require(result.grid == main['groups'] and backend.valid_cost(result.cycles), 'unsupported GA3 endpoint')
    return cell, dict(cycles=result.cycles, grid=result.grid, gsu=launch['parts'], clock_ghz=result.compute_clock_ghz,
                      l2_miss_bytes=result.l2_miss_bytes, native_fixup_cycles=result.fixup_cycles,
                      packet_sha256=main['sha'], input_sha256=sha(encode(spec)))


def predict(row, kernel, arms, *, power_cap_w):
    """The protected GA3 GSU edge defaults to native Fp; no selection, fallback, service override or refill."""
    validate(row, kernel, arms, power_cap_w)
    graph, rates, graph_hash, profile_hash = inputs()
    before, left = endpoint(row, kernel['recipe'], arms['S'], graph, rates)
    after, right = endpoint(row, kernel['recipe'], arms['T'], graph, rates)
    _, edges = bridge.paths({'GSU'}, before, after, graph)
    delta = right['cycles'] - left['cycles']
    return dict(schema='origami/gsu/1', method='Fp', regime=REGIME, case=row['id'], uid=row['uid'], body=row['body'],
                ops={arm: arms[arm]['ops'] for arm in 'ST'}, edge_ids=edges, path=PATH, aggregation='joint_once',
                graph_sha256=graph_hash, profile_sha256=profile_hash, product=PRODUCT, before=left, after=right,
                delta_cycles=delta, delta_pct=100 * delta / left['cycles'], deployment=False)


def from_files(plan, packets, case, power_cap_w, kernels=None):
    frame = parse(plan.read_bytes())
    if kernels is not None:
        raw = kernels.read_bytes()
        require('kernels' not in frame and sha(raw) == frame['kernels_sha256'], 'kernel directory drift')
        frame['kernels'] = parse(raw)
    rows = [row for row in frame['rows'] if row['id'] == case]
    require(len(rows) == 1, 'case missing or duplicated')
    row, = rows
    lines = [line for line in packets.read_text().splitlines() if line.split(maxsplit=1)[:1] == [case]]
    arms = protocol.bind(dict(rows=rows, kernels=frame['kernels']), '\n'.join(lines), resolve=strict)
    return predict(row, frame['kernels'][row['uid']], arms[case], power_cap_w=power_cap_w)
