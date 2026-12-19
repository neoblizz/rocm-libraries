"""Usage: import cov12b.side for the E packet reader. D-gradient is selector-only, never a two-launch ABI."""

from math import gcd, prod
from unittest.mock import patch

from cover11 import wire
from eval10 import panel
from graph_origami.evidence import require, sha
from model12 import pricing
from perfwave9 import protocol, schedule
from perfwave9.panel import compact
from tcov11 import releases, serial


EXT = 'b4e'
ABI = 'abi4aux'
HALF = 'AuxG6a7282fa11'
FNUZ = 'AuxGfc933dd833'
REDUCE = 'AuxGdcc2d7839b'


def carrier(table, row):
    problem = table.problem
    item = table.items[row['index']]
    gradient = problem['useGradient']
    scaled = item['dtype'] == 'fp8'
    require(problem['computeType'] == problem['activationComputeDataType'] == 'Float'
            and problem['activationType'] == 'Hipblaslt_all' and not problem['activationNoGuard']
            and problem['highPrecisionAccumulate'] and problem['stridedBatched'] and problem['useE']
            and problem['useBias'] == 1 and problem['biasSrcWhiteList'] == [3]
            and ('Half' if scaled else 'Float') in problem['biasDataTypeWhiteList']
            and problem['useScaleAlphaVec'] == int(not scaled) and not any(problem[key] for key in
            ('groupedGemm', 'sparse', 'outputAmaxD', 'swizzleTensorA', 'swizzleTensorB', 'useScaleCD')),
            'not a bound auxiliary problem')
    keys = [list(shape) for shape, index, issue in table.choices if index == row['index'] and not issue]
    fields = dict(extension=EXT, auxiliary=serial.TOKEN[problem['eType']], epilogue='drelu' if gradient else 'relu',
                  bias_type='f16' if scaled else 'f32', gradient='D' if gradient else None)
    kernel = dict(item, **fields, family=table.header['family'], exact=keys)
    row.update(**fields, wire=EXT, noise_cell=panel.category(row))
    identity(row, kernel)
    return kernel


