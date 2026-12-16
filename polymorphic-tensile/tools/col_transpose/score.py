#!/usr/bin/env python3
"""Usage: python3 -B score.py [--gates|--archive]. Replay the complete published panel; no GPU."""

import argparse
import csv
import io
import json
import math
from statistics import fmean, median, stdev

from run import collect, read
from checks import ARCHIVE, CASES, LOCKS, PANEL, PROJECT, check_gate, digest, ensure, load, plan, signature, validate
from report import interval

EDIT = PROJECT / 'graph/edits/codex-col-transpose-issue-lag.json'
SUMMARY = PROJECT / 'data/codex_col_transpose_summary.csv'
GATES = PROJECT / 'data/codex_col_transpose_gates.csv'
PUBLISHED = '8d2a7eab45b56938168e9f672379a12584db6abfef3afcd5c33e738f914c35d3'
PAIRS = ('N/A', 'E/A', 'T/A', 'P/A', 'P/T', 'P/E', 'T/E', 'E/N', 'T/N', 'P/N')


def gate_table(panel=None):
    output = io.StringIO()
    writer = csv.writer(output, lineterminator='\n')
    writer.writerow('cell arm probe full scoped uid mode groups threads internalArgs internalArgs1 bad_elements '
                    'first_bad_col exact_D_sha256 columns_D_sha256 general_D_sha256 symbol_sha256 image_sha256 '
                    'packet_sha256 gate_commitment'.split())
    info = plan()
    for name, case in CASES.items():
        gate = read(name, -1, info) if panel is None else panel['cells'][name]['gate']
        probes, verified = check_gate(name, gate, info)
        commitment = signature([name, -1, info, gate])
        for arm in case.checked:
            key = 'A' if arm == 'N' else arm
            probe = probes[key]
            packet = bytes.fromhex(probe['packet'])
            _, mode, scoped, uid, symbol, image, receipt, _, groups, threads = probe['binding'].split()
            words = [f'{int.from_bytes(packet[offset:offset+4], "little"):08x}' for offset in (4, 8)]
            writer.writerow([name, arm, key, case.index, scoped, uid, mode, groups, threads, *words,
                             *verified['columns'][arm][:2], *(verified[fill][arm][2] for fill in verified),
                             symbol, image, receipt, commitment])
    return output.getvalue()


def contrast(batches, test, reference):
    primary, means, blocks, outer, inner = [], [], [], [], []
    for batch in batches:
        width = math.isqrt(len(batch))
        ensure(width in (8, 10) and width**2 == len(batch), 'incomplete acquisition')
        ratios, events, earlier = [], [], []
        for offset in range(0, len(batch), width):
            block = batch[offset:offset + width]
            positions = {key: [slot for _, slot, arm, _ in block if key == arm] for key in (test, reference)}
            ensure(all(len(slots) == 2 and sum(slots) == width - 1 for slots in positions.values()), 'not ABBA')

            def center(key, statistic):
                return fmean(statistic(block[slot][3]) for slot in positions[key])

            ratios.append(math.log(center(test, median) / center(reference, median)))
            events.append(math.log(center(test, fmean) / center(reference, fmean)))
            earlier.append(positions[test][0] < positions[reference][0])
        ensure(sum(earlier) == width // 2, 'order imbalance')
        primary.append(100 * math.expm1(fmean(ratios)))
        means.append(100 * math.expm1(fmean(events)))
        blocks.extend(100 * math.expm1(value) for value in ratios)
        for group, first in ((outer, True), (inner, False)):
            group.append(100 * math.expm1(fmean(value for value, ahead in zip(ratios, earlier, strict=True)
                                                if ahead == first)))
    ensure(len(primary) == LOCKS, 'wrong lock count')
    low, high = interval(primary)
    return dict(median_pct=median(primary), low_pct=low, high_pct=high, sd_pp=stdev(primary),
                positive_locks=sum(value > 0 for value in primary), lock_mean_pct=fmean(primary),
                event_mean_pct=median(means), outer_pct=median(outer), inner_pct=median(inner),
                block_sd_pp=stdev(blocks))


def decision(row, null):
    low, high, floor = row['low_pct'], row['high_pct'], null['sd_pp']
    direction = 'slower' if low > 0 else 'faster' if high < 0 else 'unresolved'
    if floor > 1 or abs(null['median_pct']) > floor:
        return direction, 'noisy'
    return direction, 'inside' if -floor <= low and high <= floor else 'outside'


def summarize(panel):
    forecasts = load(EDIT.read_text())['predicted']
    validated = validate(panel)
    for name in PANEL:
        case, forecast = CASES[name], forecasts[name]
        ensure((case.index, case.item['scoped'], str(case.pin.uid), case.pin.symbol, case.groups, case.hot)
               == (forecast['full_index'], forecast['scoped_index'], forecast['uid'], forecast['symbol_sha256'],
                   forecast['groups'], forecast['changes_E']), 'mismatched forecast')
        gates, batches = validated[name]
        latency = median(median(times) for batch in batches for _, _, arm, times in batch if arm == 'A')
        null = contrast(batches, 'N', 'A')
        for label in PAIRS:
            physical = label if case.hot else label.replace('P', 'E')
            if physical == 'E/E':
                continue
            result = contrast(batches, physical[0], physical[2])
            direction, band = decision(result, null)
            prediction = forecast['predicted_pct'].get(label, '')
            yield dict(cell=name, pair=label, timed_pair=physical, locks=len(batches),
                       blocks_per_lock=2 * len(case.timed), A_us=latency, predicted_pct=prediction, **result,
                       null_sd_pp=null['sd_pp'], sign=direction, band=band,
                       A_unequal=int(gates['columns']['A'][0]), A_first=int(gates['columns']['A'][1]),
                       P_unequal=int(gates['columns']['P'][0]))


def render(panel):
    rows = list(summarize(panel))
    ensure(gate_table(panel).encode() == GATES.read_bytes(), 'gates changed during measurement')
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=list(rows[0]), lineterminator='\n')
    writer.writeheader()
    for row in rows:
        writer.writerow({key: f'{value:.6f}' if isinstance(value, float) else value for key, value in row.items()})
    return output.getvalue()


def published():
    content = ARCHIVE.read_bytes()
    ensure(digest(content) == PUBLISHED, 'published evidence digest')
    return load(content)


def archive():
    panel = collect()
    content = (json.dumps(panel, indent=1, allow_nan=False) + '\n').encode()
    summary = render(panel)
    ensure(len(content) < 5_000_000, 'panel too large')
    with ARCHIVE.open('xb') as output:
        output.write(content)
    with SUMMARY.open('x') as output:
        output.write(summary)
    print('Panel SHA256', digest(content))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--gates', action='store_true', help='seal local preflight gates once')
    group.add_argument('--archive', action='store_true', help='seal new local raw logs once, before pinning SHA256')
    args = parser.parse_args()
    if args.gates:
        content = gate_table()
        with GATES.open('x') as output:
            output.write(content)
    elif args.archive:
        archive()
    else:
        summary = render(published())
        ensure(summary.encode() == SUMMARY.read_bytes(), 'changed summary')
        print(summary, end='')
