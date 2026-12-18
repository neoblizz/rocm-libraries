"""Usage: tools/gfx1201_10/cpu.sh -m unittest cpu11.test_pilot. No device calls."""

from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cpu11 import incident, pilot
from graph_origami.evidence import sha


class PilotTest(unittest.TestCase):
    @patch.object(pilot, 'storage', return_value=4 << 30)
    def test_steering_and_stop(self, space):
        with TemporaryDirectory() as directory:
            stop, steering = Path(directory) / 'stop', Path(directory) / 'instructions'
            steering.write_bytes(b'initial')
            with patch.object(pilot, 'STOP', stop), patch.object(pilot, 'STEERING', steering):
                pilot.permit(sha(b'initial'))
                with patch.object(subprocess, 'check_output', return_value='Avail\n4\n'):
                    self.assertEqual(pilot.preflight(sha(b'initial')), 4 << 30)
                    space.return_value = (4 << 30) - 1
                    with self.assertRaises(ValueError):
                        pilot.preflight(sha(b'initial'))
                space.return_value = 100 << 20
                with self.assertRaises(ValueError):
                    pilot.permit(sha(b'initial'))
                space.return_value = 4 << 30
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

    def test_isolated_attempt_and_d22_guard(self):
        self.assertNotEqual(pilot.LOCAL, pilot.support.DATA / 'local')
        self.assertNotEqual(pilot.KIND, 'cpu11_w_pilot_chunk')
        with patch.object(pilot, 'storage', return_value=(1 << 30) - 1):
            proc = Mock()
            proc.communicate.side_effect = [subprocess.TimeoutExpired('probe', .1), (b'', b'stopped')]
            pilot.wait(proc, b'input', float('inf'))
            proc.terminate.assert_called_once()

    def test_early_storage_refusal_only(self):
        output = b'DEVICE gfx1201\nPICK 5097 ...\n'
        message = b'LLVM ERROR: IO failure on output stream: No space left on device\n'
        self.assertIn('ENOSPC', incident.reason(output, message))
        for extra, stderr in [(b'BIND 0\n', message), (b'SLOT 0\n', message), (b'', b'other')]:
            with self.assertRaises(ValueError):
                incident.reason(output + extra, stderr)

    def test_prefix_and_stale_command(self):
        plan, cases, proofs = pilot.w2.inputs()
        with self.assertRaises(ValueError):
            pilot.validate(plan, [], cases, proofs, ['gate'])
        for key, case in cases.items():
            with self.assertRaises(ValueError):
                pilot.wire.job(case, dict(proofs[key], valu_slots=0))
