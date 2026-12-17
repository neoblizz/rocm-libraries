#!/usr/bin/env python3
"""Usage: python3 -B tools/review9_service.py [service.jsonl [precision_commit]] (offline GA2 audit)."""

from collections import Counter, defaultdict
import json
from math import comb, isclose
from pathlib import Path
from statistics import mean, median
import sys

from review9_dp import DATA, blob, blocks_from, check_case, load, packets, require, sha


def panel(freeze='ecb7af962e1'):
    path = 'graph/busyrate9/service.json'
    manifest = blob(freeze, path)
    pin = json.loads(blob(freeze, 'orchestration/ledger/frozen.json'))['polymorphic-tensile/' + path]
    require(sha(manifest) == pin['sha256'], 'registry')
    plan = json.loads(manifest)
    design = plan['design']
    for name, digest in plan['staged'].items():
        require(sha(blob(freeze, name)) == digest, name)
    frame, prices, work = load('ca39d019f5b')
    prior = {row['id']: row for row in frame['rows'] if row['ga'] == 2}
    stage = packets(DATA / 'packed.tsv', prices, work)
    for key in ('native', 'constants_sha256', 'packets_sha256', 'graph_sha256'):
        require(design[key] == prices[key], key)
    cold = json.loads(blob('c278defccdd', 'graph/perfwave9/c-plan.json'))['rows']
    for key in ('id', 'uid', 'body', 'symbol'):
        require({row[key] for row in cold}.isdisjoint(row[key] for row in prior.values()), key)
    profile = blob('7b0205ff430', 'graph/busyrate9/stream.json')
    require(sha(profile) == design['profile_sha256'], 'probe')
    levels = json.loads(profile)['stream_us']

    def interpolate(size, lane):
        lo = max((row for row in levels if row['bytes'] <= size), key=lambda row: row['bytes'])
        hi = min((row for row in levels if row['bytes'] >= size), key=lambda row: row['bytes'])
        slope = (hi[lane]['median'] - lo[lane]['median']) / max(1, hi['bytes'] - lo['bytes'])
        return lo[lane]['median'] + slope * (size - lo['bytes'])

    require(design['rows'].keys() == prior.keys() and len(prior) == 151, 'frame')
    remaining = set(prior)
    for gpu, batches in plan['shards'].items():
        for batch in batches:
            for command in batch['commands']:
                key = command.split()[0]
                remaining.remove(key)
                require(batch['release'] == prior[key]['release'] and design['rows'][key]['gpu'] == gpu, key)
    require(not remaining, 'omission')
    counts = Counter()
    for key, item in design['rows'].items():
        row = prior[key]
        require(all(item[field] == row[field] for field in ('uid', 'body', 'parts', 'natural', 'out')), key)
        counts[work['jobs'][key]['tranche'], row['natural'] == 1] += 1
        for arm in 'AGST':
            term = item['cycles'][arm]
            total = prices['rows'][key]['cycles'][arm][1]
            split = row['natural' if arm in 'AS' else 'parts']
            require(term['ext'] == total and isclose(total, term['main'] + term['post'])
                    and (term['post'] > 0) == (split > 1), key)
            images = [sha(stage[key, arm, post][6]) for post in range(1 + (split > 1))]
            require(images == term['packets'], (key, arm))
        for pair, delta in item['delta_pct'].items():
            base, change = [item['cycles'][arm]['ext'] for arm in pair]
            require(isclose(delta, 100 * (change / base - 1), abs_tol=1e-10), key)
        count = row['cell']['M'] * row['cell']['N']
        size = 4 * count * max(row['natural'], row['parts'])
        output = count * (4 if row['out'] == 'f32' else 2)
        proxy = (size + output) * .8
        expected = dict(partial_bytes=size, output_bytes=output, hot_reduce_us=interpolate(proxy, 'reduce'),
                        incremental_us=interpolate(proxy, 'consecutive') - interpolate(proxy, 'write'),
                        write_us=max(0, interpolate(size, 'write') - interpolate(size, 'control')))
        require(all(isclose(item['proxy'][field], value) for field, value in expected.items()), key)
    print(sha(manifest), pin['time'], counts)
    return plan, prior, stage


