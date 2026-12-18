#!/usr/bin/env python3
"""Usage: tools/tcov11/disk.py tools/cover11/cpu.sh python3 -B -m tcov11.limits [--write --ledger]."""

import argparse
from collections import Counter, defaultdict
import re

from busyrate9 import predict
from graph_origami.evidence import ROOT, encode, git, parse, require, sha, verified
from perfwave9.panel import compact, save
from tcov11 import boundaries, census, fresh, release, serial, supply


EDIT = ROOT / 'graph/edits/codex-tcov11-limits.json'
PIN = '15689e3b06d'
REFUSED = {
    'f64': 'The split main bills four-byte partials, not the eight bytes required by the Double computation.',
    'c32': 'No ComplexFloat MFMA latency in the gfx942 table. No decomposition or complex reduction price.',
    'c64': 'No ComplexDouble MFMA latency in the gfx942 table. No decomposition or complex reduction price.',
    'not_strided_dense': 'GroupedGemm is not a single strided problem; no bound group roster or group launch.',
    'int8_dest': 'All problem signatures exposed; no independent test even with an i8-D ABI.',
    'converted_mfma_type': 'All 64 threads, outside C48. Half storage to FNUZ conversion is not the X4m Half MAC.',
    'auxiliary_E': 'No priced second output in either main or PostGSU; cannot assume it cancels.',
    'fp8_E': 'No priced second output or conversion to E in the split helper.',
    'fp8_amax': 'No amax reduction price or eligible C48 schedule.',
    'gradient_A': 'No supported matrix/epilogue pair. Not the verified X2g B-gradient ABI.',
    'gradient_B': 'Zero eligible after matrix, workgroup and history. Not in the X2g release.',
    'gradient_D': 'Zero eligible after schedule, matrix, stride and history. No D-gradient service.',
    'fp8_gradient_B': 'No supported dense pair. No transfer from the BF16 B-gradient ABI.',
}


def backend():
    prefix = 'shared/origami/'
    source = {path: git('show', predict.NATIVE + ':' + prefix + path) for path in (
        'include/origami/heuristics.hpp', 'include/origami/hardware.hpp', 'include/origami/types.hpp',
        'src/origami/gemm.cpp', 'src/origami/gemm_extensions.cpp')}
    heuristics, hardware, types, gemm, extensions = source.values()
    problem = types.split('struct problem_t {', 1)[1].split('\n};', 1)[0]
    require(set(re.findall(r'data_type_t (\w+)_dtype\s*=', problem)) == {'a', 'b', 'c', 'd', 'mi'}
            and not re.search(r'\b(amax|gradient|e_dtype)\b', problem, re.I), 'side-output price changed')
    table = hardware.split('{architecture_t::gfx942,', 1)[1].split('{architecture_t::gfx950,', 1)[0]
    require('matrix_instruction(16, 16, 4, data_type_t::Double)' in table
            and not re.search(r'matrix_instruction\([^)]*data_type_t::Complex', table), 'changed gfx942 table')
    require(re.search(r'EPILOGUE_WORKSPACE_BYTES_PER_ELEM\s*=\s*4;', heuristics)
            and re.search(r'const double store_elem_bytes\s*=\s*\(splitting_factor > 1\)\s*\? '
                          r'static_cast<double>\(heuristic_defaults_t::EPILOGUE_WORKSPACE_BYTES_PER_ELEM\)', gemm)
            and 'const size_t partial_width = config.workspace_size_per_elem_c' in extensions,
            'changed split workspace model')
    return dict(revision=predict.NATIVE, blobs={prefix + path: git('rev-parse', predict.NATIVE + ':' + prefix + path)
                                              for path in source}, epilogue_partial_bytes=4,
                types=['a', 'b', 'c', 'd', 'mi'], separate_fixup_uses_config_width=True)


def sources():
    entries = parse(verified(census.RESIDUAL, supply.T0))['files']
    result = {}
    for path, item in entries.items():
        name = item['class_name']
        if name not in REFUSED:
            continue
        raw = (census.prior.BASE / path).read_bytes()
        require(sha(raw) == item['source'], 'changed logic')
        facts = {key: item[key] for key in ('source', 'keys', 'class_name', 'solutions')}
        problem, solutions, _ = census.sections(raw)
        if name == 'not_strided_dense':
            require(problem['GroupedGemm'], 'non-grouped refusal')
            facts['grouped'] = True
        if name in ('c32', 'c64', 'f64'):
            dtype = {'c32': 2, 'c64': 3, 'f64': 1}[name]
            require(problem['ComputeDataType'] == problem['DataType'] == dtype, 'unexpected arithmetic')
            facts['compute_type'] = dtype
        if name == 'f64':
            states = supply.states(raw, solutions)
            modes = Counter(entry['mode'] for group in states.values() for entry in group)
            workspace = re.findall(rb'^  _WorkspaceSizePerElemC: (\d+)$', solutions, re.M)
            require(sum(modes.values()) == len(workspace) == item['solutions'] and set(workspace) == {b'8'},
                    'unexpected Double partial')
            facts.update(workspace_bytes=8, source_modes=modes)
        result[path] = facts
    return result


