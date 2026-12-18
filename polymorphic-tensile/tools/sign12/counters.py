"""Usage: tools/cover11/cpu.sh python3 -B -m sign12.counters [--write] [--raw]. Exposed SG only."""

import argparse
from datetime import datetime
from math import log
from statistics import median

from graph_origami.evidence import ROOT, encode, parse, publish, require, sha, unique, verified
from perfwave9 import trace
from perfwave9.panel import compact
from sign12 import f1


OUT = ROOT / 'graph/codex-sign12'
LEDGER = ROOT / 'orchestration/ledger/sign12-f1.jsonl'


def raw_receipts(spec):
    f1.instrument(f1.STAGE / 'pinned')
    from sweep12p import counters

    counters.DATA = f1.HERE
    counters.FREEZE = f1.FREEZE
    ledger = (f1.HERE / 'f1-ledger.jsonl').read_bytes()
    records = []
    windows = []
    for group in f1.GROUPS:
        for offset in f1.OFFSETS:
            report = counters.audit('SG', group, offset)
            folder = f1.HERE / f'f1-SG-{group}-{offset}'
            start = parse((folder / 'start.json').read_bytes())
            end = parse((folder / 'end.json').read_bytes())
            require(start['commit'] == start['publication']['revision'] and start['gpus'] == spec['lanes']
                    and start['jobs'] == len(report['cases']) and end['codes'] == [0] * 8
                    and report['metrics'] == spec['metrics'][group], 'different F1 execution')
            windows.append(dict(group=group, offset=offset, start=start, end=end))
            for case, values in report['cases'].items():
                records.append(dict(case=case, group=group, receipt=values['receipt'],
                                    dispatches_sha256=sha(compact(values['dispatches'])),
                                    expected_sha256=sha(compact(values['expected'])), medians=values['medians']))
    return ledger, compact(windows), b''.join(map(compact, records))


def telemetry(spec, windows, ledger):
    events = list(map(parse, ledger.splitlines()))
    names = [f'F1-SG-{group}-{offset:04d}' for group in f1.GROUPS for offset in f1.OFFSETS]
    require([window['start']['mode'] for window in windows] == names ==
            list(dict.fromkeys(event['tranche'] for event in events)), 'missing or extra counter windows')
    summary = []
    for name, window in zip(names, windows, strict=True):
        start, end = window['start'], window['end']
        samples = [event for event in events if event['tranche'] == name]
        timed = [event for event in samples if event['kind'] != 'pool-sample']
        for kind in ('timed-start', 'timed-exit'):
            group = [event for event in timed if event['kind'] == kind]
            require(sorted(int(event['gpu']) for event in group) == spec['lanes'], 'incomplete locks')
        require(len(timed) == 16 and all(event['commit'] == start['commit'] and event['sha256'] == start['freeze']
                    == sha(encode(spec)) and event.get('returncode', 0) == 0 for event in timed), 'ledger drift')
        trace.metadata([start['before'], end['after'], *(event['meta'] for event in timed)])
        elapsed = (datetime.fromisoformat(end['ended']) - datetime.fromisoformat(start['started'])).total_seconds()
        require(0 < elapsed < spec['timeout_seconds'] and end['codes'] == [0] * 8
                and start['initial'] == [0] * 8, 'exceeded budget or failed chunk')
        summary.append(dict(name=name, seconds=elapsed, pool_samples=len(samples) - len(timed),
                            busy_before=start['initial'], busy_after=end['final']))
    return summary


