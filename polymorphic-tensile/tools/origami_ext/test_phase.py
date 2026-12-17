#!/usr/bin/env python3
"""Usage: python3 polymorphic-tensile/tools/origami_ext/test_phase.py"""

import unittest
from unittest.mock import Mock

from phase import ROOT, parse_time, reduce_slots


class PhaseReplay(unittest.TestCase):
    slots = ROOT / "graph/origami/phase.txt"

    def test_publication(self):
        result = reduce_slots(self.slots)
        self.assertEqual([result[size]["admitted"] for size in (32, 256)], [0, 0])
        self.assertAlmostEqual(result[256]["delta"], 0.01953791296926055)

    def test_float_event_format(self):
        self.assertEqual(parse_time("34.450750798"), 34.450750798)
        for value in ("3_4.450750798", "34.45", "34.450750799", "034.450750798", "nan"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_time(value)

    def test_well_formed_substitution(self):
        rows = self.slots.read_bytes().splitlines(keepends=True)
        rows[3] = rows[3].replace(b"34.450750798", b"62.500000000")
        self.assertEqual(parse_time(rows[3].split()[-1].decode()), 62.5)
        path = Mock()
        path.read_bytes.return_value = b"".join(rows)
        with self.assertRaisesRegex(ValueError, "unbound phase acquisition"):
            reduce_slots(path)


if __name__ == "__main__":
    unittest.main()
