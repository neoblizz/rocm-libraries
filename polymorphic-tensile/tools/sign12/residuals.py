"""Usage: tools/cover11/cpu.sh python3 -B -m sign12.residuals [--write]. Exposed SG endpoints only."""

import argparse
from collections import defaultdict
from math import isclose, log, log1p
from statistics import median

from graph_origami.evidence import encode, publish, require, sha, verified
from sign12 import exposed, pricing, score, sg_replay


def residuals(row, method):
    source, target = (row['price']['cycles'][arm][method] / pricing.CYCLES_PER_US for arm in 'ST')
    first, second = row['first']['median_us']
    observed = log1p(row['observed'] / 100)
    source_error, target_error = log(source / first), log(target / second)
    pairing = log(second / first) - observed
    total = log1p(row['predicted_pct'][method] / 100) - observed
    require(isclose(total, target_error - source_error + pairing, abs_tol=1e-12), 'residual does not telescope')
    return dict(S_us=source - first, T_us=target - second, S_log=source_error, T_log=target_error,
                pairing=pairing, ratio_log=total, differential_us=(target - source) - (second - first))


def describe(group):
    result = dict(n=len(group))
    for method in score.METHODS:
        values = [residuals(row, method) for row in group]
        result[method] = dict(median={key: median(item[key] for item in values) for key in values[0]},
                              S_over=sum(item['S_us'] > 0 for item in values),
                              T_over=sum(item['T_us'] > 0 for item in values),
                              both_over=sum(min(item['S_us'], item['T_us']) > 0 for item in values),
                              differential_over=sum(item['differential_us'] > 0 for item in values),
                              max_abs_pairing=max(abs(item['pairing']) for item in values))
    return result


def replay():
    report, rows = sg_replay.replay()
    raw = verified(sg_replay.DEST, 'bb4a3646827')
    require(encode(report) == raw, 'changed SG control')
    groups = defaultdict(list)
    for row in rows:
        groups['all'].append(row)
        call = row['predicted_pct'][score.CONTROL] < 0
        if row['resolved'] and row['observed'] < 0:
            group = 'win' if call else 'miss'
        elif row['resolved'] and call:
            group = 'loss'
        else:
            group = 'other'
        groups[('fixed2/' if row['natural'] == 2 else 'elect/') + group].append(row)
    return dict(schema='sign12/sg-endpoints/1', scope='Exposed SG GA3 first passes, descriptive P1 strata',
                policy=report['policy'], replay=sha(raw), signs='model minus observation; positive overpredicts time',
                formula='e(T/S) = log(T/Tmed) - log(S/Smed) + log(Tmed/Smed) - log(median paired ratio)',
                reference_cycles_per_us=pricing.CYCLES_PER_US,
                groups={name: describe(group) for name, group in groups.items()})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    result = replay()
    publish(exposed.OUT / 'residuals.json', encode(result), args.write)
    for group in ('fixed2/miss', 'fixed2/loss', 'elect/loss'):
        print(group, result['groups'][group])
