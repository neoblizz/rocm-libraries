#!/usr/bin/env python3
"""Usage: codex_review_calibration5.py [EXT_REV] [--witness] — replay R84 CPU reductions and check source binding."""

import argparse
from collections import defaultdict
from hashlib import sha256
import math
from pathlib import Path
import re
import runpy
from statistics import mean, median, stdev
from tempfile import TemporaryDirectory

from codex_review_graphrows import Snapshot
from codex_review_menu5 import document
from codex_review_pub4 import PREFIX, ancestor, git, published
from codex_review_queue import require


RULE = 'c637941e54d'
GUARD = '4f0a24a7ebe'
FIRST = '76e4cc12c0f'
PLAN = 'graph/edits/codex-origami-ext-phase.json'
SLOTS = 'graph/origami/phase.txt'
CONSTANTS = 'graph/origami/constants-ext.json'
SOURCE = 'tools/origami_ext/phase.cpp'
SCRIPT = 'tools/origami_ext/phase.py'
SERVICE = 'graph/codex-2/service.txt'


def pins(snapshot):
    require(ancestor(RULE, GUARD) and ancestor(GUARD, FIRST) and ancestor(FIRST, snapshot.rev), 'phase history')
    original = document(Snapshot(RULE), PLAN)
    require(not git('ls-tree', GUARD, '--', PREFIX + SLOTS) and original['measured_delta'] is None, 'early slots')
    before = Snapshot(RULE).text(SOURCE).split('int main()')[0]
    require(before == Snapshot(GUARD).text(SOURCE).split('int main()')[0], 'probe changed at host correction')
    record = document(snapshot, PLAN)
    require(all(record[key] == original[key] for key in ('predicted_delta', 'identification', 'regime', 'edit_ops')),
            'post-measurement rule drift')
    result = record['measured_delta']
    require(result['prediction_commit'] == RULE and result['baseline_commit'] == result['candidate_commit'] == GUARD,
            'unregistered source')
    raw = snapshot.text(SLOTS)
    require(raw == Snapshot(FIRST).text(SLOTS) and sha256(raw.encode()).hexdigest() == result['slots_sha256'] and
            sha256(Snapshot(GUARD).text(SOURCE).encode()).hexdigest() == result['source_sha256'], 'evidence hashes')
    return result, raw


def contrast(result, raw, constants):
    lines = raw.splitlines()
    require(len(lines) == 79 and lines[0] == 'device gfx1201 32 70226015 70226015 2520000 1259000 8388608'
            and lines[-2:] == ['complete', 'idle'], 'wrong envelope')
    for mib, begin, key in [(32, 1, 'mall_excess'), (256, 39, 'dram_excess')]:
        checks = [f'verified {mib} {mib * 32} {mask} {mib * 8192}' for mask in (0, 31)]
        require(lines[begin:begin+2] == checks, 'missing validation')
        deltas, nulls = [], []
        for block in range(9):
            slots = defaultdict(list)
            order = [31, 0, 0, 31] if block % 2 == 0 else [0, 31, 31, 0]
            for position, mask in enumerate(order):
                prefix = f'slot {mib} {block} {position} {mask} '
                match = re.fullmatch(prefix + r'((?:0|[1-9][0-9]*)\.[0-9]{9})', lines[begin+2+block*4+position])
                require(match and math.isfinite(float(match[1])) and float(match[1]) > 0, 'slot grammar')
                slots[mask].append(float(match[1]))
            deltas.append(100 * (sum(slots[0]) / sum(slots[31]) - 1))
            nulls.append(abs(100 * (slots[31][1] / slots[31][0] - 1)))
        values = dict(delta_pct=median(deltas), noise_sd=stdev(deltas), null_pct=median(nulls))
        admit = values['delta_pct'] > max(values['noise_sd'], values['null_pct'])
        saved = result[f'{mib}_MiB']
        require(all(abs(saved[field] - value) < 5.1e-7 for field, value in values.items())
                and saved['resolved'] is admit and constants['address_phase'][key] == (median(deltas)/100 if admit else 0),
                'phase reduction disagrees')
        print(mib, 'MiB delta, SD, null, ranks 2/8, even/odd medians [percent]',
              *(round(value, 5) for value in (*values.values(), sorted(deltas)[1], sorted(deltas)[7],
                                              median(deltas[::2]), median(deltas[1::2]))), 'admit', admit)