def diagnostics(data):
    screen = parse(verified(census.OUT / 'side-dense.json', PIN))
    ledgers, plans, pending = fresh.declared(screen['cut'])
    blocked, _ = release.joint(ledgers, plans, pending)
    by_class = defaultdict(Counter)
    for name in ('side', 'converted', 'integer'):
        directory = list(serial.directory(name))
        pool, codes = [], {}
        for _, items, _ in directory:
            for item in items.values():
                codes[item['abi']['body']] = item['abi']['code']
        local = {key: set(values) for key, values in blocked.items() if key != 'code'}
        local['body'].update(body for body, code in codes.items() if code in blocked['code'])
        fresh.augment(directory, local, codes, pool)
        for header, items, choices in directory:
            info = data['files'][header['path']]
            counts, _ = serial.scan(header, items, choices, local)
            require(counts == info['reasons'], 'diagnostic closure drift')
            for shape, index, refusal in choices:
                kernel = items[index]
                if (not refusal and serial.guard(kernel, local) == 'matrix_or_workgroup'
                        and boundaries.diagnostic(kernel, shape, local) == 'workgroup_only'):
                    rows, cols, batch, depth = shape
                    by_class[header['class_name']][f'gfx942|{rows}|{cols}|{depth}|{batch}'] += 1
    for name, total in data['totals'].items():
        require(sum(by_class[name].values()) == total['within_matrix'].get('workgroup_only', 0), 'guard drift')
    return by_class


def report():
    data = parse(verified(boundaries.TARGET, PIN))
    files = sources()
    baseline = backend()
    counterfactual = diagnostics(data)
    groups = {}
    for name, reason in REFUSED.items():
        entries = [entry for entry in files.values() if entry['class_name'] == name]
        facts = dict(files=len(entries), solutions=sum(entry['solutions'] for entry in entries),
                     keys=sum(entry['keys'] for entry in entries))
        if name in data['totals']:
            counts = data['totals'][name]
            require(all(facts[key] == counts[key] for key in ('keys', 'files')), 'different population')
            facts.update(pre_wire=counts['fresh'], problems_if_only_workgroup_ignored=counterfactual[name])
        groups[name] = dict(**facts, reason=reason, status='refused under frozen contract', measured_delta=None)
    require(len(files) == 132 and sum(item['keys'] for item in files.values()) == 54023, 'wrong small-class cut')
    return dict(schema='polymorphic-tensile/graph-v2-edit-record/1', id=EDIT.stem, status='guarded, not an experiment',
                regime='gfx942 304 CU, static protected split, unchanged C48 limits', classes=groups, files=files,
                nodes=['STORAGE', 'MAC', 'WORKGROUP', 'GROUPED_GEMM', 'GSU', 'EPILOGUE', 'WORKSPACE', 'TIME'],
                edges=['req:STORAGE->MAC', 'req:MAC->WORKGROUP', 'req:GSU->WORKSPACE', 'perf:EPILOGUE->TIME'],
                ops=[dict(op='guard split edit against launch, independent problem and service availability'),
                     dict(op='retain the incumbent where the protected edit lacks a legal test or native price')],
                graph_path='ExactLogic -> identity -> MAC -> schedule -> split -> partials -> epilogue -> TIME',
                predicted_delta=None, measured_delta=None, interpretation='Refused is not a prediction of zero.',
                evidence=dict(source=sha(census.RESIDUAL.read_bytes()), diagnostics=sha(compact(data)),
                              prior=PIN, backend=baseline))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--ledger', action='store_true')
    args = parser.parse_args()
    result = report()
    save(EDIT, encode(result), args.write)
    print(sha(encode(result)), len(result['files']))
    for name, entry in result['classes'].items():
        print(name, entry['files'], entry['keys'], len(entry.get('problems_if_only_workgroup_ignored', {})))
    if args.ledger:
        census.ledger('limits', EDIT, result['interpretation'], files=len(result['files']), native=predict.NATIVE)
