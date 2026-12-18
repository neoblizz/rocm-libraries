#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m ga3_10.replay [--write] (exposed CPU diagnostic)."""

import argparse
from statistics import median

from ga3_10 import attribution, frontier
from ga3_10.contract import JOBS, METHODS, PRICES
from ga3_10.factorial import resolve
from ga3_10.frame import OUT, PARTS
from graph_origami.evidence import ROOT, encode, parse, publish, require, sha
from perfwave9.panel import compact
from perfwave9.trace import decode


PRICED = OUT / 'frontier.jsonl'
RECORD = ROOT / 'graph/edits/codex-ga3-10-frontier.json'
NAME = 'F2+GA3'
PATH = 'GlobalSplitU -> GRID_FILL -> resident cohorts -> main completion frontier -> TIME'
OP = dict(op='reweight', edge='perf:GRID_FILL->TIME', structural_changes=[],
          rule='F2 + 2100 * refill_us * (ceil(grid / (304 * occupancy)) - ceil(tiles / (304 * occupancy)))',
          support='static gfx942, strict, serialized g=1/2/4/8, 750 W; occupancy from incumbent, not measured',
          reason='Later admission dominates real 4->8 main frontier growth. Median same-key handoff growth zero. '
                 'Do not change the election, partial-store, read/add or output price.',
          cost='constant host arithmetic per endpoint, one scalar; no kernel, workspace or packing change')


def predict(roster, prices, refill):
    jobs = parse(JOBS.read_bytes())['jobs']
    for case, (row, kernel) in roster.items():
        arms = prices[case]['arms']
        base = arms['1']['cycles']['F2']
        occupancy = kernel['recipe']['size']['CUOccupancy']
        name, launches, pairs = decode(jobs[case]['command'])
        require(name == case and not pairs and len(launches) == len(PARTS), 'wrong launch frame')
        costs = {}
        for parts, (_, _, packets, mask) in zip(PARTS, launches.values(), strict=True):
            arm = arms[str(parts)]
            main, = packets
            _, _, post, symbol, packet, groups, width = main.split()
            require(post == '0' and packet == arm['packet'] and symbol == row['symbol'] and mask == 3
                    and int(width) == kernel['threads'], 'not the registered main')
            term = frontier.price(arm['cycles']['F2'], row['tiles'], occupancy, int(groups), parts, refill)
            costs[parts] = dict(extra=term['extra'], cycles=term['total'], delta_pct=100 * (term['total'] / base - 1))
        require(costs[1]['delta_pct'] == 0, 'changed unsplit endpoint')
        yield dict(case=case, body=row['body'], uid=row['uid'], natural=row['natural'], arms=costs)


def contrast(first, replicas, prices, predicted, parts):
    primary = {case: item['pairs'][parts] for case, item in first.items()}
    repeat = {case: item['pairs'][parts] for case, item in replicas.items()}
    drift = attribution.drifts(primary, repeat)
    results = {}
    for label, add in (('all', None), ('natural_one', True), ('natural_split', False)):
        pairs = []
        for item in predicted:
            if add is not None and (item['natural'] == 1) != add:
                continue
            case = item['case']
            price = item['arms'][int(parts)]
            baseline = prices[case]['arms'][parts]['delta_pct']
            pair = primary[case]
            pairs.append(dict(predicted={**baseline, NAME: price['delta_pct']}, changed=price['extra'] > 0,
                              observed=pair['observed'], drift=drift[case],
                              resolved=resolve(pair, repeat.get(case), drift[case])))
        results[label] = dict(bodies=len(pairs), changed=sum(item['changed'] for item in pairs),
                              median_pct=median(item['observed'] for item in pairs), enable=False,
                              resolved=sum(item['resolved'] for item in pairs),
                              methods={name: attribution.calls(pairs, name) for name in (*METHODS, NAME)})
    return results


def replay(write):
    refill = frontier.profile(False)
    first, replicas, prices, _ = attribution.paired()
    predicted = list(predict(frontier.inputs(), prices, refill['refill_us']))
    raw = b''.join(map(compact, predicted))
    measured = {parts: contrast(first, replicas, prices, predicted, parts) for parts in ('2', '4', '8')}
    record = dict(schema='ga3-10/frontier/1', status='calibration diagnostic, not prospective; no enablement',
                  regime='P20 common support: 528 real GA3 bodies; g/1 strict, not necessarily from natural',
                  nodes=['GlobalSplitU', 'GlobalAccumulation', 'GRID_FILL', 'TIME'],
                  edges=['perf:SummationSplit->GRID_FILL', 'perf:GRID_FILL->TIME'], structural_changes=[],
                  ops=[OP], path=PATH, profile=refill,
                  predicted_delta='graph/ga3-10/frontier.jsonl:arms[g].delta_pct vs 1; positive slower',
                  measured_delta=measured, evidence=dict(decision='bc029cffa86', forecast=sha(raw),
                  exposed=sha(PRICES.read_bytes()), profile=sha(frontier.PROFILE.read_bytes()),
                  observations='graph/ga3-10/stages.jsonl:pairs', attribution=sha(attribution.RECORD.read_bytes())))
    publish(PRICED, raw, write)
    publish(RECORD, encode(record), write)
    return measured


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    for count, cells in replay(parser.parse_args().write).items():
        for cell, result in cells.items():
            print(count, cell, result['changed'], *(round(values['median_abs_log'], 5)
                                                   for values in result['methods'].values()))
