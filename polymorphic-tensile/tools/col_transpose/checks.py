"""Usage: imported by run.py, score.py and test_checks.py. No device operations."""

from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import sys

TOOLS = Path(__file__).resolve().parent
PROJECT = TOOLS.parents[1]
STORAGE = Path(os.environ.get('COL_TRANSPOSE_STORAGE', Path.home() / 'pt-data/codex-col-transpose'))
ROOT = STORAGE / 'build'
RAW = STORAGE / 'raw'
PLAN = PROJECT / 'data/codex_col_transpose_build.json'
ARCHIVE = PROJECT / 'data/codex_col_transpose_gfx1201.json'
os.environ['COL_PANEL'] = 'square'
sys.path.insert(0, str(TOOLS.parent / 'col_ring'))
from panel import CELLS, FILLS, Cell, digest, ensure
from evidence import HASH, Trace, binding, check_manifest, event_time, integer, load
from images import original

PANEL = ('bb512', 'fb512', 'ff512', 'kv2048', 'kv8192')
LOCKS = 32
DEVICE = 'DEVICE gfx1201 32 70226015 70226015 2520000'
WARNING = 'Warning: Resource leak detected by SharedSignalPool, 2 Signals leaked.\n'
MANIFEST = original('square')
check_manifest(MANIFEST)


@dataclass(frozen=True)
class Case(Cell):
    @property
    def hot(self):
        return self.columns == 8192

    @property
    def timed(self):
        return 'AENTP' if self.hot else 'AENT'

    @property
    def checked(self):
        return 'AENTPV' if self.hot else 'AENTP'

    @property
    def probes(self):
        return [*self.checked.replace('N', ''), 'control']

    @property
    def item(self):
        return MANIFEST[str(self.index)]

    def packet(self, arm):
        ensure(arm in self.checked, 'unknown arm')
        packet = bytearray(super().packet('A' if arm in ('A', 'N') else 'C'))
        if arm == 'T' or (arm not in ('A', 'N') and self.pin.dtype != 'hh'):
            packet[6] = 8
        if self.hot and arm in ('P', 'V'):
            packet[7] = 1
            if arm == 'P':
                packet[8] = 1
        return bytes(packet)

    def schedule(self, chunk):
        ensure(integer(chunk) and 0 <= chunk < LOCKS, 'unexpected acquisition')
        count = len(self.timed) * 2
        for local in range(count):
            split = local // 2
            order = self.timed[split:] + self.timed[:split]
            if local % 2:
                order = order[::-1]
            for position, arm in enumerate(order + order[::-1]):
                yield count * chunk + local, position, arm


CASES = {name: Case(**vars(CELLS[name])) for name in PANEL}


def signature(value):
    return digest(json.dumps(value, sort_keys=True, allow_nan=False).encode())


def plan():
    info = load(PLAN.read_text())
    required = {'baseline', 'candidate', 'client', 'images', 'sources', 'frontend', 'host', 'patched_host'}
    ensure(set(info) == required and all(re.fullmatch(HASH, value) for key, value in info.items()
                                       if key not in ('baseline', 'candidate')), 'build attestations')
    ensure(info['baseline'] == '2722efdab34' and re.fullmatch('[0-9a-f]{11}', info['candidate'])
           and info['host'] != info['patched_host'], 'same or unknown host')
    return info


def trace(record, name, stage, host):
    ensure(set(record) == {'exit', 'err', 'lines', 'host'}, 'invocation envelope')
    ensure(integer(record['exit']) and record['exit'] == 0 and record['err'] in ('', WARNING), 'client failure')
    ensure(record['host'] == host, 'wrong linked host')
    lines = record['lines']
    ensure(isinstance(lines, list) and all(isinstance(line, str) and '\r' not in line and '\n' not in line
                                          for line in lines), 'malformed lines')
    case = CASES[name]
    result = Trace('\n'.join(lines) + '\n', name, case.item, stage, DEVICE)
    result.case = case
    return result


