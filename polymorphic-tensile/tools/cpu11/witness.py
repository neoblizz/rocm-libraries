"""Usage: tools/gfx1201_10/cpu.sh -m cpu11.witness gate|events DIR PLAN.json. D25d after runner Q1 only."""

import argparse
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from cpu11 import w2, wire
from graph_origami.evidence import encode, parse, require, sha


B21 = '608ce6f1c4f738a895b1c165932d81ae7ffdf8b9'
B8_NODE = '54930d96ba86f10de80deaaf7ff52cb31f11c2ea070153bd84211defa8d80771'
HIP = '3c3bfc27c40f43ba2692bebcc2cea65fe3809e7eeef1e94682fa85d16dc0c2c1'
RADEON = 'AMD Radeon RX 9070 XT'
GENERIC = 'AMD Radeon Graphics'
D25D = dict(source='libdrm-2.4.128/data/amdgpu.ids:591',
            ids_sha256='392124cc7a41fefc6493c598b8b18b2b0e48874f7311a3341e560e02d696ceb0',
            vendor='0x1002', device='0x7550', revision='0xc0', product=RADEON, fallback=GENERIC,
            vram_gib=16, global_pool_kib=16695296, power_cap_w=304, cu=64, arch='gfx1201')


def product(card):
    require(card['product'] == RADEON and card['runtime'] == 70125424 and card['driver'] > 0
            and card['power_cap_w'] == D25D['power_cap_w'] and re.fullmatch('[0-9a-f]{64}', card['bus_sha256']),
            'wrong Q1 product, runtime, power cap or bus')
    if 'reported_product' not in card and 'product_witness' not in card:
        return RADEON
    pci = card.get('product_witness', {})
    total = pci.get('vram_bytes')
    require(card.get('reported_product') == GENERIC and
            all(pci.get(key) == D25D[key] for key in ('vendor', 'device', 'revision', 'global_pool_kib')) and
            isinstance(total, int) and total % (1 << 20) == 0 and
            D25D['global_pool_kib'] * 1024 <= total <= D25D['vram_gib'] * (1 << 30), 'missing D25d PCI or VRAM proof')
    return GENERIC


def headers(binding):
    """Use a checked B21 binding, not a name supplied by the probe or a free-standing PCI lookup."""
    require(binding['device'] == 'gfx1201' and binding['cu'] == 64 and binding['rocm'] == '7.1.0'
            and binding['hip_sha256'] == HIP and binding['max_mhz'] > 0
            and re.fullmatch('[0-9a-f]{64}', binding['node_sha256']) and binding['node_sha256'] != B8_NODE,
            'wrong D25d node or platform')
    card = binding['devices']['0']
    reported = product(card)
    prefix = f"DEVICE gfx1201 32 {card['runtime']} {card['driver']} {binding['max_mhz'] * 1000} "
    return (prefix + reported + '\n').encode(), (prefix + RADEON + '\n').encode()


def adapt(stdout, stderr, binding):
    """Return a reader view and both wire digests. Every byte after the first LF stays raw."""
    original, canonical = headers(binding)
    require(stdout.startswith(original), 'raw DEVICE line does not match admitted HIP 0')
    view = canonical + stdout[len(original):]
    suffix = b'\nSTDERR\n' + stderr
    return view, sha(stdout + suffix), sha(view + suffix)


def read(directory, action, binding):
    """Read originals only. w2.read, wire.replay and the observer consume temporary reader views."""
    original, canonical = headers(binding)
    _, cases, _ = w2.inputs()
    phases = {'gate': ['gate'], 'events': ['gate', *wire.EVENTS]}[action]
    raw, reader = {}, {}
    with TemporaryDirectory() as temp:
        for phase in phases:
            folder = Path(temp) / phase
            folder.mkdir()
            raw[phase], reader[phase] = {}, {}
            for key in cases:
                source = directory / phase / key
                diagnostic = source.with_suffix('.stderr').read_bytes()
                view, raw[phase][key], reader[phase][key] = adapt(source.with_suffix('.stdout').read_bytes(),
                                                                 diagnostic, binding)
                (folder / (key + '.stdout')).write_bytes(view)
                (folder / (key + '.stderr')).write_bytes(diagnostic)
        score = w2.read(Path(temp), action)
    require(reader == score['transcripts'], 'reader transcript drift')
    score['transcripts'] = raw
    score['d25d'] = dict(binding_sha256=sha(encode(binding)), reported_header=original.decode(),
                         reader_header=canonical.decode(), reader_transcripts=reader)
    return score


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['gate', 'events'])
    parser.add_argument('directory', type=Path)
    parser.add_argument('plan', type=Path)
    args = parser.parse_args()
    print(encode(read(args.directory, args.action, parse(args.plan.read_bytes())['binding'])).decode(), end='')
