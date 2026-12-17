"""Usage: detaxis.packet.launch(row, kernel, cohort); host-independent ABI and shape check."""

from math import ceil
import re
import struct

from graph_origami.evidence import require


FIELDS = ('id', 'arch', 'uid', 'index', 'symbol', 'body', 'macro', 'problem')
NAMES = {'axis': ('off', 'uso1', 'flip'), 'column': ('off', 'uso1', 'e1')}


def uid_number(uid):
    require(re.fullmatch('0u[1-9a-zA-Z][a-zA-Z0-9]{0,10}', uid), 'invalid UID')
    value = 0
    for digit in uid[2:]:
        value = value * 62 + '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz'.index(digit)
    require(0 < value < 2**64, 'UID overflow')
    return value


def controls(size):
    low = 1 | size['globalSplitUCoalesced'] << 15 | size['globalSplitUWorkGroupMappingRoundRobin'] << 14
    high = size['staggerU'] << 16 | size['staggerStrideShift'] << 24 | size['staggerUMapping'] << 29
    group = size['workGroupMappingXCCGroup']
    group = 304 if group == -1 else group
    mapping = group << 22 | size['workGroupMappingXCC'] << 16 | size['workGroupMapping']
    return low | high, low, mapping


def launch(row, kernel, cohort):
    recipe, abi, cell = kernel['recipe'], kernel['abi'], row['cell']
    size = recipe['size']
    rows, cols, depth = cell['M'], cell['N'], cell['K']
    layout = cell['transA'] + cell['transB']
    require(type(row['index']) is int and row['index'] == recipe['index'] >= 0 and row['uid'] == recipe['uid']
            and row['symbol'] == recipe['symbol_sha256'] and row['body'] == abi['body']
            and row['arch'] == recipe['arch'] == cell['arch'] == 'gfx942'
            and layout == recipe['transA'] + recipe['transB'] and cell['GSU'] == cell['batch'] == 1
            and size['macroTile'] == [cell['MT0'], cell['MT1'], 1] and size['depthU'] == cell['DU']
            and row['problem'] == f'gfx942|{rows}|{cols}|{depth}|1' and row['macro'] == kernel['macro'],
            'unbound incumbent')
    bias = row['release'] == 'GridBased'
    length = abi['packed']
    require(row['release'] == kernel['release'] and length in ((172, 192) if bias else (136, 156))
            and (not bias or cell['dtype'] == 'f16'), 'wrong argument ABI')
    tiles_m, tiles_n = ceil(rows / cell['MT0']), ceil(cols / cell['MT1'])
    grid = tiles_m * tiles_n
    require(grid == row['grid'] and (size['globalSplitU'] == 1 or size['globalSplitU'] == -1 and grid > 152),
            'not resolved GSU1')
    off, strict, traversal = controls(size)
    words = [off, strict]
    if cohort == 'column':
        require(off >> 29 == 1 and depth % cell['DU'] == 0, 'outside E1g guard')
        shipped, reaim = (min(row['effective'], tiles) for tiles in (tiles_n, tiles_m))
        kept = 1 << (shipped - 1).bit_length()
        su = kept if 2 <= shipped and kept < reaim else size['staggerU']
        words.append(strict | su << 16 | size['staggerStrideShift'] << 24)
    elif cohort == 'axis' and row['starts'] > 1:
        words.append(off ^ (1 << 29))
    require(cohort in NAMES and [row['predictions'][key]['word'] for key in NAMES[cohort][:len(words)]] == words
            and len(row['predictions']) == len(words), 'control differs from prediction')
    images = []
    for word in words:
        values = [1, word, traversal, grid, rows, cols, 1, depth, 0, 0, 0, 0,
                  depth if layout[0] == 'T' else rows, rows * depth,
                  cols if layout[1] == 'T' else depth, cols * depth, 0x3a800000, 0, 0, 0, 0, 0,
                  rows, rows * cols, rows, rows * cols] + [0] * (length // 4 - 26)
        if bias:
            values[30] = 4
        images.append(struct.pack(f'<{len(values)}I', *values).hex())
    calls = max(4, min(128, ceil(2**36 / (2 * rows * cols * depth))))
    return [rows, cols, depth, layout, cell['dtype'], row['index'], uid_number(row['uid']), row['symbol'],
            grid, kernel['threads'], calls, int(bias), *images]
