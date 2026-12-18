#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m cov12.operands [--write]. T0's 42 residual operand/ABI files."""

import argparse
from collections import Counter

from cover11.census import sections
from eval10.census import BASE
from eval12 import history as registry
from graph_origami.evidence import ROOT, encode, parse, require, sha, verified
from perfwave9 import inventory
from perfwave9.panel import compact, save, uid_number
from sk11 import fresh
from tcov11 import boundaries, limits, releases, serial, tables

from cov12 import census, history


PIN = '1af2cc37a45'
GROUPS = {'complex': ('c32', 'c64'), 'groupabi': ('not_strided_dense',),
          'converted': ('converted_mfma_type',), 'integer': ('int8_dest',)}
SIZES = {'complex': 18, 'groupabi': 8, 'converted': 12, 'integer': 4}


def catalog(directory):
    return [[str(uid_number(item['recipe']['uid'])), item['recipe']['symbol_sha256'], item['abi']['body'],
             item['abi']['code']] for _, items, _ in directory for item in items.values()]


def reclose(directory, revisions):
    blocked, entries, manifests, proof = history.closure(revisions)
    extended = catalog(directory)
    entries.extend(extended)
    fresh.close(blocked, entries)
    proof['additions'] = dict(sha256=sha(compact(extended)), entries=len(extended))
    proof['expanded'] = registry.digest({key: blocked[key] for key in fresh.packets.KEYS})
    return blocked, entries, manifests, proof


def inspect(group, files, pinned, revisions):
    directory = [serial.read(job, by_layout) for name, by_layout in sorted(tables.groups(group).items())
                 for job in inventory.tables({name: releases.folder(name)})]
    require(len(files) == len(directory) and {header['path'] for header, _, _ in directory} == files.keys(),
            'different residual population')
    blocked, _, _, proof = reclose(directory, revisions)
    for header, items, keys in directory:
        path = header['path']
        row = files[path]
        require(header.items() <= pinned[path].items() and header['keys'] == row['keys']
                and row['source'] == header['source'], 'different original release or selector')
        before, _ = serial.scan(header, items, keys, dict(problem=set(), macro=set()))
        after, possible = serial.scan(header, items, keys, blocked)
        require(not possible and 'allocation_bound' not in before, 'inspect potential eligible pair')
        exposed, workgroup = [], Counter()
        for shape, index, reason in keys:
            item = items[index]
            rows, cols, batch, depth = shape
            problem = f'gfx942|{rows}|{cols}|{depth}|{batch}'
            if problem in blocked['problem']:
                exposed.append(problem)
            if group == 'converted':
                require(not reason and item['threads'] == 64 and item['recipe']['size']['matrixInstruction'] ==
                        [16, 16, 32, 1] and item['recipe']['size']['globalAccumulation'] == 2
                        and header['storage'] == ['Half', 'Half']
                        and set(header['inputs']) <= {'Float8_fnuz', 'BFloat8_fnuz'}, 'conversion changed')
                if serial.guard(item, blocked) == 'matrix_or_workgroup':
                    workgroup[boundaries.diagnostic(item, shape, blocked)] += 1
            else:
                require(header['dest'] == 'Int8' and header['inputs'] == ['Int8', 'Int8'], 'not integer output')
        row.update(release=header, before=before, after=after, problems_exposed=len(exposed),
                   distinct_hits=sorted(set(exposed)), secondary_workgroup_checks=workgroup)
        if group == 'integer':
            require(len(exposed) == len(keys), 'potential new i8-D problem')
            row['refusal'] = 'all original problem signatures already held or exposed'
        else:
            require(before == {'matrix_or_workgroup': row['keys']}, 'recheck 64-thread scope')
            row['refusal'] = '64-thread conversion outside protected 128/256; Half storage is not the FNUZ MAC'
    return proof


def source(group, files):
    for path, row in files.items():
        raw = (BASE / path).read_bytes()
        require(sha(raw) == row['source'], 'changed source')
        problem, _, _ = sections(raw)
        row['compute'] = problem['ComputeDataType']
        if group == 'complex':
            kind = row['first_reason'].removeprefix('unbound_')
            require(row['compute'] == problem['DataType'] == {'c32': 2, 'c64': 3}[kind], 'not complex')
            row['refusal'] = limits.REFUSED[kind]
        else:
            require(problem['GroupedGemm'], 'not a group')
            row['grouped'] = True
            row['refusal'] = limits.REFUSED['not_strided_dense']


def report(group, output):
    population = verified(census.OUTPUT, PIN)
    files = {path: dict(row, serialized_launch=None, p1_method=None, measured_delta=None)
             for path, row in parse(population)['files'].items()
             if row['first_reason'].removeprefix('unbound_') in GROUPS[group]}
    require(len(files) == SIZES[group], 'changed T0 population')
    evidence = dict(census=sha(population), eval=census.EVAL, model=census.MODEL, backend=limits.backend(),
                    guards={path: sha(verified('tools/' + path, PIN)) for path in
                            ('model12/pricing.py', 'tcov11/serial.py', 'tcov11/boundaries.py', 'tcov11/limits.py')})
    closure = None
    if group in ('converted', 'integer'):
        prior = verified(f'graph/codex-tcov11/{group}-dense.json', census.EVAL)
        evidence['prior'] = sha(prior)
        revisions = parse(output.read_bytes())['closure']['tips'] if output.exists() else history.tips()
        closure = inspect(group, files, parse(prior)['files'], revisions)
    else:
        source(group, files)
    counts = dict(files=len(files), keys=sum(entry['keys'] for entry in files.values()), bindable_files=0,
                  owners=Counter(entry['owner'] for entry in files.values()),
                  after=sum((Counter(row.get('after', {})) for row in files.values()), Counter()),
                  workgroup=sum((Counter(row.get('secondary_workgroup_checks', {})) for row in files.values()), Counter()))
    return dict(schema='cov12/operands/1', counts=counts, files=files, rows=[], registration=False,
                closure=closure, inputs=evidence, scope='Negative admission. Secondary checks do not authorize timings.')


def publish(group, write):
    output = census.OUT / f'supply-{group}.json'
    result = report(group, output)
    record = dict(schema='cov12/guard/1', id='codex-cov12-' + group, regime='P1 gfx942 304 CU static ' + group,
                  nodes=['GlobalSplitU', 'GRID_FILL', 'WORKSPACE', 'TIME'], structural_changes=[],
                  edges=['perf:SummationSplit->GRID_FILL', 'perf:GRID_FILL->TIME'],
                  ops=['require protected incumbent split pair', 'check arithmetic, launch ABI and freshness'],
                  graph_path='storage -> instruction and workgroup -> protected GSU -> Origami(T) - Origami(S)',
                  predicted_delta=None, measured_delta=None,
                  evidence=dict(supply=str(output.relative_to(ROOT)), sha256=sha(compact(result)),
                                counts=result['counts'], inputs=result['inputs']))
    save(output, compact(result), write)
    save(ROOT / 'graph/edits' / f'codex-cov12-{group}.json', encode(record), write)
    print(group, sha(compact(result)), result['counts'], flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    for name in GROUPS:
        publish(name, args.write)
