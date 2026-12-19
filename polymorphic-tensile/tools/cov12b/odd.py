"""Usage: tools/cover11/cpu.sh python3 -B -m cov12b.odd. CPU-only Half B-gradient packet check."""

from unittest.mock import patch

from cover11 import wire
from eval10 import panel
from graph_origami.evidence import require, sha
from model12 import pricing
from perfwave9 import protocol, schedule
from perfwave9.panel import compact
from tcov11 import releases, serial


EXT = 'b9g'
ABI = 'abi9grad'
RELEASE = 'AuxG58739fa6cc'
HELPER = 'Cijk_SH_DBiasH_BiasSrcB_ScaleAlphaVec_PostGSU2_VW4'
CONTROL = '0uTnqKZDpVNI'
OFFER = '0uTnqIkIoMG2'
ROSTER = {('TN', 511): (10, CONTROL), ('NN', 1023): (5, OFFER),
          ('NT', 1023): (2, '0uTnqHrsPILN'), ('TT', 1023): (7, '0uTnqJaurgKS')}
folder = releases.folder


def identity(row, kernel):
    cell, recipe, image = row['cell'], kernel['recipe'], kernel['abi']
    size, types = recipe['size'], recipe['types']
    require(row['wire'] == row['extension'] == kernel['extension'] == EXT and kernel['family'] == 'GridBased'
            and row['logic_file'] == 'gfx942/GridBased/' + kernel['filename']
            and row['release'] == kernel['release'] == RELEASE and row['arch'] == cell['arch'] == recipe['arch'] == 'gfx942'
            and row['macro'] == kernel['macro'] and row['uid'] == recipe['uid'] and row['index'] == recipe['index']
            and row['symbol'] == recipe['symbol_sha256'] and row['body'] == image['body'] and row['code'] == image['code']
            and ROSTER.get((row['layout'], cell['K'])) == (row['index'], row['uid']), 'wrong odd incumbent')
    require(all(types[key] == 'Half' for key in ('a', 'b', 'c', 'd', 'mi')) and kernel['compute_inputs'] == ['Half'] * 2
            and row['out'] == cell['dtype'] == cell['dtypeB'] == kernel['dtype'] == kernel['dtypeB'] == kernel['out'] == 'f16'
            and row['gradient'] == kernel['gradient'] == 'B' and row['bias'] == kernel['bias'] == 1
            and row['bias_type'] == kernel['bias_type'] == 'f16' and row['scale_ab'] == kernel['scale_ab'] == ''
            and row['scale_cd'] == kernel['scale_cd'] is False and row['bias_bytes'] == 2 * cell['N']
            and row['bias_workspace'] == 8 * cell['N'] and image['packed'] == 160, 'wrong B-gradient output')
    require(kernel['threads'] == 256 and size['matrixInstruction'] == [32, 32, 8, 1] and size['WaveGroup'] == [2, 2]
            and size['WavefrontSize'] == 64 and size['LocalSplitU'] == 1 and size['macroTile'] == [128, 256, 1]
            and size['depthU'] == 32 and size['SourceSwap'] and kernel['mbsk'] == -1
            and serial.guard(kernel, {}) == 'matrix_or_workgroup' and serial.service_guard(kernel) is None,
            'not the one-block B-gradient carrier')
    require([cell[key] for key in ('M', 'N', 'batch', 'K')] == [512, 256, 1, cell['K']] in kernel['exact']
            and row['layout'] == recipe['transA'] + recipe['transB'] == cell['transA'] + cell['transB']
            and (cell['MT0'], cell['MT1'], cell['DU'], cell['layoutA']) == (128, 256, 32, 'natural')
            and row['tiles'] == 4 and row['ga'] == size['globalAccumulation'] == 2 and row['parts'] == 2
            and row['natural'] == cell['GSU'] == size['globalSplitU'] == 1
            and row['problem'] == f"gfx942|512|256|{cell['K']}|1"
            and row['id'] == 'cov12b-' + sha(compact([row['logic_file'], row['uid'], row['problem']]))[:16]
            and pricing.default(row, kernel, abi=ABI, power_cap_w=750, cus=304) == 'F0', 'unbound odd key or split')


def extension(frame):
    require(frame['rows'] and frame['extension'] == EXT and frame['abi'] == ABI, 'wrong odd ABI')
    return EXT


def abi(frame):
    extension(frame)
    return ABI


def pack_input(frame):
    extension(frame)
    for row in frame['rows']:
        identity(row, frame['kernels'][row['uid']])
    return ('\n'.join(protocol.inputs(frame, resolve=panel.strict, strided=True)) + '\n').encode()


def validate(row, kernel, arm, item, main, post):
    rows, cols, depth = (row['cell'][key] for key in 'MNK')
    parts = 1 if arm == 'S' else 2
    space = 0 if parts == 1 else 4 * rows * cols * parts + row['bias_workspace']
    require(main['natural'] == 1 and main['gsu'] == item['gsu'] == parts and item['mode'] == 1 and not item['wgm']
            and item['mask'] == 3 and main['width'] == kernel['threads'] and main['groups'] == row['tiles'] * parts
            and main['symbol'] == row['symbol'] and main['space'] == space <= 256 << 20
            and bool(post) == (parts == 2), 'wrong gradient allocation or launch')
    strides, alpha = [rows, rows * cols], 0x3f800000
    words = [1, item['control'], item['traversal'], main['groups'], rows, cols, 1, depth, 1, 0, 2, 0,
             depth if row['layout'][0] == 'T' else rows, rows * depth,
             cols if row['layout'][1] == 'T' else depth, cols * depth, alpha, 0]
    words += [4 if post else 3, 0] * 2 + strides * 2 + [0, 0, 5, 0, 4, 0] + [0] * 8
    require(main['raw'] == words and 4 * len(words) == kernel['abi']['packed'], 'wrong gradient main packet')
    if post:
        words = [3, 0, 4, 0, 3, 0, 5, 0, 0, 0, alpha, 0] + strides * 3 + [0, rows, cols, 1, 2] + [0] * 7
        require(post['natural'] == 1 and post['gsu'] == 2 and post['space'] == space and post['width'] == 256
                and post['groups'] == 128 and post['raw'] == words and post['symbol'] == sha(HELPER.encode()),
                'wrong gradient PostGSU packet')


def bind(frame, text):
    with patch.multiple(wire, identity=identity, extension=extension, validate=validate):
        return wire.bind(frame, text)


def command(row, ends, pairs):
    return schedule.command(row, ends, pairs, strided=True)


if __name__ == '__main__':
    from cov12b import odd_scan
    odd_scan.main()
