"""Usage: tools/gfx1201_10/cpu.sh -m unittest cpu11.test_qualification. Synthetic D25c admissions."""

from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cpu11 import qualification


class QualificationTest(unittest.TestCase):
    def setUp(self):
        self.selector = dict(exclude_sha256='a' * 64, rocm='7.1.0', hip_sha256='b' * 64, cu=64,
                             runtime=70125424, power_cap_w=304, device='gfx1201')
        self.guard = dict(job='123', receipt_sha256='c' * 64, tag='d25-admit')
        self.next = dict(self.selector, refused={'d' * 64: self.guard})

    def test_exclusion_requires_previous_logged_guard(self):
        ledger = {('123', 'c' * 64)}
        qualification.continuation(self.selector, self.next, 'd25-admit', ledger)
        for changed in [dict(self.next, cu=32), dict(self.next, refused={}),
                        dict(self.next, refused={'d' * 64: self.guard, 'e' * 64: self.guard}),
                        dict(self.next, refused={'a' * 64: self.guard}),
                        dict(self.next, refused={'d' * 64: dict(self.guard, tag='d25-gate')})]:
            with self.assertRaises(ValueError):
                qualification.continuation(self.selector, changed, 'd25-admit', ledger)
        with self.assertRaisesRegex(ValueError, 'unrecorded'):
            qualification.continuation(self.selector, self.next, 'd25-admit', set())

    def test_cumulative_ledger_and_distinct_receipts(self):
        latest = dict(job='125', tag='d25-admit2', receipt_sha256='e' * 64)
        ledger = {('123', 'c' * 64), ('125', 'e' * 64)}

        def advance(entry, records):
            binding = dict(self.next, refused={**self.next['refused'], 'f' * 64: entry})
            qualification.continuation(self.next, binding, 'd25-admit2', records)

        advance(latest, ledger)
        with self.assertRaisesRegex(ValueError, 'unrecorded'):
            advance(latest, {('125', 'e' * 64)})
        for changed in (dict(latest, job='123'), dict(latest, receipt_sha256='c' * 64)):
            with self.assertRaisesRegex(ValueError, 'reused'):
                advance(changed, ledger | {(changed['job'], changed['receipt_sha256'])})

    def test_opaque_node_and_ordinal_not_bus_alone(self):
        card = dict(bus_sha256='f' * 64, product='AMD Radeon RX 9070 XT', runtime=70125424,
                    driver=70125424, power_cap_w=304)
        allocation = dict(node_sha256='e' * 64, device='gfx1201', devices={'0': card}, cu=64,
                          hip_sha256='b' * 64, rocm='7.1.0', max_mhz=2400)
        self.assertEqual(qualification.device(self.next, allocation)['wgp'], 32)
        for change in [dict(node_sha256='a' * 64), dict(node_sha256='d' * 64), dict(hip_sha256='other'),
                       dict(cu=32), dict(rocm='7.2'), dict(device='gfx1200')]:
            with self.assertRaises(ValueError):
                qualification.device(self.next, dict(allocation, **change))
        for change in [dict(bus_sha256=''), dict(power_cap_w=300), dict(product='AMD Radeon Graphics'),
                       dict(runtime=70226015)]:
            with self.assertRaises(ValueError):
                qualification.device(self.next, dict(allocation, devices={'0': dict(card, **change), '1': card}))

    def test_no_missing_guard_or_gate(self):
        for names in (['admit', 'admit3'], ['admit2'], ['admit', 'timed']):
            paths = '\n'.join('polymorphic-tensile/graph/burst11/d25-' + name + '.json' for name in names)
            with patch.object(qualification, 'git', return_value=paths), self.assertRaisesRegex(ValueError, 'plans'):
                list(qualification.sequence('tip'))

    def test_refuse_unzoned_timestamp(self):
        local = qualification.stamp('2026-12-18T03:30:00-08:00')
        self.assertEqual(local, qualification.stamp('2026-12-18T11:30:00+00:00'))
        with self.assertRaisesRegex(ValueError, 'zone'):
            qualification.stamp('2026-12-18T03:30:00')
