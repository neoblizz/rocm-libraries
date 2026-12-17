"""Usage: PYTHONPATH=tools:tools/demand python3 -BO -m unittest detaxis.test_recovery."""

from collections import Counter
from copy import deepcopy
import unittest

from detaxis.column import AXIS
from detaxis.recovery import PATTERN, protected
from detaxis.registry import OUT, candidate, ledger
from graph_core import load_patterns, parse_edit
from graph_origami.evidence import parse, verified
from graph_origami.menu import match


class RecoveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pattern, = [item for item in load_patterns() if item['id'] == PATTERN]
        cls.plan = parse(verified(OUT / 'axis.json', AXIS))
        cls.blocked = ledger()

    def test_natural_words_only(self):
        offered = Counter()
        for row in self.plan['rows']:
            kernel = self.plan['kernels'][row['uid']]
            word = int.from_bytes(bytes.fromhex(row['launch'][12])[4:8], 'little')
            result = protected(self.pattern, row, kernel, word, self.blocked)
            expected = {'M': ['col'], 'N': ['row'], 'single': ['row', 'col', 'both']}
            self.assertEqual(result, [] if row['layout'] == 'NN' else expected[row['driver']])
            offered[tuple(result)] += 1
            with self.assertRaises(ValueError):
                protected(self.pattern, row, kernel, word ^ (1 << 29), self.blocked)
        self.assertEqual(offered, {('col',): 2, ('row',): 23, ('row', 'col', 'both'): 5, (): 4})

    def test_evidence_subset(self):
        panel = self.pattern['qualification']
        self.assertEqual(panel['source_commit'], '618a3e10325b2c81ce0e07b307d490f616ad31fe')
        report = parse(verified('graph/edits/codex-detaxis-axis.json', panel['source_commit']))
        self.assertEqual(report['measured_delta']['verdict'], 'passed')
        self.assertTrue(report['measured_delta']['supports_mechanism'])
        arms = [arm for arm in report['arms'] if arm['layout'] in ('TT', 'NT', 'TN')]
        natural = [arm for arm in arms if arm['arm'] == 'off']
        active = [arm for arm in natural if arm['prediction']['starts'] > 1]
        flips = {arm['key']['id']: arm for arm in arms if arm['arm'] == 'flip'}
        self.assertEqual(set(flips), {arm['key']['id'] for arm in active})
        for layout in ('TT', 'NT', 'TN'):
            self.assertEqual({arm['prediction']['driver'] for arm in arms if arm['layout'] == layout
                              and arm['observed']['failed']}, {'M', 'N'})
        self.assertEqual(panel['measurements'], dict(
            bodies=len(natural), protected_checks=sum(len(arm['prediction']['preserved']) for arm in arms),
            violations=sum(len(arm['observed']['violations']) for arm in arms),
            natural_M=sum(arm['prediction']['driver'] == 'M' for arm in active),
            natural_N=sum(arm['prediction']['driver'] == 'N' for arm in active),
            natural_single=len(natural) - len(active),
            natural_M_row_breaks=sum(arm['observed']['failed'] == ['rows'] for arm in active),
            natural_N_col_breaks=sum(arm['observed']['failed'] == ['cols'] for arm in active),
            probe_flips=len(flips), paired_axis_changes=sum(arm['observed']['failed'] == ['cols'] and
                 flips[arm['key']['id']]['observed']['failed'] == ['rows'] for arm in active)))

    def test_reject_mismatches(self):
        row = self.plan['rows'][0]
        kernel = self.plan['kernels'][row['uid']]
        word = row['predictions']['off']['word']
        for changed in (dict(index=True), dict(uid=''), dict(body=''), dict(driver='N'), dict(layout='TT'),
                        dict(cell=dict(row['cell'], K=32768)), dict(cell=dict(row['cell'], GSU=2))):
            with self.subTest(change=changed), self.assertRaises(ValueError):
                protected(self.pattern, dict(row, **changed), kernel, word, self.blocked)
        wrong = deepcopy(self.pattern)
        wrong['expected_recovery']['regime']['multi_start_by_mapping']['0'] = ['row']
        with self.assertRaisesRegex(ValueError, 'graph closure'):
            protected(wrong, row, kernel, word, self.blocked)

    def test_reject_self_consistent_bad_identities(self):
        row = self.plan['rows'][0]
        kernel = self.plan['kernels'][row['uid']]
        shape = tuple(row['cell'][key] for key in ('M', 'N', 'batch', 'K'))
        word = row['predictions']['off']['word']
        derived = candidate(shape, kernel, self.blocked)
        self.assertEqual(protected(self.pattern, derived, kernel, word, self.blocked), ['col'])
        for field, values in [('index', [None, True, -1, row['index'] + 1]),
                              ('uid', [None, '', '0u0', '0u01', '0uzzzzzzzzzzz', '0u1']),
                              ('symbol_sha256', ['', 'a' * 63, 'g' * 64, 'f' * 64])]:
            for value in values:
                altered = deepcopy(kernel)
                altered['recipe'][field] = value
                derived = candidate(shape, altered, self.blocked)
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    protected(self.pattern, derived, altered, word, self.blocked)
        for field in ('body', 'args_sha256'):
            altered = deepcopy(kernel)
            altered['abi'][field] = ''
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, 'digest'):
                protected(self.pattern, candidate(shape, altered, self.blocked), altered, word, self.blocked)
        with self.assertRaisesRegex(ValueError, 'identity'):
            protected(self.pattern, row, dict(kernel, aliases=[]), word, self.blocked)

    def test_registered_launch_is_binding(self):
        row = self.plan['rows'][0]
        kernel = self.plan['kernels'][row['uid']]
        word = row['predictions']['off']['word']
        for position, value in [(5, None), (5, True), (6, 0), (7, ''), (12, row['launch'][13]),
                                (12, row['launch'][12][:-2] + 'ff')]:
            altered = deepcopy(row)
            altered['launch'][position] = value
            with self.subTest(position=position), self.assertRaisesRegex(ValueError, 'launch'):
                protected(self.pattern, altered, kernel, word, self.blocked)
        for field in ('launch', 'predictions', 'index', 'uid'):
            altered = dict(row)
            del altered[field]
            with self.subTest(field=field), self.assertRaises(ValueError):
                protected(self.pattern, altered, kernel, word, self.blocked)

    def test_no_price_or_performance_offer(self):
        self.assertEqual(self.pattern['measured_recovery'], [])
        trigger = parse_edit(self.pattern['trigger']['edit'])
        for requirement in self.pattern['requirement']:
            self.assertIsNone(match(self.pattern, trigger, self.plan['rows'][0]['cell'], requirement))
