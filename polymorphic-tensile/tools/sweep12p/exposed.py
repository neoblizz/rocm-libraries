"""Usage: tools/cover11/cpu.sh python3 -B -m sweep12p.exposed P01 [--write]."""

import argparse
from statistics import mean

from graph_origami.evidence import parse, require, sha, verified
from perfwave9.panel import compact
from perfwave9.trace import stamp
from sweep12p.counters import DATA, FREEZE, audit


def summary(panel):
    source = verified(FREEZE, 'HEAD')
    spec = parse(source)
    cases = spec['panels'][panel]['cases']
    result = dict(schema='sweep12p/F1/1', panel=panel, freeze=sha(source),
                  scope='Exposed, no labels. Median over 8 ordered gate launches per arm/stage, not unprofiled time.',
                  columns={group: ['duration_ns'] + metrics for group, metrics in spec['metrics'].items()},
                  definitions=sha(spec['definitions'].encode()), chunks=[], medians={})
    for offset in range(0, len(cases), 32):
        for group in spec['groups']:
            folder = DATA / f'f1-{panel}-{group}-{offset}'
            receipt = folder.with_suffix('.json')
            if not receipt.exists():
                continue
            report = audit(panel, group, offset)
            raw = receipt.read_bytes()
            require(compact(report) == raw, 'private capture replay drift')
            telemetry = (folder / 'use.jsonl').read_bytes()
            samples = list(map(parse, telemetry.splitlines()))
            values = [value for row in samples for value in row[1:]]
            require(all(len(row) == 9 for row in samples) and all(0 <= value <= 100 for value in values), 'F1 use')
            before = parse((folder / 'start.json').read_bytes())['before']
            after = parse((folder / 'end.json').read_bytes())['after']
            result['chunks'].append(dict(group=group, offset=offset, capture=sha(raw), n=len(report['cases']),
                                         telemetry=sha(telemetry), samples=len(samples), mean_busy_pct=mean(values),
                                         idle_pct=100 * values.count(0) / len(values), before=before, after=after,
                                         **report['window']))
            for case, item in report['cases'].items():
                result['medians'].setdefault(case, {})[group] = item['medians']
    require(result['chunks'], 'no verified F1 windows')
    return result


def shares():
    intervals = []
    for path in [*FREEZE.parent.glob('p*-trace.json'), *FREEZE.parent.glob('sg2-trace.json')]:
        record = parse(path.read_bytes())
        intervals.append((record['start']['started'], record['end']['ended'], 'timing'))
    for path in DATA.glob('f1-P*-*-*.json'):
        window = parse(path.read_bytes())['window']
        intervals.append((window['start'], window['end'], 'F1'))
    intervals.sort()
    require(all(left[1] <= right[0] for left, right in zip(intervals, intervals[1:])), 'shared window')
    start, end = intervals[0][0], intervals[-1][1]
    total = stamp(end) - stamp(start)
    return dict(pool_utc=[start, end], elapsed_s=total, **{
        name: 100 * sum(stamp(high) - stamp(low) for low, high, kind in intervals if kind == name) / total
        for name in ['F1', 'timing']})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('panel')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    report = summary(args.panel)
    output = compact(report)
    require(len(output) < 5_000_000, 'oversized F1 report')
    if args.write:
        (FREEZE.parent / f'counters-{args.panel.lower()}.json').write_bytes(output)
    print(len(report['chunks']), len(report['medians']), sha(output), shares())
