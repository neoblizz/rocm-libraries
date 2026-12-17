"""Usage: PYTHONPATH=tools:<ext>/py:<observer> python3 -m graph_origami.decompose [--write]. CPU only."""

import argparse
import math

from graph_origami import backend, extended_score, extensions, freeze
from graph_origami.evidence import GRAPH, OUT, ROOT, encode, parse, publish, require, sha, verified


TERMS = OUT / 'binding-terms.json'
SOURCES = ('decompose.py', 'observer/terms.cpp', 'observer/CMakeLists.txt', 'observer/build.sh')
TRACE = ('l2_miss_bytes', 'mall_read_bytes', 'dram_read_bytes', 'concentration')
CYCLES = ('L_main', 'L_mainloop', 'L_prologue', 'L_pgr_stall', 'L_tile_total')


def binding(tile, pgr):
    memory = {key: getattr(tile.memory, 'L_mem_' + key) for key in ('l2', 'mall', 'dram')}
    require(max(memory.values()) == tile.memory.L_mem, 'unexpected memory composition')
    winner = '+'.join(name for name, cost in memory.items() if cost == tile.memory.L_mem)
    count = tile.num_main_iters
    penalty = 1 / tile.compute_utilization if tile.compute_utilization > 1.e-9 else 1.
    compute = tile.L_compute * count * penalty
    stream = tile.memory.L_mem * count
    if not count:
        active = 'no_main'
    elif pgr <= 1 or compute == stream:
        active = 'compute+' + winner
    else:
        active = 'compute' if compute > stream else winner
    main = stream + compute if pgr <= 1 else max(stream, compute)
    total = main * tile.eff_scale + tile.L_cvt * count * penalty
    require(math.isclose(total, tile.L_main, rel_tol=1.e-14, abs_tol=1.e-10), 'inconsistent main composition')
    return dict(memory, binding=active, memory_max=winner, additive=pgr <= 1, compute=tile.L_compute * penalty,
                pgr=pgr, main_iters=count, **{key: getattr(tile, key) for key in CYCLES})


def observe(kernel, cell, frozen):
    api = backend.binding(extensions.NATIVE)
    import _graph_terms

    spec = backend.arguments(kernel, cell)
    require(sha(encode(spec)) == frozen['input_sha256'], 'changed stock inputs')
    args = backend.native(spec, revision=extensions.NATIVE)
    stock = api.compute_total_latency(*args)
    if not backend.valid_cost(stock):
        require(frozen['costs']['stock'] is None, 'changed refusal')
        return {key: dict(refusal=frozen['refusals'][key]) for key in ('stock', 'traffic', 'all')}
    require(frozen['costs']['stock'] == stock, 'stock drift')
    context = api.context_t(*args)
    baseline = api.compute_tile_latency_terms(*args)
    require(baseline.L_tile_total == api.compute_tile_latency(*args, context), 'different stock tile')
    output = {'stock': dict(binding(baseline, cell['PGR']), cycles=stock)}
    launch, flags = extensions.resolved_launch(cell, kernel)
    require((launch, flags) == (frozen['launch'], frozen['flags']), 'different native inputs')
    for method in ('traffic', 'all'):
        options = extensions.options(api, launch, method)
        try:
            result, tile = _graph_terms.observe(*args, options)
        except ValueError as error:
            require(frozen['refusals'][method] == str(error), 'different refusal')
            output[method] = dict(refusal=str(error))
            continue
        trace = extensions.observations(result, cell, method, launch)
        require(result.stock_cycles == stock and result.cycles == frozen['costs'][method]
                and trace == frozen['observables'][method], 'observer changed endpoint or estimates')
        output[method] = dict(binding(tile, cell['PGR']), cycles=result.cycles,
                              warm=launch['warm'], l2_resident=trace['l2_miss_bytes'] == 0,
                              **{key: trace[key] for key in TRACE})
    return output


def decompose(case, kernel, frozen, graph):
    result = {key: case[key] for key in ('id', 'uid', 'cohort', 'family')}
    result.update(arch=case['cell']['arch'], refusal=frozen['refusal'], before=None, after=None, delta=None)
    if case['refusal']:
        return result
    pair = backend.close(kernel, case['cell'], case['base'], case['edit'], graph, revision=extensions.NATIVE)
    for side, cell in zip(('before', 'after'), pair[:2], strict=True):
        result[side] = observe(kernel, cell, frozen[side])
    result['delta'] = {}
    for method in ('stock', 'traffic', 'all'):
        before, after = (result[side][method] for side in ('before', 'after'))
        if 'refusal' in before or 'refusal' in after:
            require(frozen['delta_pct'][method] is None, 'price on refused endpoint')
            result['delta'][method] = None
        else:
            keys = ('cycles', *CYCLES) + (() if method == 'stock' else TRACE)
            delta = {key: after[key] - before[key] for key in keys}
            require(delta['cycles'] == frozen['delta_cycles'][method], 'different signed price')
            result['delta'][method] = delta
    return result


def run(write):
    graph = parse(verified(GRAPH))
    directory = ROOT / 'tools/graph_origami'
    receipt = dict(schema='graph-origami/observer/1', native_revision=extensions.NATIVE,
                   freeze=extended_score.FROZEN, input_sha256={},
                   observer_sha256={name: sha((directory / name).read_bytes()) for name in SOURCES},
                   units='cycles; compute (edge-adjusted) and memory levels per iteration; L_* per tile; bytes per trace',
                   binding='steady state, additive if PGR <= 1; no_main if no main iterations',
                   l2_resident='zero modeled read misses, not a device observation',
                   comparison='after minus before; stock does not supply trace bytes or C')
    rows = []
    for fresh in (False, True):
        frame, forecasts, _, digest = extended_score.archive(fresh)
        receipt['input_sha256']['fresh' if fresh else 'historical'] = digest
        for case, forecast in zip(frame['rows'], forecasts, strict=True):
            kernel = None if case['refusal'] else frame['kernels'][case['uid']]
            rows.append(decompose(case, kernel, forecast, graph))
    publish(TERMS, freeze.freeze_bytes(receipt, rows), write)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    run(parser.parse_args().write)
