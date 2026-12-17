"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m unittest detaxis.test_frame."""

import unittest

from detaxis import frame, worker
from detaxis.axis import compare
from detaxis.gates import score
from guard import sha
from kstart.worker import authorize


def fixture(row, timing=False, *, distinct=False):
    rows, cols, depth, _, dtype, index, uid, symbol, grid, threads, calls, _, *images = row['launch']
    lines = ['SINGLE 1 BUS_MATCH 1', 'DEVICE gfx942 304 70200000 70200000 2100000',
             f'PICK {index} {uid} {symbol}']
    signature = ''
    for pattern in frame.PATTERNS:
        for arm, image in enumerate(images):
            digest = sha((pattern + (str(arm) if distinct else '')).encode('ascii'))
            if pattern == 'exact':
                signature += image
                digest = frame.product(rows, cols, depth, dtype)
                lines.append(f'BIND {arm} {grid} {threads} {image}')
            signature += digest
            lines.append(f'GATE {pattern} {arm} 0 {rows * cols} {digest}')
    prior = sha(signature.encode('ascii'))
    lines.append('IDENTITY ' + prior)
    if timing:
        for block in range(12):
            order = frame.ORDER[block % 6]
            for slot, arm in enumerate(order + order[::-1]):
                lines.append(f'SLOT {block} {slot} {arm} {calls} 1.000000000 0.100000000')
    return '\n'.join(lines) + '\nEND\n', prior


class FrameTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan, cls.target, cls.grants, cls.cases = worker.inputs('axis')
        cls.row = cls.plan['rows'][0]
        cls.raw, cls.identity = fixture(cls.row)

    def test_all_shapes(self):
        for row, prior in self.cases.values():
            raw, identity = fixture(row)
            self.assertEqual(frame.decode(raw, 'axis', row, prior)['identity'], identity)

    def test_falsifiers_counted(self):
        transcript, _ = fixture(self.row, distinct=True)
        for arm, name in enumerate(('off', 'uso1', 'flip')):
            for axis in ('rows', 'cols'):
                raw = transcript.replace(f'GATE {axis} {arm} 0 ', f'GATE {axis} {arm} 1 ')
                result = frame.decode(raw, 'axis', self.row)['outputs'][name]
                prediction = self.row['predictions'][name]
                verdict = compare(prediction, {key: result[key]['differences'] for key in ('rows', 'cols')})
                self.assertEqual(verdict['violations'], [axis] if axis in prediction['preserved'] else [])

    def test_equal_outputs_require_equal_counts(self):
        rows, cols = self.row['launch'][:2]
        total = rows * cols
        for invalid in (self.raw.replace('GATE rows 0 0 ', 'GATE rows 0 1 '),
                        self.raw.replace(f'GATE cols 1 0 {total} ', f'GATE cols 1 0 {total - cols} '),
                        self.raw.replace(f'GATE general 2 0 {total} ', f'GATE general 2 0 {total - 1} ')):
            with self.assertRaisesRegex(ValueError, 'conflicting counts'):
                frame.decode(invalid, 'axis', self.row)

    def test_timing_requires_complete_metadata_match(self):
        row = worker.inputs('column')[0]['rows'][0]
        raw, identity = fixture(row, distinct=True)
        prior = frame.decode(raw, 'column', row)
        timed, _ = fixture(row, True, distinct=True)
        frame.match_gate(frame.decode(timed, 'time', row, identity), prior)
        for changed in (timed.replace('GATE cols 0 0 ', 'GATE cols 0 1 '),
                        timed.replace('70200000', '70200001', 1)):
            with self.assertRaisesRegex(ValueError, 'full gate metadata'):
                frame.match_gate(frame.decode(changed, 'time', row, identity), prior)

    def test_missing_does_not_erase_violation(self):
        rows = self.plan['rows'][:2]
        raw = fixture(self.row, distinct=True)[0].replace('GATE cols 0 0 ', 'GATE cols 0 1 ')
        records = {rows[0]['id']: dict(receipt_sha256=sha(raw.encode()), refusal=None,
                                       validation=frame.decode(raw, 'axis', rows[0])),
                   rows[1]['id']: dict(receipt_sha256=sha(b''), refusal='busy', validation=None)}
        summary, arms = score(dict(rows=rows), records)
        self.assertEqual(summary['verdict'], 'falsified')
        self.assertEqual(len(summary['violations']), 1)
        self.assertEqual(len(summary['missing']), 1)
        self.assertEqual(len(arms), 3)
        records[rows[0]['id']]['validation'] = frame.decode(self.raw, 'axis', rows[0])
        self.assertEqual(score(dict(rows=rows), records)[0]['verdict'], 'incomplete')

    def test_column_acceptance_and_discrimination(self):
        row = worker.inputs('column')[0]['rows'][0]
        plan = dict(cohort='column', rows=[row])
        raw, _ = fixture(row, distinct=True)

        def assess(transcript):
            valid = frame.decode(transcript, 'column', row) if transcript else None
            item = dict(receipt_sha256=sha(transcript.encode()), refusal=None if valid else 'busy', validation=valid)
            return score(plan, {row['id']: item})[0]['column']

        self.assertTrue(assess(raw)['accepted'])
        self.assertFalse(assess(raw)['discriminating'])
        active = assess(raw.replace('GATE rows 2 0 ', 'GATE rows 2 7 ').replace('GATE cols 0 0 ', 'GATE cols 0 4 '))
        self.assertTrue(active['accepted'] and active['discriminating'])
        self.assertEqual(active['strata']['TT/exact'], dict(registered=1, tested=1, off_cols=1, e1_rows=1, e1_cols=0))
        self.assertFalse(assess(raw.replace('GATE cols 2 0 ', 'GATE cols 2 1 '))['accepted'])
        self.assertFalse(assess('')['accepted'])

    def test_omissions_and_tampering(self):
        for token in ('SINGLE 1', 'PICK ', 'BIND 2', 'GATE exact 1', 'GATE cols 0', 'GATE rows 2',
                      'GATE general 0', 'IDENTITY ', self.identity, 'END', self.row['launch'][12],
                      str(self.row['launch'][6]), self.row['symbol']):
            with self.subTest(token=token[:12]), self.assertRaises(ValueError):
                frame.decode(self.raw.replace(token, '-', 1), 'axis', self.row)
        for raw in (self.raw + 'END\n', self.raw.replace('GATE exact 0 0 ', 'GATE exact 0 1 '),
                    self.raw.replace('GATE cols 0 0 ', 'GATE cols 0 999999999 ')):
            with self.assertRaises(ValueError):
                frame.decode(raw, 'axis', self.row)

    def test_timing_needs_gate_and_all_slots(self):
        row = dict(self.row, predictions={'off': {'preserved': ['rows']}, 'uso1': {'preserved': ['rows', 'cols']},
                                          'e1': {'preserved': ['cols']}})
        raw, identity = fixture(row, True)
        self.assertEqual(len(frame.decode(raw, 'time', row, identity)['slots']), 72)
        with self.assertRaises(ValueError):
            frame.decode(raw, 'time', row, '0' * 64)
        for invalid in (raw.replace('SLOT 11 5', 'SLOT 11 4'), raw.replace('1.000000000', '0.000000000'),
                        raw.replace('GATE cols 2 0 ', 'GATE cols 2 1 ')):
            with self.assertRaises(ValueError):
                frame.decode(invalid, 'time', row, identity)

    def test_permit_and_lane(self):
        when = '2026-12-17T14:40:00.000000+00:00'
        lines = ['APPROVED panel ' + self.grants['panel'], 'issued 2026-12-17T14:39:00Z']
        for invalid in ([], lines[:1], lines * 2, lines[::-1], [lines[0], 'issued 2026-12-17T14:41:00Z']):
            with self.assertRaises(ValueError):
                authorize(self.grants, invalid, when)
        receipt = authorize(self.grants, lines, when)
        args = ['axis', self.grants['panel'], self.plan, self.target, self.grants, (self.row, '-'), receipt, {}]
        self.assertEqual(worker.bound(*args)['allocation']['physical'], '2')
        receipt['permits']['panel']['sha256'] = '0' * 64
        with self.assertRaises(ValueError):
            worker.bound(*args)
