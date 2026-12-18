"""Usage: python3 -B -m unittest discover -s tools/cpu11. Frozen recovery guards."""

from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cpu11.patterns import ARCHIVE, AXES, DETAIL, EDIT, REFUSED, bind, guard, regrade, report
from graph_origami.evidence import GRAPH, ROOT, parse, sha


def archived(name):
    row = parse((ARCHIVE / (name + '.jsonl')).read_bytes().splitlines()[228])
    if row['id'] != 'r228':
        raise ValueError('wrong archived row')
    return row


class RecoveryTest(unittest.TestCase):
    def test_never_weaken_the_contract(self):
        for arm, axes in AXES.items():
            strict = dict(arch='gfx1201', packed=True, literal_off=True)
            self.assertFalse(guard(arm, axes, arch='gfx1260', packed=True, literal_off=False))
            if arm in ('col', 'row', 'cap8'):
                self.assertFalse(guard(arm, axes, **strict))
                self.assertFalse(guard(arm, ['rows', 'cols'], arch='gfx1201', packed=True, literal_off=False))
                self.assertTrue(guard(arm, axes, arch='gfx1201', packed=False, literal_off=False))
            else:
                self.assertTrue(guard(arm, ['rows', 'cols'], **strict))
                self.assertFalse(guard(arm, axes, arch='gfx1201', packed=False, literal_off=True))
        self.assertFalse(guard('wgm1', ['rows', 'cols'], **strict))

    def test_forced_word_is_not_host_clamp_evidence(self):
        case = archived('panel')
        price = archived('predictions')
        graph = parse((ROOT / GRAPH).read_bytes())
        self.assertEqual(bind(case, price, graph), 4)
        self.assertEqual(price['ends']['col']['word'], 0x02200001)
        for change in ('proposal', 'clock', 'capped'):
            mutated = deepcopy(price)
            if change == 'proposal':
                mutated['proposal'] = 'row'
            elif change == 'clock':
                mutated['ends']['strict']['cycles']['serial_l2'] += 1
            else:
                mutated['ends']['col']['word'] = 0x02040001
            with self.subTest(change=change), self.assertRaises(ValueError):
                bind(case, mutated, graph)

    def test_second_measurement_confirms_but_cannot_replace_first(self):
        first = archived('measurements')
        second = archived('confirm/comparisons')
        prices = {'r228': archived('predictions')}
        result = report([first], prices, {'r228': second}, 'col', 'strict')
        self.assertEqual((result['released']['strict_check'], result['full']['strict_check']), (0, 1))
        self.assertEqual(result['clean_in_both'], ['r228'])
        second['second_null_median'] = 0.02
        noisy = report([first], prices, {'r228': second}, 'col', 'strict')
        self.assertEqual(noisy['clean_in_both'], [])
        self.assertEqual(noisy['full'], result['full'])
        with self.assertRaises(ValueError):
            regrade(first, second, second=True)
        with self.assertRaises(ValueError):
            regrade(first, dict(second, uid='another'))

    def test_records_are_not_performance_weights(self):
        record, refused = (parse(path.read_bytes()) for path in (EDIT, REFUSED))
        self.assertEqual(record['evidence']['sha256'], sha(DETAIL.read_bytes()))
        self.assertEqual(record['column_word_guard']['changed_clean_both'], ['r228'])
        self.assertIsNone(refused['predicted_delta'])
        self.assertIsNone(refused['measured_delta'])
        for entry in (record, refused):
            self.assertFalse(entry['enable'])
            self.assertIsNone(entry['new_weight'])
            self.assertTrue(all(not arm['enable'] for arm in entry['recovery_patterns']))
