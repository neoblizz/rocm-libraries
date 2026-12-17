#!/usr/bin/env python3
"""Usage: python3 -B tools/review9_repeat.py 70c4d42df2e [7b8b581f33d] (local raw copies)."""

from collections import Counter, defaultdict
import json
from math import isclose
from statistics import median, quantiles
import sys

from review9_dp import DATA, FREEZE, blob, load, packets, require, seal, sha, transcript


def compare(name, first, second, sample):
    gaps, counts = [], Counter()
    for key, pair in sample:
        before, left, _ = first[key][pair]
        after, right, _ = second[key][pair]
        gap = abs(before - after)
        gaps.append(gap)
        both = abs(before) > left and abs(after) > right
        counts.update(outside_max=gap > max(left, right), outside_sum=gap > left + right,
                      resolved=abs(before) > left, kept=abs(before) > left and before * after > 0,
                      jointly_resolved=both, flips=both and before * after < 0)
    print(name, len(gaps), median(gaps), quantiles(gaps, n=10, method='inclusive')[8], counts)


def main(result, same=None):
    lock = '39a5f0cd534'
    manifest = seal(lock, 'repeat-')
    plan, prices, work = load(FREEZE)
    rows = {row['id']: row for row in plan['rows']}
    evidence = defaultdict(dict)
    for (key, arm, post), packet in packets(DATA / 'packed.tsv', prices, work).items():
        evidence[key][arm, post] = packet
    initial = transcript(DATA / 'A1', seal(FREEZE), rows, work['jobs'], evidence)
    raw = blob('00776d4e9d5', 'graph/perfwave9/dp-A.json')
    require(sha(raw) == manifest['source_sha256'] and manifest['rule_commit'] == '0169a6b6bc8', 'source')
    devices = {key: row['gpu'] for key, row in json.loads(raw)['rows'].items()}
    ranked = {sha(f"pw9-replicate:{rows[key]['uid']}:{pair}".encode('ascii')): (key, pair)
              for key, pairs in initial.items() for pair in pairs}
    require(len(ranked) == 3777, 'population')
    sample = {ranked[digest] for digest in sorted(ranked)[:378]}
    jobs = json.loads(blob(lock, 'graph/perfwave9/repeat-jobs.json'))['jobs']
    for key, job in jobs.items():
        original = work['jobs'][key]
        words = original['command'].split()
        prefix = words[:-len(initial[key])]
        retained = [pair for pair in initial[key] if (key, pair) in sample]
        require(retained and job['command'].split() == prefix + retained and job['release'] == original['release']
                and job['forced_gpu'] == (devices[key] + 1) % 7, key)
    replay = transcript(DATA / 'repeat', manifest, rows, jobs, evidence, result)
    require(sample == {(key, pair) for key, pairs in replay.items() for pair in pairs}, 'coverage')
    report = json.loads(blob(result, 'graph/perfwave9/repeat-score.json'))
    published = {(row['case'], row['pair']): row for row in report['rows']}
    require(len(report['rows']) == len(sample) and published.keys() == sample, 'published population')
    gaps, floors, counts = defaultdict(list), defaultdict(list), defaultdict(Counter)
    for key, pair in sorted(sample):
        first, left, _ = initial[key][pair]
        second, right, _ = replay[key][pair]
        gap = abs(second - first)
        row = published[key, pair]
        require(all(isclose(row[field], value, abs_tol=1e-10) for field, value in zip(
            ('dp_pct', 'repeat_pct', 'dp_floor', 'repeat_floor', 'gap_pp'), (first, second, left, right, gap))), key)
        primary = any(roles['edit'] == pair for roles in work['jobs'][key]['pairs'].values())
        for group in ('all', ('gsu' if pair in ('AG', 'ST') else 'su_uso') if primary else 'wgm'):
            gaps[group].append(gap)
            floors[group].append(max(left, right))
            both = abs(first) > left and abs(second) > right
            counts[group].update(n=1, within_max=gap <= max(left, right), within_sum=gap <= left + right,
                                 dp_resolved=abs(first) > left, both_resolved=both,
                                 same_sign_both=both and first * second > 0)
    for group, values in gaps.items():
        stats = dict(counts[group], gap_pp=median(values), max_floor=median(floors[group]),
                     p90_gap_pp=quantiles(values, n=10, method='inclusive')[8])
        require(all(isclose(value, report['metrics'][group][field], abs_tol=1e-10)
                    for field, value in stats.items()), group)
        print(group, stats)
    if same:
        seal2 = seal('f13a1753f0a', 'repeat2-')
        require(seal2['price_sha256'] == manifest['price_sha256'], 'changed forecast')
        original_jobs = json.loads(blob('f13a1753f0a', 'graph/perfwave9/repeat2-jobs.json'))['jobs']
        require(original_jobs == {key: dict(job, forced_gpu=devices[key], tranche='R2') for key, job in jobs.items()},
                'not the same sample on original GPUs')
        second = transcript(DATA / 'repeat2', seal2, rows, original_jobs, evidence, same)
        require(sample == {(key, pair) for key, pairs in second.items() for pair in pairs}, 'R2 coverage')
        for label, left, right in [('A/R2', initial, second), ('A/R', initial, replay), ('R/R2', replay, second)]:
            compare(label, left, right, sample)
            compare(label + ' new', left, right, {(key, pair) for key, pair in sample if jobs[key]['novel_macro']})


if __name__ == '__main__':
    main(*sys.argv[1:])
