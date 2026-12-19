#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m cov12b.unreleased [--write]. CPU D27, no registration."""

import argparse
from collections import Counter
from math import prod
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest.mock import patch

from cov12b import census, checks, directory, fnuz
from eval12 import preflight
from graph_origami.evidence import encode, parse, require, sha
from perfwave9 import schedule
from perfwave9.panel import compact, save
from tcov11 import preflight as selector, releases


OUT = census.OUT / 'unreleased.json'
EDIT = checks.EDIT / 'codex-cov12b-unreleased.json'
OPEN = {'unreleased_multiple_key_guards', 'unreleased_allocation_bound'}


def binary(name):
    require(Path('/dev/null').samefile('/dev/dxg'), 'mask device first')
    folder = directory.DATA / name
    source, code, host = (folder / 'receipt').read_text().splitlines()
    expected = subprocess.check_output([checks.TOOLS / 'prepare.sh', name, '--source']).decode().strip()
    require(expected == source and sha((folder / 'pack').read_bytes()) == code and host == selector.LOCAL_HOST
            == sha((releases.GENERATOR / 'tensilelite/libtensilelite-host.so').read_bytes()), 'changed CPU host or probe')
    return folder / 'pack', dict(source=source, binary=code, host=host)


def packet_check(frame):
    executable, verifier = binary('selector')
    pack, builder = binary('pack')
    folders = {row['release']: releases.folder(row['release']) for row in frame['rows']}
    with TemporaryDirectory() as temporary:
        for name, folder in folders.items():
            (Path(temporary) / name).symlink_to(folder, target_is_directory=True)
        with patch.dict(preflight.WIRES, {fnuz.EXT: fnuz}):
            accepted, d27 = preflight.eligible(frame, fnuz.EXT, executable, temporary)
        require(accepted == frame['rows'], 'different D27 cut; do not issue prior offer')
        env = dict(os.environ, LD_LIBRARY_PATH=f'{releases.GENERATOR}/tensilelite:/opt/rocm/lib:/opt/rocm/llvm/lib')
        raw = subprocess.check_output([pack, temporary], input=fnuz.pack_input(frame), env=env)
    text = raw.decode('ascii')
    bound = fnuz.decode(frame, text)
    helpers = schedule.helpers(frame, text, releases=folders)
    hashes = {case: sha(compact(pair)) for case, pair in bound.items()}
    images = {name: sha((folder / 'Kernels.so-000-gfx942.hsaco').read_bytes()) for name, folder in folders.items()}
    return dict(d27=d27, selector=verifier, pack=builder, packets=sha(raw), helpers=helpers, images=images,
                packet_hashes=hashes)


