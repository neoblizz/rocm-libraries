#!/usr/bin/env python3
"""Usage: git fetch origin; tools/cover11/cpu.sh python3 -B -m cov12b.outputs [--write]. CPU only."""

import argparse
from collections import defaultdict
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest.mock import patch

from cov12b import census, checks, directory, side
from cover11 import inventory
from eval10 import strata
from eval12 import preflight
from graph_origami.evidence import ROOT, encode, parse, require, sha, verified
from perfwave9 import schedule
from perfwave9.panel import compact, save
from tcov11 import limits, releases, serial, preflight as selector


OUT = census.OUT / 'outputs.json'
EDIT = checks.EDIT / 'codex-cov12b-outputs.json'
OPEN = {'auxiliary_E', 'fp8_E'}
TENSILE = 'projects/hipblaslt/tensilelite/'
SOURCES = {
    TENSILE + 'tensilelite/SolutionStructs/Solution.py': b'OutputAmaxD requires GlobalSplitU=1',
    TENSILE + 'include/Tensile/ContractionProblemPredicates.hpp':
        b'problem.getParams().gsu() == 0 || problem.getParams().gsu() == 1',
    TENSILE + 'src/ContractionSolution.cpp': b'problemType.useBias && problemType.useGradient',
    TENSILE + 'tensilelite/KernelWriterConversion.py': b'arg.E[idxE+%d] = (%s)(accum[%d])',
    'projects/hipblaslt/library/src/amd_detail/rocblaslt/src/tensile_host.cpp': b'tensileProblem.setE(aux_type,',
    'shared/origami/include/origami/hardware.hpp': b'matrix_instruction(32, 32, 8, data_type_t::Half)',
}


def inputs():
    record = checks.inputs('side.py', 'outputs.py', 'side.sh', 'side.patch', 'side-selector.patch')
    record['backend'] = limits.backend()
    sources = {key: verified(ROOT.parent / key, directory.BASE) for key in SOURCES}
    require(all(marker in sources[key] for key, marker in SOURCES.items()), 'changed source contract')
    record['source_contract'] = {key: sha(raw) for key, raw in sources.items()}
    for key in ('tools/tcov11/prepare.sh', 'tools/tcov11/selector.patch', 'tools/tcov11/mixed.patch',
                'tools/cover11/scalar.patch', 'tools/eval10/strided.patch', 'tools/tcov11/limits.py'):
        record['pinned'][key] = sha(verified(key, directory.BASE))
    return record


def binary(stage):
    require(stage in ('selector', 'pack') and Path('/dev/null').samefile('/dev/dxg'), 'CPU mask required')
    folder = directory.DATA / ('side-' + stage)
    source, code, host = (folder / 'receipt').read_text().splitlines()
    expected = subprocess.check_output([checks.TOOLS / 'side.sh', stage, '--source']).decode().strip()
    require(source == expected and code == sha((folder / 'pack').read_bytes()) and host == selector.LOCAL_HOST
            == sha((releases.GENERATOR / 'tensilelite/libtensilelite-host.so').read_bytes()), 'different host or builder')
    return folder / 'pack', dict(source=source, binary=code, host=host)


def frame_for(frame, rows):
    return dict(extension=side.EXT, abi=side.ABI, rows=rows,
                kernels={row['uid']: frame['kernels'][row['uid']] for row in rows})


def d27(frame, executable, temporary):
    with patch.dict(preflight.WIRES, {side.EXT: side}):
        accepted, receipt = preflight.eligible(frame, side.EXT, executable, temporary)
    require(accepted == frame['rows'] and receipt['flags'] == {'11111': 2 * len(accepted)}, 'changed B4 D27 cut')
    return receipt


