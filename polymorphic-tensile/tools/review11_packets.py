#!/usr/bin/env python3
"""Usage: python3 -B tools/review11_packets.py [JOBS_COMMIT [panel]] (offline; default A)."""

from collections import Counter, defaultdict
import json
from math import ceil, gcd
from pathlib import Path
from struct import unpack
import sys

from review9_clock import blob, require, sha
from review9_panel import encoded, unpack_plan
from review10_gate import batch, opening


def blind(revision, prefix, attempt, rows, work, jobs):
    receipt = json.loads(blob(revision, prefix + 'gate.json'))
    owner = prefix.split('/')[1].removeprefix('codex-')
    folder = Path.home() / 'pt-data' / ('codex-' + owner) / attempt
    if 'chunks' in receipt['run']:
        chunks = receipt['run']['chunks']
        require(len(chunks) == 2 and set(folder.iterdir()) == {folder / 'part0', folder / 'part1'}, 'gate pieces')
        for part, run in enumerate(chunks):
            segment = f'part{part}'
            keys = sorted(rows)[part::2]
            batches = {name.split('/', 1)[1]: record for name, record in receipt['batches'].items()
                       if name.startswith(segment + '/')}
            require(run['commit'] == receipt['run']['commit'], 'changed acquisition pin')
            verify(folder / segment, {case: rows[case] for case in keys}, work, jobs, revision, prefix,
                   dict(receipt, rows={case: receipt['rows'][case] for case in keys}, batches=batches, run=run))
        require(rows.keys() == receipt['rows'].keys() and all(name.startswith(('part0/', 'part1/'))
                for name in receipt['batches']), 'gate population drift')
    else:
        verify(folder, rows, work, jobs, revision, prefix, receipt)


def verify(folder, rows, work, jobs, revision, prefix, receipt):
    runs = json.loads((folder / 'run.json').read_bytes())
    require(runs == receipt['run'] and not any(runs['codes']) and sha(jobs) == runs['jobs_sha256'] and
            blob(runs['commit'], prefix + 'jobs.json') == jobs, 'wrong jobs or incomplete run')
    for meta in (runs['before'], runs['after']):
        require(meta['power_cap_w'] == [750] * 8 and meta['skus'] == [meta['sku']] * 8 and meta['clocks'], 'pool')
    gates, batches = {}, {}
    for path in sorted(folder.glob('gpu*-*.json')):
        info, lines = batch(path)
        require(not info['replicate'] and not {'started', 'finished'}.intersection(info) and
                next(lines) == receipt['device'] and receipt['device'].startswith('DEVICE gfx942 304 '), path.stem)
        batches[path.stem] = dict(sha256=sha(path.read_bytes()), stdout=info['stdout_sha256'])
        for case in info['cases']:
            require(case not in gates and info['release'] == rows[case]['release'], case)
            evidence = opening(lines, case, work['jobs'][case])
            for arm, field in [('S', 'natural'), ('T', 'parts')]:
                row = rows[case]
                if row['ga'] == 4:
                    helper = 8 if arm == 'S' and row['kind'] == 'parallel' else 0
                else:
                    helper = 8 if row['ga'] == 2 and row[field] > 1 else 0
                require(next(lines) == f'CALLS {arm} 8 {helper}', case)
            require(next(lines) == 'END ' + case, case)
            gates[case] = dict(gates=evidence, gpu=info['gpu'], failed=[], pairs={})
        require(next(lines, None) is None, 'unexpected timing or extra rows')
    require(gates.keys() == rows.keys() and receipt['rows'] == gates and batches == receipt['batches']
            and not receipt['replicates'] and not (folder / 'abort').exists(), 'receipt mismatch')
    devices = Counter(item['gpu'] for item in gates.values())
    for gpu in devices:
        status = json.loads((folder / f'exit{gpu}.json').read_bytes())
        require(status['kfd_idle'] and (folder / f'ready{gpu}').exists(), 'missing barrier')
    print(revision, folder.name, len(batches), 'batches', 8 * len(gates), 'gates', devices)


