"""Usage: tools/fabric12/cpu.sh sign [--raw [--write]] (exposed T19 visits only)."""

import argparse
from math import isclose
from statistics import median

import numpy as np

from attr11 import diagnostics, released, suite19
from eval10.score import correlations
from graph_origami.evidence import ROOT, encode, parse, publish, require, sha, verified
from perfwave9.panel import compact
from perfwave9.score import log_ratio


BASE = '972265e34ed276bd0812d52f929017e0c40d5cab'
OUT = ROOT / 'graph/fabric12'
PANEL_KEYS = ('L7A', 'L8A', 'L9A')
COUNTERS = ('TCC_EA0_RDREQ_sum', 'TCC_EA0_WRREQ_sum')
STAGES = ('S', 'T', 'Tp')
METHOD = 'F2+GA3'


def packets(sample, job):
    """Recheck private receipts and packet geometry; publish only paired counts."""
    from review11_attr import raw_visits

    result = []
    for visit in raw_visits(suite19.DATA, sample, job):
        require(visit.keys() == set(STAGES), 'not a GA2 addition')
        counts = [visit[stage][counter] for stage in STAGES for counter in COUNTERS]
        require(all(value == int(value) for value in counts), 'fractional request')
        result.append(list(map(int, counts)))
    return result


def components(visits):
    """Compute each contrast within visit, then take its median. Never subtract medians."""
    require(len(visits) == 6 and all(len(row) == 6 for row in visits)
            and all(isinstance(value, int) and not isinstance(value, bool) and value >= 0
                    for row in visits for value in row), 'invalid paired visits')
    terms = []
    for s_read, s_write, t_read, t_write, post_read, post_write in visits:
        main_read = t_read - s_read
        main_write = t_write - s_write
        helper = post_read + post_write
        outside = main_write + helper
        terms.append((outside, main_read, main_write, helper, main_read + outside,
                      main_read + post_read, main_write + post_write))
    return tuple(map(median, zip(*terms, strict=True)))


def measured(visits, sample):
    outside, main_read, main_write, helper, total, reads, writes = components(visits)
    published = [sample['counts'][stage][index] for stage in STAGES for index in (4, 7)]
    require(not sample['invalid'] and list(map(median, zip(*visits, strict=True))) == published
            and sample['change'][:4] == [total, reads, writes, main_read], 'T19 paired count mismatch')
    return dict(outside=outside, main_read=main_read, main_write=main_write, helper=helper, total=total)


def distribution(rows):
    """Compute joint row-bootstrap support for the two F0-contract sign tests."""
    data = np.array([[row['residual'], row['outside']] for row in rows], dtype=float)
    require(len(rows) > 1 and np.isfinite(data).all(), 'insufficient or nonfinite support')
    draws = []
    for indices in diagnostics.draws(rows):
        block = data[indices]
        draws.append(np.column_stack((np.median(block[..., 1], axis=1), correlations(block)[:, 0])))
    samples = np.concatenate(draws)
    result = {}
    for index, (name, estimate) in enumerate((('median', median(data[:, 1])), ('rho', correlations(data)[0]))):
        interval = diagnostics.interval(samples[:, index])
        require(np.isfinite(estimate), 'undefined sign estimate')
        result[name] = dict(estimate=float(estimate), **interval)
    result['positive'] = all(item['draws'] == diagnostics.DRAWS and item['interval95'][0] > 0
                             for item in result.values())
    return result


def describe(rows):
    names = ['outside', 'main_read', 'main_write', 'helper', 'total']
    valid = [row for row in rows if 'outside' in row]
    joint = [row for row in valid if 'outside_bytes' in row]
    ranks = {}
    for key in ('residual', 'residual_f0'):
        points = correlations(np.array([[row[key], *[row[name] for name in names]] for row in valid]))
        ranks[key] = dict(zip(names, map(float, points), strict=True))
    quantities = {name: dict(positive=sum(row[name] > 0 for row in valid),
                             median=median(row[name] for row in valid)) for name in names}
    sizes = np.array([[row['residual'], row['outside_bytes']] for row in joint])
    return dict(bodies=len(rows), valid=len(valid), refused=len(rows) - len(valid),
                cases_sha256=diagnostics.support(valid), requests=quantities, rho=ranks,
                sign=distribution(valid), joint_bytes=dict(n=len(joint), cases_sha256=diagnostics.support(joint),
                    positive=sum(row['outside_bytes'] > 0 for row in joint), median=median(sizes[:, 1]),
                    rho=float(correlations(sizes)[0])))


