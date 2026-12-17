#!/usr/bin/env python3
"""Usage: PYTHONPATH=PEER_TOOLS:tools python3 -B -m busyrate9.attribution [--write]. CPU-only receipt replay."""

import argparse
from collections import Counter, defaultdict
import math
from pathlib import Path
from statistics import mean, median

from busyrate9 import evaluate, meter, post
from busyrate9.predict import compact
from busyrate9.score import EDITS
from graph_origami.evidence import encode, parse, publish, require, sha, unique
from perfwave9 import trace


PIN = 'ecb7af962e1943b4507541681133deca1f9659a2'
SLOTS = ('instrumented', 'main', 'post', 'isolated_main', 'isolated_post')
COMPONENTS = meter.OUT / 'attribution.jsonl'
OUTCOME = EDITS / 'codex-busyrate9-service.json'


def interval(values):
    size = len(values)
    require(size >= 8 and all(math.isfinite(value) for value in values), 'invalid block sample')
    ordered = sorted(values)
    index = 0
    cumulative = 1
    while 2 * (cumulative + math.comb(size, index + 1)) <= .05 * 2 ** size:
        index += 1
        cumulative += math.comb(size, index)
    point = median(ordered)
    low, high = ordered[index], ordered[-1 - index]
    return dict(us=point, ci=[low, high], radius=max(point - low, high - point))


