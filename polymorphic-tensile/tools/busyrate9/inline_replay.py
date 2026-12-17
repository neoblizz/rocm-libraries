#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m busyrate9.inline_replay [--write]. CPU attribution, no fitting."""

import argparse
from collections import Counter, defaultdict
import math
from statistics import mean, median

from busyrate9 import inline, meter
from busyrate9.predict import compact
from graph_origami.evidence import ROOT, encode, parse, publish, require, sha, unique, verified
from graph_origami.score import spearman


PIN = 'df57bc8fcea1b74f4551c87bdd438aa349ad8e1e'
EVENTS = meter.OUT / 'inline-events.jsonl'
EDIT = ROOT / 'graph/edits/codex-busyrate9-inline-measured.json'
PHASES = ('write', 'nonwinner_ticket', 'winner_ticket', 'winner_tail', 'polls', 'read', 'add', 'store', 'empty')
FINE = PHASES[5:]


def mirrored(events):
    require(len(events) == 42 and all(math.isfinite(value) and 0 < value < 1.e6 for value in events),
            'bad event series')
    arms = defaultdict(list)
    gaps = defaultdict(list)
    for block in range(7):
        slots = ('WEFFEW', 'FEWWEF')[block % 2]
        for label in 'WEF':
            pair = [events[block * 6 + index] for index, arm in enumerate(slots) if arm == label]
            arms[label].append(mean(pair))
            gaps[label].append(abs(pair[1] - pair[0]))
    result = {name: median(values) for name, values in arms.items()}
    for left, right in ('FW', 'EW', 'FE'):
        result[left + right] = median(after - before for after, before in zip(arms[left], arms[right], strict=True))
    result['floor'] = max(map(median, gaps.values()))
    return result


def decode(line, shape, variant, gpu):
    parts, fixed = inline.VARIANTS[variant]
    fields = line.split()
    require(len(fields) == 80 and fields[:4] == ['CASE', str(shape['index']), str(parts), str(int(fixed))]
            and fields[-1] == 'PASS', 'wrong case, slot or gate')
    events = mirrored(list(map(float, fields[4:46])))
    stamps = list(map(float, fields[46:52]))
    require(all(math.isfinite(value) and 0 < value < 1.e6 for value in stamps), 'bad stamped events')
    events.update(coarse=median(stamps[:3]), fine=median(stamps[3:]))
    stages = {key: [int(low), int(high)] for key, low, high in zip(PHASES, fields[52:70:2], fields[53:70:2], strict=True)}
    require(all(0 <= low <= high and (low or name == 'polls') for name, (low, high) in stages.items())
            and stages['polls'][1] < 32768 and (fixed or stages['polls'][1] == 0), 'invalid stamp summary')
    winners = shape['tiles'] * 3
    ties = dict(zip(FINE, map(int, fields[70:74]), strict=True))
    totals = list(map(int, fields[74:78]))
    cross = int(fields[78])
    require(all(0 <= count <= winners for count in ties.values()) and min(totals) > 0
            and 0 <= cross <= winners * (parts - 1), 'invalid stamp population')
    return dict(case=shape['case'], index=shape['index'], gpu=int(gpu), variant=variant, us=events,
                predicted_us=shape['predicted_us'][variant]['full_minus_writers'], cycles_p50_p90=stages,
                shadow_ties=ties, winner_cycles_wall=totals, cross=cross, winners=winners, retries=[])


def rejection(line, shape, row):
    fields = line.split()
    parts, fixed = inline.VARIANTS[row['variant']]
    require(len(fields) == 21 and fields[:4] == ['CLOCK', str(shape['index']), str(parts), str(int(fixed))],
            'unbound clock rejection')
    trace, repeat, attempt, count, block = map(int, fields[4:9])
    elapsed = float(fields[9])
    outer = list(map(int, fields[10:14]))
    inner = list(map(int, fields[14:18]))
    winner, die, invalid = map(int, fields[18:])
    slot = (trace - 1) * 3 + repeat
    earlier = [entry['slot'] for entry in row['retries']]
    require(trace in (1, 2) and 0 <= repeat < 3 and earlier.count(slot) == attempt < 2 and
            (not earlier or earlier[-1] <= slot) and 0 <= block < shape['tiles'] * parts and
            0 < count <= shape['tiles'] * parts and 0 < elapsed < 1.e6 and 0 <= die < 8 and
            winner in (0, 1) and invalid in (0, 1) and min(outer + inner) >= 0, 'bad clock rejection')
    bad = min(outer) == 0 or max(outer) >= 1 << 32
    bad_fine = trace == 2 and winner and (invalid or min(inner) == 0 or sum(inner) > outer[2])
    require(bad or bad_fine, 'valid slot cannot be replaced')
    return dict(slot=slot, attempt=attempt, count=count, block=block, elapsed=elapsed, outer=outer,
                inner=inner, winner=winner, die=die, invalid=invalid)


