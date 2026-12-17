#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand:$BUILD/py python3 -B -m unittest kstart.test_probe."""

from copy import deepcopy
from math import exp, log
from unittest import TestCase
from unittest.mock import patch

from guard import encode, read, sha
from kstart import acquire, contrast, frame, model, worker
from kstart.registry import STORE


PLAN = read(STORE / 'probe.json')
ROW = PLAN['rows'][0]
LAUNCH = ROW['launch']


def fixture(stage='probe'):
    rows, cols, depth, _, index, uid, symbol, groups, _, calls, threads, _ = LAUNCH
    packets = frame.packets_for(LAUNCH, stage == 'probe')
    lines = ['DEVICE gfx942 304 70226015 70226015 2100000', f'PICK {index} {uid} {symbol}']
    for pattern in frame.PATTERNS:
        for arm, packet in enumerate(packets):
            if pattern == 'exact':
                lines.append(f'BIND {arm} 136 {groups * threads} 1 1 {threads} 1 1 0 0 {packet}')
            lines.append(f'GATE {pattern} {arm} 0 {rows * cols} {frame.exact(rows, cols, depth)}')
    signature = sha(('\n'.join(lines) + '\n').encode())
    lines.append('IDENTITY ' + signature)
    if stage != 'gate':
        for block, slot, turn, role, arm in frame.schedule(2 if stage == 'probe' else 1):
            lines.append(f'SLOT {block} {slot} {turn} {role} {arm} {calls} 2.000000000 1.000000000')
    lines.append('END')
    return '\n'.join(lines) + '\n'


def sample(signal=0., sham=0.):
    blocks = [[[value, value] for value in [exp(-signal), 1., exp(-sham), 1.]] for _ in range(12)]
    return dict(contrast.contrast(blocks, 0.), spread=.5)


def utc(second):
    return f'2026-12-17T00:00:{second:02d}.100000+00:00'


class Frame(TestCase):
    def test_mirrors(self):
        data = frame.parse_frame(fixture(), LAUNCH, 'probe')
        self.assertEqual(data['packets'], ROW['packets'])
        self.assertEqual(set(data['blocks']), {'M', 'N'})
        self.assertEqual(data['blocks']['N'], [[[2.] * 2] * 4] * 12)
        for axes in (1, 2):
            blocks = list(frame.schedule(axes))
            for offset in range(0, len(blocks), 8):
                roles = [slot[3] for slot in blocks[offset:offset + 8]]
                self.assertEqual(roles, roles[::-1])
                self.assertEqual(sorted(roles[:4]), list(range(4)))

    def test_gate_matches_timing(self):
        gate = frame.parse_frame(fixture('gate'), LAUNCH, 'gate')
        measured = fixture('measure')
        timed = frame.parse_frame(measured, LAUNCH, 'measure', gate['identity'])
        self.assertEqual(dict(timed, blocks={}, host=[]), gate)
        with self.assertRaises(ValueError):
            frame.parse_frame(measured, LAUNCH, 'measure', '0' * 64)

    def test_refuse_invalid_record(self):
        raw = fixture()
        for old, changed in [('PICK 66 ', 'PICK 0 '), (str(LAUNCH[5]), '0'), (LAUNCH[6], 'b' * 64),
                             (ROW['packets'][0], ROW['packets'][1]), ('GATE cols 3 0 ', 'GATE cols 3 1 '),
                             ('GATE exact 0 0 ', 'GATE exact 0 1 '), ('DEVICE gfx942', 'DEVICE gfx950'),
                             ('SLOT 0 0 0 0 2', 'SLOT 0 0 0 0 1'), (' 2.000000000', ' 0.000000000'),
                             ('SLOT 11 15', 'SLOT 11 14'), ('END\n', ''), ('END\n', 'END\nEND\n')]:
            with self.subTest(old=old), self.assertRaises(ValueError):
                frame.parse_frame(raw.replace(old, changed, 1), LAUNCH, 'probe')

    def test_schedule_matches_release(self):
        self.assertEqual(len(worker.schedule('probe', PLAN, None)), 8)
        for field, value in [('index', 0), ('index', True), ('uid', None), ('body', ''), ('symbol', ''),
                             ('packets', []), ('lane', 'local')]:
            damaged = deepcopy(PLAN)
            damaged['rows'][0][field] = value
            with self.subTest(field=field), self.assertRaises((KeyError, ValueError)):
                worker.schedule('probe', damaged, None)