def measure(observations, spec, labels):
    pairs = unique(((record['group'], record['case']), record) for record in observations)
    lookup = spec['predicted_delta']['rows']
    results = []
    for case in spec['panels']['SG']['cases']:
        schedule = lookup[case]
        metrics = {}
        for group in f1.GROUPS:
            record = pairs.pop((group, case))
            require(record['receipt']['packet'] == schedule['packet'] and record['receipt']['group'] == group
                    and record['receipt']['case'] == case and set(record['medians']) == {'S-main', 'T-main'},
                    'counter receipt mismatch')
            keys = ['duration_ns', *spec['metrics'][group]]
            metrics[group] = {arm: dict(zip(keys, record['medians'][arm + '-main'], strict=True)) for arm in 'ST'}
            require(all(metrics[group][arm]['SQ_WAVES_sum'] == schedule['waves'][arm] for arm in 'ST'), 'wrong waves')
        before, after = (metrics['C'][arm] for arm in 'ST')
        busy = log(after['PT_DUTY'] / before['PT_DUTY'])
        elapsed = log(after['duration_ns'] / before['duration_ns'])
        extra = before['PT_SMEM'] / before['SQ_WAVES_sum'] - after['PT_SMEM'] / after['SQ_WAVES_sum']
        traffic = metrics['R']
        changes = {name: traffic['T'][name] - traffic['S'][name] for name in spec['metrics']['R'][1:]}
        label = labels[case]
        require(label['natural'] == schedule['split'] and label['ga'] == 3 and label['parts'] == 1,
                'wrong original label')
        results.append(dict(case=case, split=label['natural'], gain=label['resolved'] and label['observed'] < 0,
                            resolved=label['resolved'], sign_match=elapsed * label['observed'] > 0,
                            extra_smem_per_wave=extra, q=busy, service=elapsed - busy, elapsed=elapsed,
                            equal=before['PT_MFMA'] == after['PT_MFMA'] > 0,
                            scheduled=before['PT_MFMA'] == after['PT_MFMA'] == schedule['scheduled_mfma_each'], **changes))
    require(not pairs and len(results) == 84, 'incomplete exposed group')
    return results


def summarize(rows):
    fields = ['extra_smem_per_wave', 'q', 'service', 'elapsed', 'TCC_EA0_RDREQ_sum', 'TCP_TCC_READ_REQ_sum',
              'TCP_TCC_WRITE_REQ_sum', 'TCC_EA0_WRREQ_sum']

    def summary(items):
        return dict(n=len(items), medians={key: median(item[key] for item in items) for key in fields},
                    concordant=sum(item['resolved'] and item['sign_match'] for item in items),
                    resolved=sum(item['resolved'] for item in items))

    fixed = [row for row in rows if row['split'] == 2]
    elect = [row for row in rows if row['split'] == 4]
    require(len(fixed) == len(elect) == 42, 'unexpected ticket contrast')
    cells = dict(fixed=summary(fixed), election=summary(elect), gain=summary([row for row in fixed if row['gain']]),
                 other=summary([row for row in fixed if not row['gain']]))
    extra = cells['fixed']['medians']['extra_smem_per_wave']
    gains = cells['gain']['medians']
    gates = dict(equal_mfma=all(row['equal'] for row in rows), positive=extra > 0,
                 higher=extra > cells['election']['medians']['extra_smem_per_wave'], lower_q=gains['q'] < 0)
    return dict(gates=gates, pursue_ticket=all(gates.values()), cells=cells, scheduled=sum(row['scheduled'] for row in rows),
                lower_reads=gains['TCC_EA0_RDREQ_sum'] < 0, q_smaller=gains['q'] < cells['other']['medians']['q'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--raw', action='store_true')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    spec = parse(verified(f1.FREEZE, 'HEAD'))
    paths = [LEDGER, OUT / 'windows.json', OUT / 'counters.jsonl']
    source = raw_receipts(spec) if args.raw or args.write else [path.read_bytes() for path in paths]
    ledger, windows, data = source
    telemetry_rows = telemetry(spec, parse(windows), ledger)
    raw_labels = verified('graph/eval12/sg-labels.jsonl', spec['evidence']['pin'])
    require(sha(raw_labels) == spec['panels']['SG']['labels'], 'not the exposed SG outcomes')
    labels = unique((row['case'], row) for row in map(parse, raw_labels.splitlines()))
    rows = measure(map(parse, data.splitlines()), spec, labels)
    summary = summarize(rows)
    record = dict(schema='sign12/counter-result/1', forecast=sha(encode(spec)), measured_delta=summary,
                  telemetry=telemetry_rows, evidence={str(path.relative_to(ROOT)): sha(raw)
                                                     for path, raw in zip(paths, source, strict=True)})
    for path, blob in zip(paths, source, strict=True):
        publish(path, blob, args.write)
    publish(OUT / 'counter-result.json', encode(record), args.write)
    print(summary['gates'], summary['pursue_ticket'])


if __name__ == '__main__':
    main()
