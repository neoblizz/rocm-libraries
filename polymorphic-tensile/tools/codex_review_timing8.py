#!/usr/bin/env python3
"""Usage: tools/codex_review_timing8.py [--raw | --score SHA]. Verify D10, replay D12 and compare the score."""

import argparse
from collections import Counter, defaultdict
from datetime import datetime
from itertools import combinations
from math import isfinite, sqrt
import re
from statistics import NormalDist, median, stdev
from struct import unpack_from

import numpy as np

from codex_review_detaxis8 import BASE, HOST
from codex_review_gates8 import (COLUMN, FOLDER, IDENTITY, PANEL_GRANTS, TARGET, blob, captures, commit_time,
                                 encode, git, parse, pin, require, sha)


GATE_RAW = '6eb689764c55be90078dc32c0c59aad556ee264c'
GATE_SCORE = '286ee3b35831520f8c53a3eb02405086af209a63'
FREEZE = 'e0185f5936cde3a022deb5325022e218e4f48326'
REQUEST = 'd0792b6b29d788eb2021e102ae31a662185b14c4'
STEERING = 'aabf60fd0e1eda6386acd646adfde0a9bb72dbf4'
TIMES = 'f9cf8b7b1040f79c00b8be427c480e14f305b310'
PRE = 'graph/edits/codex-detaxis-forecast.json'
GRANTS = dict(panel=PANEL_GRANTS['column'], freeze='2026-12-17T15:10:10Z', acquisition='2026-12-17T15:10:10Z')
ARMS = ('off', 'uso1', 'e1')
PAIRS = ('e1/off', 'e1/uso1', 'uso1/off')
METHODS = ('ext', 'stock', 'zero')
SEED, DRAWS = 94206, 20000


def verify_price(case, forecast, prior):
    identity, results, _, receipt = prior
    outputs = {arm: {key: dict(differences=count, nonzero=nonzero, digest=digest)
                     for key, (count, nonzero, digest) in tests.items()} for arm, tests in results.items()}
    validation = dict(version=['70226015', '70226015', '2100000'], identity=identity, outputs=outputs, slots=[])
    require(forecast['key'] == {key: case[key] for key in IDENTITY} and case['release'] == 'GridBased'
            and case['layout'] in ('TT', 'NT') and case['cell']['dtype'] == 'f16'
            and forecast['calls'] == case['launch'][10] and forecast['identity'] == identity
            and forecast['gate_sha256'] == receipt and forecast['validation_sha256'] == sha(encode(validation))
            and forecast['refusal'] is None and forecast['endpoints'].keys() == set(ARMS)
            and all(forecast[key] == case[key] for key in ('layout', 'stratum')), 'different gate support')
    for name, packet in zip(ARMS, case['launch'][12:], strict=True):
        item, prediction = forecast['endpoints'][name], case['predictions'][name]
        word, traverse, grid = unpack_from('<III', bytes.fromhex(packet), 4)
        group, domains = traverse >> 22, (traverse >> 16) & 63
        wgm = dict(wgm=traverse & 65535, wgmxcc=domains, wgmxccchunk=group // domains if domains > 1 else 0,
                   wgmxccsplitk=0)
        stagger = dict(staggerU=prediction['effective'], staggerUMapping=word >> 29, staggerUStrideShift=(word >> 24) & 31)
        launch, context = item['launch'], item['stock_context']
        require(word == item['word'] == prediction['word'] and launch['stagger'] == stagger and launch['mapping'] == wgm
                and launch['grid'] == grid == case['grid'] == context['grid'] == item['trace']['grid']
                and launch['parts'] == context['split'] == 1 and not any(launch[key] for key in
                ('dynamic', 'work_stealing', 'warm', 'mall_phase_excess', 'dram_phase_excess', 'reduction'))
                and context['flags'] == (['wgm_differs'] if context['wgm'] != wgm['wgm'] else []), 'launch drift')
        cost = item['cycles']
        require(item['refusal'] is None and cost.keys() == {'stock', 'ext'} and item['scale'] == 1
                and isfinite(cost['stock']) and cost['stock'] == cost['ext'] > 0, 'non-neutral or invalid price')
    expected = {}
    for pair in PAIRS:
        after, before = (forecast['endpoints'][key]['cycles'] for key in pair.split('/'))
        require(after == before, 'not a flat forecast')
        expected[pair] = dict(delta_cycles=dict(stock=0., ext=0.), delta_pct=dict(stock=0., ext=0., zero=0.))
    require(encode(expected) == encode(forecast['contrasts']), 'incorrect delta')


