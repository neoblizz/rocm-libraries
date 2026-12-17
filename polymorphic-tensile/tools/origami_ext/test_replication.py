#!/usr/bin/env python3
"""Usage: python3 -B polymorphic-tensile/tools/origami_ext/test_replication.py"""

import unittest

import exposure
from replication import level


def frame(gap, arithmetic):
    return [[[100] * 2, [100 + gap] * 2, [arithmetic] * 2] for _ in range(7)]


class Admission(unittest.TestCase):
    def setUp(self):
        self.cells = {(pitch, pad, intensity): frame(0 if pad else gap, 150 if intensity else 5)
                      for pitch in (2048, 4096, 8192) for pad in (0, 128)
                      for intensity, gap in ((0, 10), (16, 4), (128, 2))}

    def test_all_eligible_signals_contribute(self):
        result = level(self.cells)
        self.assertEqual(result['private_controls'], 3)
        self.assertEqual(result['eligible'], [16, 128])
        self.assertAlmostEqual(result['exposure'], .3)
        self.assertEqual(exposure.PITCH, (4096, 8192))

    def test_arithmetic_gate_requires_every_pitch(self):
        self.cells[2048, 0, 16] = frame(4, 105)
        self.assertEqual(level(self.cells)['eligible'], [128])
        self.cells[8192, 0, 128] = frame(2, 105)
        self.assertIsNone(level(self.cells)['exposure'])

    def test_one_failed_control_excludes_the_level(self):
        for key, changed in [((2048, 0, 0), frame(0, 5)), ((4096, 128, 0), frame(10, 5)),
                             ((8192, 0, 128), frame(0, 150)), ((8192, 0, 16), frame(11, 150))]:
            with self.subTest(key=key):
                self.assertIsNone(level({**self.cells, key: changed})['exposure'])


if __name__ == '__main__':
    unittest.main()
