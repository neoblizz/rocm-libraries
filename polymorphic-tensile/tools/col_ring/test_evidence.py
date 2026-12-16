#!/usr/bin/env python3
"""Usage: python3 -B test_evidence.py [--local] (CPU only, exact published panel)."""

import copy
import re
import sys
import unittest

from evidence import Trace, check_manifest, load
import hostcheck
from layout import CELLS, DATA, EDIT, SQUARE
from panel import ARMS, ensure, schedule
from report import collect, contrast, interval, read_record, validate


LOCAL = '--local' in sys.argv


def damage(lines, prefix, position, value):
    index = next(index for index, line in enumerate(lines) if line.startswith(prefix))
    words = lines[index].split(' ')
    ensure(words[position] != value, 'ineffective test mutation')
    words[position] = value
    lines[index] = ' '.join(words)


class EvidenceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = read_record()
        cls.good = validate(cls.record)

    def test_positive(self):
        self.assertEqual(len(self.good), 9 if SQUARE else 10)
        self.assertEqual(sum(len(rows) for _, rows in self.good.values()), 1728 if SQUARE else 2048)
        self.assertEqual(interval(range(1, 25)), (7, 18))
        self.assertEqual(interval(range(1, 41)), (14, 27))
        for name, (gates, rows) in self.good.items():
            self.assertEqual([(block, position, arm) for block, position, arm, _ in rows],
                             [slot for chunk in range(CELLS[name].locks) for slot in schedule(chunk)])
            self.assertEqual(gates['columns']['R'][0], '0')
            for arm in ARMS:
                for slot in range(8):
                    self.assertEqual(sum(current == arm and position == slot for _, position, current, _ in rows),
                                     2 * CELLS[name].locks)

    def test_position_null(self):
        rows = [(block, slot, arm, (100 + (slot - 3.5)**2,) * 7) for block, slot, arm in schedule(0)]
        for arm in 'CNR':
            self.assertEqual(contrast(rows, arm, 'A')['matched'], 0)

    def test_host_transfer(self):
        reports = load(hostcheck.OUT.read_text())
        hostcheck.verify(reports, self.record, self.good)
        for fault in ('lost cell', 'wrong host', 'short frame', 'wrong fill', 'wrong UID', 'wrong column'):
            with self.subTest(fault=fault):
                damaged = copy.deepcopy(reports)
                name = hostcheck.NAMES[0]
                traces = damaged[name]['traces']
                if fault == 'lost cell':
                    del damaged[name]
                elif fault == 'wrong host':
                    for row in damaged.values():
                        row['host'] = '0' * 64
                elif fault == 'short frame':
                    traces.pop()
                elif fault == 'wrong fill':
                    traces[2] = traces[1]
                elif fault == 'wrong UID':
                    traces[1] = traces[1].replace(str(CELLS[name].pin.uid), '0')
                elif fault == 'wrong column':
                    traces[2] = traces[2].replace(self.good[name][0]['columns']['C'][3], 'b' * 64)
                with self.assertRaises(ValueError):
                    hostcheck.verify(damaged, self.record, self.good)

    def test_manifest(self):
        for field, value in [('shape', [64, 64, True]), ('uid', True), ('scoped', 13.0),
                             ('images', self.record['manifest']['7886']['images'])]:
            with self.subTest(field=field):
                manifest = copy.deepcopy(self.record['manifest'])
                manifest['1514'][field] = value
                with self.assertRaises(ValueError):
                    check_manifest(manifest)
        manifest = copy.deepcopy(self.record['manifest'])
        manifest['10132']['images'][1] = 'a' * 64
        with self.assertRaisesRegex(ValueError, 'split bundle'):
            check_manifest(manifest)

    def test_fields(self):
        prefix = 'SLOT 0 0 '
        changes = [('uid', 6, '0'), ('missing UID', 6, ''), ('index', 5, '0'), ('mode', 4, '2'),
                   ('position', 2, '1'), ('arm', 3, 'N'), ('symbol', 7, 'b' * 64),
                   ('image', 8, 'f' * 64), ('packet', 9, 'e' * 64), ('word', 10, '1'),
                   ('grid', 11, '129'), ('threads', 12, '64'), ('launches', 13, '63'),
                   ('nan', -1, 'nan'), ('zero', -1, '0.000000000'), ('negative', -1, '-3.000000000'),
                   ('short', -1, ''), ('two fields', -1, '1.000000000 4.000000000'),
                   ('impossible event round trip', 14, '34.123456789')]
        for label, position, value in changes:
            with self.subTest(label=label):
                record = copy.deepcopy(self.record)
                damage(record['cells']['bb512']['chunks'][0], prefix, position, value)
                with self.assertRaises(ValueError):
                    validate(record)

    def test_external_commitments(self):
        for field in ('build', 'resources', 'exact matrix', 'exact column', 'inconsistent matrix'):
            with self.subTest(field=field):
                record = copy.deepcopy(self.record)
                lines = record['cells']['bb512']['verify']
                if field == 'build':
                    record['build'] = '0' * 64
                elif field == 'resources':
                    record['manifest']['1514']['resources'] = [[1, 1, 1], [1, 1, 1]]
                elif field.startswith('exact'):
                    for index, line in enumerate(lines):
                        if ' exact ' in line:
                            words = line.split()
                            words[8 if field == 'exact matrix' else 9] = 'e' * 64
                            lines[index] = ' '.join(words)
                else:
                    safe = next(line for line in lines if line.startswith('VALID C columns ')).split()[8]
                    for index, line in enumerate(lines):
                        if line.startswith(('VALID A columns ', 'VALID N columns ')):
                            lines[index] = line.replace(line.split()[8], safe)
                with self.assertRaises(ValueError):
                    validate(record)

    def test_gate(self):
        changes = [('START ', 3, 'hh'), ('START ', 4, '1023'), ('START ', 5, '128'),
                   ('START ', 6, '2048'), ('START ', 7, '1514'), ('DISPATCH R ', 2, '0'),
                   ('VALID R columns ', 3, '1'), ('VALID R columns ', 4, '37'),
                   ('VALID R columns ', 5, '4'), ('VALID R columns ', 6, '1'),
                   ('VALID C columns ', 7, '128'), ('VALID A columns ', 6, '524289'),
                   ('VALID R columns ', 8, 'failed'), ('VALID R columns ', 9, 'z' * 64),
                   ('VALID R general ', 8, '5' * 64), ('COMPLETE ', 0, 'FAILED')]
        for prefix, position, value in changes:
            with self.subTest(prefix=prefix, field=position):
                record = copy.deepcopy(self.record)
                damage(record['cells']['bb512']['verify'], prefix, position, value)
                with self.assertRaises(ValueError):
                    validate(record)

    def test_frame(self):
        for fault in ('missing cell', 'missing lock', 'lost repeat', 'duplicate slot', 'changed order',
                      'no run', 'extra status', 'missing probe', 'cross-wire', 'rebound UID', 'missing environment'):
            with self.subTest(fault=fault):
                record = copy.deepcopy(self.record)
                cell = record['cells']['bb512']
                lines = cell['chunks'][0]
                if fault == 'missing cell':
                    del record['cells']['kv8192']
                elif fault == 'missing lock':
                    cell['chunks'].pop()
                elif fault == 'lost repeat':
                    cell['verify'].pop(-2)
                elif fault == 'duplicate slot':
                    lines[-2] = lines[-3]
                elif fault == 'changed order':
                    lines[-2], lines[-3] = lines[-3], lines[-2]
                elif fault == 'no run':
                    cell['verify'].insert(0, 'NO_RUN')
                elif fault == 'extra status':
                    lines.append('VALIDATION FAILED')
                elif fault == 'missing probe':
                    del cell['probes']['A']
                elif fault == 'cross-wire':
                    cell['probes']['R'] = cell['probes']['C']
                elif fault == 'rebound UID':
                    record['manifest']['1514']['uid'] += 1
                elif fault == 'missing environment':
                    del record['device']
                with self.assertRaises(ValueError):
                    validate(record)
        with self.assertRaises(ValueError):
            load('{"uid":1,"uid":2}')

    if LOCAL:
        def test_local(self):
            self.assertEqual(collect(), self.record)
            manifest = self.record['manifest']['1514']
            raw = (DATA / 'raw/bb512/R.log').read_text()
            pointer, = re.findall(r'\[32\.\.39\] a: .*\((0x[0-9a-f]+)\)', raw)
            overlap = int(pointer, 16) + 2 * CELLS['bb512'].period
            changed = re.sub(r'(?m)^\[40\.\.47\] b: .*$',
                             f'[40..47] b: {overlap.to_bytes(8, "little").hex(" ")} ({hex(overlap)})', raw)
            with self.assertRaisesRegex(ValueError, 'overlapping'):
                Trace(changed, 'bb512', manifest, 'probe').probe('R')
            for old, new in [('OBS R 2 13 ', 'OBS R 2 12 '), ('Running kernel: ', 'Running kernel: other'),
                             ('Kernel Cijk_', 'Kernel wrong_'), (' g(128, 1, 1)', ' g(127, 1, 1)'),
                             ('[4..7] internalArgs: 01', '[4..7] internalArgs: 00'),
                             (f'/{EDIT}/library', '/base/library'), ('VALID R ', 'FAILED R '),
                             ('strideA1:', 'strideB1:'), ('COMPLETE ', 'NO_RUN\nCOMPLETE ')]:
                with self.subTest(old=old):
                    self.assertIn(old, raw)
                    with self.assertRaises(ValueError):
                        Trace(raw.replace(old, new), 'bb512', manifest, 'probe').probe('R')


if __name__ == '__main__':
    if LOCAL:
        sys.argv.remove('--local')
    unittest.main()
