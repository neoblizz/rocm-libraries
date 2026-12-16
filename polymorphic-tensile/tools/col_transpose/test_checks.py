#!/usr/bin/env python3
"""Usage: python3 -B test_checks.py. Replay and mutate the sealed panel; no GPU."""

from copy import deepcopy
import unittest

from score import SUMMARY, decision, interval, published, render
from checks import LOCKS, PANEL, check_gate, load, replay, validate

HOT = 'kv8192'


class EvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.panel = published()
        cls.info = cls.panel['build']
        cls.cell = cls.panel['cells'][HOT]
        cls.probes, _ = check_gate(HOT, cls.cell['gate'], cls.info)

    def change(self, lines, prefix, position, value):
        index, = [index for index, line in enumerate(lines) if line.startswith(prefix)]
        fields = lines[index].split(' ')
        self.assertNotEqual(fields[position], value)
        fields[position] = value
        lines[index] = ' '.join(fields)

    def test_positive(self):
        self.assertEqual(render(self.panel).encode(), SUMMARY.read_bytes())
        self.assertEqual(interval(range(1, LOCKS + 1)), (10, 23))
        self.assertEqual(tuple(self.panel['cells']), PANEL)
        null = dict(median_pct=0, sd_pp=0.6)
        self.assertEqual(decision(dict(low_pct=0.1, high_pct=0.4), null), ('slower', 'inside'))
        self.assertEqual(decision(dict(low_pct=-0.1, high_pct=0.7), null), ('unresolved', 'outside'))
        self.assertEqual(decision(dict(low_pct=-2, high_pct=-1), dict(null, sd_pp=1.01)), ('faster', 'noisy'))

    def test_observed_path(self):
        for position, value in [(2, '0'), (3, ''), (3, '10132'), (4, ''), (4, '1'), (5, '0' * 64), (6, '1')]:
            with self.subTest(field=position, value=value):
                gate = deepcopy(self.cell['gate'])
                self.change(gate['probes']['P']['lines'], 'OBS P ', position, value)
                with self.assertRaises(ValueError):
                    check_gate(HOT, gate, self.info)
        for old, new in [(' g(512,', ' g(128,'), ('WGM: 1,', 'WGM: 8,'), ('$BUILD/base/', '$BUILD/square/'),
                         ('01 00 20 01 (', '01 00 20 02 ('), ('[8..11]', '[8..13]'), ('VALID P ', 'FAILED P ')]:
            with self.subTest(token=old):
                gate = deepcopy(self.cell['gate'])
                probe = gate['probes']['P']
                probe['lines'] = [line.replace(old, new) for line in probe['lines']]
                self.assertNotEqual(gate, self.cell['gate'])
                with self.assertRaises(ValueError):
                    check_gate(HOT, gate, self.info)

    def test_exact_cannot_be_replicated_columns(self):
        for group in ('ET', 'PV'):
            with self.subTest(group=group):
                gate = deepcopy(self.cell['gate'])
                lines = gate['verify']['lines']
                reference, = [line.split()[-2:] for line in lines if line.startswith('VALID A exact 0 ')]
                for arm in group:
                    for trial in range(3):
                        for position, value in zip((-2, -1), reference, strict=True):
                            self.change(lines, f'VALID {arm} columns {trial} ', position, value)
                with self.assertRaisesRegex(ValueError, 'hash reused'):
                    check_gate(HOT, gate, self.info)

    def test_dispatch_and_validation(self):
        for prefix, field, value in [('DISPATCH P ', 3, ''), ('DISPATCH P ', 4, '1'),
                                     ('DISPATCH P ', 5, '0' * 64), ('DISPATCH T ', 6, '0' * 64),
                                     ('DISPATCH P ', 7, '0' * 64), ('DISPATCH P ', 9, '128'),
                                     ('VALID P columns 1 ', 6, '1'), ('VALID A columns 0 ', 7, '-1'),
                                     ('VALID E exact 2 ', 8, '0' * 64), ('VALID V general 0 ', 9, '0' * 64)]:
            with self.subTest(prefix=prefix, field=field):
                gate = deepcopy(self.cell['gate'])
                self.change(gate['verify']['lines'], prefix, field, value)
                with self.assertRaises(ValueError):
                    check_gate(HOT, gate, self.info)

    def test_incomplete_gates(self):
        for fault in ('truncated', 'extra', 'missing', 'host', 'exit', 'boolean', 'stderr'):
            with self.subTest(fault=fault):
                gate = deepcopy(self.cell['gate'])
                trial = gate['verify']
                if fault == 'truncated':
                    trial['lines'].pop(-2)
                elif fault == 'extra':
                    trial['lines'].insert(-1, trial['lines'][-2])
                elif fault == 'missing':
                    gate['probes'].pop('V')
                elif fault == 'host':
                    gate['probes']['P']['host'] = self.info['host']
                elif fault == 'stderr':
                    trial['err'] = 'FAILED\n'
                else:
                    trial['exit'] = False if fault == 'boolean' else 1
                with self.assertRaises(ValueError):
                    check_gate(HOT, gate, self.info)

    def test_timing_slots(self):
        for field, value in [(1, '2'), (2, '8'), (3, 'N'), (4, '0' * 64), (5, '2'), (6, ''), (7, 'NaN'),
                             (8, '1.123456789'), (9, '0.000000000'), (10, '-1.000000000'), (11, '1e3')]:
            with self.subTest(field=field):
                trial = deepcopy(self.cell['chunks'][0])
                self.change(trial['lines'], 'SLOT 0 0 ', field, value)
                with self.assertRaises(ValueError):
                    replay(HOT, trial, self.probes, self.info, 0)

    def test_inventory_and_order(self):
        with self.assertRaises(ValueError):
            load('{"exit":0,"exit":0}')
        for fault in ('missing', 'renumber', 'partial', 'wrong_build', 'missing_slot', 'extra_slot', 'reorder'):
            with self.subTest(fault=fault):
                panel = deepcopy(self.panel)
                chunks = panel['cells']['bb512']['chunks']
                lines = chunks[0]['lines']
                if fault == 'missing':
                    panel['cells'].pop('ff512')
                elif fault == 'renumber':
                    chunks[1] = deepcopy(chunks[0])
                    for index, line in enumerate(lines):
                        if line.startswith('SLOT '):
                            fields = line.split()
                            fields[1] = str(int(fields[1]) + 8)
                            chunks[1]['lines'][index] = ' '.join(fields)
                elif fault == 'partial':
                    chunks.pop()
                elif fault == 'wrong_build':
                    panel['build']['client'] = '0' * 64
                elif fault == 'missing_slot':
                    lines.pop(-2)
                elif fault == 'extra_slot':
                    lines.insert(-1, lines[-2])
                else:
                    lines[-3], lines[-2] = lines[-2], lines[-3]
                with self.assertRaises(ValueError):
                    validate(panel)


if __name__ == '__main__':
    unittest.main()
