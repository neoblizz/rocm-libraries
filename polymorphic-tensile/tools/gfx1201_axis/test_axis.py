"""Usage: from polymorphic-tensile, PYTHONPATH=tools python3 -B -m unittest gfx1201_axis.test_axis."""

import unittest

from detaxis.packet import uid_number
from gfx1201_axis.frame import SAMPLE, forecast
from gfx1201_axis.worker import WARNING, classify, decode, load, termination
from graph_origami.evidence import sha


class TestLocalAxis(unittest.TestCase):
    def test_exact_termination_diagnostic_only(self):
        self.assertEqual(termination(b''), 'empty')
        self.assertEqual(termination(WARNING), 'two_signals')
        for invalid in [WARNING * 2, WARNING.replace(b'2', b'103'), WARNING + b'ERROR', b'\n']:
            with self.assertRaises(ValueError):
                termination(invalid)

    def test_clamp_and_driver_boundary(self):
        base = dict(M=128, N=65, K=256, dtype='bf16', dest='f32', layout='TN',
                    mt=[64, 64, 32], su=32, shift=2, sum=0, pgr=2)
        for changes, protected in [({}, ['cols']), ({'sum': 1}, ['rows']),
                                   ({'K': 255}, ['rows', 'cols']), ({'M': 64}, ['rows', 'cols']),
                                   ({'sum': 1, 'N': 64}, ['rows', 'cols'])]:
            pred = forecast(dict(base, **changes))['prediction']
            self.assertEqual(pred, dict(axis_su_on=protected, uso1=['rows', 'cols']))
        with self.assertRaises(ValueError):
            forecast(dict(base, sum=3))

    def test_registration(self):
        cases = load(SAMPLE)
        for key in ('id', 'solution_index', 'symbol', 'uid'):
            self.assertEqual(len(cases), len({row[key] for row in cases}))
        for case in cases:
            off, strict = case['words']
            self.assertEqual(off & 65535, strict)
            self.assertEqual(strict & 16383, 1)
            self.assertEqual(off >> 16, case['su'] + 256 * case['shift'] + 8192 * case['sum'])
            for key, value in forecast(case).items():
                self.assertEqual(case[key], value)

    def test_extra_preservation_is_not_a_violation(self):
        case = dict(M=64, N=64, prediction=dict(axis_su_on=['cols']))
        counts = dict(su_on_rows=0, su_on_cols=0, uso1_rows=0, uso1_cols=0)
        tied = classify(case, counts)
        self.assertTrue(tied['axis_ok'] and tied['uso1_ok'])
        self.assertFalse(tied['axis_exact'])
        self.assertTrue(classify(case, dict(counts, su_on_rows=2))['axis_exact'])
        self.assertFalse(classify(case, dict(counts, su_on_cols=1))['axis_ok'])
        self.assertFalse(classify(case, dict(counts, uso1_rows=1))['uso1_ok'])
        for invalid in [None, True, -1, 4096]:
            with self.assertRaises(ValueError):
                classify(case, dict(counts, uso1_cols=invalid))

    def test_gate_receipt_rejects_stale_or_partial_output(self):
        case = load(SAMPLE)[0]
        lines = ['DEVICE gfx1201 32 1 1 1', f"PICK {case['solution_index']} {uid_number(case['uid'])} {case['symbol']}"]
        identity = ''
        for pattern in ('exact', 'rows', 'cols'):
            for arm, word in enumerate(case['words']):
                if pattern == 'exact':
                    lines.append(f"BIND {arm} {case['grid']} {case['threads']} {word} 10 204")
                    identity += str(word)
                digest = sha(pattern.encode())
                lines.append(f"GATE {pattern} {arm} 0 {case['M'] * case['N']} {digest}")
                identity += digest
        lines.extend(['IDENTITY ' + sha(identity.encode()), 'END'])
        text = '\n'.join(lines)
        self.assertTrue(decode(case, text)['axis_exact'])
        for invalid in (text[:-4], text + '\nEND', text.replace(' 10 204', ' 11 204', 1),
                        text.replace(case['symbol'], '0' * 64), text.replace('GATE rows 1', 'GATE rows 0'),
                        text.replace(' 0 ' + str(case['M'] * case['N']), ' 0 0', 1)):
            with self.assertRaises(ValueError):
                decode(case, invalid)


if __name__ == '__main__':
    unittest.main()
