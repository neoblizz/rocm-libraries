"""Usage: from cover11.wire import pack_input, bind, command (eval10 strided transport)."""

from math import gcd, prod
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from cover11 import inventory, releases
from detaxis.registry import HOST, LIBRARIES
from eval10.panel import strict
from graph_origami.evidence import ROOT, require, sha
from perfwave9 import protocol, schedule


def extension(frame):
    selected = {releases.extension(row['release']) for row in frame['rows']}
    require(len(selected) == 1, 'mixed or empty ABI')
    return selected.pop()


def abi(frame):
    return {'x1': 'abi1', 'x2v': 'abi2v', 'x2i': 'abi2i', 'x2g': 'abi2g'}[extension(frame)]


def transport(row):
    cell = row['cell']
    if row['release'] == 'GradB':
        require(row['gradient'] == 'B' and cell['dtype'] == cell['dtypeB'] == row['out'] == 'bf16',
                'wrong gradient transport')
        return row
    if row['release'] == 'Int8':
        require(cell['dtype'] == cell['dtypeB'] == 'i8' and row['out'] == 'i32', 'wrong integer transport')
        return row
    require(cell['dtype'] in inventory.SOURCE and cell['dtypeB'] in inventory.SOURCE, 'unbound operand type')
    return dict(row, cell=dict(cell, dtype=cell['dtype'] + '+' + cell['dtypeB']))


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
            and row['symbol'] == recipe['symbol_sha256'] and row['body'] == kernel['abi']['body'], 'wrong incumbent')
    require(row['layout'] == recipe['transA'] + recipe['transB'] == cell['transA'] + cell['transB']
            and cell['batch'] == 1 and (cell['MT0'], cell['MT1'], cell['DU']) == (
                *recipe['size']['macroTile'][:2], recipe['size']['depthU'])
            and row['tiles'] == prod(-(-cell[key] // cell[tile]) for key, tile in [('M', 'MT0'), ('N', 'MT1')]),
            'wrong problem or tiling')
    scale = {'x1': 'Scalar', 'x2v': 'Vector', 'x2i': '', 'x2g': ''}[releases.extension(row['release'])]
    require(cell['dtype'] == kernel['dtype'] == inventory.TOKEN[recipe['types']['a']]
            and cell['dtypeB'] == kernel['dtypeB'] == inventory.TOKEN[recipe['types']['b']]
            and row['out'] == kernel['out'] == inventory.TOKEN[recipe['types']['d']]
            and recipe['types']['d'] == recipe['types']['c']
            and row['scale_ab'] == kernel['scale_ab'] == scale
            and row['scale_cd'] == kernel['scale_cd'] == (row['out'] in inventory.SOURCE), 'wrong scale contract')
    require(row['natural'] == cell['GSU'] and row['parts'] == (2 if row['natural'] == 1 else 1)
            and row['natural'] in ((1, 2) if row['ga'] == 2 else (1, 2, 4, 8)), 'not the registered split')
    if row['release'] == 'GradB':
        require(row['gradient'] == kernel['gradient'] == 'B' and row['layout'] == 'NT'
                and (row['ga'], row['natural'], row['parts']) == (2, 1, 2)
                and row['bias_bytes'] == 2 * cell['N'] and row['bias_workspace'] == 8 * cell['N'],
                'wrong B-gradient side output')


def validate(row, kernel, arm, item, main, post):
    cell = row['cell']
    rows, cols, depth = (cell[field] for field in 'MNK')
    parts = item['gsu']
    strides = [rows, rows * cols]
    padded = 4 * row['tiles'] * cell['MT0'] * cell['MT1'] * parts if parts > 1 else 0
    gradient = row['release'] == 'GradB'
    if gradient and parts > 1:
        padded += row['bias_workspace']
    require(main['natural'] == row['natural'] and main['gsu'] == parts and main['space'] == padded
            and main['width'] == kernel['threads'] and main['groups'] == row['tiles'] * parts
            and main['symbol'] == row['symbol'] and bool(post) == (parts > 1 and row['ga'] == 2),
            f"{row['id']} {arm} main geometry or allocation")
    integer = row['release'] == 'Int8'
    alpha = 1 if integer else 0x3f800000
    scales = [] if integer or gradient else [7, 0, 8, 0] + ([9, 0, 10, 0] if row['scale_cd'] else [])
    destinations = [4 if parts > 1 else 3, 0, 4 if post else 3, 0]
    tail = [3, 0, 6, 0, 0] if row['ga'] == 3 else []
    words = [1, item['control'], item['traversal'], main['groups'], rows, cols, 1, depth, 1, 0, 2, 0,
             depth if row['layout'][0] == 'T' else rows, rows * depth,
             cols if row['layout'][1] == 'T' else depth, cols * depth, alpha, 0]
    epilogue = [0] * 5 if integer else [0, 0, 5, 0, 0] + [0] * 4
    if gradient:
        epilogue = [0, 0, 5, 0, 7, 0]
    words += destinations + strides * 2 + scales + epilogue + tail + [0] * 8
    require(main['raw'] == words and len(words) * 4 == kernel['abi']['packed'], f"{row['id']} {arm} main packet")
    if post:
        span = 256 * (gcd(rows, 4) if rows * cols > 2048 else 1)
        bias = [] if integer else [5, 0]
        expected = [3, 0, 4, 0, 3, 0] + bias + scales + [0, 0, alpha, 0, 0, 0, 0] + strides * 3
        expected += ([] if integer else [0]) + [rows, cols, 1, parts] + [0] * (7 if integer else 6)
        if gradient:
            expected = [3, 0, 4, 0, 3, 0, 5, 0, 0, 0, alpha, 0] + strides * 3 + [0, rows, cols, 1, 2] + [0] * 7
        require(post['natural'] == row['natural'] and post['gsu'] == parts and post['space'] == padded
                and post['raw'] == expected and post['width'] == 256 and post['groups'] == -(-rows * cols // span),
                f"{row['id']} {arm} PostGSU packet")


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
        subprocess.run([ROOT / 'tools/cover11/prepare.sh', target, abi(frame)], check=True, stdout=subprocess.DEVNULL)
        require(sha((target / 'pack.cpp').read_bytes()) == checks[0]
                and sha((target / 'probe.cpp').read_bytes()) == checks[3]
                and checks[2] == LIBRARIES['tensilelite/libtensilelite-host.so'], 'wrong packer, host or probe')
    selected = {row['release']: frame['releases'][row['release']]['images'] for row in frame['rows']}
    folders = {name: releases.folder(name) for name in selected}
    helpers = schedule.helpers(frame, text, releases=folders)
    return dict(host=HOST, libraries=LIBRARIES, hip=checks[5], pack=checks[1], pack_source=checks[0],
                probe=checks[4], probe_source=checks[3], packets_sha256=sha(text.encode()), releases=selected,
                helpers=helpers, input_sha256=sha(pack_input(frame)), probe_inputs=True)