def packet_check(frame):
    executable, verifier = binary('selector')
    pack, builder = binary('pack')
    folders = {row['release']: releases.folder(row['release']) for row in frame['rows']}
    forward = frame_for(frame, [row for row in frame['rows'] if not row['gradient']])
    with TemporaryDirectory() as temporary:
        for name, folder in folders.items():
            (Path(temporary) / name).symlink_to(folder, target_is_directory=True)
        receipt = d27(frame, executable, temporary)
        env = dict(os.environ, LD_LIBRARY_PATH=f'{releases.GENERATOR}/tensilelite:/opt/rocm/lib:/opt/rocm/llvm/lib')
        raw = subprocess.check_output([pack, temporary], input=side.pack_input(forward), env=env)
    text = raw.decode('ascii')
    bound = side.decode(forward, text)
    writers = {row['release']: folders[row['release']] for row in forward['rows']}
    helpers = schedule.helpers(forward, text, releases=writers)
    images = {name: sha((folder / 'Kernels.so-000-gfx942.hsaco').read_bytes()) for name, folder in writers.items()}
    return dict(d27=receipt, selector=verifier, pack=builder, packets=sha(raw), images=images,
                helpers=helpers, packet_hashes={case: sha(compact(pair)) for case, pair in bound.items()})


def check_contract(table):
    source, problem = table.entry['interface'], table.problem
    inputs, outputs = source['inputs'], source['outputs']
    gradient = source['gradient']

    def token(dtype):
        name = serial.TOKEN[dtype]
        return inventory.SOURCE.get(name, name)

    bias = (outputs if gradient else inputs).get('bias')
    require(problem['useGradient'] == bool(gradient) and problem['outputAmaxD'] == ('amaxD' in outputs)
            and problem['useE'] == ('E' in (inputs if gradient else outputs))
            and (not problem['useE'] or token(problem['eType']) == (inputs if gradient else outputs)['E'])
            and token(problem['dType']) == outputs['D'] and problem['useBias'] == int(bool(bias))
            and (not bias or ([token(value) for value in problem['biasDataTypeWhiteList']] == bias
                and problem['biasSrcWhiteList'] == [{'A': 0, 'B': 1, 'D': 3, None: 3}[gradient]]))
            and problem['useScaleAB'] == source['scale_ab'] and problem['useScaleCD'] == source['scale_cd']
            and problem['useScaleAlphaVec'] == source['scale_alpha']
            and problem['activationType'].lower() == source['activation'], 'changed output contract')
    for record in table.records.values():
        guards = record['problemPredicate']['value']
        if problem['outputAmaxD']:
            size = record['sizeMapping']
            require([pred['value'] for pred in guards if pred['type'] == 'AmaxDCheck'] == [True]
                    and size['globalSplitU'] == 1 and size['globalAccumulation'] == 2
                    and size['tileProcessingStrategy'] == 'None' and token(problem['computeType']) == outputs['amaxD'],
                    'unverified amax split veto')
        if problem['useE']:
            require([pred['value'] for pred in guards if pred['type'] == 'DataTypeE'] == [problem['eType']],
                    'different DataTypeE predicate')


def reason(table, audit, row):
    name = table.entry['tranche']
    if name == 'fp8_amax':
        return 'AmaxDCheck_requires_GSU1'
    if audit['source_issue']:
        return audit['source_issue']
    if audit['hits']:
        return 'exposed'
    if not row:
        return audit['physical']
    if audit['service']:
        return audit['service']
    if name == directory.X3:
        require(table.entry['interface']['gradient'] == 'D' and audit['instruction'] == [32, 32, 2, 1],
                'wrong X3 survivor')
        return 'no_disjoint_Float_D_control'
    if name in ('gradient_A', 'gradient_B', 'fp8_gradient_B'):
        require(audit['threads'] == 64 and audit['schedule'] == 'matrix_or_workgroup', 'new B/A opportunity')
        return '64_threads_no_disjoint_B_control'
    if row['release'] in (side.HALF, side.REDUCE) or not audit['schedule']:
        return 'selector'
    return audit['schedule']


