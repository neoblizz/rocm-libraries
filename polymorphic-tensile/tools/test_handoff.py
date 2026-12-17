#!/usr/bin/env python3
"""Usage: python3 tools/test_handoff.py — offline receipt and evidence rejection checks."""

import csv
import hashlib
import json
from pathlib import Path
import unittest

import handoff_columns as columns


class ColumnChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with columns.RECEIPTS.open(newline='') as stream:
            cls.header, *cls.rows = csv.reader(stream, strict=True)

    def test_committed(self):
        record = columns.PROJECT / 'graph/edits/codex-handoff-qualification.json'
        delta = json.loads(record.read_text())['measured_delta']
        self.assertEqual(hashlib.sha256(columns.RECEIPTS.read_bytes()).hexdigest(), delta['sha256'])
        self.assertEqual(self.header, columns.HEADER)
        columns.verify(self.rows)

    def test_bad_or_missing_field(self):
        for pos, key in enumerate(self.header):
            for replacement in ('', '0' if self.rows[0][pos] != '0' else '1'):
                first = self.rows[0].copy()
                first[pos] = replacement
                with self.subTest(field=key, value=replacement), self.assertRaises(ValueError):
                    columns.verify([first, *self.rows[1:]])

    def test_incomplete_duplicate_and_malformed(self):
        for rows in ([], self.rows[:-1], self.rows + [self.rows[-1]], [self.rows[0], *self.rows[:-1]],
                     [self.rows[0][:-1], *self.rows[1:]], [self.rows[0] + [''], *self.rows[1:]]):
            with self.assertRaises(ValueError):
                columns.verify(rows)

    def test_object_binding(self):
        device = Path('device')
        lines = ['loaded code object device/Kernels.so-000-gfx1201.hsaco',
                 'loaded code object device/TensileLibrary_F8F8_SF8_HA_Bias_SAB_SCD_SAV_UA_Type_F8S_'
                 'HPA_Contraction_l_Alik_Bljk_Cijk_Dijk_gfx1201.co']
        columns.check_objects(lines, device, '9468')
        for loads, path, index in ((lines, Path('other'), '9468'), (lines, device, '1514'),
                                   (lines[:1], device, '9468'), (lines * 2, device, '9468')):
            with self.assertRaises(ValueError):
                columns.check_objects(loads, path, index)


if __name__ == '__main__':
    unittest.main()
