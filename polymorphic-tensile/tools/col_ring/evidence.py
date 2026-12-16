"""Usage: shared fail-closed trace reader for run.py and report.py."""

from collections import deque
from functools import cache
import json
import math
import re
import struct

from layout import CELLS, EDIT, SQUARE
from panel import ARMS, BUILD, FILLS, PINS, SCOPED, digest, ensure, schedule


HASH = r'[0-9a-f]{64}'
POINTERS = ('a', 'b', 'd', 'c')


def unique(items):
    result = dict(items)
    ensure(len(items) == len(result), 'duplicate JSON field')
    return result


def load(text):
    return json.loads(text, object_pairs_hook=unique)


def integer(value):
    return isinstance(value, int) and not isinstance(value, bool)


def check_manifest(manifest):
    indices = {case.index for case in CELLS.values()}
    ensure(set(manifest) == set(map(str, indices)), 'incorrect pin set')
    objects = {}
    for index in indices:
        pin = PINS[index]
        item = manifest[str(index)]
        ensure(set(item) == {'bundle', 'images', 'loop', 'resources', 'scoped', 'shape', 'symbol', 'uid'}, 'manifest keys')
        ensure(integer(item['uid']) and item['uid'] == pin.uid, 'UID')
        ensure(integer(item['scoped']) and item['scoped'] == SCOPED[index], 'scoped index')
        ensure(digest(item['symbol'].encode()) == pin.symbol, 'symbol')
        ensure(item['shape'] == [pin.height, pin.width, 1] and all(map(integer, item['shape'])), 'shape')
        dtype, category = {'hh': ('HH_HH', 'HH'), 'ff': ('F8F8_SF8', 'F8S'), 'fb': ('F8B8_SF8B8', 'F8S'),
                           'bb': ('B8B8_SB8', 'B8S')}[pin.dtype]
        ensure(item['bundle'] == f'TensileLibrary_{dtype}_HA_Bias_SAB_SCD_SAV_UA_Type_{category}_HPA_Contraction_l_Alik_Bljk_Cijk_Dijk_gfx1201.co', 'bundle')
        ensure(isinstance(item['images'], list) and len(item['images']) == len(set(item['images'])) == 2
               and all(re.fullmatch(HASH, value) for value in item['images']), 'object identity')
        ensure(objects.setdefault(item['bundle'], item['images']) == item['images'], 'split bundle identity')
        for field, width in [('loop', 4), ('resources', 3)]:
            ensure(len(item[field]) == 2 and all(len(row) == width and all(integer(value) and value > 0
                   for value in row) for row in item[field]), field)
        before, after = item['loop']
        ensure(before[0] == 2 * pin.instructions and before[2:] == after[2:], 'loop')
        ensure(before == after if SQUARE else before[1] - after[1] == before[0] - after[0] == 30, 'loop delta')
        ensure(item['resources'][0] == item['resources'][1], 'resource drift')
    ensure(len({image for images in objects.values() for image in images}) == 2 * len(objects), 'aliased bundles')


def mode(arm):
    return 0 if arm in ('A', 'N') else 2


def binding(case, item, arm):
    packet = case.packet(arm)
    word = int.from_bytes(packet[4:8], 'little')
    return f"{arm} {mode(arm)} {item['scoped']} {case.pin.uid} {case.pin.symbol} {item['images'][arm in ('R', 'T')]} {digest(packet)} {word} {case.groups} {case.threads}"


