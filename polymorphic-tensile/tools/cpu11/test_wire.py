"""Usage: tools/gfx1201_10/cpu.sh -m unittest cpu11.test_wire. Synthetic W probe, archived N packet."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cpu11 import wire
from gfx1201_9.receipt import PATTERNS
from graph_origami.evidence import ROOT, parse, sha


def fixture():
    source = ROOT / 'graph/gfx1201-10/single'
    case = parse((source / 'panel.jsonl').read_bytes().splitlines()[0])
    receipt = parse((source / 'gates/receipts.jsonl').read_bytes().splitlines()[0])
    proof = dict(image='a' * 64, code=case['code'], valu_slots=33)
    lines = receipt['header'].splitlines()
    packet = next(line.split()[-1] for line in lines if line.startswith('BIND 0 '))
    header, identity = lines[:2], ''
    for pattern in PATTERNS:
        gate = next(line for line in lines if line.startswith(f'GATE {pattern} 0 '))
        for arm, tag in enumerate(wire.ARMS):
            if pattern == 'exact':
                payload = packet[:16] + f'{wire.TRAVERSAL[tag] & 255:02x}' + packet[18:]
                image = proof['image'] if arm >= 2 else '-'
                header.append(f"BIND {arm} {case['grid'] * case['threads']} {case['threads']} {image} {payload}")
                identity += str(case['words'][0])
            header.append(gate.replace(f'{pattern} 0 ', f'{pattern} {arm} '))
            identity += gate.split()[-1]
    header.append('IDENTITY ' + sha(identity.encode()))
    return case, proof, ('\n'.join(header) + '\n').encode()


class WireTest(unittest.TestCase):
    def setUp(self):
        self.case, self.proof, self.header = fixture()

    def test_commands(self):
        command = wire.job(self.case, self.proof)
        self.assertEqual(len(command['argv']), 13)
        for phase in wire.PHASES:
            stream = command['stdin'][phase].splitlines()
            self.assertEqual(stream[0].split()[2], str(int(phase in wire.EVENTS)))
            self.assertEqual(stream[3].split()[-2:], [self.proof['image'] + '.hsaco', self.proof['image']])
            self.assertEqual([int(arm) for arm in stream[-1].split()], command['order'][phase])
            self.assertEqual(sorted(command['order'][phase]), list(range(6)))
        self.assertNotEqual(command['order']['first'], command['order']['repeat'])
        self.assertEqual(command['order']['first'], command['order']['counter_first'])
        with self.assertRaises(ValueError):
            wire.job(self.case, dict(self.proof, code='other'))

    def test_event_and_counter_replay(self):
        for phase in wire.PHASES:
            output = self.header
            if phase != 'gate':
                for entry in wire.slots(self.case, phase):
                    if phase in wire.EVENTS:
                        output += b'SLOT %d %d %d 1 45.000000000 2.000000000\n' % entry
                    else:
                        output += b'SAMPLE %d %d %d\n' % entry
            output += b'END\n'
            result = wire.receive(self.case, self.proof, phase, output, b'')
            self.assertEqual(len(result['event_us']), 144 if phase in wire.EVENTS else 0)
            wire.replay(self.case, self.proof, result)
            with self.assertRaises(ValueError):
                wire.replay(self.case, self.proof, dict(result, transcript='changed'))
            if phase == 'first':
                with self.assertRaises(ValueError):
                    wire.receive(self.case, self.proof, 'repeat', output, b'')

    def test_unbound_packet_or_gate_refused(self):
        raw = self.header + b'END\n'
        for before, after in [(b'18000108', b'08000108'), (b'08000108', b'18000108'),
                              (b'BIND 3', b'BIND 2'), (b'a' * 64, b'b' * 64), (b'GATE rows 2 0', b'GATE rows 2 1')]:
            corrupted = raw.replace(before, after, 1)
            self.assertNotEqual(corrupted, raw)
            with self.assertRaises(ValueError):
                wire.receive(self.case, self.proof, 'gate', corrupted, b'')