def ticket(snapshot, constants):
    data = snapshot.text(SERVICE)
    require(ancestor('e10dc962140', 'origin/polymorphic-tensile') and
            sha256(data.encode()).hexdigest() == 'ba26d8eb35199299494c3836008c15a09d006c25f825e4251c892529951e7f28',
            'old service pin')
    readings = defaultdict(list)
    for line in data.splitlines():
        fields = line.split()
        if fields[0] == 'SLOT' and fields[3] in ('pop64', 'pop128'):
            require(fields[4] == '304' and fields[3] == 'pop' + fields[5], 'worker count or depth')
            readings[int(fields[1]), int(fields[5])].append(float(fields[-1]))
    require(set(readings) == {(block, count) for block in range(9) for count in (64, 128)} and
            all(len(samples) == 2 for samples in readings.values()), 'incomplete ticket rounds')
    fitted = median((mean(readings[block, 128]) - mean(readings[block, 64])) / 64 for block in range(9))
    queue = constants['queue']
    require((queue['ticket_round_us'], queue['workers_per_queue'], queue['reference_clock_ghz']) == (fitted, 38, 2.1),
            'ticket constant or units')
    print('38-worker round us', fitted, 'implied cycles/ticket under serialization', fitted * 2100 / 38)


def challenge(snapshot, raw):
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        path = folder / 'phase.txt'
        for relative in (SCRIPT, SOURCE, PLAN):
            (folder / relative).parent.mkdir(parents=True, exist_ok=True)
            (folder / relative).write_text(snapshot.text(relative))
        code = folder / SCRIPT
        reduce_slots = runpy.run_path(str(code))['reduce_slots']
        path.write_text(raw)
        require(all(panel['admitted'] == 0 for panel in reduce_slots(path).values()), 'native positive control')
        first = '34.450750798'
        changes = {'underscore': (first, '3_4.450750798'), 'truncated': (first, '34.45'),
                   'nan': (first, 'nan'), 'zero': (first, '0.000000000'), 'mask': ('0 0 31 34.', '0 0 0 34.'),
                   'validation': ('verified 32 1024', 'failed 32 1024'), 'incomplete': ('complete\n', ''),
                   'duplicate': ('idle\n', 'idle\nidle\n')}
        accepted = []
        for label, (before, after) in changes.items():
            require(before in raw, 'invalid test')
            path.write_text(raw.replace(before, after, 1))
            try:
                reduce_slots(path)
            except ValueError:
                continue
            accepted.append(label)
        if snapshot.rev == Snapshot(FIRST).rev:
            shifted = []
            for line in raw.splitlines():
                fields = line.split()
                if fields[:2] == ['slot', '256'] and fields[4] == '0':
                    fields[-1] = f'{2 * float(fields[-1]):.9f}'
                shifted.append(' '.join(fields))
            path.write_text('\n'.join(shifted) + '\n')
            altered = reduce_slots(path)[256]['admitted']
            require(altered > 1, 'initial unchecked source did not flip admission')
            print('initial unbound reducer, synthetic alternate slots admitted fraction', altered)
        else:
            for field, destination, content in [('slots', path, raw.replace(first, '62.500000000', 1)),
                                                ('source', folder / SOURCE, snapshot.text(SOURCE) + '\n'),
                                                ('publication', folder / PLAN, snapshot.text(PLAN) + '\n')]:
                path.write_text(raw)
                original = destination.read_bytes()
                destination.write_text(content)
                try:
                    reduce_slots(path)
                except ValueError:
                    pass
                else:
                    accepted.append(field)
                finally:
                    destination.write_bytes(original)
            print('extra tests: valid event substitution, source, publication')
    print('accepted malformed probes', accepted, 'of', len(changes))
    return accepted


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision', nargs='?')
    parser.add_argument('--witness', action='store_true', help='diagnose the initial phase publication only')
    args = parser.parse_args()
    snapshot = published('codex-origami-ext', args.revision)
    result, raw = pins(snapshot)
    constants = document(snapshot, CONSTANTS)
    contrast(result, raw, constants)
    ticket(snapshot, constants)
    accepted = challenge(snapshot, raw)
    if args.witness:
        require(snapshot.rev == Snapshot(FIRST).rev and accepted == ['underscore', 'truncated'], 'witness changed')
    else:
        require(not accepted, 'phase accepted malformed records')


if __name__ == '__main__':
    main()
