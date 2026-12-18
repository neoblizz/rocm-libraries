#!/usr/bin/env python3
"""Usage: from xcov11.wire import pack_input, bind, command, receipt (eval11 ST transport)."""

from math import gcd, prod
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from detaxis.registry import HOST, LIBRARIES
from eval10.panel import strict
from graph_origami.evidence import ROOT, require, sha
from perfwave9 import protocol, schedule
from xcov11 import inventory, releases


def extension(frame):
    targets = {releases.extension(row['release']) for row in frame['rows']}
    require(len(targets) == 1 and targets <= {'x3f', 'x3s'}, 'mixed, empty or unknown X3 ABI')
    return targets.pop()


def abi(frame):
    return {'x3f': 'abi3f', 'x3s': 'abi3s'}[extension(frame)]


def transport(row):
    cell = row['cell']
    require(cell['dtype'] == cell['dtypeB'] and not row['scale_cd'], 'unbound operand or output scale')
    if not row['swizzle']:
        require(cell['dtype'] == row['out'] == 'f32' and not row['scale_ab'] and row['bias'] == 1,
                'wrong Float transport')
        return row
    require(row['layout'] == 'TN' and row['swizzle'] in ('A', 'B') and row['bias'] in (0, 1)
            and cell['dtype'] in ('f16', 'bf16', 'fp8'), 'wrong TN transport')
    scale = {'': 'N', 'Scalar': 'S', 'Vector': 'V'}[row['scale_ab']]
    token = cell['dtype'] + '+' + row['swizzle'] + scale + str(row['bias'])
    return dict(row, cell=dict(cell, dtype=token))


def pack_input(frame):
    extension(frame)
    packed = dict(frame, rows=[transport(row) for row in frame['rows']])
    return ('\n'.join(protocol.inputs(packed, resolve=strict, strided=True)) + '\n').encode()


def command(row, ends, pairs):
    return schedule.command(transport(row), ends, pairs, strided=True)


def identity(row, kernel):
    cell, recipe = row['cell'], kernel['recipe']
    require(inventory.schedule(kernel, None) is None and row['ga'] == recipe['size']['globalAccumulation']
            and row['uid'] == recipe['uid'] and row['index'] == recipe['index'] and row['release'] == kernel['release']
            and row['symbol'] == recipe['symbol_sha256'] and row['body'] == kernel['abi']['body']
            and row['code'] == kernel['abi']['code'] and row['macro'] == kernel['macro'], 'wrong incumbent')
    require(row['layout'] == recipe['transA'] + recipe['transB'] == cell['transA'] + cell['transB']
            and cell['batch'] == 1 and (cell['MT0'], cell['MT1'], cell['DU']) == (
                *recipe['size']['macroTile'][:2], recipe['size']['depthU'])
            and row['tiles'] == prod(-(-cell[key] // cell[tile]) for key, tile in [('M', 'MT0'), ('N', 'MT1')])
            and row['problem'] == f"gfx942|{cell['M']}|{cell['N']}|{cell['K']}|1", 'wrong problem or tiling')
    require(cell['dtype'] == kernel['dtype'] == inventory.TOKEN[recipe['types']['a']]
            and cell['dtypeB'] == kernel['dtypeB'] == inventory.TOKEN[recipe['types']['b']]
            and row['out'] == kernel['out'] == inventory.TOKEN[recipe['types']['d']]
            and recipe['types']['d'] == recipe['types']['c'] and not row['scale_cd'] and not kernel['scale_cd']
            and row['scale_ab'] == kernel['scale_ab'] and row['bias'] == recipe['epilogue']['bias']
            and all(recipe['swizzle' + side] == (row['swizzle'] == side) for side in 'AB'), 'wrong typed arguments')
    require(row['natural'] == cell['GSU'] and row['parts'] == (2 if row['natural'] == 1 else 1)
            and row['natural'] in ((1, 2) if row['ga'] == 2 else (1, 2, 4, 8)), 'not the registered split')
    transport(row)


def validate(row, kernel, arm, item, main, post):
    if row['swizzle']:
        from xcov11.swizzle import validate_packet

        validate_packet(row, kernel, arm, item, main, post)
    else:
        protocol.validate(row, kernel, arm, item, main, post)
    if post:
        rows, cols = row['cell']['M'], row['cell']['N']
        span = 256 * (gcd(rows, 4) if rows * cols > 2048 else 1)
        require(post['width'] == 256 and post['groups'] == -(-rows * cols // span), 'PostGSU geometry')


def bind(frame, text):
    extension(frame)
    launches = protocol.packets(text)
    result = {}
    for row in frame['rows']:
        case = row['id']
        require(case not in result, 'duplicate case')
        kernel = frame['kernels'][row['uid']]
        identity(row, kernel)
        result[case] = arms = strict(row, kernel)
        for arm, item in arms.items():
            main = launches.pop((case, arm, 0))
            post = launches.pop((case, arm, 1), None)
            validate(row, kernel, arm, item, main, post)
            item['launches'] = [main, post] if post else [main]
    require(not launches and result, 'unplanned or empty packet set')
    return result


def receipt(frame, text, log):
    checks = Path(log).read_text().splitlines()
    require(len(checks) == 6 and all(len(bytes.fromhex(key)) == 32 for key in checks), 'wrong build receipt')
    with TemporaryDirectory() as directory:
        target = Path(directory) / 'proof'
        subprocess.run([ROOT / 'tools/xcov11/prepare.sh', target, abi(frame)], check=True, stdout=subprocess.DEVNULL)
        require(sha((target / 'pack.cpp').read_bytes()) == checks[0]
                and sha((target / 'probe.cpp').read_bytes()) == checks[3]
                and checks[2] == LIBRARIES['tensilelite/libtensilelite-host.so'], 'wrong packer, host or probe')
    selected = {row['release']: frame['releases'][row['release']]['images'] for row in frame['rows']}
    folders = {name: releases.folder(name) for name in selected}
    helpers = schedule.helpers(frame, text, releases=folders)
    return dict(host=HOST, libraries=LIBRARIES, hip=checks[5], pack=checks[1], pack_source=checks[0],
                probe=checks[4], probe_source=checks[3], packets_sha256=sha(text.encode()), releases=selected,
                helpers=helpers, input_sha256=sha(pack_input(frame)), probe_inputs=True)
