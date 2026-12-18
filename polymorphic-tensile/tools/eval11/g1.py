#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m eval11.g1  # device-hidden replay of the exposed pilot, no pricing."""

from functools import lru_cache
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

from eval10.timed import REGISTRY, blob
from gfx1201_axis.worker import BUILD, ENV, termination
from graph_origami.evidence import ROOT, encode, git, parse, require, sha
from perfwave9 import trace
from perfwave9.panel import compact


BRANCH = 'origin/pt/codex-add11'
CENSUS = '007d9fce8540d2c0d3aa90f1aa78c8a3714dc75c'
WIRE = 'f7406fbec819fb47a822dafec4b5264cc78d9b09'
SEAL = '3ec4a2a3f0dbc29fbba79157281e6c3b0fd9a3e2'
PILOT = '16ac9587cf11d30e91bb9ed76bd3800e2504babd'
DEVICE = ['gfx1201', '32', '70226015', '70226015', '2520000']
PEER = Path.home() / 'pt-data/codex-add11'
PROBE = PEER / 'g1-probe-v3/probe'
PREFIX = 'polymorphic-tensile/graph/add11/'


@lru_cache(maxsize=1)
def api():
    """Import only the launch interface. Read its census from Git rather than the builder's working tree."""
    for earlier, later in ((CENSUS, WIRE), (WIRE, SEAL), (SEAL, PILOT), (PILOT, BRANCH)):
        git('merge-base', '--is-ancestor', earlier, later)
    with TemporaryDirectory() as temporary:
        directory = Path(temporary)
        for name in ('add11/adopt.py', 'add11/g1.py', 'add11/g1_wire.py', 'graph_origami/gsu.py'):
            (directory / name).parent.mkdir(exist_ok=True)
            (directory / name).write_bytes(blob(WIRE, 'polymorphic-tensile/tools/' + name))
        sys.path[:0] = [temporary, str(ROOT / 'tools/demand')]
        try:
            from add11 import g1_wire as wire
        finally:
            del sys.path[:2]
        require(Path(wire.__file__).parent == directory / 'add11' and wire.CENSUS == CENSUS and wire.PROBE == PROBE,
                'unexpected G1 wire')
    inventory = parse(blob(CENSUS, PREFIX + 'g1-census.json'))
    wire.census = lambda: inventory
    return wire


def binaries():
    wire = api()
    support = parse(blob(WIRE, PREFIX + 'g1-support.json'))
    signatures = parse(blob(SEAL, PREFIX + 'g1-pilot.json'))['signatures']
    require(sha(wire.PACK.read_bytes()) == support['pack_sha256'] and sha(wire.HELPERS.read_bytes()) ==
            support['helper_sha256'] and sha(PROBE.read_bytes()) == signatures['probe'] and
            sha(PROBE.with_suffix('.cpp').read_bytes()) == signatures['assembled'], 'G1 binary drift')
    links = subprocess.check_output(['ldd', PROBE], env=ENV, text=True)
    for name, digest in signatures['host'].items():
        image = BUILD / name
        require('not found' not in links and str(image) + '.1 ' in links and sha(image.read_bytes()) == digest,
                'different host library')
    manifest = {file.name: sha(file.read_bytes()) for file in wire.LIB.iterdir() if file.is_file()}
    require(sha(encode(manifest)) == signatures['device_manifest'] and len(manifest) == signatures['device_files'],
            'device library drift')
    for name, digest in signatures['sources'].items():
        require(sha(blob(SEAL, 'polymorphic-tensile/tools/add11/' + name)) == digest, 'G1 source drift')
    return signatures


def receive(job, raw, timed, *, clone=True):
    stdout, stderr = raw.split(b'\nSTDERR\n')
    diagnostic = termination(stderr)
    lines = iter(stdout.decode().splitlines())
    require(next(lines).split() == ['DEVICE', *DEVICE], 'different gfx1201 workstation')
    result = trace.validate(lines, job, timed)
    gates = result['gates']
    require(next(lines, None) is None and not result['failed'] and gates['S'][0] == gates['T'][0]
            and gates.keys() == set('STU' if clone else 'ST') and (not clone or gates['U'] == gates['S'])
            and result['pairs'].keys() == ({'ST', 'SU'} if timed else set()), 'invalid exact, uniform or A/A gate')
    return dict(termination=diagnostic, device=DEVICE, **result)


def geometry(frame, bound):
    for row in frame['rows']:
        ends = bound[row['id']]
        require(ends.keys() == {'S', 'T'}, 'wrong G1 endpoints')
        for arm, item in ends.items():
            parts = row['natural'] if arm == 'S' else row['parts']
            main = item['launches'][0]
            require(main['natural'] == row['natural'] and main['gsu'] == main['raw'][1] == parts
                    and main['raw'][2] >> 22 == 32 and main['raw'][3] == main['groups'] == row['tiles'] * parts
                    and len(item['launches']) == 1 + int(parts > 1), 'G1 serialized split, grid or host count')


def pilot():
    wire = api()
    proposal = blob(SEAL, PREFIX + 'g1-pilot.json')
    plan = parse(proposal)
    packets = blob(SEAL, PREFIX + 'g1-pilot.tsv')
    forecast = 'polymorphic-tensile/graph/edits/codex-add11-g1-forecast.json'
    control = blob(SEAL, forecast)
    actual = parse(blob(PILOT, forecast.replace('-forecast', '')))
    meta = actual['gates']
    receipts = blob(PILOT, PREFIX + 'g1-gates.jsonl')
    require(plan['wire'] == WIRE and plan['support_sha256'] == sha(blob(WIRE, PREFIX + 'g1-support.json'))
            and sha(control) == parse(blob(SEAL, REGISTRY))[forecast]['sha256'] == actual['forecast_sha256']
            and all(actual[key] == value for key, value in parse(control).items())
            and actual['evidence']['pilot_sha256'] == sha(proposal) and plan['packets_sha256'] == sha(packets)
            and meta['receipts_sha256'] == sha(receipts) and meta['forecast'] == SEAL and not meta['timed_calls']
            and meta['passed'] == meta['attempted'] == meta['planned'] == len(plan['samples']) == 12
            and re.fullmatch('g1-[0-9]+', meta['chunk']), 'unsealed pilot')
    signatures = binaries()
    frame = wire.plan(plan['samples'])
    require(compact(frame) == compact(plan['frame']) and wire.pack(frame).encode() == packets, 'pilot packet drift')
    bound = wire.bind(frame, packets.decode())
    geometry(frame, bound)
    require(wire.jobs(frame, bound) == plan['jobs'], 'pilot commands changed')
    for row, receipt in zip(frame['rows'], map(parse, receipts.splitlines()), strict=True):
        case = row['id']
        job = plan['jobs'][case]
        require(receipt['case'] == case and receipt['status'] == 'ok' and receipt['rc'] == 0
                and sha(job['command'].encode()) == receipt['command_sha256'], 'wrong pilot receipt')
        raw = (PEER / meta['chunk'] / case).read_bytes()
        require(sha(raw) == receipt['raw_sha256'] and all(receipt[key] == value for key, value in
                receive(job, raw, False, clone=False).items()), 'pilot gate replay drift')
    return frame['rows'], dict(wire=WIRE, pilot=SEAL, gates=PILOT, pilot_sha256=sha(proposal),
                               receipts_sha256=sha(receipts), signatures_sha256=sha(encode(signatures)))


if __name__ == '__main__':
    rows, source = pilot()
    print(len(rows), 'G1 pilots', source)
