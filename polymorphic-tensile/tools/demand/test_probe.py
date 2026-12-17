#!/usr/bin/env python3
"""Usage: python3 -B -m unittest discover -s polymorphic-tensile/tools/demand -p test_probe.py."""

from copy import deepcopy
import unittest

from identify import admission, exposure, signal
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
        item = {'direction': 1, 'pad_direction': 0, 'medians': {'gap': 8.}}
        record = {'1:0': item, '4:0': item, '4:384': dict(item, dominant_blocks=8, medians={'gap': 6.}),
                  'pressure': dict(direction=1, relative=.1, separated=True)}
        rows = [deepcopy(record) for _ in range(6)]
        self.assertGreater(admission(rows[:3]), .1)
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
