#!/usr/bin/env python3
"""Usage: python3 -B sensitivity.py. Post-hoc serial-dependence check; never changes the primary gate."""

from collections import defaultdict
import csv
from statistics import correlation, geometric_mean, median, stdev
import sys

from score import SUMMARY, interval, published, render, validate
from checks import ensure


def statistics(batches, numerator, denominator):
    locks = []
    for batch in batches:
        blocks = defaultdict(lambda: defaultdict(list))
        for block, _, arm, events in batch:
            blocks[block][arm].append(median(events))
        locks.append(geometric_mean(sum(pair[numerator]) / sum(pair[denominator]) for pair in blocks.values()))
    combined = [100 * (geometric_mean(locks[index:index+2]) - 1) for index in range(0, 32, 2)]
    changes = [100 * (value - 1) for value in locks]
    return ([median(changes), *interval(changes), stdev(changes)],
            [median(changes[:16]), median(changes[16:]), correlation(changes[:-1], changes[1:]),
             median(combined), *interval(combined)])


def sensitivity():
    panel = published()
    ensure(render(panel).encode() == SUMMARY.read_bytes(), 'summary drift')
    data = validate(panel)
    ensure(interval(range(1, 17)) == (4, 13), 'incorrect sensitivity ranks')
    with SUMMARY.open() as stream:
        for row in csv.DictReader(stream):
            pair = row['timed_pair']
            primary, extra = statistics(data[row['cell']][1], *pair.split('/'))
            for value, key in zip(primary, ('median_pct', 'low_pct', 'high_pct', 'sd_pp'), strict=True):
                ensure(f'{value:.6f}' == row[key], 'independent block reduction disagrees')
            if pair == row['pair']:
                yield [row['cell'], pair, *(f'{value:.6f}' for value in extra)]


if __name__ == '__main__':
    rows = list(sensitivity())
    output = csv.writer(sys.stdout, lineterminator='\n')
    output.writerow('cell pair first16_pct last16_pct lag1 paired_locks_pct paired_low_pct paired_high_pct'.split())
    output.writerows(rows)