def blocks(slots, index):
    require(len(slots) % 4 == 0 and index in (0, 1), 'bad mirror')
    return [mean(value for slot, value in enumerate(slots[4 * block:4 * block + 4])
                 if ((slot in (1, 2)) != bool(block % 2)) == bool(index)) for block in range(len(slots) // 4)]


def components(lines, pair, arms, full, design):
    samples = {arm: defaultdict(list) for arm in pair}
    counts = Counter({arm: 9 + 2 * design['full_blocks'] * (design['warm'] + design['hot']) for arm in pair})
    for block in range(design['blocks']):
        mirrored = defaultdict(list)
        for slot in range(4):
            arm = pair[int((slot in (1, 2)) != bool(block % 2))]
            split = len(arms[arm][2]) == 2
            counts[arm] += design['warm'] + design['hot']
            expected = ['COMP', block, slot, arm, design['hot'], counts[arm], counts[arm] if split else 0]
            tokens = next(lines).split()
            require(tokens[:7] == list(map(str, expected)), 'component order, counts or helper')
            observations = dict(zip(SLOTS, map(float, tokens[7:]), strict=True))
            for key, value in observations.items():
                require(0. < value < 1.e6 if split or 'post' not in key else value == 0., 'component duration')
            mirrored[arm].append(observations)
        for arm in pair:
            for key in SLOTS:
                samples[arm][key].append(mean(item[key] for item in mirrored[arm]))
    for index, arm in enumerate(pair):
        samples[arm].update(full=blocks(full[0], index), host=blocks(full[1], index))
    return samples


def decompose(case, pair, row, timings, limit):
    plain, split = pair if row['natural'] == 1 else pair[::-1]
    cycles = row['cycles']
    require(cycles[plain]['post'] == 0 < cycles[split]['post'], 'reversed helper')
    unsplit, extra = ({key: interval['us'] for key, interval in timings[arm].items()} for arm in (plain, split))
    scale = unsplit['full'] / cycles[plain]['ext']
    estimate_main = scale * cycles[split]['main']
    estimate_post = scale * cycles[split]['post']
    gap = extra['full'] - scale * cycles[split]['ext']
    main = extra['main'] - estimate_main
    post = extra['post'] - estimate_post
    residual = extra['full'] - extra['main'] - extra['post']
    require(abs(main + post + residual - gap) < 1.e-7, 'unclosed budget')
    proxy = row['proxy']
    costs = dict(gap=gap, main=main, post=post, unassigned=residual, anchor_closure=unsplit['full'] - unsplit['main'],
                 scaled_post=estimate_post, scaled_main=estimate_main, measured_post=extra['post'],
                 isolated_post=extra['isolated_post'], measured_main=extra['main'], unsplit=unsplit['full'],
                 split=extra['full'], instrumented_gap=extra['instrumented'] - extra['full'],
                 main_vs_isolated=extra['main'] - extra['isolated_main'], write=proxy['write_us'],
                 incremental=proxy['incremental_us'], proxy_minus_post=proxy['incremental_us'] - extra['post'],
                 gap_after_post=gap - post, gap_after_post_and_all_write=gap - post - proxy['write_us'])
    flags = {key: max(timings[arm][key]['radius'] for arm in pair) <= limit for key in ('full', 'main', 'post')}
    flags['joint'] = all(flags.values())
    flags['closure'] = max(abs(residual), abs(costs['anchor_closure'])) <= limit
    return dict(case=case, pair=pair, body=row['body'], gpu=row['gpu'], split_arm=split, natural=row['natural'],
                parts=max(row['natural'], row['parts']), predicted_pct=row['delta_pct'][pair],
                measured_pct=100 * (timings[pair[1]]['full']['us'] / timings[pair[0]]['full']['us'] - 1),
                precise=flags, times=timings, budget_us=costs)


def analyze(frozen, runs, raw_blocks=None):
    require(Path(trace.__file__).read_bytes() == evaluate.blob(evaluate.RESULTS, 'tools/perfwave9/trace.py'),
            'wrong trace decoder')
    design = frozen['design']
    cases = design['rows']
    batches = unique(((gpu, batch['id']), batch) for gpu, shard in frozen['shards'].items() for batch in shard)
    rows = []
    tested = set()
    for capture in runs:
        gpu = capture['gpu']
        batch = batches.pop((gpu, capture['id']))
        commands = batch['commands']
        require(sha(('\n'.join(commands) + '\n').encode('ascii')) == capture['stdin_sha256'], 'wrong batch')
        lines = iter(capture['stdout'])
        trace.expect(lines, meter.DEVICE)
        for command in commands:
            case, arms, pairs = trace.decode(command)
            metadata = cases[case]
            require(metadata['gpu'] == gpu and case not in tested and set(pairs) == {'AG', 'ST'}, 'case identity')
            tested.add(case)
            evidence = trace.validate(lines, dict(command=command), True)
            require(not evidence['failed'], 'failed gate')
            for pair in pairs:
                trace.expect(lines, f'ATTR {case} {pair}')
                samples = components(lines, pair, arms, evidence['pairs'][pair], design)
                if raw_blocks is not None:
                    raw_blocks[case, pair] = samples
                timings = {arm: {key: interval(data) for key, data in values.items()} for arm, values in samples.items()}
                rows.append(decompose(case, pair, metadata, timings, design['resolution_us']))
            trace.expect(lines, 'FINAL ' + case)
        require(next(lines, None) is None, 'extra stdout')
    require(tested == set(cases) and not batches, 'missing measurements')
    return sorted(rows, key=lambda item: (item['pair'], item['case']))


def summarize(rows):
    absolute = lambda key: [abs(item['budget_us'][key]) for item in rows]
    flags = {flag: sum(item['precise'][flag] for item in rows) for flag in rows[0]['precise']}
    costs = {key: median(item['budget_us'][key] for item in rows) for key in rows[0]['budget_us']}
    return dict(count=len(rows), within_5us=flags, median_us=costs,
                abs_median_us={key: median(absolute(key)) for key in costs},
                positive={key: sum(item['budget_us'][key] > 0 for item in rows) for key in costs},
                exceeds_5us={key: sum(value > 5 for value in absolute(key)) for key in costs},
                post_within_5us=sum(abs(item['budget_us']['post']) <= 5 for item in rows),
                exceeds_write_and_post=sum(item['budget_us']['gap_after_post_and_all_write'] > 5 for item in rows))


def report(rows, receipt, design):
    stats = {}
    for pair in ('AG', 'ST'):
        population = [item for item in rows if item['pair'] == pair]
        stats[pair] = dict(all=summarize(population),
                           add=summarize([item for item in population if item['natural'] == 1]),
                           remove=summarize([item for item in population if item['natural'] != 1]),
                           precise=summarize([item for item in population if item['precise']['joint']]))
    return dict(schema='busyrate9/service-edit/1', regime='gfx942 MI300X 750W GA2 A+B exposed, AG and ST',
                ops=['incumbent GlobalSplitU switch; isolate main and parallel post, no structural change'],
                nodes=['GlobalSplitU', 'GlobalAccumulation', 'PARTIAL_BYTES', 'POSTGSU', 'TIME'],
                edges=['perf:GlobalSplitU->PARTIAL_BYTES', 'perf:PARTIAL_BYTES->TIME', 'perf:POSTGSU->TIME'],
                paths=design['path'], predicted_delta='service.json:design.rows[case].delta_pct[pair]',
                measured_delta='attribution.jsonl:measured_pct (natural to forced); budget_us is split cost',
                results=stats, evidence=dict(receipt=receipt, rows_sha256=sha(b''.join(map(compact, rows)))))


def transfer(frozen, rows):
    profile = parse(post.PROFILE.read_bytes())
    require(sha(post.PROFILE.read_bytes()) == '16aa5657d418b54a0e336bd13363e6ad5678142e5b00aa2e4a8501e578bd610d',
            'different helper profile')
    arms = unique((case, launch) for shard in frozen['shards'].values() for batch in shard
                  for case, launch, _ in map(trace.decode, batch['commands']))
    comparisons = defaultdict(list)
    for row in rows:
        case = row['case']
        entry = frozen['design']['rows'][case]
        parts = row['parts']
        helper = arms[case][row['split_arm']][2][1].split()
        elements = entry['proxy']['partial_bytes'] // (4 * parts)
        price = post.estimate(profile['slots'], entry['out'], parts, elements, helper[3])
        observed = row['budget_us']['measured_post']
        comparisons[row['pair']].append(price - observed)
    return dict(profile_sha256=sha(post.PROFILE.read_bytes()), calibration_sha256=sha(b''.join(map(compact, rows))),
                exposed=True, units='predicted minus event helper microseconds',
                metrics={key: dict(n=len(values), med=median(values), abs_med=median(map(abs, values)),
                                   within_5us=sum(abs(value) <= 5 for value in values))
                         for key, values in comparisons.items()})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--transfer', action='store_true')
    args = parser.parse_args()
    frozen, runs, receipt = meter.archive('service', PIN)
    rows = analyze(frozen, runs)
    if args.transfer:
        evaluation = transfer(frozen, rows)
        publish(meter.OUT / 'transfer.json', encode(evaluation), args.write)
        print(evaluation['metrics'])
        raise SystemExit
    result = report(rows, receipt, frozen['design'])
    publish(COMPONENTS, b''.join(map(compact, rows)), args.write)
    publish(OUTCOME, encode(result), args.write)
    for pair, groups in result['results'].items():
        for name, group in groups.items():
            print(pair, name, group['count'], group['within_5us'], *(round(group['median_us'][key], 3)
                  for key in ('gap', 'main', 'post', 'unassigned', 'scaled_post', 'measured_post', 'write',
                              'incremental', 'gap_after_post_and_all_write')), group['exceeds_write_and_post'])