def check_probes(name, probes, info):
    case = CASES[name]
    ensure(set(probes) == set(case.probes), 'wrong probe inventory')
    results = {}
    for key, record in probes.items():
        arm = 'A' if key == 'control' else key
        expected = info['patched_host' if key in ('control', 'P') else 'host']
        source = trace(record, name, 'probe', expected)
        root = Path('$BUILD') / ('square' if arm == 'T' else 'base') / 'library/gfx1201'
        results[key] = source.probe(arm, root=root)
    ensure(results.pop('control') == results['A'], 'patched stagger-on changed')
    if not case.hot:
        ensure(results['E']['packet'] == results['P']['packet'], 'guard escaped')
    return results


def replay(name, record, probes, info, chunk=None):
    case = CASES[name]
    verify = chunk is None
    source = trace(record, name, 'verify' if verify else 'bench', info['host'])
    arms = case.checked if verify else case.timed
    receipts = {}
    for arm in arms:
        expected = binding(case, case.item, arm)
        source.expect('DISPATCH ' + expected)
        receipts[arm] = digest(expected.encode())
    gates, provenance, repeated = {}, {}, {}
    for fill in FILLS if verify else ('general',):
        outputs = {}
        for arm in arms:
            records = [source.validation(arm, fill, trial) for trial in range(3 if verify else 1)]
            ensure(len(set(records)) == 1, 'nonrepeating output')
            outputs[arm] = records[0]
            bad, _, whole, column = records[0]
            for extent, value in [('matrix', whole), ('column', column)]:
                ensure(provenance.setdefault(value, (fill, extent)) == (fill, extent),
                       'hash reused across fills or extents')
            if fill == 'columns' and bad == '0':
                ensure(repeated.setdefault(column, whole) == whole, 'contradictory repeated columns')
            if fill == 'general':
                ensure(list(records[0]) == probes['A' if arm == 'N' else arm]['validation'], 'different host output')
        ensure(outputs['A'] == outputs['N'] and outputs['T'] == outputs['E'], 'incorrect order or output')
        if fill == 'columns':
            bad = int(outputs['A'][0])
            repeats = max(1, case.columns // (32 * case.pin.width))
            granule = repeats * case.pin.width
            ensure(0 < bad <= case.rows * (case.columns - granule) and bad % granule == 0
                   and outputs['A'][1] == str(case.pin.width), 'insensitive or inconsistent control')
        if fill == 'exact':
            ensure(len(set(outputs.values())) == 1, 'exact outputs disagree')
        if verify:
            ensure(outputs['P'] == outputs['V' if case.hot else 'E'], 'wrong proposal order')
            if case.hot and fill == 'general':
                ensure(outputs['E'][2] != outputs['P'][2], 'indistinguishable changed phase')
        gates[fill] = outputs
    samples = []
    if not verify:
        for block, slot, arm in case.schedule(chunk):
            prefix = f'SLOT {block} {slot} {arm} {receipts[arm]} {case.launches} '
            line = source.pop()
            ensure(line.startswith(prefix), f'bad binding or order: {block}/{slot}/{arm}')
            values = line[len(prefix):].split(' ')
            ensure(len(values) == 7 and all(re.fullmatch(r'(?:0|[1-9]\d*)\.\d{9}', value)
                                            for value in values), 'malformed event')
            samples.append((block, slot, arm, tuple(event_time(value, case.launches) for value in values)))
    source.finish()
    return gates, samples


def check_gate(name, gate, info):
    ensure(set(gate) == {'probes', 'verify'}, 'incomplete gate')
    probes = check_probes(name, gate['probes'], info)
    results, _ = replay(name, gate['verify'], probes, info)
    return probes, results


def validate(panel):
    info = plan()
    ensure(set(panel) == {'build', 'cells'} and panel['build'] == info, 'unrecognized build')
    ensure(set(panel['cells']) == set(PANEL), 'incomplete problem panel')
    reduced = {}
    seen = set()
    for name in PANEL:
        cell = panel['cells'][name]
        ensure(set(cell) == {'gate', 'chunks'} and isinstance(cell['chunks'], list)
               and len(cell['chunks']) == LOCKS, 'partial cell')
        probes, gates = check_gate(name, cell['gate'], info)
        batches = []
        for chunk, invocation in enumerate(cell['chunks']):
            _, samples = replay(name, invocation, probes, info, chunk)
            identity = tuple(row[3] for row in samples)
            ensure(identity not in seen, 'duplicated timings')
            seen.add(identity)
            batches.append(samples)
        reduced[name] = gates, batches
    return reduced
