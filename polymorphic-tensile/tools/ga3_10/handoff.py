#!/usr/bin/env python3
"""Usage: bash tools/ga3_10/handoff.sh ISOLATED_BUILD PRODUCT_COMMIT [--write]. Post-release parity, not a forecast."""

import argparse
from collections import Counter

from busyrate9 import reduction
from ga3_10 import confirm, library, released
from graph_origami import backend, extensions
from graph_origami.evidence import GRAPH, ROOT, encode, git, parse, publish, require, sha, verified
from perfwave9 import forecast


RECORD = ROOT / 'graph/edits/codex-ga3-10-handoff.json'
TREES = ['7088336fa7b57d38489a2f19bf2dbc7f3ee0cbfa', 'ef661295b204bbe7fcc3259bff74299af039edbc']
LABELS = '9226e39de215721941f4821c6358ebed8fdad55d'


def parity(panel, revision, api, profiles, graph):
    if panel == 'G':
        frame, held, bills = released.confirmation()
        bound, images, _ = confirm.material(held['peer'])
    else:
        frame, held, bills = released.transfer()
        bound, images, _ = library.material()
    require(frame == bound and held['methods'] == confirm.METHODS, 'unregistered launch')
    endpoints, matches = Counter(), []
    for row in frame['rows']:
        if row['ga'] != 3:
            continue
        case = row['id']
        recipe = frame['kernels'][row['uid']]['recipe']
        for arm, item in images[case].items():
            cycles = held['rows'][case]['cycles'][arm]
            bill = bills[case][arm]
            cell, _ = forecast.graph_input(row, recipe, item, graph, revision)
            spec = backend.arguments(recipe, cell)
            launch, _ = extensions.resolved_launch(cell, recipe)
            launch['warm'] = True
            main, = item['launches']
            require(sha(encode(spec)) == bill['input_sha256'] and bill['packet_sha256'] == [main['sha']]
                    and launch['grid'] == main['groups'] and launch['parts'] == item['gsu'], 'different input')
            inputs = backend.native(spec, revision=revision)
            options = extensions.options(api, launch, 'all')
            pressure = api.estimate_with_pressure_clocks(*inputs, options, profiles)
            options.compute_clocks_ghz = profiles[0]
            fixed = api.estimate_with_mechanisms(*inputs, options)
            require(pressure.stock_cycles == fixed.stock_cycles == cycles[0] == api.compute_total_latency(*inputs)
                    and pressure.cycles == cycles[3] and fixed.cycles == cycles[2]
                    and fixed.compute_clock_ghz == bill['f1']['clock'] and pressure.compute_clock_ghz == bill['f2']['clock']
                    and pressure.grid == fixed.grid == main['groups'] and pressure.partial_bytes == fixed.partial_bytes
                    and pressure.l2_miss_bytes == fixed.l2_miss_bytes == bill['misses']
                    and pressure.fixup_cycles == fixed.fixup_cycles, f'not equivalent: {panel} {case} {arm}')
            endpoints[row['cell']['dtype']] += 1
            matches.append([case, arm, main['sha'], fixed.cycles, pressure.cycles, pressure.compute_clock_ghz])
    require(len(matches) == {'G': 1512, 'L': 1886}[panel], 'missing GA3 launch')
    return dict(endpoints=endpoints, checked=len(matches), matches_sha256=sha(encode(matches)),
                components_sha256=held['components_sha256'])


def replay(revision):
    require([git('rev-parse', f'{revision}:{tree}') for tree in backend.TREES] == TREES, 'not the pressure handoff')
    api = backend.binding(revision)
    profiles = [row['ghz'] for row in reduction.profiles()[2]]
    graph = parse((ROOT / GRAPH).read_bytes())
    checks, evidence = {}, {}
    for panel in ('G', 'L'):
        checks[panel] = parity(panel, revision, api, profiles, graph)
        path = f'graph/edits/codex-ga3-10-{panel.lower()}.json'
        result = parse(verified(path, LABELS))
        measured = result['tests']['overall']['paired']['Fp minus F0']
        evidence[panel] = dict(path=path, forecast=result['evidence']['forecast'],
                               measured=result['measured_delta'], primary=measured)
    return dict(schema='ga3-10/handoff/1', status='Opt-in host-only parity after release; no new forecast',
                regime='gfx942 static GA3, warm, USO, batch 1, resolved grid/mapping, 750 W profiles',
                nodes=['GRID_FILL', 'L2_MISS_BYTES', 'TIME'], edges=['perf:GRID_FILL->TIME', 'perf:L2_MISS_BYTES->TIME'],
                ops=['replace fill-only compute clock with pressure x grid interpolation, retain native post'],
                structural_changes=[], predicted_delta='G and L frozen Fp slots: same incumbent split edit T vs S',
                measured_delta=evidence, equivalence=checks, source_trees=dict(zip(backend.TREES, TREES, strict=True)),
                cost='Caller supplies 16 doubles. Reuse warm trace; no extra kernel, workspace, packing or selection.',
                limitation='No enablement. Endpoint clock levels do not validate predicted clock changes. No refill.',
                decisions='graph/edits/codex-ga3-10-{g,l}.json:qualified', deployment=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    result = replay(args.revision)
    publish(RECORD, encode(result), args.write)
    print(result['equivalence'])
