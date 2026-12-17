#!/usr/bin/env python3
"""Usage: python3 -B -m unittest discover -s polymorphic-tensile/tools/demand -p test_probe.py."""

from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import guard
from identify import DELTA_C, admission, excess, exposure, service, signal
import probe


def transcript():
    assignment = '01234567' * 38
    lines = ['device gfx942 304 70226015 70226015 2100000 1300000 4194304 100000 19 4096 time']
    for count in probe.CAL:
        lines.append(f'calibrated-check {count} 77824 {assignment}')
    for burst, flops, arm in probe.COORDS:
        lines.append(f'verified {burst} {flops} {arm} 77824 {assignment}')
    for block in range(9):
        for slot in range(4):
            count = probe.CAL[(block + int(slot in (1, 2))) % 2]
            lines.append(f'clock {block} {slot} {count} {count / 500:.9f} 2000 100 {assignment*4}')
        for pos in range(6):
            pair = (block + pos) % 6
            for slot in range(10):
                arm = (block + pos + min(slot, 9 - slot)) % 5
                lines.append(f'slot {block} {probe.BURSTS[pair%2]} {probe.MATH[pair//2]} {slot} {arm} '
                             f'1.000000000 2000 100 {assignment*4}')
    return ('\n'.join([*lines, 'complete']) + '\n').encode('ascii')


class Reader(unittest.TestCase):
    def test_quarantine(self):
        work = dict.fromkeys(probe.COUNTERS, 1216)
        second = dict.fromkeys(probe.SERVICE, 1216)
        self.assertEqual(service(work, second, 19, 0)['stalled'], 1.)
        for target, name, value in [(work, 'SQ_WAVES_sum', 1), (second, 'SQ_WAVES_sum', 1),
                                    (second, 'TCC_EA0_RDREQ_LEVEL_sum', -1),
                                    (second, 'TCC_CYCLE_sum', 1), (second, 'DEMAND_MAX_RDREQ', 0),
                                    (work, 'TCC_EA0_RDREQ_32B_sum', 1217)]:
            target[name] = value
            result = service(work, second, 19, 0)
            self.assertTrue(result['quarantined'])
            self.assertEqual(set(result), {'counts', 'service_counts', 'waves_match', 'quarantined'})
            target[name] = 1216

    def test_counter_sequence(self):
        header = b'Dispatch_Id,Agent_Id,Queue_Id,Grid_Size,Workgroup_Size,Kernel_Name,Counter_Name,Counter_Value\n'
        body = [f'{index},Agent 2,4,77824,256,{probe.SYMBOLS[int(index>2)]},{name},10\n'.encode()
                for index in range(1, 123) for name in probe.COUNTERS]
        raw = header + b''.join(body)
        self.assertEqual(len(probe.profile(raw)), 30)
        for bad in (raw.replace(probe.SYMBOLS[1].encode(), b'not_our_reader'),
                    raw.replace(b'Agent 2', b'Agent 3', 1), raw + body[4],
                    raw.replace(b'\n82,', b'\n123,'), raw[:-len(body[-1])]):
            with self.assertRaises(ValueError):
                probe.profile(bad)

    def test_bound_file_and_busy(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            attempt = root / 'frame'
            with patch('guard.idle', return_value={'sclk': '(100Mhz)', 'mclk': '(500Mhz)'}), \
                 patch('guard.time.sleep'):
                guard.run(attempt, {'mode': 'profile'}, ['bash', '-c', 'mkdir "$1/pmc"; '
                          'echo frame > "$1/pmc/frame_counter_collection.csv"', '_', str(attempt)], {})
            guard.capture(attempt)
            path = guard.pmc_file(attempt)
            path.write_bytes(b'wrong')
            with self.assertRaises(ValueError):
                guard.capture(attempt)
            path.with_name('extra_counter_collection.csv').symlink_to(path)
            with self.assertRaises(ValueError):
                guard.pmc_file(attempt)
            for label, sequence in [('prelaunch_busy', [BlockingIOError()]),
                                    ('launched_failure', [{}, BlockingIOError()])]:
                with patch('guard.idle', side_effect=sequence), patch('guard.time.sleep'), \
                     self.assertRaises(BlockingIOError):
                    guard.run(root / label, {}, ['true'], {})
                self.assertEqual(guard.read(root / label / 'end.json')['outcome'], label)

    def test_frame(self):
        raw = transcript()
        hardware, blocks = probe.unpack(raw, 'time', 19, 4096)
        self.assertEqual(len(hardware), 6)
        self.assertEqual(len(blocks), 9)
        self.assertEqual(blocks[1]['slots'][4, 384, 2][1]['kb_per_xcd'], [608] * 32)
        self.assertEqual(probe.decompress(probe.compress(raw)), raw)
        for broken in (raw[:-10], raw + b'junk', raw.replace(b'77824', b'0', 1),
                       raw.replace(b'slot 0', b'slot 1', 1), raw.replace(b'304', b'305', 1),
                       raw.replace(b'4096', b'8192', 1), raw.replace(b'1.000000000', b'nan', 1),
                       raw.replace(b'01234567', b'01234566')):
            with self.assertRaises(ValueError):
                probe.unpack(broken, 'time', 19, 4096)

    def test_admission(self):
        self.assertEqual(signal([1.] * 7 + [-.1] * 2, .5), 0)
        self.assertEqual(signal([1.] * 8 + [-.1], .5), 1)
        self.assertEqual(signal([1.] * 9, 1.), 0)
        item = {'direction': 1, 'pad_direction': 0, 'medians': {'gap': 8., 'relative': .2}}
        record = {'1:0': dict(item, medians={'relative': .1}), '4:0': item,
                  '4:384': dict(item, dominant_blocks=8, medians={'gap': 6.}),
                  'pressure': dict(direction=1, relative=.1, separated=True)}
        rows = [deepcopy(record) for _ in range(6)]
        self.assertGreater(admission(rows[:3])['b4'], .2)
        self.assertEqual(exposure(rows, True), .75)
        self.assertIsNone(exposure(rows, False))
        for field, value in [('dominant_blocks', 7), ('medians', {'gap': 9.}), ('direction', -1)]:
            bad = deepcopy(rows)
            bad[1]['4:384'][field] = value
            self.assertIsNone(exposure(bad, True))
        rows[0]['pressure']['direction'] = -1
        self.assertIsNone(admission(rows[:3]))
        rows[0]['pressure']['direction'] = 1
        rows[1]['4:0']['pad_direction'] = 1
        self.assertIsNone(admission(rows[:3]))

    def test_knots(self):
        def arm(value):
            return dict(direction=1, pad_direction=0, medians={'relative': value * DELTA_C})

        rows = [{'1:0': arm(low), '4:0': arm(high), 'pressure': dict(direction=1, separated=True)}
                for low, high in ((.0625, .125), (.125, .25), (.25, .5))]
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'reduced.json'
            guard.write(path, admission(rows))
            knots = guard.read(path)
        for kib, value in [(0, 0), (76, .0625), (152, .125), (380, .1875), (608, .25), (999, .25)]:
            self.assertEqual(excess(knots, kib) * DELTA_C, value * DELTA_C)
        rows[0]['1:0']['medians']['relative'] = .8
        rows[1]['1:0']['medians']['relative'] = .8
        self.assertIsNone(admission(rows))
        rows[0]['1:0']['direction'] = -1
        self.assertEqual(admission(rows), dict(b1=0, b4=.25, low_admitted=False))
        self.assertEqual(excess(None, 608), 0)
