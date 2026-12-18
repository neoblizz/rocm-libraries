#!/usr/bin/env python3
"""Usage: tools/gfx1201_10/cpu.sh -m unittest gfx1201_10.test_traversal. No device access."""

from copy import deepcopy
import unittest

from gfx1201_9.panel import read_lines
from gfx1201_9.receipt import PATTERNS
from gfx1201_9.score import transcript
from gfx1201_10.panel import CASES as PRIOR_CASES
from gfx1201_10.traversal_predict import CYCLES, EDITED, ORIGINAL
from gfx1201_10.traversal_receipt import SLOTS, parse_output, replay
from gfx1201_10.worker import RECEIPTS
from graph_origami.evidence import sha


class WgmProbe(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.case = read_lines(PRIOR_CASES)[0]
        cls.sample = read_lines(RECEIPTS)[0]
        cls.arms = ('on', 'wgm1')
        cls.price = dict(calls=1, cycles=CYCLES, traversal=ORIGINAL, arms=list(cls.arms),
                         ends={key: dict(word=cls.case['words'][0], traversal=traversal,
                                         axes=cls.case['prediction']['axis_su_on'])
                               for key, traversal in zip(cls.arms, (ORIGINAL, EDITED), strict=True)})

    def probe(self, timed=True, change_hash=False, change_byte=8):
        row = deepcopy(self.sample)
        identity = ''
        for pattern in PATTERNS:
            gates = row['gates'][pattern]
            gates['wgm1'] = gates['on'].copy()
            if change_hash and pattern == 'mixed':
                gates['wgm1'][2] = '0' * 64
            for key in self.arms:
                if pattern == 'exact':
                    identity += str(self.price['ends'][key]['word'])
                identity += gates[key][2]
        row.update(identity=sha(identity.encode()), event_us=[3.] * len(SLOTS), enqueue_us=[1.] * len(SLOTS))
        output, stderr = transcript(row, self.case, self.price)
        header, _, _ = output.partition(b'SLOT ')
        payload = next(line.split()[-1] for line in header.splitlines() if line.startswith(b'BIND 1 '))
        raw = bytearray.fromhex(payload.decode())
        raw[change_byte] ^= 9
        lines = header.splitlines(keepends=True)
        lines = [line.replace(payload, raw.hex().encode()) if line.startswith(b'BIND 1 ') else line for line in lines]
        events = output[len(header):-4] * (CYCLES if timed else 0)
        return b''.join(lines) + events + b'END\n', stderr

    def test_every_cycle_replays_both_exact_bindings(self):
        for timed in (False, True):
            row = parse_output(self.case, self.price, *self.probe(timed), timed)
            self.assertNotEqual(row['packets']['on'], row['packets']['wgm1'])
            self.assertEqual(len(row['event_us']), 108 if timed else 0)
            replay(self.case, self.price, row, timed)
            row['packets']['wgm1'] = row['packets']['on']
            with self.assertRaisesRegex(ValueError, 'transcript drift'):
                replay(self.case, self.price, row, timed)

    def test_only_low_wgm_byte_changes(self):
        for offset in (0, 4, 6, 9, 10, 11, 12, 32, 100, 136):
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                parse_output(self.case, self.price, *self.probe(change_byte=offset), True)

    def test_result_drift_even_with_consistent_digest(self):
        with self.assertRaisesRegex(ValueError, 'traversal changed output'):
            parse_output(self.case, self.price, *self.probe(change_hash=True), True)

    def test_reject_truncation_bad_order_and_unplanned_timing(self):
        output, stderr = self.probe()
        short = b'\n'.join(output.splitlines()[:-2]) + b'\nEND\n'
        wrong = output.replace(b'SLOT 0 0 0', b'SLOT 0 0 1', 1)
        for raw, timed in ((short, True), (wrong, True), (output, False), (self.probe(False)[0], True)):
            with self.assertRaises(ValueError):
                parse_output(self.case, self.price, raw, stderr, timed)