def estimate(slots):
    require(len(slots) in (16, 32, 48, 96), 'mirrored slots')
    blocks = sorted(map(mean, zip(slots[::2], slots[1::2])))
    mid = median(blocks)
    count = len(blocks)
    trim = max(index for index in range(count // 2) if
               40 * sum(comb(count, term) for term in range(index+1)) <= 2 ** count)
    return mid, max(mid - blocks[trim], blocks[-1-trim] - mid) <= 5


def components(lines, pair, key, original, job, pooled):
    require(next(lines) == 'ATTR ' + key + ' ' + pair, 'pair identity')
    slots = defaultdict(list)
    for line in original:
        if line.startswith('PAIR '):
            selected = line.split()[1] == pair
        if line.startswith('SLOT ') and selected:
            fields = line.split()
            slots[pair[int(fields[3])], 'full'].append(float(fields[-2]))
    for position in range(64):
        tag, block, slot, arm, hot, count, helpers, *values = next(lines).split()
        index, offset = divmod(position, 4)
        side = (offset in (1, 2)) != bool(index % 2)
        require(tag == 'COMP' and (int(block), int(slot), arm, hot) == (index, offset, pair[side], '48'), key)
        split = job['cycles'][arm]['post'] > 0
        expected = 841 + 52 * (1 + len(slots[arm, 'main']))
        require(int(count) == expected and int(helpers) == expected * split, arm)
        for label, number in zip(('whole', 'main', 'post', 'direct_main', 'direct_post'), values, strict=True):
            require(float(number) > 0 if split or 'post' not in label else float(number) == 0, label)
            slots[arm, label].append(float(number))
    for label, samples in slots.items():
        pooled[key, pair][label].extend(samples)
    return budget(pair, job, slots)


def budget(pair, job, slots):
    unsplit, split = sorted(pair, key=lambda arm: job['cycles'][arm]['post'])
    values = {name: estimate(samples) for name, samples in slots.items()}
    factor = values[unsplit, 'full'][0] / job['cycles'][unsplit]['ext']
    terms = job['cycles'][split]
    full, main, post = [values[split, label][0] for label in ('full', 'main', 'post')]
    result = dict(gap=full - factor * terms['ext'], main=main - factor * terms['main'],
                  post=post - factor * terms['post'], other=full-main-post,
                  beyond_write=main - factor * terms['main'] > job['proxy']['write_us'],
                  proxy_error=abs(job['proxy']['incremental_us'] - post),
                  helper_error=abs(post - factor * terms['post']))
    for label in ('full', 'main', 'post', 'whole', 'direct_main', 'direct_post'):
        result[label + '_pass'] = all(values[arm, label][1] for arm in pair)
    result['joint'] = all(result[label + '_pass'] for label in ('full', 'main', 'post'))
    require(isclose(result['gap'], result['main'] + result['post'] + result['other'], abs_tol=1e-10), pair)
    return result


def replay(path, repeat=None):
    plan, prior, stage = panel()
    raw = Path(path).read_bytes()
    require(raw == blob('4a6ebf42254', 'orchestration/ledger/busyrate9-service.jsonl'), 'ledger drift')
    pooled = defaultdict(lambda: defaultdict(list))
    results = capture(raw, plan, prior, stage, pooled, 'ecb7af962e1')
    check_results(results, prior, '3c46caebc38', 'attribution')
    selected = {key for group in results.values() for key, item in group.items() if not item['joint']}
    lock = 'c7f2eebceed'
    frozen = blob(lock, 'graph/busyrate9/precision.json')
    retry = json.loads(frozen)
    require(len(selected) == 110 and retry['files'] == plan['files'] and retry['design']['rows'] ==
            {key: plan['design']['rows'][key] for key in selected}, 'selection')
    for gpu, jobs in plan['shards'].items():
        commands = [line for job in jobs for line in job['commands'] if line.split()[0] in selected]
        for run in range(2):
            require(commands == [line for job in retry['shards'][gpu] if job['id'].startswith(str(run) + '-')
                                 for line in job['commands']], gpu)
    print('precision follow-up', len(selected), sha(frozen))
    if not repeat:
        return
    raw = blob(repeat, 'orchestration/ledger/busyrate9-precision.jsonl')
    repeats = capture(raw, retry, prior, stage, pooled, lock)
    merged = defaultdict(dict)
    for pair, group in results.items():
        drift = []
        for key, item in group.items():
            merged[pair][key] = budget(pair, plan['design']['rows'][key], pooled[key, pair])
            if key in selected:
                points = [item['gap']] + [repeats[pair][index, key]['gap'] for index in ('0', '1')]
                drift.append(max(points) - min(points))
        print(pair, 'gap range median, over 5', median(drift), sum(value > 5 for value in drift))
    check_results(merged, prior, repeat, 'repeat')


def capture(raw, plan, prior, stage, pooled, pin):
    logs = list(map(json.loads, raw.splitlines()))
    print('ledger', sha(raw), 'start', logs[0]['started'])
    require(logs[0]['commit'].startswith(pin) and logs[-1]['codes'] == [0] * 8, 'run')
    batches = {(gpu, batch['id']): batch['commands'] for gpu, jobs in plan['shards'].items() for batch in jobs}
    results, stats = defaultdict(dict), Counter()
    for item in logs:
        if item['kind'] in ('timed-start', 'busyrate9-shard'):
            meta = item.get('meta', item.get('after_meta'))
            require(meta['power_cap_w'] == [750] * 8 and meta['skus'] == [meta['sku']] * 8 and meta['clocks'], 'SKU')
        if 'stdout' not in item:
            continue
        commands = batches.pop((item['gpu'], item['id']))
        require(item['rc'] == 0 and item['stderr_sha256'] == sha(b'') and all(
            sha(('\n'.join(lines) + '\n').encode()) == item[field + '_sha256'] for field, lines in
            [('stdout', item['stdout']), ('stdin', commands)]), item['id'])
        lines = iter(item['stdout'])
        require(next(lines).startswith('DEVICE gfx942 304 '), 'device')
        for command in commands:
            key = command.split()[0]
            require(next(lines) == 'CASE ' + key, key)
            original = list(iter(lambda: next(lines), 'END ' + key))
            pairs = blocks_from(original)
            require(set(pairs) == {'AG', 'ST'} and list(pairs) == command.split()[-2:], key)
            evidence = {(arm, post): packet for (case, arm, post), packet in stage.items()
                        if case == key and arm in 'AGST'}
            stats.update(check_case(prior[key], original, evidence, pairs))
            for pair in pairs:
                identity = (item['id'][0], key) if plan['mode'] == 'precision' else key
                require(identity not in results[pair], identity)
                results[pair][identity] = components(lines, pair, key, original, plan['design']['rows'][key], pooled)
            require(next(lines) == 'FINAL ' + key, key)
        require(next(lines, None) is None, 'extra rows')
    require(not batches, 'missing transcript')
    print(stats)
    return results


def check_results(results, prior, commit, filename):
    unseen = {(pair, key) for pair, group in results.items() for key in group}
    for line in blob(commit, f'graph/busyrate9/{filename}.jsonl').splitlines():
        row = json.loads(line)
        pair, key = row['pair'], row['case']
        unseen.remove((pair, key))
        stats_row = results[pair][key]
        require(row['body'] == prior[key]['body'] and all(isclose(row['budget_us'][label], stats_row[field],
                abs_tol=1e-9) for label, field in [('gap', 'gap'), ('main', 'main'), ('post', 'post'),
                ('unassigned', 'other')]), key)
        require(row['precise']['joint'] == stats_row['joint'] and all(row['precise'][label] ==
                stats_row[label + '_pass'] for label in ('full', 'main', 'post')), key)
    require(not unseen, 'missing attribution')
    for pair, group in results.items():
        require(group.keys() == prior.keys(), pair)
        print(pair, {label: (sum if isinstance(value, bool) else median)(row[label] for row in group.values())
                     for label, value in next(iter(group.values())).items()})
    return results


if __name__ == '__main__':
    replay(*sys.argv[1:]) if len(sys.argv) > 1 else panel()