def audit(group, raw, write):
    prefix = suite19.OUT / group.lower()
    for suffix in ('-r.jsonl', '-w.jsonl', '-ranks.json'):
        verified(str(prefix) + suffix, BASE)
    forecast, labels = released.followup(group)
    reads, writes = (released.counters(group, kind, forecast) for kind in 'RW')
    path = OUT / (group.lower() + '-visits.jsonl')
    expected = sum(not item['invalid'] for item in reads.values())
    if raw:
        jobs = (suite19.DATA / (group + '-jobs.json')).read_bytes()
        plan = parse(verified(suite19.FROZEN, released.T19_PIN))['predicted_delta'][group]
        require(sha(jobs) == plan['jobs_sha256'], 'wrong private jobs')
        jobs = parse(jobs)['jobs']
        require(jobs.keys() == forecast.keys(), 'different exposure')
        pairs = {case: dict(case=case, counts=packets(reads[case], jobs[case])) for case in sorted(reads)
                 if not reads[case]['invalid']}
    else:
        pairs = released.keyed(path.read_bytes(), expected)
    require(pairs.keys() == {case for case in reads if not reads[case]['invalid']}, 'T19 R support drift')
    rows = []
    for case, price in sorted(forecast.items()):
        require((price['ga'], price['natural'], price['parts'], price['batch']) == (2, 1, 2, 1), 'wrong regime')
        row = dict(case=case, dtype=price['dtype'])
        rows.append(row)
        if case not in pairs:
            continue
        observed = log_ratio(labels[case]['observed'])
        row.update(residual=observed - log_ratio(price['delta_pct'][METHOD]),
                   residual_f0=observed - log_ratio(price['delta_pct']['F0']))
        changes = measured(pairs[case]['counts'], reads[case])
        row.update({key: value * 1e6 / price['padded'] for key, value in changes.items()})
        read_bytes = reads[case]['sizes']
        write_bytes = writes[case].get('sizes')
        if read_bytes is not None and write_bytes is not None and not writes[case]['invalid']:
            outside_bytes = write_bytes['T'] - write_bytes['S'] + read_bytes['Tp'] + write_bytes['Tp']
            row['outside_bytes'] = outside_bytes * 1e6 / price['padded']
    result = describe(rows)
    prior = parse(prefix.with_name(prefix.name + '-ranks.json').read_bytes())['primary']
    require(prior['cases_sha256'] == result['cases_sha256'] and isclose(result['rho']['residual']['total'],
            prior['measures']['total_F2+GA3']['estimate'], abs_tol=1e-12, rel_tol=0), 'T19 anchor drift')
    types = sorted({row['dtype'] for row in rows})
    if len(types) > 1:
        result['by_dtype'] = {dtype: describe([row for row in rows if row['dtype'] == dtype]) for dtype in types}
    content = b''.join(compact(pairs[case]) for case in sorted(pairs))
    publish(path, content, write)
    result['visits_sha256'] = sha(content)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--raw', action='store_true')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    require(args.raw or not args.write, 'publication requires raw visits')
    if args.write:
        OUT.mkdir(exist_ok=True)
    verified(suite19.OUT / 'runs.jsonl', BASE)
    panels = {group: audit(group, args.raw, args.write) for group in PANEL_KEYS}
    result = dict(schema='fabric12/sign/1', base=BASE, t19=released.T19_PIN, seed=diagnostics.SEED,
                  draws=diagnostics.DRAWS, units='requests or bytes per million padded operations',
                  columns=[stage + '.' + event for stage in STAGES for event in COUNTERS],
                  exposure='T19 revealed GA2 additions only; descriptive, no magnitude fit',
                  residual='observed minus F2+GA3 log(T/S)', primary='L8A', panels=panels)
    publish(OUT / 'sign.json', encode(result), args.write)
    for group, panel in panels.items():
        print(group, panel['valid'], panel['sign'])


if __name__ == '__main__':
    main()
