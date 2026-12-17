"""Usage: from polymorphic-tensile, PYTHONPATH=tools python3 -B -m unittest gfx1201_axis.test_axis."""

import unittest

from detaxis.packet import uid_number
from gfx1201_axis.frame import SAMPLE, SESSION, forecast
from gfx1201_axis.score import check_receipt, cross_arch, driver_test, exact_misses, guard_sensitivity, tally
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
        raw = text.encode() + b'\nSTDERR\n' + WARNING
        result = dict(decode(case, text), stderr='two_signals', log_sha256=sha(raw))
        self.assertIn(case['symbol'], check_receipt(case, result, raw))
        for altered in [dict(result, axis_ok=False), dict(result, log_sha256='0' * 64),
                        dict(result, stderr='empty'), dict(result, packet_bytes=176)]:
            with self.assertRaises(ValueError):
                check_receipt(case, altered, raw)
        for invalid in (text[:-4], text + '\nEND', text.replace(' 10 204', ' 11 204', 1),
                        text.replace(case['symbol'], '0' * 64), text.replace('GATE rows 1', 'GATE rows 0'),
                        text.replace(' 0 ' + str(case['M'] * case['N']), ' 0 0', 1)):
            with self.assertRaises(ValueError):
                decode(case, invalid)

    def test_precision_driver_forecast_and_denominators(self):
        base = dict(M=128, N=65, K=256, dtype='bf16', dest='f32', layout='TN',
                    mt=[64, 64, 32], su=32, shift=2, sum=0, pgr=2)

        def row(rows=0, cols=0, status='ok', **changes):
            case = dict(base, **changes)
            case.update(forecast(case))
            result = dict(status=status, dt=0.5)
            if status == 'ok':
                result.update(classify(case, dict(su_on_rows=rows, su_on_cols=cols, uso1_rows=0, uso1_cols=0)))
            return case, result

        excluded = [row(status='invalid'), row(status='different_incumbent'), row(dest='bf16'), row(K=64)]
        self.assertFalse(driver_test(excluded)['meets_95pct'])
        rows = excluded + [row(rows=1)] * 10 + [row(cols=1, sum=1)] * 9 + [row()]
        outcome = driver_test(rows)
        self.assertEqual((outcome['attempted'], outcome['valid'], outcome['breaks']), (22, 20, 19))
        self.assertTrue(outcome['meets_95pct'])
        self.assertFalse(driver_test(rows + [row()])['meets_95pct'])
        stats = tally(rows)
        self.assertEqual((stats['protected_axes'], stats['passing_axes']), (23, 23))
        self.assertEqual((stats['valid'], stats['exact'], stats['uso1_both']), (22, 20, 22))
        self.assertEqual(stats['valid_per_worker_hour'], 6600)
        self.assertIsNone(tally(excluded[:2])['exact_pct'])

    def test_busy_postflight_sensitivity_does_not_change_frozen_score(self):
        rows = [(case, dict(status='invalid', dt=1)) for case in load(SAMPLE)[:6]]
        event = dict(kind='libsample_gfx1201_guard', session=SESSION, preflight='idle', postflight='busy',
                     lock_exit=3, first='g0004', last='g0005')
        stats = guard_sensitivity(rows, [event, dict(event, session='other')])
        self.assertEqual(stats['busy_postflight_ids'], ['g0004', 'g0005'])
        self.assertEqual(stats['excluding_busy']['attempted'], 4)
        self.assertEqual(tally(rows)['attempted'], 6)
        for invalid in [[event, event], [dict(event, first='g0006')], [dict(event, preflight='busy')]]:
            with self.assertRaises(ValueError):
                guard_sensitivity(rows, invalid)

    def test_exposure_and_driver_ties_are_not_protected_failures(self):
        from datetime import datetime
        cutoff = datetime.fromisoformat('2026-12-17T10:28:36-08:00').timestamp()
        base = load(SAMPLE)[1]
        counts = dict(su_on_rows=0, su_on_cols=0, uso1_rows=0, uso1_cols=0)
        rows = [(base, dict(t0=cutoff - 30, dt=1, status='invalid'))]
        for position, offset in enumerate((-0.5, 1, 30), 3):
            case = dict(base, id=f'g{position:04d}')
            result = classify(case, dict(counts, su_on_rows=int(position == 4), su_on_cols=int(position == 5)))
            rows.append((case, dict(t0=cutoff + offset, dt=1, status='ok', **result)))
        scopes = cross_arch(rows)
        self.assertEqual(scopes['outside_s1'], ['g0001'])
        self.assertEqual(scopes['straddled_freeze'], ['g0003'])
        self.assertEqual(scopes['unlaunched_at_freeze']['valid'], 2)
        self.assertEqual(scopes['unlaunched_at_commit']['valid'], 1)
        self.assertEqual(exact_misses(rows), dict(at_risk_driver_held={'bf16': [], 'f16': [], 'f32': ['g0003']},
                                                  other=['g0004']))


if __name__ == '__main__':
    unittest.main()
