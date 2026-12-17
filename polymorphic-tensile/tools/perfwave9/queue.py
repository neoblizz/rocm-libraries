#!/usr/bin/env python3
"""Usage: tools/perfwave9/queue.sh GENERATOR_BUILD NEW_DIR [JOBS] [--trial]"""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
import os
from pathlib import Path
import re

import yaml

import feature_enable_p2 as prior
from graph_origami.evidence import parse, require, sha, unique
from perfwave9.inventory import FAMILY
from perfwave9.panel import PLAN, compact


class FlatDumper(yaml.CSafeDumper):
    def ignore_aliases(self, data):
        return True


def codegen(document, variant, source, isa, assembler):
    from emit_test_helpers import emit_asm
    from tensilelite.SolutionIdGen import encode_solution_uid

    state = prior.edited_state(source, variant)
    uid = encode_solution_uid(int(sha(compact(['pw9', source['SolutionUID'], variant]))[:16], 16))
    state['SolutionUID'] = uid
    config = prior.fe.edited_params(state, document['ProblemType'], None)
    try:
        solution, assembly = emit_asm(isa, assembler, config)
    except Exception as error:
        return None, dict(reason='emit:' + type(error).__name__, detail=sha(str(error).encode()))
    if not assembly or not solution['Valid']:
        return None, dict(reason='invalid', detail=sha(str(solution.get('RejectReason')).encode()))
    policy = tuple(solution[key] for key in ('TileProcessingStrategy', 'WorkAssignment', 'WorkQueueStealing'))
    if policy != ('StreamK', 'DynamicWorkQueue', int(variant == 'sk4_ws')):
        return None, dict(reason='policy')
    if any(solution[key] for key in ('GlobalSplitU', 'StreamKAtomic', 'DebugStreamK', 'PrefetchAcrossPersistent')):
        return None, dict(reason='closure')
    error = prior._assemble(assembly, 'gfx942')
    if error:
        return None, dict(reason='assembler', detail=sha(str(error).encode()))
    symbol, = re.findall(r'^\s*\.globl\s+(\S+)', assembly, re.M)
    return state, dict(uid=uid, symbol=sha(symbol.encode()), occupancy=solution['CUOccupancy'],
                       threads=solution['NumThreads'], **prior.fe.kernel_cost(assembly))


def prepare(job):
    filename, records, target = job
    prior.fe._setup_generator_paths()
    from toolchain_test_helpers import shared_assembler, shared_full_isa_info_map
    from tensilelite.LibraryIO import fillSolutionDefaults

    isa, assembler = shared_full_isa_info_map(), shared_assembler()
    raw, tail = (FAMILY / 'GridBased' / filename).read_bytes().split(b'\nExactLogic:', 1)
    footer = re.search(rb'^[A-Za-z].*', tail, re.M | re.S)
    document = yaml.load(raw + b'\n' + (footer[0] if footer else b''), Loader=yaml.CSafeLoader)
    defaults = document.pop('DefaultSolution')
    states = unique((item['SolutionIndex'], item) for item in document.pop('Solutions'))
    prepared, exact, witnesses = [], [], {}
    for row, index in records:
        base = fillSolutionDefaults(dict(states[index]), dict(defaults))
        require(row['uid'] == base['SolutionUID'], 'changed source incumbent')
        edits = {}
        evidence = witnesses[row['id']] = {}
        for arm, variant in [('Q', 'sk4'), ('S', 'sk4_ws')]:
            state, evidence[arm] = codegen(document, variant, base, isa, assembler)
            if state is not None:
                edits[arm] = state
        if edits:
            cell = row['cell']
            exact.append([[cell['M'], cell['N'], 1, cell['K']], [len(prepared), 1.0]])
            evidence['A'] = dict(uid=row['uid'], symbol=row['symbol'])
            for arm, state in [('A', base), *edits.items()]:
                state['SolutionIndex'] = len(prepared)
                evidence[arm]['local'] = len(prepared)
                prepared.append(state)
    if prepared:
        document.update(DefaultSolution={}, Solutions=prepared, ExactLogic=exact)
        image = yaml.dump(document, Dumper=FlatDumper, sort_keys=False, default_flow_style=None, width=1 << 20)
        (target / filename).write_text(image)
    (target.parent / (filename + '.json')).write_bytes(compact(witnesses))
    summary = Counter(record.get('reason', 'accepted') for pair in witnesses.values() for record in pair.values())
    print(filename, summary, flush=True)
    return witnesses


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('target', type=Path)
    parser.add_argument('jobs', type=int)
    parser.add_argument('--trial', action='store_true')
    args = parser.parse_args()
    require(os.environ['HIP_VISIBLE_DEVICES'] == '-1', 'CPU only')
    frame = parse(PLAN.read_bytes())
    groups = defaultdict(list)
    folder = args.target / 'library/aquavanjaram/gfx942/GridBased'
    folder.mkdir(parents=True)
    for row in frame['rows']:
        item = frame['kernels'][row['uid']]
        groups[item['filename']].append((row, item['logic_index']))
    tasks = [(name, records[:1] if args.trial else records, folder) for name, records in sorted(groups.items())]
    if args.trial:
        tasks = tasks[:3]
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        report = unique((key, result) for group in pool.map(prepare, tasks) for key, result in group.items())
    (args.target / 'assembly.json').write_bytes(compact(report))


if __name__ == '__main__':
    main()
