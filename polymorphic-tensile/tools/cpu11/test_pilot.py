"""Usage: tools/gfx1201_10/cpu.sh -m unittest cpu11.test_pilot. No device calls."""

from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cpu11 import pilot
from graph_origami.evidence import sha


class PilotTest(unittest.TestCase):
    def test_steering_and_stop(self):
        with TemporaryDirectory() as directory:
            stop, steering = Path(directory) / 'stop', Path(directory) / 'instructions'
            steering.write_bytes(b'initial')
            with patch.object(pilot, 'STOP', stop), patch.object(pilot, 'STEERING', steering):
                pilot.permit(sha(b'initial'))
                with self.assertRaises(ValueError):
                    pilot.permit(sha(b'changed'))
                stop.touch()
                with self.assertRaises(ValueError):
                    pilot.permit(sha(b'initial'))
                proc = Mock()
                proc.communicate.side_effect = [subprocess.TimeoutExpired('probe', .1), (b'', b'stopped')]
                self.assertEqual(pilot.wait(proc, b'input', float('inf')), (b'', b'stopped'))
                proc.terminate.assert_called_once()
                proc.kill.assert_not_called()

    def test_prefix_and_stale_command(self):
        plan, cases, proofs = pilot.w2.inputs()
        with self.assertRaises(ValueError):
            pilot.validate(plan, [], cases, proofs, ['gate'])
        for key, case in cases.items():
            with self.assertRaises(ValueError):
                pilot.wire.job(case, dict(proofs[key], valu_slots=0))