def identity(row, kernel):
    cell, recipe, image = row['cell'], kernel['recipe'], kernel['abi']
    size, types = recipe['size'], recipe['types']
    require(row['wire'] == row['extension'] == EXT and kernel['family'] == 'GridBased'
            and row['logic_file'] == 'gfx942/GridBased/' + kernel['filename']
            and all(row[key] == kernel[key] for key in ('release', 'extension', 'macro', 'out', 'epilogue', 'auxiliary',
                        'scale_ab', 'scale_cd', 'bias', 'bias_type', 'gradient'))
            and row['uid'] == recipe['uid'] and row['index'] == recipe['index']
            and row['symbol'] == recipe['symbol_sha256'] and row['body'] == image['body'] and row['code'] == image['code'],
            'wrong auxiliary incumbent')
    scaled = kernel['dtype'] == 'fp8'
    derivative = row['release'] == REDUCE
    require(cell['dtype'] == cell['dtypeB'] == kernel['dtype'] == kernel['dtypeB'] == serial.TOKEN[types['a']]
            and types['a'] == types['b'] == types['mi'] and kernel['compute_inputs'] == [types['a'], types['b']]
            and types['d'] == types['c'] and row['out'] == serial.TOKEN[types['d']] and row['bias'] == 1
            and row['scale_ab'] == ('Scalar' if scaled else '') and not row['scale_cd']
            and row['bias_type'] == ('f16' if scaled else 'f32') and row['gradient'] == ('D' if derivative else None)
            and row['epilogue'] == ('drelu' if derivative else 'relu')
            and image['packed'] == (180 if derivative else 196 if scaled else 188), 'wrong auxiliary type')
    if row['release'] in (HALF, REDUCE):
        require(row['out'] == cell['dtype'] == row['auxiliary'] == 'f16' and kernel['threads'] == 256
                and size['matrixInstruction'] == [32, 32, 8, 1] and size['macroTile'] == [128, 256, 1]
                and size['depthU'] == 32 and serial.guard(kernel, {}) == 'matrix_or_workgroup'
                and serial.service_guard(kernel) is None, 'not the native one-block Half carrier')
    else:
        require(not serial.guard(kernel, {}) and row['layout'] == 'TN' and row['out'] == ('fp8' if scaled else
                row['auxiliary']) and row['auxiliary'] == ('f16' if row['release'] == FNUZ else row['out']),
                'wrong E/D contract')
    dims = [cell[key] for key in ('M', 'N', 'batch', 'K')]
    require(dims in kernel['exact'] and kernel['static'] and kernel['limits'] == [[32, 1]]
            and cell['batch'] == 1 and row['layout'] == recipe['transA'] + recipe['transB'] == cell['transA'] + cell['transB']
            and (cell['MT0'], cell['MT1'], cell['DU']) == (*size['macroTile'][:2], size['depthU'])
            and row['tiles'] == prod(-(-cell[dim] // cell[tile]) for dim, tile in [('M', 'MT0'), ('N', 'MT1')])
            and size['globalAccumulation'] == row['ga'] == 2 and row['parts'] == 2
            and size['globalSplitU'] == cell['GSU'] == row['natural'] == 1
            and row['problem'] == 'gfx942|' + '|'.join(str(cell[key]) for key in ('M', 'N', 'K', 'batch'))
            and row['id'] == 'cov12b-' + sha(compact([row['logic_file'], row['uid'], row['problem']]))[:16],
            'unbound auxiliary key or split')


def transport(row):
    cell = row['cell']
    return dict(row, cell=dict(cell, dtype=':'.join([cell['dtype'], row['auxiliary'], row['epilogue']])))


def pack_input(frame):
    for row in frame['rows']:
        identity(row, frame['kernels'][row['uid']])
    request = dict(frame, rows=[transport(row) for row in frame['rows']])
    return ('\n'.join(protocol.inputs(request, resolve=panel.strict, strided=True)) + '\n').encode()


def validate(row, kernel, arm, item, main, post):
    cell = row['cell']
    rows, cols, depth = (cell[key] for key in 'MNK')
    strides, alpha = [rows, rows * cols], 0x3f800000
    parts, tiles = item['gsu'], row['tiles']
    space = 4 * tiles * cell['MT0'] * cell['MT1'] * parts if parts == 2 else 0
    require(not row['gradient'] and main['natural'] == 1 and main['gsu'] == parts == (2 if arm == 'T' else 1)
            and main['width'] == kernel['threads'] and main['groups'] == tiles * parts and main['symbol'] == row['symbol']
            and main['space'] == space <= 256 << 20 and rows * cols * 8 <= 128 << 20 and bool(post) == (parts == 2),
            'wrong E geometry, extra reduction or workspace')
    scales = [7, 0, 8, 0] if row['scale_ab'] else [0, 0]
    bias_tag = 4 if row['bias_type'] == 'f16' else 0
    words = [1, item['control'], item['traversal'], main['groups'], rows, cols, 1, depth, 1, 0, 2, 0,
             depth if row['layout'][0] == 'T' else rows, rows * depth,
             cols if row['layout'][1] == 'T' else depth, cols * depth, alpha, 0]
    words += [4 if post else 3, 0] * 2 + strides * 2 + scales + [5, 0, bias_tag, 0, 11, 0] + strides
    words += [0, 0, 5] + [0] * 8
    require(main['raw'] == words and 4 * len(words) == kernel['abi']['packed'], 'wrong E main arguments')
    if post:
        span = 256 * (gcd(rows, 4) if rows * cols > 2048 else 1)
        words = [11, 0, 3, 0, 4, 0, 3, 0, 5, 0] + scales + [alpha, 0, 0, 0, 5] + strides * 4
        words += [0, rows, cols, 1, parts] + [0] * 6
        require(post['natural'] == 1 and post['gsu'] == parts and post['space'] == space and post['width'] == 256
                and post['groups'] == -(-rows * cols // span) and post['raw'] == words, 'wrong E PostGSU arguments')


def extension(frame):
    require(frame['rows'] and frame['extension'] == EXT and frame['abi'] == ABI, 'wrong E ABI')
    return EXT


def decode(frame, text):
    with patch.multiple(wire, identity=identity, extension=extension, validate=validate):
        return wire.bind(frame, text)


def bind(frame, text):
    for row in frame['rows']:
        kernel = frame['kernels'][row['uid']]
        require(row['release'] in (HALF, FNUZ) and row['auxiliary'] == 'f16' and row['epilogue'] == 'relu'
                and pricing.default(row, kernel, abi=ABI, power_cap_w=750, cus=304) == 'F0', 'not a B4 E price')
    return decode(frame, text)


def command(row, ends, pairs):
    return schedule.command(transport(row), ends, pairs, strided=True)


folder = releases.folder
