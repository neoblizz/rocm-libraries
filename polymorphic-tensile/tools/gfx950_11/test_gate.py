"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m unittest gfx950_11.test_gate"""

from copy import deepcopy
import unittest

from gfx950_11 import gate, receipt
from graph_origami.evidence import parse, sha
from perfwave9 import trace


class Gate(unittest.TestCase):
    def test_published_control(self):
        path = receipt.OUTPUT.with_name('gate.json')
        report = parse(path.read_bytes())
        text = path.with_suffix('.txt').read_bytes()
        self.assertEqual(sha(text), report['stdout'])
        self.assertEqual(report['binding'], parse(receipt.OUTPUT.read_bytes())['binding'])
        self.assertTrue(report['passed'] and not report['timing_admitted'] and not report['timing_pairs'])
        command, identity = gate.control()
        self.assertEqual(report['exposure'], identity)
        audit = gate.audit(text.decode(), command.decode(), report['binding'])
        self.assertEqual(audit, dict(gates=report['gates'], failed=[], pairs={}))

    def test_explicit_exclusion_and_no_pairs(self):
        raw, identity = gate.control()
        case, arms, pairs = trace.decode(raw.decode())
        self.assertEqual(sha(raw), gate.CONTROL)
        self.assertEqual((case, identity['logic_index'], pairs), ('p5-3', 3, []))
        self.assertEqual([len(arm[2]) for arm in arms.values()], [1, 2])
        self.assertEqual([arm[1] for arm in arms.values()], ['0', '132096'])
        self.assertEqual(list(arms), ['Q', 'W'])

    def test_opaque_binding_or_idle_mismatch(self):
        public = parse(receipt.OUTPUT.read_bytes())
        hardware = public['binding']
        card = {key: hardware[key] for key in ('power_cap_w', 'compute_mode', 'memory_mode', 'sku')}
        record = dict(hardware, pci_match=True, agents=[{'cu': 256}], idle=True, pci_id='0x75a3', agent_chip='30115',
                      inventory_sha256=public['inventory_sha256'], worker_sha256=public['worker_sha256'],
                      cards={'0': dict(card, sclk_mhz=94, mclk_mhz=2000)})
        another = deepcopy(record)
        another['cards']['0']['sclk_mhz'] = 123
        gate.match(record, another)
        for key in ('bus_sha256', 'node_sha256', 'pci_id', 'hip_sha256', 'idle', 'pci_match'):
            with self.assertRaisesRegex(ValueError, key):
                gate.match(record, dict(another, **{key: False}))
        another['cards']['0']['power_cap_w'] = 750
        with self.assertRaisesRegex(ValueError, 'power_cap_w'):
            gate.match(record, another)

    def test_only_untimed_bound_trace(self):
        raw, _ = gate.control()
        command = raw.decode()
        case, arms, _ = trace.decode(command)
        device = parse(receipt.OUTPUT.read_bytes())['binding']
        lines = ['DEVICE gfx950 256 70226015 70226015 2400000', 'CASE ' + case]
        for name, (identity, space, _, _) in arms.items():
            lines.extend(['ARM ' + name, 'EDIT ' + identity, 'BIND ' + identity, f'SPACE {name} {space}'])
        for pattern in range(4):
            for name, (_, _, launches, _) in arms.items():
                if not pattern:
                    lines.extend(launches)
                lines.append(f'GATE {name} {pattern} 8 17 8 17 1')
        lines.extend(['CALLS Q 8 0', 'CALLS W 8 8', 'END ' + case])
        text = '\n'.join(lines)
        self.assertEqual(gate.audit(text, command, device)['failed'], [])
        for invalid in (text + '\nSLOT 0', text.replace('EDIT', 'PICK'), text.replace('W 8 8', 'W 8 0'),
                        text.replace('PACK Q 0', 'PACK W 0')):
            with self.assertRaises(ValueError):
                gate.audit(invalid, command, device)