def audit(revision='5a2de7075d4', panel='A', attempt=None):
    proof = panel.startswith('x')
    group = 'cover11' if proof else 'eval11'
    if panel.startswith('x3'):
        group = 'xcov11'
    if panel.startswith('x4'):
        group = 'codex-tcov11'
    prefix = 'graph/' + group + '/' + panel.lower() + '-'
    raw, packets, jobs = [blob(revision, prefix + suffix) for suffix in ('plan.json', 'packets.tsv', 'jobs.json')]
    kernels = None if proof else blob(revision, prefix + 'kernels.json')
    frame, work = unpack_plan(raw, kernels), json.loads(jobs)
    rows = {row['id']: row for row in frame['rows']}
    require(len(rows) == len(frame['rows']) and rows.keys() == work['jobs'].keys() and
            sha(raw) == work['plan_sha256'], 'jobs')
    if not proof:
        require((work['blocks'], work['warm'], work['hot']) == (8, 4, 48), 'protocol')
    images = {}
    for line in packets.decode().splitlines():
        case, arm, natural, split, helper, space, groups, width, symbol, image = line.split()
        row = rows[case]
        kernel = frame['kernels'][row['uid']]
        cell, size = row['cell'], kernel['recipe']['size']
        height, cols, batch, depth = (cell[field] for field in ('M', 'N', 'batch', 'K'))
        tiles = ceil(height / cell['MT0']) * ceil(cols / cell['MT1']) * batch
        parts = row['natural'] if arm == 'S' else row['parts']
        padded = 4 * tiles * cell['MT0'] * cell['MT1'] * parts if parts > 1 else 0
        gradient = row.get('gradient') == 'B'
        if gradient:
            require(row['ga'] == 2 and batch == 1 and row['layout'] == 'NT' and row['out'] == 'bf16' and
                    parts in (1, 2) and row['bias_bytes'] == 2 * cols and row['bias_workspace'] == 8 * cols, case)
            if parts > 1:
                padded += 8 * cols
        require(tiles == row['tiles'] and row['ga'] == size['globalAccumulation'] and
                (int(natural), int(split), int(space)) == (row['natural'], parts, padded), case)
        binary = bytes.fromhex(image)
        words = unpack(f'<{len(binary) // 4}I', binary)
        integer = row['out'] == 'i32'
        alpha = 1 if integer else 0x3f800000
        scales = (7, 0, 8, 0) if row.get('scale_ab') else ()
        if row.get('scale_cd'):
            scales += (9, 0, 10, 0)
        compact = row.get('extension') in ('x4m', 'x4e', 'x4p') and row['epilogue'] != 'full'
        if compact:
            require((row['scale_ab'], row['bias'], row['scale_cd']) == {
                'plain': ('', 0, False), 'ab': ('Scalar', 0, False), 'bias': ('Scalar', 1, False)
            }[row['epilogue']], case)
        stride = (height, height * cols)
        if helper == '1':
            require(row['ga'] == 2 and parts > 1 and width == '256', case)
            vector = 1 if height * cols * batch <= 2048 else gcd(height, 4)
            require(int(groups) == ceil(height * cols * batch / (256 * vector)), case)
            expected = (3, 0, 4, 0, 3, 0) + (() if integer else (5, 0)) + scales + (0, 0, alpha, 0, 0, 0, 0)
            expected += stride * 3 + (() if integer else (0,)) + (height, cols, batch, parts) + (0,) * (6 + integer)
            if gradient:
                expected = (3, 0, 4, 0, 3, 0, 5, 0, 0, 0, alpha, 0) + stride * 3
                expected += (0, height, cols, batch, parts) + (0,) * 7
            if compact:
                expected = (3, 0, 4, 0, 3, 0) + ((5, 0) if row['bias'] else ()) + scales + (alpha, 0)
                expected += stride * 3 + (0,) * row['bias'] + (height, cols, batch, parts) + (0,) * (6 + row['bias'])
            symbol = sha(symbol.encode())
        else:
            require(helper == '0' and int(groups) == tiles * parts and int(width) == kernel['threads'] and
                    len(binary) == kernel['abi']['packed'] and symbol == row['symbol'], case)
            group = size['workGroupMappingXCCGroup']
            traversal = ((304 if group == -1 else group) << 22) | size['workGroupMappingXCC'] << 16 | size['workGroupMapping']
            control = size['globalSplitUCoalesced'] << 15 | size['globalSplitUWorkGroupMappingRoundRobin'] << 14 | parts
            expected = (1, control, traversal, int(groups), height, cols, batch, depth, 1, 0, 2, 0,
                        depth if row['layout'][0] == 'T' else height, height * depth,
                        cols if row['layout'][1] == 'T' else depth, cols * depth, alpha, 0,
                        4 if parts > 1 else 3, 0, 4 if parts > 1 and row['ga'] == 2 else 3, 0)
            bias = 0 if scales or integer or row.get('swizzle') else {'f16': 4, 'bf16': 7, 'f32': 0}[row['out']]
            epilogue = (0,) * 5 if integer else (0, 0, 5, 0, bias) + (0,) * (1 if gradient else 4)
            if row.get('swizzle') and not row['bias']:
                epilogue = ()
            if compact:
                epilogue = (5, 0, 0, 0) if row['bias'] else ()
            expected += stride * 2 + scales + epilogue
            expected += ((3, 0, 6, 0, 0) if row['ga'] == 3 else ()) + (0,) * 8
        require(words == expected and (case, arm, helper) not in images, (case, arm, helper))
        images[case, arm, helper] = [space, groups, width, symbol, sha(binary)]
    strata = defaultdict(list)
    for case, row in rows.items():
        job = work['jobs'][case]
        tokens = job['command'].split()
        dtype = row['cell']['dtype'] + ('+' + row['cell']['dtypeB'] if row.get('scale_ab') else '')
        if row.get('extension') in ('x4e', 'x4m'):
            dtype = row['cell']['dtype'] + '+' + row['cell']['dtypeB'] + ':' + row['epilogue']
        if row.get('swizzle'):
            scale = {'': 'N', 'Scalar': 'S', 'Vector': 'V'}[row['scale_ab']]
            dtype = row['cell']['dtype'] + '+' + row['swizzle'] + scale + str(row['bias'])
        require(tokens[:6] == [case, *(str(row['cell'][field]) for field in ('M', 'N', 'K', 'batch')), row['layout']]
                and tokens[6:9] == [dtype, row['out'], '2'] and job['release'] == row['release'], case)
        command = tokens[:9]
        for arm, forced in [('S', 0), ('T', row['parts'])]:
            uid = tokens[len(command) + 6]
            require(encoded(int(uid)) == row['uid'], case)
            command.extend([arm, '1', str(forced), '0', '3', str(row['index']), uid, *images.pop((case, arm, '0'))])
            if row['ga'] == 2 and (forced or row['natural']) > 1:
                command.extend(images.pop((case, arm, '1'))[1:])
            else:
                command.append('0')
        require(command + ['ST'] == tokens, case)
        if not proof:
            strata[row['noise_cell']].append((sha(f"pw11-{panel}-replicate:{row['uid']}".encode()), case))
    repeats = sorted(case for cell in strata.values() for _, case in sorted(cell)[:max(2, ceil(len(cell) / 10))])
    require(not images and repeats == frame.get('replicate', []) == work.get('replicate', []), 'launch or repeats')
    print(panel, len(rows), len(packets.splitlines()), sha(packets), len(repeats),
          Counter((row['ga'], row['cell']['batch'] > 1) for row in rows.values()))
    if attempt:
        blind(revision, prefix, attempt, rows, work, jobs)


if __name__ == '__main__':
    audit(*sys.argv[1:])