class Acquisition(TestCase):
    def test_exact_approval(self):
        pin = 'b' * 40
        lines = [f'APPROVED probe {pin}', 'issued 2026-12-17T00:00:00Z']
        self.assertEqual(worker.authorize({'probe': pin}, lines, utc(1))['permits']['probe']['line'], lines[0])
        for invalid in [[], lines[:1], lines * 2, [lines[0][:-1], lines[1]], [lines[0], lines[1][:-1]],
                        [lines[0], 'issued 2026-12-17T00:00:10Z']]:
            with self.assertRaises(ValueError):
                worker.authorize({'probe': pin}, invalid, utc(1))

    @patch('kstart.acquire.revision_time', return_value=0)
    def test_receipts(self, _time):
        raw = fixture()
        pin = 'b' * 40
        lines = [f'APPROVED probe {pin}', 'issued 2026-12-17T00:00:00Z']
        request = dict(approval=worker.authorize({'probe': pin}, lines, utc(1)), stage='probe',
                       key={'uid': ROW['uid']}, command=['probe', *LAUNCH, '-'], prior='-')
        opening = dict(left=utc(2), device=utc(2), right=utc(3))
        begin = dict(opening=opening, started=utc(4), pins=request)
        sample = dict(sclk='(123Mhz)', mclk='(123Mhz)', model='0x74a9')
        end = dict(before=sample, after=sample, launched=utc(5), ended=utc(6), outcome='complete',
                   status=0, stdout_sha256=sha(raw.encode()), stderr_sha256=sha(b''), begin_sha256=sha(encode(begin)))
        entry = dict(begin=begin, end=end, stdout=raw, closing=dict(left=utc(7), device=utc(7), right=utc(8)))
        self.assertIsNone(acquire.validate(entry, request, 0)[1]['refusal'])
        for field, replacement in [('status', False), ('before', {}), ('stdout_sha256', '0' * 64),
                                   ('ended', utc(9)), ('launched', utc(4)), ('outcome', 'busy'),
                                   ('outcome', 'rejected'), ('outcome', 'interference')]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                acquire.validate(dict(entry, end=dict(end, **{field: replacement})), request, 0)
        for field, replacement in [('closing', {}), ('begin', dict(begin, started=utc(1))), ('stdout', '')]:
            with self.assertRaises(ValueError):
                acquire.validate(dict(entry, **{field: replacement}), request, 0)
        with self.assertRaises(ValueError):
            acquire.validate(entry, dict(request, key={}), 0)


class Estimator(TestCase):
    def test_signed_law_null_and_vetoes(self):
        rows = [dict(uid=index, problem=index, body=index, refusal=None,
                     axes=dict(M=sample(.03), N=sample(-.03))) for index in range(8)]
        estimates = contrast.identify(rows)
        self.assertAlmostEqual(estimates['rates']['M'], .06)
        self.assertAlmostEqual(estimates['rates']['N'], -.06)
        for replacement in (sample(-.03), sample(.03, .02)):
            rows[0]['axes']['M'] = replacement
            self.assertIsNone(contrast.identify(rows)['rates']['M'])
        for row in rows:
            row['axes']['M'] = sample(.001)
        self.assertIsNone(contrast.identify(rows)['rates']['M'])
        rows[0]['refusal'] = 'busy'
        self.assertEqual(contrast.identify(rows)['rates'], dict(M=None, N=None))
        with self.assertRaises(ValueError):
            contrast.identify(rows[:7])

    def test_floors(self):
        self.assertEqual(contrast.direction([.01] * 12, .01), 0)
        self.assertEqual(contrast.direction([.02] * 9 + [0.] * 3, .01), 0)
        self.assertEqual(contrast.direction([.02] * 10 + [0.] * 2, .01), 1)
        self.assertEqual(sample(.001)['active']['floor'], contrast.MINIMUM)
        with self.assertRaises(ValueError):
            contrast.contrast([[[1., 1.]] * 4] * 11, 0.)

    def test_native_sign(self):
        packets = frame.packets_for(LAUNCH, False)
        for rate in (None, .02, -.02):
            priced = model.price(ROW, PLAN['kernels'][ROW['uid']], packets, dict(M=rate, N=None))['M']
            change = priced['delta_pct']
            self.assertAlmostEqual(log((100 + change['kstart']) / (100 + change['ext'])), (rate or 0.) / 2)
        with self.assertRaises(ValueError):
            model.price(ROW, PLAN['kernels'][ROW['uid']], packets, dict(M=float('nan'), N=None))