def registration():
    for first, last in zip((COLUMN, GATE_RAW, GATE_SCORE, FREEZE), (GATE_RAW, GATE_SCORE, FREEZE, REQUEST), strict=True):
        git('merge-base', '--is-ancestor', pin(first, TARGET), pin(last, TARGET))
        require(commit_time(first) < commit_time(last), 'publication order')
    grant = blob(pin(STEERING, 'graph-steer-7'), 'notes/claude-steer-7.md').decode().split(' - T8:')[-1]
    require(f'`APPROVED freeze` and `APPROVED acquisition` on `{FREEZE}`, issued\n  {GRANTS["freeze"]}.' in grant
            and commit_time(REQUEST) < datetime.fromisoformat(GRANTS['freeze'].replace('Z', '+00:00')).timestamp()
            <= commit_time(STEERING), 'grant provenance')
    permits = parse(blob(REQUEST, FOLDER + 'control-time.json'))
    require(permits == dict(panel=COLUMN, freeze=FREEZE, acquisition=FREEZE), 'request drift')
    plan, prior, _ = captures('column', GATE_RAW, {'panel': GRANTS['panel']})
    raw = blob(FREEZE, FOLDER + 'freeze.json')
    frozen, edit = parse(raw), parse(blob(FREEZE, PRE))
    require(sha(raw) == '31338cf2ed62da03e1178ae89a894cbce907e9805b32eab1e23f9ab528965606'
            and raw == blob(REQUEST, FOLDER + 'freeze.json') and frozen['plan_sha256'] == sha(encode(plan))
            and frozen['panel'] == COLUMN and frozen['gate_publication'] == GATE_RAW and frozen['gates'] == GATE_SCORE
            and frozen['gate_sha256'] == sha(blob(GATE_SCORE, 'graph/edits/codex-detaxis-column.json'))
            and frozen['native'] == BASE and frozen['pattern_sha256'] == sha(blob(GATE_SCORE, frozen['pattern']))
            and frozen['graph_sha256'] == sha(blob(BASE, 'graph/graph-v2.json'))
            and frozen['implementation_sha256'] == sha(blob(FREEZE, 'tools/detaxis/forecast.py'))
            and all(sha(blob(BASE, path)) == digest for path, digest in frozen['sources'].items())
            and all(git('rev-parse', BASE + ':' + path) == digest for path, digest in frozen['trees'].items()),
            'forecast provenance')
    changes = {pair: Counter() for pair in PAIRS}
    flags = Counter()
    for case, row in zip(plan['rows'], frozen['rows'], strict=True):
        verify_price(case, row, prior[case['id']])
        for arm in row['endpoints'].values():
            flags.update(arm['stock_context']['flags'])
        for pair in PAIRS:
            after, before = (row['endpoints'][name]['trace'] for name in pair.split('/'))
            for field in ('l2_miss_bytes', 'concentration', 'dram_read_bytes'):
                changes[pair][field] += int(after[field] != before[field])
    projection = {row['key']['id']: row['contrasts'] for row in frozen['rows']}
    require(edit['measured_delta'] is None and edit['evidence']['sha256'] == sha(raw) and len(projection) == 16
            and encode(edit['predicted_delta']['comparisons']) == encode(projection), 'projection drift')
    summary = dict(cases=len(projection), changes=changes, flags=flags, prices_sha256=sha(raw),
                   calls_per_slot_sum=sum(row['calls'] for row in frozen['rows']))
    return frozen, prior, summary


