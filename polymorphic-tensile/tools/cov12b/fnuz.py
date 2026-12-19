"""Usage: import cov12b.fnuz for the B1 Equality ABI. No changes to the original X4 or P1 bindings."""

from math import prod
from unittest.mock import patch

from cover11 import wire as typed
from eval10 import panel
from graph_origami.evidence import require, sha
from model12 import pricing
from perfwave9 import protocol
from perfwave9.panel import compact
from tcov11 import dense, mixed, releases, serial


ABI = 'abi4m'
EXT = 'b1'
FULL = ('fp8', 'bf8', 'f16', 'full', 304)
AB = ('bf8', 'fp8', 'f32', 'ab', -1)
BARE = ('fp8', 'fp8', 'fp8', 'plain', -1)
ZERO_GROUP = ('fp8', 'fp8', 'f16', 'plain', 0)
TYPES = {FULL: (188, 8), AB: (152, 1), BARE: (136, 8), ZERO_GROUP: (136, 1)}


def kind(kernel):
    return (kernel['dtype'], kernel['dtypeB'], kernel['out'], kernel['epilogue'],
            kernel['recipe']['size']['workGroupMappingXCCGroup'])


def carrier(table, row):
    problem = table.problem
    values = tuple(problem[field] for field in ('useScaleAB', 'useBias', 'useScaleAlphaVec', 'activationType'))
    require(values in dense.EPILOGUES and problem['computeType'] == 'Float' and problem['cType'] == problem['dType']
            and problem['highPrecisionAccumulate'] and problem['stridedBatched'] and not any(problem[key] for key in
            ('groupedGemm', 'sparse', 'useGradient', 'useE', 'outputAmaxD', 'swizzleTensorA', 'swizzleTensorB'))
            and (not problem['useBias'] or ('Float' in problem['biasDataTypeWhiteList'] and
                 problem['biasSrcWhiteList'] == [3])), 'not a bound FNUZ problem')
    mode = dense.EPILOGUES[values]
    kernel = dict(table.items[row['index']], family=table.header['family'], extension=EXT, epilogue=mode)
    row.update(extension=EXT, wire=EXT, epilogue=mode, noise_cell=panel.category(row))
    identity(row, kernel)
    return kernel


def identity(row, kernel):
    cell, recipe, image = row['cell'], kernel['recipe'], kernel['abi']
    size, types = recipe['size'], recipe['types']
    signature = kind(kernel)
    require(signature in TYPES and kernel['family'] == 'Equality' and row['extension'] == row['wire'] == EXT
            and row['logic_file'] == 'gfx942/Equality/' + kernel['filename']
            and all(row[key] == kernel[key] for key in ('release', 'extension', 'macro', 'out', 'epilogue',
                                                        'scale_ab', 'scale_cd', 'bias'))
            and row['uid'] == recipe['uid'] and row['index'] == recipe['index']
            and row['symbol'] == recipe['symbol_sha256'] and row['body'] == image['body'] and row['code'] == image['code'],
            'wrong B1 incumbent or ABI')
    require((image['packed'], size['workGroupMappingXCC']) == TYPES[signature] and not row['scale_cd']
            and row['scale_ab'] == ('' if row['epilogue'] == 'plain' else 'Scalar')
            and row['bias'] == int(row['epilogue'] == 'full') and types['a'] == types['mi'] and types['c'] == types['d']
            and kernel['compute_inputs'] == [types['a'], types['b']]
            and tuple(serial.TOKEN[types[key]] for key in 'abd') == signature[:3]
            and (cell['dtype'], cell['dtypeB']) == signature[:2], 'unbound FNUZ operands')
    require(kernel['static'] and size['globalAccumulation'] == row['ga'] == 2 and kernel['limits'] == [[32, 1]]
            and size['globalSplitU'] == cell['GSU'] == row['natural'] == 1 and row['parts'] == 2
            and size['matrixInstruction'] == [16, 16, 32, 1] and kernel['threads'] == 256
            and cell['batch'] == 1 and row['layout'] == recipe['transA'] + recipe['transB'] == cell['transA'] + cell['transB']
            and (cell['MT0'], cell['MT1'], cell['DU']) == (*size['macroTile'][:2], size['depthU'])
            and row['tiles'] == prod(-(-cell[dim] // cell[tile]) for dim, tile in [('M', 'MT0'), ('N', 'MT1')])
            and row['problem'] == 'gfx942|' + '|'.join(str(cell[key]) for key in ('M', 'N', 'K', 'batch'))
            and row['id'] == 'cov12b-' + sha(compact([row['logic_file'], row['uid'], row['problem']]))[:16],
            'wrong B1 shape or split')
    require(only_group(kernel), 'other schedule guard')


def only_group(kernel):
    """Test the other conjuncts of serial.guard; this view never enters selection, packets or pricing."""
    recipe = kernel['recipe']
    view = dict(recipe, size=dict(recipe['size'], workGroupMappingXCCGroup=-1))
    return serial.guard(dict(kernel, recipe=view), {}) is None


def extension(frame):
    require(frame['rows'] and all(row['extension'] == EXT for row in frame['rows']), 'wrong B1 cohort')
    return EXT


def pack_input(frame):
    extension(frame)
    for row in frame['rows']:
        identity(row, frame['kernels'][row['uid']])
    request = dict(frame, rows=[mixed.transport(row) for row in frame['rows']])
    return ('\n'.join(protocol.inputs(request, resolve=panel.strict, strided=True)) + '\n').encode()


def decode(frame, text):
    with patch.multiple(typed, extension=extension, identity=identity, validate=mixed.validate):
        return typed.bind(frame, text)


def bind(frame, text):
    require(frame['abi'] == ABI and frame['extension'] == EXT, 'wrong B1 wire')
    for row in frame['rows']:
        kernel = frame['kernels'][row['uid']]
        require(kind(kernel) in (FULL, AB) and pricing.default(row, kernel, abi=ABI, power_cap_w=750, cus=304) == 'F0',
                'not on B1 GA2-other path')
    return decode(frame, text)


def receipt(frame, text, log):
    with patch.multiple(mixed, abi=lambda _: ABI, pack_input=pack_input):
        return mixed.receipt(frame, text, log)


command = mixed.command
folder = releases.folder
