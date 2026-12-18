"""Usage: tools/gfx1201_10/cpu.sh -m unittest cpu11.test_witness. Exposed gates, synthetic events."""

from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cpu11 import pilot_score, w2, w2_replay, wire, witness
from graph_origami.evidence import parse, sha, verified


def binding():
    pci = dict(vendor='0x1002', device='0x7550', revision='0xc0', vram_bytes=16 << 30, global_pool_kib=16695296)
    card = dict(bus_sha256='b' * 64, power_cap_w=304, product=witness.RADEON, reported_product=witness.GENERIC,
                product_witness=pci, driver=70125424, runtime=70125424)
    return dict(device='gfx1201', cu=64, rocm='7.1.0', hip_sha256=witness.HIP, node_sha256='a' * 64,
                max_mhz=2400, devices={'0': card})


class WitnessTest(unittest.TestCase):
    def test_only_exact_reported_header(self):
        venue = binding()
        generic, named = witness.headers(venue)
        raw = generic + b'PICK literal AMD Radeon Graphics\nEND\n'
        output, original, view = witness.adapt(raw, b'test', venue)
        self.assertEqual(output, named + raw[len(generic):])
        self.assertEqual(original, sha(raw + b'\nSTDERR\ntest'))
        self.assertEqual(view, sha(output + b'\nSTDERR\ntest'))
        for bad in (named, generic.replace(b'32', b'64'), generic.replace(b'2400', b'2500'),
                    generic.replace(b'Graphics', b'Graphics Extra'), generic.replace(b'Graphics', b'RX 9070')):
            with self.assertRaisesRegex(ValueError, 'DEVICE'):
                witness.adapt(bad, b'', venue)
        for field in ('reported_product', 'product_witness'):
            del venue['devices']['0'][field]
        self.assertEqual(witness.adapt(named, b'', venue)[0], named)
        with self.assertRaises(ValueError):
            witness.adapt(raw, b'', venue)

    def test_do_not_accept_a_nearby_model(self):
        venue = binding()
        card = venue['devices']['0']
        for change in [dict(cu=32), dict(hip_sha256='x'), dict(node_sha256=witness.B8_NODE), dict(device='gfx942')]:
            with self.assertRaises(ValueError):
                witness.headers(dict(venue, **change))
        for change in [dict(product='AMD Radeon RX 9070'), dict(reported_product='AMD Radeon RX 9070'),
                       dict(power_cap_w=305), dict(product_witness={}), dict(runtime=70226015), dict(bus_sha256='')]:
            with self.assertRaises(ValueError):
                witness.product(dict(card, **change))
        for change in [dict(revision='0xc2'), dict(revision='0xc3'), dict(vendor='0x1234'), dict(device='0x7551'),
                       dict(vram_bytes=8 << 30), dict(vram_bytes=20 << 30), dict(vram_bytes=(16 << 30) - 1),
                       dict(global_pool_kib=16695295)]:
            with self.assertRaises(ValueError):
                witness.product(dict(card, product_witness=dict(card['product_witness'], **change)))

    def test_four_gates_and_two_synthetic_passes_keep_original_wire_hashes(self):
        local = parse(verified(pilot_score.FILES['gate'], w2_replay.LOCAL_GATE))['records']
        _, cases, _ = w2.inputs()
        venue = binding()
        first_line = witness.headers(venue)[0]
        with TemporaryDirectory() as temp:
            root = Path(temp)
            originals = {}
            for phase in ('gate', *wire.EVENTS):
                (root / phase).mkdir()
                originals[phase] = {}
                for row in local:
                    key = row['id']
                    raw = first_line + row['header'].split('\n', 1)[1].encode()
                    if phase != 'gate':
                        raw += b''.join(b'SLOT %d %d %d 1 10.000000000 1.000000000\n' % slot
                                        for slot in wire.slots(cases[key], phase))
                    raw += b'END\n'
                    (root / phase / (key + '.stdout')).write_bytes(raw)
                    (root / phase / (key + '.stderr')).write_bytes(b'')
                    originals[phase][key] = sha(raw + b'\nSTDERR\n')
            gate = witness.read(root, 'gate', venue)
            result = witness.read(root, 'events', venue)
            self.assertEqual(gate['transcripts']['gate'], result['transcripts']['gate'])
            self.assertEqual(result['transcripts'], originals)
            self.assertNotEqual(result['d25d']['reader_transcripts'], originals)
            self.assertEqual(result['summary']['U/N']['median_log'], [0., 0.])
            with self.assertRaisesRegex(ValueError, 'unexpected device'):
                w2.read(root, 'gate')
            for path in root.glob('*/*.stdout'):
                self.assertEqual(sha(path.read_bytes() + b'\nSTDERR\n'), originals[path.parent.name][path.stem])