def decode(lines, calls):
    require(len(lines) == 73 and lines[-1] == 'END', 'short or extra recording')
    samples = {arm: [[] for _ in range(12)] for arm in ARMS}
    load = []
    for number, line in enumerate(lines[:-1]):
        block, position = divmod(number, 6)
        index = (block % 3 + min(position, 5 - position)) % 3
        if block % 6 >= 3:
            index = (2 - min(position, 5 - position) + block % 3) % 3
        record = re.fullmatch(f'SLOT {block} {position} {index} {calls}' + r' ((?:0|[1-9]\d*)\.\d{9})' * 2,
                              line, re.ASCII)
        require(record, 'slot order, call count or format')
        event, host = map(float, record.groups())
        require(0 < event < 1e6 and 0 < host < 1e6, 'invalid duration')
        samples[ARMS[index]][block].append((event, host))
        load.append(host / event)
    arms, elapsed = {}, {}
    for name, pairs in samples.items():
        times = [(left[0] + right[0]) / 2 for left, right in pairs]
        mirrors = [100 * abs(left[0] - right[0]) / avg for (left, right), avg in zip(pairs, times, strict=True)]
        elapsed[name] = times
        arms[name] = dict(event_us=median(times), sd_us=stdev(times), mirror_pct=median(mirrors),
                          enqueue_us=median((left[1] + right[1]) / 2 for left, right in pairs))
    results = {}
    for pair in PAIRS:
        after, before = pair.split('/')
        ratios = [post / pre for post, pre in zip(elapsed[after], elapsed[before], strict=True)]
        delta = 100 * (median(ratios) - 1)
        floor = max(arms[after]['mirror_pct'], arms[before]['mirror_pct'])
        spread = 100 * stdev(ratios)
        direction = 'slower' if delta > floor else 'faster' if delta < -floor else 'unresolved'
        results[pair] = dict(observed=delta, sd_pct=spread, floor=floor, ratios=ratios, direction=direction,
                             prices=dict.fromkeys(METHODS, 0.), review=abs(delta) >= spread and delta != 0,
                             magnitude_resolved=abs(delta) > 2 * floor)
    return dict(arms=arms, contrasts=results, host_at_least_event=sum(value >= 1 for value in load),
                host_over_event_median=median(load), host_over_event_max=max(load))


def fraction(hits, total):
    if not total:
        return dict(hits=0, total=0, fraction=None, ci=None)
    critical = NormalDist().inv_cdf(.975)
    middle = hits + critical**2 / 2
    radius = critical * sqrt(hits * (1 - hits / total) + critical**2 / 4)
    denominator = total + critical**2
    return dict(hits=hits, total=total, fraction=hits / total, ci=[(middle - radius) / denominator if hits else 0.,
                (middle + radius) / denominator if hits < total else 1.])


def metrics(rows, pair):
    count = len(rows)
    require(count == 16 and all(len({row['key'][field] for row in rows}) == count
                                for field in ('problem', 'body', 'uid')), 'expected distinct D5 bodies')
    groups = defaultdict(list)
    for row in rows:
        groups[row['layout'] + '/' + row['stratum']].append(row['contrasts'][pair]['observed'])
    items = [row['contrasts'][pair] for row in rows]
    values, floors = (np.array([item[name] for item in items]) for name in ('observed', 'floor'))
    require(np.isfinite(values).all() and min(values) > -100 and min(floors) >= 0, 'invalid ratio')
    signs, sizes = (int(np.count_nonzero(abs(values) > width * floors)) for width in (1, 2))
    draws = np.random.default_rng(SEED).integers(count, size=(DRAWS, count))
    tied = dict(rank=dict(spearman=None, ci=None, nonconstant_draws=0), zeros=count,
                correct_sign=fraction(0, signs), within_floor=fraction(0, sizes))
    errors = -np.log1p(values / 100)
    for name, series in [('signed', errors), ('absolute', abs(errors))]:
        tied['median_' + name] = float(np.median(series))
        estimates = np.median(series[draws], axis=1)
        tied[name + '_ci'] = np.percentile(estimates, [2.5, 97.5]).tolist()
    gaps = {first + '-' + second: dict(estimate=0., ci=[0., 0.]) for first, second in combinations(METHODS, 2)}
    return dict(planned=count, complete=count, paired_rows=count, unit='uid', models=dict.fromkeys(METHODS, tied),
                gaps=gaps, median_pct=float(np.median(values)), median_floor=float(np.median(floors)),
                sign_resolved=fraction(signs, count), magnitude_resolved=fraction(sizes, count),
                review=sum(item['review'] for item in items), direction=Counter(item['direction'] for item in items),
                strata={key: dict(count=len(group), median_pct=median(group)) for key, group in groups.items()})