@cache
def exact_hashes(case):
    element = struct.Struct('<e' if case.pin.dtype == 'hh' else '<f')
    column_bytes = case.rows * element.size
    period = bytearray()
    for column in range(10):
        scale = (1 + column % 5) * (-1 if column % 2 else 1) * case.depth / 1024
        cycle = b''.join(element.pack(row * scale) for row in range(1, 8))
        period.extend((cycle * ((case.rows + 6) // 7))[:column_bytes])
    copies, tail = divmod(case.columns, 10)
    return digest(period * copies + period[:tail * column_bytes]), digest(period[:column_bytes])


def event_time(field, launches):
    microseconds = float(field)
    ensure(math.isfinite(microseconds) and 0 < microseconds < 180e6 / launches, 'event time')
    elapsed_ms, = struct.unpack('<f', struct.pack('<f', microseconds * launches / 1000))
    ensure(f'{1000.0 * elapsed_ms / launches:.9f}' == field, 'not a float HIP event')
    return microseconds


class Trace:
    def __init__(self, text, name, item, stage, device=None):
        ensure(text.endswith('\n') and '\r' not in text, 'unterminated record')
        self.lines = deque(text[:-1].split('\n'))
        self.outputs = {}
        self.name, self.item, self.stage = name, item, stage
        case = self.case = CELLS[name]
        self.device = self.pop()
        ensure(re.fullmatch(r'DEVICE gfx1201 32 [1-9]\d+ [1-9]\d+ [1-9]\d*', self.device)
               and (device is None or self.device == device), 'device or environment changed')
        self.expect(f"START {stage} {name} {case.pin.dtype} {case.rows} {case.columns} {case.depth} {item['scoped']} {case.pin.uid}")

    def pop(self):
        ensure(self.lines, 'truncated trace')
        return self.lines.popleft()

    def expect(self, wanted):
        actual = self.pop()
        ensure(actual == wanted, f'expected {wanted[:90]!r}, got {actual[:90]!r}')

    def finish(self):
        self.expect(f'COMPLETE {self.stage} {self.name}')
        ensure(not self.lines, 'extra records')

    def validation(self, arm, fill, trial):
        case = self.case
        size = case.rows * case.columns * (2 if case.pin.dtype == 'hh' else 4)
        match = re.fullmatch(f'VALID {arm} {fill} {trial} {size} {case.columns} '
                             + rf'(0|[1-9]\d*) (-1|[1-9]\d*) ({HASH}) ({HASH})', self.pop())
        ensure(match, 'missing or malformed validation')
        bad, first = int(match[1]), int(match[2])
        if bad:
            ensure(fill == 'columns' and mode(arm) == 0 and case.index != 10475
                   and 0 < first < case.columns and first % case.pin.width == 0
                   and bad <= case.rows * (case.columns - first), 'invalid or failed column gate')
        else:
            ensure(first == -1, 'contradictory first difference')
        ensure(match[3] != match[4], 'whole matrix cannot be column 0')
        if fill == 'exact':
            ensure((match[3], match[4]) == exact_hashes(case), 'bad integer reference hash')
        summary = match[4], bad, first
        ensure(self.outputs.setdefault(match[3], summary) == summary, 'contradictory whole-D hash')
        return match.groups()

    def probe(self, arm, fill='general', *, root=None):
        case, item = self.case, self.item
        if root is None:
            root = BUILD / (EDIT if arm == 'R' else 'base') / 'library/gfx1201'
        self.expect(f'loaded code object {root}/Kernels.so-000-gfx1201.hsaco')
        self.expect(f"OBS {arm} {mode(arm)} {item['scoped']} {case.pin.uid} {case.pin.symbol} 0")
        self.expect(f"Running kernel: {item['symbol']} [MatchingTag: ContractionSolution::MatchingTag::Others]")
        self.expect('OCCUPANCY: 2')
        packet = case.packet(arm)
        wgm = int.from_bytes(packet[8:10], 'little', signed=True)
        self.expect(f'WGM: {wgm}, WGMXCC: 1, WGMXCCCHUNK: 0, WGMXCCSPLITK: 0')
        self.expect(f'StaggerUMapping: {packet[7] >> 5}, StaggerU: {packet[6]}, StaggerUStrideShift: {packet[7] & 31}')
        self.expect('PureGemmArgBit: 0 (capability 0)')
        self.expect(f"loaded code object {root}/{item['bundle']}")
        self.expect(f"Kernel {item['symbol']}")
        self.expect(f' l({case.threads}, 1, 1) x g({case.groups}, 1, 1) = ({case.groups * case.threads}, 1, 1)')
        fields = ('gemm_count internalArgs internalArgs1 numWorkGroups size_0 size_1 size_2 size_3 '
                  'a b strideA1 strideA2 strideB1 strideB2 alpha beta d c strideD1 strideD2 strideC1 strideC2 '
                  + ('ESMRuntimeSupported ' if len(packet) == 208 else '')
                  + 'scaleA scaleB scaleC scaleD scaleAlphaVec bias bias_type strideBias activation_0 '
                    'activation_1 activationType batchOffsetD batchOffsetC batchOffsetA batchOffsetB').split()
        observed = bytearray()
        pointers = {}
        for field in fields:
            offset = len(observed)
            width = 8 if field in POINTERS or field == 'bias' or field.startswith(('scale', 'batchOffset')) else 4
            record = re.fullmatch(rf'\[{offset}\.\.{offset+width-1}\] {field}: ((?:[0-9a-fA-F]{{2}} ){{{width}}})\(([^()]+)\)', self.pop())
            ensure(record, f'bad field {field}')
            payload = bytes.fromhex(record[1])
            if field in POINTERS:
                address = int.from_bytes(payload, 'little')
                ensure(address and record[2] == hex(address) and address % (2 * case.period if field in ('a', 'b') else 256) == 0,
                       'bad data address')
                pointers[field] = address
                payload = bytes(width)
            elif field == 'alpha':
                ensure(record[2] == format(struct.unpack('<f', payload)[0], '.6g'), 'bad alpha')
            else:
                ensure(record[2] == str(int.from_bytes(payload, 'little')), f'contradictory {field}')
            observed.extend(payload)
        ensure(pointers['c'] == pointers['d'] and len(set(pointers.values())) == 3 and observed == packet, 'wrong packet')
        extents = {'a': case.period * case.rows, 'b': case.period * case.columns,
                   'd': case.rows * case.columns * (2 if case.pin.dtype == 'hh' else 4)}
        end = 0
        for address, size in sorted((pointers[field], size) for field, size in extents.items()):
            ensure(end <= address and address + size <= 2**64, 'overlapping or wrapped tensor span')
            end = address + size
        validated = self.validation(arm, fill, 0)
        self.finish()
        return dict(binding=binding(case, item, arm), packet=observed.hex(), validation=list(validated))

    def replay(self, chunk, probes):
        for arm in ARMS:
            self.expect('DISPATCH ' + binding(self.case, self.item, arm))
        validations = {}
        for fill in FILLS if chunk is None else ('general',):
            results = {}
            for arm in ARMS:
                records = [self.validation(arm, fill, trial) for trial in range(3 if chunk is None else 1)]
                ensure(len(set(records)) == 1, 'non-repeating output')
                results[arm] = records[0]
                if fill == 'general':
                    ensure(list(records[0]) == probes['A' if arm == 'N' else arm]['validation'], 'host/replay disagreement')
            ensure(results['A'] == results['N'] and results['R'] == results['C'], 'wrong D')
            if self.case.index == 10475 or fill == 'exact':
                ensure(results['A'] == results['C'], 'identity control')
            validations[fill] = results
        samples = []
        if chunk is not None:
            for block, slot, arm in schedule(chunk):
                prefix = f'SLOT {block} {slot} {binding(self.case, self.item, arm)} {self.case.launches} '
                line = self.pop()
                ensure(line.startswith(prefix), f'bad binding or slot order: {block}/{slot}/{arm}')
                fields = line[len(prefix):].split(' ')
                ensure(len(fields) == 7 and all(re.fullmatch(r'(?:0|[1-9]\d*)\.\d{9}', value) for value in fields), 'event shape')
                times = tuple(event_time(field, self.case.launches) for field in fields)
                samples.append((block, slot, arm, times))
        self.finish()
        return validations, samples