def observations():
    cycle, captures, receipt = meter.archive('inlineaudit', PIN)
    require(sha(verified(inline.REFUSAL, PIN)) == cycle['design']['refusal'] and
            sha(verified(inline.SECOND, PIN)) == cycle['design']['second_refusal'] and
            cycle['design']['dual'] == inline.DUAL, 'changed refusal')
    prior = verified(meter.OUT / 'inline.json', inline.FIRST)
    require(cycle['design']['original'] == inline.FIRST and cycle['design']['prior_sha256'] == sha(prior),
            'changed baseline')
    original = parse(prior)
    require(cycle['shards'] == original['shards'] and all(sha(verified(path, PIN)) == digest
            for path, digest in cycle['staged'].items()) and
            cycle['files']['inline.cpp'] == sha(verified('tools/busyrate9/inline.cpp', PIN)), 'probe drift')
    shapes = original['design']['shapes']
    arguments = unique((inline.argument(shape), shape) for shape in shapes)
    batches = unique(((gpu, case['id']), case['argv']) for gpu, shard in cycle['shards'].items() for case in shard)
    rows = []
    names = list(inline.VARIANTS)
    for capture in captures:
        gpu = capture['gpu']
        batch = batches.pop((gpu, capture['id']))
        lines = capture['stdout']
        require(lines[0] == meter.DEVICE + ' 100000' and lines[-1] == 'END', 'incomplete batch')
        cursor = 1
        for argument in batch:
            shape = arguments.pop(argument)
            for offset in range(4):
                name = names[(shape['index'] + offset) % 4]
                require(inline.price(shape, *inline.VARIANTS[name]) == shape['predicted_us'][name], 'price drift')
                row = decode(lines[cursor], shape, name, gpu)
                cursor += 1
                while lines[cursor].startswith('CLOCK '):
                    row['retries'].append(rejection(lines[cursor], shape, row))
                    cursor += 1
                rows.append(row)
        require(cursor == len(lines) - 1, 'extra records')
    require(not batches and not arguments and len(shapes) == 883 and len(rows) == 4 * len(shapes), 'coverage')
    rows.sort(key=lambda row: (row['index'], names.index(row['variant'])))
    receipt.update(original=inline.FIRST, original_sha256=sha(prior), rejected=cycle['design']['refusal'],
                   rejected_dual=cycle['design']['second_refusal'])
    return shapes, rows, receipt


def contrasts(rows, shapes):
    costs = [shapes[row['index']]['predicted_us'][row['variant']] for row in rows]
    floors = [row['us']['floor'] for row in rows]
    summary = dict(count=len(rows), median_floor_us=median(floors))
    for label, price in (('FW', 'full_minus_writers'), ('EW', 'sync'), ('FE', 'full_minus_elect')):
        predicted = [cost[price] for cost in costs]
        observed = [row['us'][label] for row in rows]
        gap = [actual - expected for actual, expected in zip(observed, predicted, strict=True)]
        summary[label] = dict(predicted_us=median(predicted), measured_us=median(observed),
                              residual_us=median(gap), spearman=spearman(predicted, observed),
                              above=sum(delta > floor for delta, floor in zip(gap, floors, strict=True)),
                              below=sum(delta < -floor for delta, floor in zip(gap, floors, strict=True)),
                              resolved=sum(abs(value) > floor for value, floor in zip(observed, floors, strict=True)),
                              negative=sum(value < 0 for value in observed))
    return summary


