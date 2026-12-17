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

    def test_packet_abi_with_and_without_esm(self):
        data = columns.PROJECT / 'data'
        transpose = json.loads((data / 'codex_col_transpose_gfx1201.json').read_text())
        band = json.loads((data / 'codex_col_band_host_cap.json').read_text())
        layouts = [('\n'.join(transpose['cells']['ff512']['gate']['probes']['E']['lines']),
                    '9468', '1024', '4096', 200),
                   (band['biggate512']['traces'][0], '10555', '28672', '8192', 196)]
        for text, index, rows, depth, tail in layouts:
            columns.check_layout(text.splitlines(), index, rows, depth)
            truncated = text.replace(f'[{tail}..{tail + 7}] batchOffsetB: 00 00 00 00 00 00 00 00',
                                     f'[{tail}..{tail}] batchOffsetB: 00')
            shifted = text.replace('[0..3] gemm_count: 01 00 00 00', '[0..2] gemm_count: 01 00 00')
            shifted = shifted.replace('[4..7] internalArgs:', '[3..7] internalArgs:')
            shifted = '\n'.join(line.replace(' (', ' 00 (') if line.startswith('[3..7]') else line
                                for line in shifted.splitlines())
            for malformed in (truncated, shifted):
                self.assertNotEqual(text.splitlines(), malformed.splitlines())
                with self.subTest(pin=index), self.assertRaisesRegex(ValueError, 'wrong ABI extent'):
                    columns.check_layout(malformed.splitlines(), index, rows, depth)


if __name__ == '__main__':
    unittest.main()
