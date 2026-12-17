"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m unittest chanphase.test_phase."""

from copy import deepcopy
from itertools import islice
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from chanphase import phase, run
from graph_origami.evidence import ROOT, verified
from guard import encode, read, sha
from kstart.worker import authorize
from usotail import reader
from usotail.pack import pack, unpack


ARCHIVE = '31d4b6c271bc8a6fd3f86e1bb782c2f72d8d17b9'
PATH = 'graph/origami/usotail/reader-raw.json'


def counter(address, domain):
    low = (address >> 8 ^ address >> 15) & 15
    return low ^ ((low & 8) >> 1) ^ domain


def fixture(error=None):
    for ordinal, site in enumerate(phase.sites(), 1):
        _, role, page, within = site
        matrices = []
        for metric in phase.METRICS:
            rows = []
            for domain in range(8):
                label = counter(within, domain) ^ ((3 * page + ord(role)) % 16)
                if error == (ordinal, domain) or (error == 'metric' and ordinal == 321 and metric == 'TCC_REQ'):
                    label ^= 1
                row = [0] * 16
                row[label] = 20000
                rows.append(row)
            matrices.append(rows)
        yield site, matrices


class TestPhase(unittest.TestCase):
    def test_addresses(self):
        self.assertEqual(len(phase.sites()), 5824)
        self.assertEqual(phase.program().count(b'\n'), len(phase.sites()))
        self.assertEqual(phase.output().count('CHECK '), len(phase.sites()))
        self.assertEqual(len(set(line.split()[-1] for line in phase.output().splitlines() if line.startswith('CHECK '))),
                         len(phase.sites()))
        for invalid in [-4, 1, 2, True, 0., phase.PAGE]:
            with self.assertRaises(ValueError):
                phase.relative(invalid)

    def test_nonlinear_page_origins(self):
        result = phase.score(fixture())
        self.assertTrue(result['identified'])
        self.assertEqual(result['totals']['challenge'], 42032)
        self.assertEqual(result['totals']['anchor_recheck'], 2512)
        self.assertEqual(result['minimum_distinct_labels'], 16)
        with self.assertRaises(ValueError):
            phase.channel(result['phases'], 'B', 64 * phase.PAGE, 0)

    def test_error_or_drift(self):
        for error in [(258, 7), (5824, 6), 'metric']:
            result = phase.score(fixture(error))
            self.assertFalse(result['identified'])
            self.assertIsNone(result['phases'])
            if error == 'metric':
                self.assertEqual(result['totals']['dominance_failures'], 8)
            else:
                self.assertEqual(result['first_errors'][0]['ordinal'], error[0])
                self.assertEqual(result['first_errors'][0]['xcd'], error[1])

    def test_reject_incomplete_or_wrong_identity(self):
        with self.assertRaises(ValueError):
            phase.score(islice(fixture(), 1))
        with self.assertRaises(ValueError):
            phase.score(islice(fixture(), 1, 3))
        site, matrices = next(fixture())
        matrices[0][0][0] = True
        with self.assertRaises(ValueError):
            phase.score([(site, matrices)])

    def test_floor(self):
        _, matrices = next(fixture())
        for name in matrices:
            name[0] = [18000, 2000] + [0] * 14
        self.assertEqual(phase.peaks(matrices, dict.fromkeys(phase.METRICS, 1.))[0], 0)
        matrices[0][0][1] += 1
        self.assertIsNone(phase.peaks(matrices, dict.fromkeys(phase.METRICS, 1.))[0])

    def test_prior_counter_envelope(self):
        verified(PATH, ARCHIVE)
        pmc = read(ROOT / PATH)['attempts'][0]['pmc']
        self.assertEqual(len(list(islice(phase.decode(pmc), 960))), 960)
        with self.assertRaises(ValueError):
            list(phase.decode(pmc))
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'raw'
            raw = unpack(pmc)
            for text in (raw.replace('DISPATCH 4 ', 'DISPATCH 5 ', 1),
                         raw.replace('0:0:', '1:0:', 1), raw.replace('TCC_REQ', 'TCC_READ', 1)):
                path.write_text(text)
                with self.assertRaises(ValueError):
                    list(islice(phase.decode(pack(path)), 2))

    def test_historical_overlap(self):
        verified(PATH, ARCHIVE)
        records = reader.decode(read(ROOT / PATH)['attempts'][0]['pmc'])
        for pool in range(2):
            observations = [(offset, phase.peaks(fields, dict.fromkeys(phase.METRICS, 1.)))
                            for offset, fields in records[pool * 480:(pool + 1) * 480]]
            origins = {offset: labels for offset, labels in observations if not offset % phase.PAGE}
            compared = 0
            for offset, labels in observations:
                within = offset % phase.PAGE
                if within and offset - within in origins:
                    compared += 1
                    self.assertEqual(labels, [value ^ phase.relative(within) for value in origins[offset - within]])
            self.assertEqual((len(origins), compared), (29, 351))

    def test_receipt(self):
        pin = 'a' * 40
        lines = [line for step in run.steps(pin) for line in (f'APPROVED {step} {pin}', 'issued 2026-12-17T13:00:00Z')]
        earlier = authorize(run.steps(pin), lines, '2026-12-17T13:00:01.000000+00:00')
        later = authorize(run.steps(pin), lines, '2026-12-17T13:00:02.000000+00:00')
        document = run.ticket(pin, earlier, {'reader': 'c' * 64})
        expected = run.bound(document, 'b' * 40, later)
        record = read(ROOT / PATH)['attempts'][0]
        record['begin']['pins'] = deepcopy(expected)
        record['end']['begin_sha256'] = sha(encode(record['begin']))
        record['stdout'] = phase.output()
        record['end']['stdout_sha256'] = sha(record['stdout'].encode('ascii'))
        self.assertTrue(run.validate(record, expected, 0)[1])
        for key, value in [('status', False), ('outcome', 'failed'), ('pmc_sha256', '0' * 64)]:
            changed = deepcopy(record)
            changed['end'][key] = value
            with self.assertRaises(ValueError):
                run.validate(changed, expected, 0)
        for field in ('key', 'path', 'approval', 'binary'):
            changed = deepcopy(record)
            del changed['begin']['pins'][field]
            changed['end']['begin_sha256'] = sha(encode(changed['begin']))
            with self.assertRaises(ValueError):
                run.validate(changed, expected, 0)
        with self.assertRaises(ValueError):
            run.bound(document, 'b' * 40, earlier)
