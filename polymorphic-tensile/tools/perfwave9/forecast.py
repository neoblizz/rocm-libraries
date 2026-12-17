#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:$HOME/pt-data/codex-splitx/ext/py python3 -B -m perfwave9.forecast [--cohort AB|C] [--write]"""

import argparse
from collections import Counter
import hashlib
import math
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from graph_origami import backend, extensions
from graph_origami.evidence import BASE, GRAPH, ROOT, parse, require, sha
from perfwave9.inventory import DATA, OUT
from perfwave9.panel import compact, save
from perfwave9.protocol import C_DIGEST, EDITS, PANEL_DIGEST, bind, plan
from splitx.forecast import runtime


NATIVE = extensions.NATIVE
PRICES = OUT / 'prices.json'
METHODS = ('stock', 'ext', 'zero')
PREVIOUS = Path.home() / 'pt-data/codex-splitx'
SU0 = 'remove_node(StaggerU); set(StaggerUMapping=0,strideShift=0)'
AB_REVISION = 'ca39d019f5b3c53297c1f0fa0cd43145e2bc18fb'
AB_CORE = '3aabb1a4cf4d4a9067d1196eab24e553c7264665'
GRAPH_PATHS = {
    'su0': 'StaggerU->SU_eff->K_START_SPREAD->TIME',
    'uso1': 'USO1->StaggerU=0->SU_eff->K_START_SPREAD->TIME',
    'uso2': 'USO2->StaggerUMapping=0+start_cap->K_START_SPREAD->TIME',
    'gsu': 'GlobalSplitU->grid+split K loops+partials+reduction->TIME',
    'gsu_strict': 'USO1;GlobalSplitU->grid+split K loops+partials+reduction->TIME',
    'repair': 'WorkGroupMapping->SHARED_OPERAND_REUSE->TIME',
}


def graph_input(row, kernel, item, graph, revision):
    _, closed, _, trace = backend.close(kernel, row['cell'], '', item['ops'], graph, revision=revision)
    size = kernel['size']
    word = item['control']
    require(closed['GSU'] == word & 0x3fff == item['gsu'] and closed['SU'] == word >> 16 & 255
            and closed['mapping'] == word >> 29 and closed['shift'] == word >> 24 & 31
            and closed['GSUC'] == (word >> 15 & 1) and closed['GSUWGMRR'] == (word >> 14 & 1)
            and closed['GA'] == row['ga'] and closed['WGM'] == item['traversal'] & 65535
            and size['workGroupMappingXCC'] == (item['traversal'] >> 16 & 63), 'packet vs graph')
    return closed, trace


def independent(lane, *args):
    core_dir = Path(backend.core.__file__).resolve().parent
    env = dict(os.environ, PYTHONPATH=f'{core_dir}:tools:{PREVIOUS}/stock/py', HIP_VISIBLE_DEVICES='-1')
    return parse(subprocess.check_output([sys.executable, '-B', '-m', lane, '--stock', *args], env=env, cwd=ROOT))


def graph_blob():
    raw = Path(backend.core.__file__).read_bytes()
    return hashlib.sha1(f'blob {len(raw)}\0'.encode() + raw).hexdigest()


def replay_ab():
    with TemporaryDirectory() as scratch:
        before = subprocess.check_output(['git', 'show', AB_REVISION + ':polymorphic-tensile/tools/graph_core.py'],
                                         cwd=ROOT)
        tools = Path(scratch) / 'tools'
        tools.mkdir()
        (tools / 'graph_core.py').write_bytes(before)
        (tools.parent / 'graph').symlink_to(ROOT / 'graph', target_is_directory=True)
        env = dict(os.environ, PYTHONPATH=f"{tools}:{os.environ['PYTHONPATH']}")
        subprocess.run([sys.executable, '-B', '-m', 'perfwave9.forecast', '--pinned', *sys.argv[1:]],
                       env=env, cwd=ROOT, check=True)


def native(kernel, cell, control, launch):
    api = backend.binding(NATIVE)
    spec = backend.arguments(kernel, cell)
    require(sha(backend.encode(spec)) == control['input_sha256'], 'stock/native input drift')
    inputs = backend.native(spec, revision=NATIVE)
    unmodified = api.estimate_with_mechanisms(*inputs, api.mechanisms_t())
    require(unmodified.cycles == unmodified.stock_cycles == api.compute_total_latency(*inputs)
            == control['cycles'] and backend.valid_cost(unmodified.cycles), 'stock drift')
    result = api.estimate_with_mechanisms(*inputs, extensions.options(api, launch, 'all'))
    require(result.stock_cycles == unmodified.cycles and backend.valid_cost(result.cycles), 'extension refused')
    evidence = extensions.observations(result, cell, 'all', launch)
    return [unmodified.cycles, result.cycles], evidence


