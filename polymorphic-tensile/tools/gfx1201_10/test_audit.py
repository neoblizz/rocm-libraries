#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m unittest gfx1201_10.test_audit."""

from copy import deepcopy
import unittest

from gfx1201_9.panel import json_lines
from gfx1201_10.audit import cover
from graph_origami.evidence import sha


class Restart(unittest.TestCase):
    def setUp(self):
        self.rows = [dict(chunk='batch', run='primary', id='r000', status='ok', rc=0)]
        state = dict(workload_matches=0, smi_rc=0, smi_use=None, snapshot='0' * 64, dxg_holders=0)
        self.meta = dict(chunk='batch', first='r000', last='r000', run='primary', statuses={'ok': 1},
                         steering='absent', lock_s=30, initial=dict(**state, before_gap=state.copy()),
                         final=state, passed_postcheck=True, receipts_sha256=sha(json_lines(self.rows)))
        self.log = {'batch': deepcopy(self.meta)}

    def test_complete(self):
        cover(self.rows, [self.meta], self.log)

    def test_partial_or_missing(self):
        for rows, metadata, ledger in ((self.rows, [], {}), (self.rows, [], self.log), (self.rows, [self.meta], {}),
                                       ([], [self.meta], self.log), (self.rows * 2, [self.meta], self.log)):
            with self.assertRaises(ValueError):
                cover(rows, metadata, ledger)

    def test_matching_failed_postcheck(self):
        for record in (self.meta, self.log['batch']):
            record['passed_postcheck'] = False
        with self.assertRaisesRegex(ValueError, 'postcheck'):
            cover(self.rows, [self.meta], self.log)

    def test_holder(self):
        for record in (self.meta, self.log['batch']):
            record['final']['dxg_holders'] = 1
        with self.assertRaisesRegex(ValueError, 'holder'):
            cover(self.rows, [self.meta], self.log)
        for record in (self.meta, self.log['batch']):
            record['final']['all_exited'] = True
        with self.assertRaisesRegex(ValueError, 'holder'):
            cover(self.rows, [self.meta], self.log)
        for record in (self.meta, self.log['batch']):
            record['final']['recheck'] = record['initial']['before_gap'].copy()
        cover(self.rows, [self.meta], self.log)

    def test_failed_device_query(self):
        for record in (self.meta, self.log['batch']):
            record['final']['smi_rc'] = 1
        with self.assertRaisesRegex(ValueError, 'metadata'):
            cover(self.rows, [self.meta], self.log)

    def test_modified_receipt(self):
        self.rows[0]['index'] = 2
        with self.assertRaisesRegex(ValueError, 'rejected chunk'):
            cover(self.rows, [self.meta], self.log)

    def test_refused_incumbent_even_with_matching_digests(self):
        self.rows[0]['status'] = 'different_incumbent'
        for record in (self.meta, self.log['batch']):
            record['statuses'] = {'different_incumbent': 1}
            record['receipts_sha256'] = sha(json_lines(self.rows))
        with self.assertRaisesRegex(ValueError, 'rejected chunk'):
            cover(self.rows, [self.meta], self.log)