def replay(score):
    frozen, prior, registration_info = registration()
    git('merge-base', '--is-ancestor', REQUEST, pin(TIMES, TARGET))
    plan, timed, evidence = captures('time', TIMES, GRANTS, prior)
    raw = blob(TIMES, FOLDER + 'time-raw.json')
    require(evidence['driver'] == REQUEST and evidence['raw_sha256'] == sha(raw)
            and commit_time(TIMES) > commit_time(STEERING), 'wrong timing source')
    rows = []
    for case, price, item in zip(plan['rows'], frozen['rows'], parse(raw)['attempts'], strict=True):
        identity, _, lines, digest = timed[case['id']]
        rows.append(dict(key=price['key'], receipt_sha256=digest, gate_sha256=price['gate_sha256'],
                         identity=identity, layout=case['layout'], calls=price['calls'], stratum=case['stratum'],
                         refusal=None, idle_clocks=[item['end'][side] for side in ('before', 'after')],
                         version=['70226015', '70226015', '2100000'], **decode(lines, price['calls'])))
    summary = {pair: metrics(rows, pair) for pair in PAIRS}
    output = dict(raw_sha256=sha(raw), host_at_least_event=sum(row['host_at_least_event'] for row in rows),
                  host_over_event_max=max(row['host_over_event_max'] for row in rows),
                  rows_sha256=sha(encode(rows)), summary_sha256=sha(encode(summary)))
    if score:
        revision = pin(score, TARGET)
        git('merge-base', '--is-ancestor', TIMES, revision)
        report = parse(blob(revision, FOLDER + 'score.json'))
        checks = dict(rows=rows, summary=summary, seed=SEED, draws=DRAWS, repeat_count=12, descriptive_only=True,
                      approvals=dict(panel=COLUMN, freeze=FREEZE, acquisition=FREEZE), baseline_commit=HOST,
                      candidate_commit=HOST, driver=REQUEST, publication=TIMES, raw_sha256=sha(raw),
                      forecast_sha256=registration_info['prices_sha256'])
        for key, value in checks.items():
            require(encode(report[key]) == encode(value), 'different score: ' + key)
        edit = parse(blob(revision, 'graph/edits/codex-detaxis-timing.json'))
        forecast = parse(blob(FREEZE, PRE))
        require(all(edit[key] == value for key, value in forecast.items() if key not in ('measured_delta', 'evidence'))
                and edit['evidence'] == dict(forecast['evidence'], forecast=FREEZE, score=FOLDER + 'score.json',
                score_sha256=sha(encode(report)), publication=TIMES, raw_sha256=sha(raw))
                and encode(edit['measured_delta']) == encode(summary), 'different timing projection')
        output.update(score_sha256=sha(encode(report)), edit_sha256=sha(encode(edit)))
    for pair, results in summary.items():
        tied = results['models']['zero']
        output[pair] = dict(median_pct=results['median_pct'], median_floor=results['median_floor'],
                            directions=results['direction'], sizes=results['magnitude_resolved']['hits'],
                            review=results['review'], absolute=tied['median_absolute'], ci=tied['absolute_ci'])
    return output


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--raw', action='store_true')
    group.add_argument('--score')
    args = parser.parse_args()
    print(encode(replay(args.score) if args.raw or args.score else registration()[2]).decode(), end='')