def endpoint(row, kernel, item, graph, control):
    cell, trace = graph_input(row, kernel, item, graph, NATIVE)
    launch, flags = extensions.resolved_launch(cell, kernel)
    launch['warm'] = True
    if launch['stagger']['staggerU'] != item['effective']:
        require(cell['K'] // cell['DU'] % cell['GSU'] and launch['stagger']['staggerU'] < item['effective'],
                'unexpected split-loop clamp')
        flags.append('longest_split_proxy')
        launch['stagger']['staggerU'] = item['effective']
    require(launch['grid'] == row['tiles'] * item['gsu'] and not launch['dynamic'] and not launch['work_stealing'],
            'launch grid')
    cycles, evidence = native(kernel, cell, control, launch)
    return cycles, flags, [trace, control, launch, evidence]


def delta(left, right):
    result = [100. * (new - old) / old for old, new in zip(left, right, strict=True)] + [0.]
    require(all(math.isfinite(value) and value > -100 for value in result), 'invalid price')
    return result


def contrast(cycles, base, edit, repair):
    result = dict(edit=delta(cycles[base], cycles[edit]))
    if repair in cycles:
        result.update(repaired=delta(cycles[base], cycles[repair]), incremental=delta(cycles[edit], cycles[repair]))
    return result


def calculate(stock_only=False, cohort='AB'):
    frame = plan(cohort)
    text = (DATA / ('packed.tsv' if cohort == 'AB' else 'c-packed.tsv')).read_text()
    endpoints = bind(frame, text)
    graph = parse((ROOT / GRAPH).read_bytes())
    stock = {} if stock_only else independent('perfwave9.forecast', '--cohort', cohort)
    flags = Counter()
    forecasts = {}
    for row in frame['rows']:
        case = row['id']
        kernel = frame['kernels'][row['uid']]['recipe']
        terms = dict(endpoints[case])
        for arm, source in (('X', 'S'), ('Y', 'R')):
            if source in terms:
                width = terms[source]['wgm']
                terms[arm] = dict(terms[source], ops=SU0 + (f'; set(WorkGroupMapping={width})' if width else ''))
        if stock_only:
            forecasts[case] = {arm: backend.endpoint(kernel, graph_input(row, kernel, item, graph, BASE)[0])
                               for arm, item in terms.items()}
            continue
        cycles, details, warnings = {}, {}, {}
        for arm, item in terms.items():
            control = stock['rows'][case][arm]
            cycles[arm], concerns, details[arm] = endpoint(row, kernel, item, graph, control)
            if concerns:
                warnings[arm] = concerns
            flags.update(concerns)
            flags.update('stock:' + tag for tag in control['launch']['flags'])
        edits = {key: contrast(cycles, *('AXY' if key == 'su0' else arms)) for key, arms in EDITS.items()}
        forecasts[case] = dict(cycles=cycles, delta_pct=edits, flags=warnings,
                               diagnostics_sha256=sha(compact(details)))
    if stock_only:
        return dict(build=runtime(BASE), rows=forecasts)
    return dict(schema='perfwave9/prices/1', plan_sha256=PANEL_DIGEST if cohort == 'AB' else C_DIGEST,
                packets_sha256=sha(text.encode()),
                stock=stock['build'], native=runtime(NATIVE), ordered_methods=METHODS, graph_paths=GRAPH_PATHS,
                graph_sha256=sha((ROOT / GRAPH).read_bytes()), constants_sha256=extensions.constants()[1],
                zero_pct=0., flags=flags, arms=EDITS, su0_logical='AXY', rows=forecasts)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock', action='store_true')
    parser.add_argument('--pinned', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('--cohort', choices=('AB', 'C'), default='AB')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    if args.cohort == 'AB' and graph_blob() != AB_CORE:
        require(not args.pinned, 'historical graph engine did not load')
        replay_ab()
        raise SystemExit(0)
    result = calculate(args.stock, args.cohort)
    if args.stock:
        sys.stdout.buffer.write(compact(result))
    else:
        raw = compact(result)
        print(sha(raw), len(raw), result['flags'])
        save(PRICES if args.cohort == 'AB' else DATA / 'c-prices.json', raw, args.write)
