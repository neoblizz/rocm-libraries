"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m unittest chanphase.test_readout."""

from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from chanphase import phase, readout
from chanphase.test_phase import fixture
from usotail import address
from usotail.pack import pack


class TestReadout(unittest.TestCase):
    def test_complete_counter_file(self):
        @lru_cache(maxsize=128)
        def histogram(domain, channel):
            return ' '.join(f'{label}:{domain}:{20000 if label == channel else 0}' for label in range(16))

        with TemporaryDirectory() as directory:
            path = Path(directory) / 'synthetic'
            with path.open('x', encoding='ascii') as stream:
                for metric in phase.METRICS:
                    print('METRIC', metric, 'DIMENSION_INSTANCE:16 DIMENSION_XCC:8', file=stream)
                for ordinal, (_, matrices) in enumerate(fixture(), 1):
                    print('DISPATCH', 3 * ordinal - 2, 11, 1, 57953, file=stream)
                    for metric, matrix in zip(phase.METRICS, matrices, strict=True):
                        print(metric, *(histogram(domain, row.index(20000)) for domain, row in enumerate(matrix)),
                              file=stream)
            self.assertEqual(phase.score(phase.decode(pack(path))), phase.score(fixture()))

    def test_same_law(self):
        columns = readout.old_rule()
        offsets = {'A': 0, 'B': address.BASE_B, 'C': 0}
        phases = {role: [[address.channel(columns, page * phase.PAGE + offsets[role]) ^ domain
                          for domain in range(8)] for page in range(count)] for role, count in phase.PAGES.items()}
        self.assertFalse(any(readout.compare(phases, columns)['totals'].values()))
        phases['B'][0][2] ^= 1
        changes = readout.compare(phases, columns)
        self.assertEqual(changes['totals']['pages_wrong'], 1)
        self.assertGreater(changes['totals']['xcd_challenges_wrong'], 0)
        self.assertEqual(changes['by_role']['B'], changes['totals'])
