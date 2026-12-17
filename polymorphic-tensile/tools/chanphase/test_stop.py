"""Usage: PYTHONPATH=tools:tools/demand python3 -BO -m unittest chanphase.test_stop."""

from copy import deepcopy
import unittest

from chanphase import quarantine, run, stop
from graph_origami.evidence import ROOT, encode, sha
from guard import read


class TestStop(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = read(ROOT / quarantine.RAW)
        cls.record = cls.raw['rejected']
        cls.pins = cls.record['begin']['pins']

    def test_unscored(self):
        data = stop.report()
        self.assertEqual(data['checked_outputs'], 422)
        self.assertEqual(data['first_unchecked']['ordinal'], 423)
        self.assertEqual(data['orphaned_file']['dispatch_headers'], 421)
        self.assertFalse(data['orphaned_file']['final_newline'])
        self.assertIsNone(data['evaluation'])
        self.assertEqual(data['scored_labels'], 0)
        edit = stop.projection(data)
        self.assertEqual(edit['predicted_delta'], read(ROOT / run.EDIT)['predicted_delta'])
        self.assertTrue(all(value is None for value in edit['measured_delta'].values()))
        self.assertFalse(edit['permits_next_design'] or edit['eligible_for_pricing'])

    def test_no_splicing(self):
        with self.assertRaisesRegex(ValueError, 'reader failed'):
            run.validate(self.record, self.pins, 0)
        changed = deepcopy(self.record)
        changed['pmc'] = self.raw['orphaned_bytes']
        changed['end']['pmc_sha256'] = sha(encode(changed['pmc']))
        with self.assertRaises(ValueError):
            quarantine.rejection(changed, self.pins, 0)
        changed['end'].update(status=0, outcome='complete')
        with self.assertRaises(ValueError):
            run.validate(changed, self.pins, 0)

    def test_exact_prefix(self):
        for old, new in [('CHECK A', 'CHECK B'), (' 512\n', ' 1024\n'), ('REJECT dispatch sequence', 'END')]:
            changed = deepcopy(self.record)
            changed['stdout'] = changed['stdout'].replace(old, new, 1)
            changed['end']['stdout_sha256'] = sha(changed['stdout'].encode('ascii'))
            with self.assertRaises(ValueError):
                quarantine.rejection(changed, self.pins, 0)

    def test_refusal_is_bound(self):
        for key, value in [('status', True), ('status', 0), ('outcome', 'interrupted'),
                           ('launched', self.record['end']['ended']), ('before', self.record['end']['before']
                                                                     | {'mclk': '0Mhz'})]:
            changed = deepcopy(self.record)
            changed['end'][key] = value
            with self.assertRaises(ValueError):
                quarantine.rejection(changed, self.pins, 0)
        for field in ('path', 'program', 'publication', 'allocation', 'approval'):
            changed = deepcopy(self.record)
            del changed['begin']['pins'][field]
            changed['end']['begin_sha256'] = sha(encode(changed['begin']))
            with self.assertRaises(ValueError):
                quarantine.rejection(changed, self.pins, 0)
        changed = deepcopy(self.record)
        changed['closing'] = changed['begin']['opening']
        with self.assertRaises(ValueError):
            quarantine.rejection(changed, self.pins, 0)
