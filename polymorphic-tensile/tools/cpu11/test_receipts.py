"""Usage: tools/gfx1201_10/cpu.sh -m unittest cpu11.test_receipts. Synthetic events on an exposed gate."""

from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cpu11 import acquisition, pilot_score, receipts, w2, w2_replay, wire, witness
from cpu11.test_witness import binding
from graph_origami.evidence import parse, sha, verified


def fixture(phase):
    local = parse(verified(pilot_score.FILES['gate'], w2_replay.LOCAL_GATE))['records'][0]
    _, cases, proofs = w2.inputs()
    case, proof = cases[local['id']], proofs[local['id']]
    device = binding()
    raw = witness.headers(device)[0] + local['header'].split('\n', 1)[1].encode()
    if phase in wire.EVENTS:
        raw += b''.join(b'SLOT %d %d %d 1 2.000000000 0.300000000\n' % order for order in wire.slots(case, phase))
    raw += b'END\n'
    reader, digest, _ = witness.adapt(raw, b'', device)
    row = wire.receive(case, proof, phase, reader, b'')
    row.update(raw_transcript=digest, receipt_sha256=sha(b'fixture'), tag=phase)
    return case, proof, row, device, raw


class ReceiptsTest(unittest.TestCase):
    def test_both_domains_and_complete_slots(self):
        for phase in ('gate', *wire.EVENTS):
            case, proof, row, device, raw = fixture(phase)
            decoded, hashes = receipts.decode(case, proof, row, device, phase)
            self.assertEqual(hashes['stdout'], sha(raw))
            self.assertEqual(decoded['transcript'], row['transcript'])
            for change in (dict(phase='other'), dict(id='changed'), dict(raw_transcript=row['transcript']),
                           dict(packets={}), dict(event_us=row['event_us'] + [2.])):
                with self.assertRaises(ValueError):
                    receipts.decode(case, proof, dict(row, **change), device, phase)
        with self.assertRaisesRegex(ValueError, 'drift'):
            receipts.decode(case, proof, dict(row, event_us=[1.] * 144), device, phase)

    def test_only_one_permitted_submission_exception(self):
        prior = dict(commit=acquisition.B29, prediction='gate', sha256=sha(b'gate'))
        case = dict(tag='wh-gate-04', job='68905874')
        with patch.object(receipts, 'git', side_effect=[acquisition.B29, '']):
            self.assertEqual(receipts.prior_for(case, prior), dict(prior, commit=receipts.B30))
        with patch.object(receipts, 'git', side_effect=[acquisition.B29, 'changed.py']):
            with self.assertRaisesRegex(ValueError, 'materials'):
                receipts.prior_for(case, prior)
        with self.assertRaisesRegex(ValueError, 'fourth'):
            receipts.prior_for(dict(case, job='retry'), prior)
        self.assertEqual(receipts.prior_for(dict(case, tag='wh-first-04'), prior), prior)

    def test_process_barriers(self):
        times = [f'2026-12-18T01:20:0{second}-08:00' for second in range(5)]
        begin, end = receipts.stamp(times[0]), receipts.stamp(times[-1])
        first = dict(start=times[0], end=times[2], receipt_sha256=sha(b'first'))
        last = dict(start=times[2], end=times[4], receipt_sha256=sha(b'last'))
        receipts.boundaries([first, last], begin, end)
        for change in (dict(start=times[1]), dict(end=times[2]), dict(receipt_sha256='missing')):
            with self.assertRaisesRegex(ValueError, 'process'):
                receipts.boundaries([first, dict(last, **change)], begin, end)

    def test_timed_submission_head_does_not_replace_freeze(self):
        seal = dict(commit=receipts.B34, prediction='timed', sha256=sha(b'timed'))
        submitted = dict(seal, submitted_from='d' * 40)
        meta = dict(prior=submitted, tag='wh-first-01', start='2026-12-18T01:45:00-08:00')
        with (patch.object(receipts, 'git', return_value='0'), patch.object(receipts, 'sealed') as check,
              patch.object(receipts.venue, 'committed', return_value=0) as committed):
            check.return_value = None, seal, None
            self.assertEqual(receipts.prior_for(meta, seal, 'tip'), submitted)
            committed.return_value = receipts.stamp(meta['start']) + 1
            with self.assertRaisesRegex(ValueError, 'late'):
                receipts.prior_for(meta, seal, 'tip')
            committed.return_value = 0
            check.return_value = None, dict(seal, sha256=sha(b'new')), None
            with self.assertRaisesRegex(ValueError, 'timing command'):
                receipts.prior_for(meta, seal, 'tip')
            with self.assertRaisesRegex(ValueError, 'B34'):
                receipts.prior_for(dict(meta, prior=dict(submitted, commit=submitted['submitted_from'])), seal, 'tip')