def classify(audit, item, row):
    matrix = audit['instruction']
    if matrix[-1] == 4:
        tile = audit['matrix_tile']
        require(matrix == [16, 16, 4, 4] and item['threads'] == 64 and item['compute_inputs'] == ['Half', 'Half']
                and all(not (extent % width) for extent, width in zip(tile, matrix[:3], strict=True))
                and not prod(tile) % prod(matrix), 'unexpected four-block accounting')
        audit['per_unroll'] = dict(serialized=prod(tile) // prod(matrix),
                                   origami_dim3=prod(tile) // prod(matrix[:3]))
        return 'four_block_mixed_MAC'
    if audit['source_issue']:
        return audit['source_issue']
    if audit['physical'] == 'batch':
        return 'batch'
    if audit['schedule'] == 'bias_type':
        epilogue = item['recipe']['epilogue']
        audit.update(allowed_bias=epilogue['bias_types'], dest=item['recipe']['types']['d'])
        return 'bias_type'
    if audit['schedule'] == 'split_schedule':
        if audit['ga'] == 3 and item['dtype'] != item['dtypeB']:
            return 'mixed_GA3_no_P1'
        if audit['ga'] == 2 and audit['gsu'] > 2:
            return 'fixed_GA2_not_two'
        require(audit['hits'] or not row, 'new fixed split needs packet proof')
    if audit['hits']:
        return 'exposed'
    if not row:
        return audit['physical']
    if audit['service']:
        return audit['service']
    if audit['schedule'] and not (audit['schedule'] == 'unsupported_schedule' and
                                  audit['xcc'][1] in (0, 304) and fnuz.only_group(item)):
        return audit['schedule']
    return 'packet'


def scan(tables, blocked):
    files, kernels, rows = {}, {}, []
    for path, table in tables.items():
        if not table.entry['tranche'].startswith('unreleased_'):
            continue
        decisions = []
        for shape, index, issue in table.choices:
            audit, row = checks.inspect(table, shape, index, issue, blocked)
            reason = classify(audit, table.items[index], row)
            if reason == 'packet':
                kernel = fnuz.carrier(table, row)
                require(row['uid'] not in kernels, 'repeated diagnostic UID')
                kernels[row['uid']] = kernel
                rows.append(row)
                audit['id'] = row['id']
                reason = {fnuz.ZERO_GROUP: 'zero_XCC_group_unpriced', fnuz.BARE: 'no_disjoint_plain_control',
                          fnuz.AB: 'ab_proof_required', fnuz.FULL: 'full_proof_required'}[fnuz.kind(kernel)]
            decisions.append(dict(audit, reason=reason))
        files[path] = checks.file_record(table, decisions)
    require(len(files) == 47 and sum(len(item['decisions']) for item in files.values()) == 311, 'wrong T0 tranche')
    require(Counter(map(fnuz.kind, kernels.values())) == {fnuz.BARE: 1, fnuz.ZERO_GROUP: 2, fnuz.AB: 2, fnuz.FULL: 1},
            'changed Equality leads')
    return files, dict(rows=rows, kernels=kernels, extension=fnuz.EXT, abi=fnuz.ABI)


def run(revisions):
    tables, aliases = directory.catalog()
    blocked, _, closure = checks.close(revisions, aliases)
    files, frame = scan(tables, blocked)
    proof = packet_check(frame)
    inputs = checks.inputs('unreleased.py', 'prepare.sh', 'fnuz.patch', 'fnuz.py')
    return dict(schema='cov12b/unreleased/1', files=files, counts=checks.summary(files), closure=closure,
                inputs=inputs, preflight=proof, diagnostic=frame, registration=False,
                scope='No offer. Both endpoints CPU only. Split and nominal P1 route are not proof of ABI.'), aliases


def publish(write):
    revisions = checks.tips() if write else parse(OUT.read_bytes())['closure']['tips']
    report, aliases = run(revisions)
    raw = compact(report)
    save(checks.ALIASES, compact(aliases), write)
    save(OUT, raw, write)
    record = dict(schema='cov12b/screen/1', id='codex-cov12b-unreleased', regime='gfx942 304 CU 750 W USO1',
                  ops=['bind serialized fixed split, MI blocks and XCC group', 'gate by D18 and both predicates'],
                  nodes=['GlobalSplitU', 'GRID_FILL', 'WORKSPACE', 'TIME'], structural_changes=[],
                  edges=['perf:SummationSplit->GRID_FILL', 'perf:GRID_FILL->TIME'],
                  graph_path='exact incumbent -> split and ABI reachability -> Origami(T) - Origami(S) if released',
                  predicted_delta=None, measured_delta=None,
                  evidence=dict(screen=sha(raw), counts=report['counts'], inputs=report['inputs'],
                                closure=report['closure']['closed'], selector=report['preflight']['d27']))
    save(EDIT, encode(record), write)
    print(sha(raw), report['counts'], report['preflight']['d27']['flags'], flush=True)
    names = {item['tranche'] for item in report['files'].values()}
    for name in sorted(names - OPEN):
        files = {path: item for path, item in report['files'].items() if item['tranche'] == name}
        require(not any('id' in decision for item in files.values() for decision in item['decisions']),
                'cannot discard a D27 lead')
        receipt = dict(schema='cov12b/supply/1', extension=None, files=files, rows=[], counts=checks.summary(files),
                       inputs=dict(report['inputs'], screen=sha(raw)), closure=report['closure'], registration=False)
        checks.emit(name, receipt, ['guard exact split edit', 'refuse outside P1 or the bound ABI'], write)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--write', action='store_true')
    publish(cli.parse_args().write)