def summary(rows, shapes, variant):
    parts, _ = inline.VARIANTS[variant]
    records = [row for row in rows if row['variant'] == variant]
    require(len(records) == len(shapes) and all(row['index'] == index for index, row in enumerate(records)),
            'unmatched shapes')
    result = contrasts(records, shapes)
    result['no_retry'] = contrasts([row for row in records if not row['retries']], shapes)
    result['arms_us'] = {label: median(row['us'][label] for row in records) for label in 'WEF'}
    result['inflation'] = {name: median(row['us'][name] / row['us']['F'] for row in records)
                           for name in ('coarse', 'fine')}
    result['median_wg_p50_p90'] = {key: [median(row['cycles_p50_p90'][key][column] for row in records)
                                          for column in (0, 1)] for key in PHASES}
    result['shadow_ties'] = {key: sum(row['shadow_ties'][key] for row in records) for key in FINE}
    result['winners_per_trace'] = sum(row['winners'] for row in records)
    result['cross_fraction'] = sum(row['cross'] for row in records) / (result['winners_per_trace'] * (parts - 1))
    result['winner_ghz'] = {name: median(.1 * row['winner_cycles_wall'][offset] /
                                           row['winner_cycles_wall'][offset + 1] for row in records)
                            for offset, name in ((0, 'coarse'), (2, 'fine'))}
    result['retry_launches'] = sum(len(row['retries']) for row in records)
    result['nonpositive_add_minus_control'] = sum(row['cycles_p50_p90']['add'][0] <=
                                                  row['cycles_p50_p90']['empty'][0] for row in records)
    result['control_difference_cycles'] = {
        name: median(row['cycles_p50_p90'][name][0] - row['cycles_p50_p90']['empty'][0] for row in records)
        for name in FINE[:3]}
    return result


def increments(rows, shapes):
    lookup = unique(((row['index'], row['variant']), row) for row in rows)
    report = {}
    for before, after in zip(list(inline.VARIANTS)[:-1], list(inline.VARIANTS)[1:], strict=True):
        pairs = [(lookup[shape['index'], before], lookup[shape['index'], after]) for shape in shapes]
        require(all(left['gpu'] == right['gpu'] for left, right in pairs), 'unpaired controls')
        change = {label: median(right['us'][label] - left['us'][label] for left, right in pairs)
                  for label in ('W', 'E', 'F', 'FW', 'EW', 'FE')}
        change['predicted_FW'] = median(right['predicted_us'] - left['predicted_us'] for left, right in pairs)
        change['FW_increase_beyond_summed_floor'] = sum(
            right['us']['FW'] - left['us']['FW'] > right['us']['floor'] + left['us']['floor']
            for left, right in pairs)
        change['FW_decrease_beyond_summed_floor'] = sum(
            left['us']['FW'] - right['us']['FW'] > right['us']['floor'] + left['us']['floor']
            for left, right in pairs)
        report[after + '_minus_' + before] = change
    return report


def diagnostics(rows):
    attempts = [entry for row in rows for entry in row['retries']]
    labels = ('write', 'ticket', 'tail', 'wall')
    fields = Counter(labels[index] for entry in attempts for index, value in enumerate(entry['outer'])
                     if not 0 < value < 1 << 32)
    return dict(accepted=len(rows) * 6, rejected=len(attempts), event_slot_retries=0,
                variants_affected=sum(bool(row['retries']) for row in rows),
                rejected_coarse=sum(entry['slot'] < 3 for entry in attempts),
                rejected_fine=sum(entry['slot'] >= 3 for entry in attempts),
                invalid_wgs=sum(entry['count'] for entry in attempts),
                first_invalid_high_bit=sum(max(entry['outer']) >= 1 << 63 for entry in attempts),
                first_bad_outer=fields, retries_after_first=sum(entry['attempt'] > 0 for entry in attempts))


def replay(write=False):
    shapes, rows, receipt = observations()
    raw = b''.join(map(compact, rows))
    publish(EVENTS, raw, write)
    report = parse(verified('graph/edits/codex-busyrate9-inline-forecast.json', inline.FIRST))
    report.update(measured_delta={name: summary(rows, shapes, name) for name in inline.VARIANTS},
                  increments_us=increments(rows, shapes), receipt=receipt, diagnostics=diagnostics(rows),
                  bodies=len(shapes), cases=len(rows), events_sha256=sha(raw),
                  units='FW=F-W, EW=E-W, FE=F-E in us; cycles per WG except poll count. Medians, not sums.',
                  decision='C failed. F1 underprices both handoff and winner in synthetic isolation. No GEMM price.',
                  limits=['elect2 is counterfactual', 'fixed2 EW omits a store', 'stamps serialize and perturb',
                          'scalar stages and agent-scope atomics are not the shipped epilogue',
                          'add vs empty is unresolved at small g; no additive inference'])
    report['evidence'].extend(['orchestration/ledger/busyrate9-inlineaudit.jsonl',
                               'graph/busyrate9/inline-events.jsonl', 'tools/busyrate9/inline_replay.py:replay',
                               'notes/codex-busyrate9.md:R27-R29'])
    publish(EDIT, encode(report), write)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    output = replay(parser.parse_args().write)
    for name, result in output['measured_delta'].items():
        print(name, result['count'], 'F-W us: predicted', result['FW']['predicted_us'],
              'measured', result['FW']['measured_us'])