def scan(tables, blocked):
    files, kernels, rows = {}, {}, []
    support = defaultdict(set)
    for path, table in tables.items():
        name = table.entry['tranche']
        if name not in census.OUTPUTS:
            continue
        check_contract(table)
        decisions = []
        for shape, index, issue in table.choices:
            audit, row = checks.inspect(table, shape, index, issue, blocked)
            decision = reason(table, audit, row)
            audit.update(minimum_split_bytes=8 * shape[0] * shape[1] * shape[2],
                         predicate_amax=table.problem['outputAmaxD'])
            if decision == 'selector':
                kernel = side.carrier(table, row)
                require(kernels.setdefault(row['uid'], kernel) == kernel, 'ambiguous kernel directory')
                rows.append(row)
                audit.update(id=row['id'], e_type=row['auxiliary'], bias_type=row['bias_type'], activation=row['epilogue'])
                if row['gradient']:
                    decision = 'D_requires_separate_reduction_price'
                elif row['release'] in (side.HALF, side.FNUZ):
                    decision = 'E_charge_and_proof_required'
                else:
                    decision = 'no_disjoint_E_control'
            if name != 'fp8_amax' and row and not audit['hits'] and not issue:
                support[row['release']].add(row['problem'])
            decisions.append(dict(audit, reason=decision))
        files[path] = checks.file_record(table, decisions)
    require(len(files) == 98 and sum(len(item['decisions']) for item in files.values()) == 549
            and len(rows) == 31 and sum(not row['gradient'] for row in rows) == 19, 'changed side tranche')
    require({name for name, problems in support.items() if len(problems) > 1} == {side.HALF, side.FNUZ, side.REDUCE}
            and len(support[side.HALF]) == 3 and support[side.HALF] == support[side.REDUCE]
            and len(support[side.FNUZ]) == 2 and not support[side.HALF] & support[side.FNUZ]
            and support['SideFloatD'] == {'gfx942|128|128|1280|1'},
            'changed independent problem support')
    return files, dict(extension=side.EXT, abi=side.ABI, rows=rows, kernels=kernels), {
        name: sorted(values) for name, values in support.items()}


def report(revisions):
    tables, aliases = directory.catalog()
    blocked, _, closure = checks.close(revisions, aliases)
    files, frame, support = scan(tables, blocked)
    return dict(schema='cov12b/outputs/1', registration=False, files=files, counts=checks.summary(files),
                inputs=inputs(), closure=closure, diagnostic=frame, preflight=packet_check(frame),
                non_amax_problems_before_schedule=support, logical_cap=strata.SPACE, padded_cap=strata.PREFERENCE,
                scope='Selector and CPU packet diagnostics only. No registrations, price guesses or live dispatches.')


def publish(write):
    revisions = checks.tips() if write else parse(OUT.read_bytes())['closure']['tips']
    screen = report(revisions)
    raw = compact(screen)
    save(OUT, raw, write)
    edit = dict(schema='cov12b/screen/1', id=EDIT.stem, regime='gfx942 304 CU, 750 W, batch 1', structural_changes=[],
                ops=['bind typed auxiliary strides and bias roles', 'guard split, E writer and gradient service'],
                nodes=['GlobalSplitU', 'WORKSPACE', 'EPILOGUE', 'POSTGSU', 'TIME'],
                edges=['req:GSU->WORKSPACE', 'perf:EPILOGUE->TIME'], graph_path='GSU -> owner of E -> service -> TIME',
                predicted_delta=None, measured_delta=None, evidence=dict(screen=sha(raw), inputs=screen['inputs'],
                closure=screen['closure']['closed'], counts=screen['counts'], d27=screen['preflight']['d27']))
    save(EDIT, encode(edit), write)
    print(sha(raw), screen['counts'], screen['closure']['closed'], screen['preflight']['d27']['flags'])
    for name in sorted(set(census.OUTPUTS) - OPEN):
        files = {path: doc for path, doc in screen['files'].items() if doc['tranche'] == name}
        tranche = dict(schema='cov12b/supply/1', files=files, extension=None, rows=[], counts=checks.summary(files),
                       closure=screen['closure'], registration=False, inputs=dict(screen['inputs'], screen=sha(raw)))
        checks.emit(name, tranche, ['guard auxiliary or reduction ABI', 'refuse unsupported split or side service'], write)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--write', action='store_true')
    publish(cli.parse_args().write)
