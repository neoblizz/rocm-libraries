"""Usage: tools/gfx1201_10/cpu.sh -m unittest cpu11.test_exposure. Synthetic exposure packets only."""

from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cpu11 import contrast, exposure, resolution, w2, wire
from graph_origami.evidence import encode, sha


def packet(prospective=True):
    card = dict(sku='card', power_cap_w=304, smi='1')
    venue = dict(binding=dict(devices={'0': card}), device={'arch': 'gfx1201'}, priors={})
    prefix = 'd25-' if prospective else 'w-'

    def job(kind, phases, minute):
        tag = prefix + kind
        prior = dict(commit=kind)
        venue['priors'][tag] = prior
        times = [f'2026-12-18T03:{minute:02d}:{second:02d}-08:00' for second in (0, 59)]
        evidence = {key: sha(key.encode()) for key in ('receipt.json', 'preflight.json',
                                                      'orchestration/ledger/ledger.jsonl', 'bus', 'use', 'pids')}
        hashes = {phase + '/' + key: sha((phase + key).encode()) for phase in phases for key in resolution.IDS}
        return dict(tag=tag, prior=prior, start=times[0], end=times[1], job=minute, hashes=evidence,
                    cards={'1': dict(card, mclk_mhz=60, sclk_mhz=25)}, processes=hashes)

    _, cases, _ = w2.inputs()
    samples = [{key: contrast.measure(case, dict(id=key, phase=phase, event_us=[5] * 144, enqueue_us=[1] * 144))
                for key, case in cases.items()} for phase in wire.EVENTS]
    streams = {phase: {key: sha((phase + key).encode()) for key in cases} for phase in ('gate', *wire.EVENTS)}
    venue['gate'] = streams['gate']
    score = dict(freeze=w2.FREEZE, device=venue['device'], passes=samples, transcripts=streams, **contrast.panel(*samples))
    receipt = dict(score=score, score_sha256=sha(encode(score)), gate=job('gate', ['gate'], 28),
                   run=job('timed', wire.EVENTS, 29))
    if prospective:
        venue['d25'] = dict(rule=dict(deadline='2026-12-18T03:30:00-08:00'))
        receipt['decision'] = resolution.criterion(*samples)
    return receipt, venue


@patch.object(exposure, 'git', return_value='0')
class ExposureTest(unittest.TestCase):
    def test_frozen_pilot_scale_is_not_the_clone_gate(self, _git):
        scale = exposure.scale()
        self.assertEqual(scale['minimum_between_log'], .035)
        above = scale['above']
        self.assertEqual(set(above), set(wire.PAIRS))
        for pair, methods in above.items():
            for name, ids in methods.items():
                expected = ['s000'] if name == 'total' and pair in ('B/N', 'J/G', 'J/H') else []
                self.assertEqual(ids, expected)

    def test_only_prospective_receipt_gets_a_decision(self, _git):
        trial, commands = packet()
        self.assertTrue(exposure.audit(trial, commands)['decision']['numerical_gate'])
        old, previous = packet(False)
        with patch.object(resolution, 'criterion', side_effect=AssertionError):
            self.assertNotIn('decision', exposure.audit(old, previous))
            with self.assertRaisesRegex(ValueError, 'pre-D25'):
                exposure.audit(dict(old, decision=trial['decision']), previous)
        with self.assertRaisesRegex(ValueError, 'wrong gate'):
            exposure.audit(old, commands)

    def test_barrier_deadline_and_process_receipts(self, _git):
        trial, commands = packet()
        for change in (dict(start=trial['gate']['start']), dict(end='2026-12-18T03:30:01-08:00'),
                       dict(processes=trial['gate']['processes']), dict(prior=dict(commit='wrong'))):
            with self.assertRaises(ValueError):
                exposure.audit(dict(trial, run=dict(trial['run'], **change)), commands)

    def test_review_not_just_a_digest(self, _git):
        trial, commands = packet()
        score = trial['score']
        with self.assertRaisesRegex(ValueError, 'E56'):
            exposure.audit(dict(trial, decision={}), commands)
        score['controls_clear'] = False
        with self.assertRaisesRegex(ValueError, 'unbound'):
            exposure.audit(trial, commands)
        with self.assertRaisesRegex(ValueError, 'panel'):
            exposure.audit(dict(trial, score_sha256=sha(encode(score))), commands)
        score['passes'][0]['s000']['deltas']['U/N']['floor'] = .01
        with self.assertRaisesRegex(ValueError, 'floor'):
            exposure.audit(dict(trial, score_sha256=sha(encode(score))), commands)
