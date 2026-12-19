"""Usage: tools/cover11/cpu.sh python3 -B -m sweep12p.e1_score [--write]."""

import argparse
from collections import Counter
from datetime import datetime
from math import comb, isfinite, log, log1p
import runpy
from statistics import median, stdev

from graph_origami.evidence import ROOT, parse, require, sha, verified
from perfwave9.panel import compact, save
from sweep12p.e1_release import DATA, FILE, OUT, meta


FE = runpy.run_path(str(ROOT / 'bench/remote/fe2_run.py'))
TIMED = DATA / 'e1-timed'


def measure(values, research):
    require(len(values) == 5 and all(set(pair) == {'S', 'T'} and all(isfinite(value) and value > 0
            for value in pair.values()) for pair in values), 'incomplete pair')
    medians = {arm: median(pair[arm] for pair in values) for arm in 'ST'}
    observed = log(medians['T'] / medians['S'])
    noise = {arm: stdev(log(pair[arm]) for pair in values) for arm in 'ST'}
    return dict(pairs_us=values, median_us=medians, sd_log=noise, log_ratio=observed,
                gap=abs(observed - research), agree=observed * research > 0, noisy=abs(observed) < max(noise.values()))


def timing(text, flags, uid):
    problem, missing = FE['problem_from_args'](flags)
    problem.update(FE['call_settings'](flags))
    row, errors = FE['parse_result'](text)
    require(not missing and not errors, 'missing or invalid result')
    require(not FE['row_problems'](row, problem), 'problem or rate mismatch')
    listings, errors = FE['parse_listings_strict'](text)
    require(not errors and len(listings) == 1, 'ambiguous listing')
    listing, = listings
    require(str(listing['index']) == flags[flags.index('--solution_index') + 1] and listing['uid'] == uid,
            'solution identity mismatch')
    return float(row['us'])


def assess(item, case, record, freeze):
    research = log1p(item['observed'] / 100)
    result = dict(case=item['case'], research=research, agree=False, cell=item['cell'],
                  helper={arm: [stage['symbol'] for stage in evidence.get('stages', [])[1:]]
                          for arm, evidence in case['witness'].items()}, slots=record['slots'])
    if not case['admitted']:
        require(not record['slots'], 'unwitnessed timing')
        return dict(result, refusal='gate')
    values = [{} for _ in freeze['order']]
    for slot, call in enumerate(record['slots']):
        arm = call['arm']
        raw = (TIMED / f"{record['index']:03}-{slot}-{arm}.log").read_bytes()
        require(call['sha256'] == sha(raw) and arm == ''.join(freeze['order'])[slot], 'slot drift')
        if call['code']:
            return dict(result, refusal='bench error')
        try:
            values[slot // 2][arm] = timing(raw.decode(), case['flags'][arm] + freeze['flags'], item['uid'])
        except ValueError as error:
            return dict(result, refusal=str(error))
    if len(record['slots']) != 10:
        return dict(result, refusal='incomplete slots')
    return dict(result, **measure(values, research))


def check_windows(records):
    windows = []
    for side in ('before', 'after'):
        require(set(TIMED.glob(side + '-*.json')) == {TIMED / f'{side}-{i}.json' for i in range(0, 272, 8)},
                'wrong metadata windows')
    for first in range(0, 272, 8):
        before, after = (meta(TIMED / f'{side}-{first}.json') for side in ('before', 'after'))
        low, high = (datetime.fromisoformat(item['time']).timestamp() for item in (before, after))
        require(0 <= high - low <= 300, 'excessive lock window')
        previous = low
        for record in records[first:first+8]:
            sequence = [record['start'], *(slot[key] for slot in record['slots'] for key in ('start', 'end')), record['end']]
            times = [datetime.fromisoformat(value).timestamp() for value in sequence]
            require(times == sorted(times) and previous <= times[0] <= times[-1] < high + 1, 'clock drift')
            previous = times[-1]
        windows.append(dict(before=before, after=after))
    return windows


def score():
    raw = verified(FILE, 'HEAD')
    freeze = parse(raw)
    proof = parse((DATA / 'e1-witness.json').read_bytes())
    require(sha(raw) == proof['sha256'] and raw == verified(FILE, proof['publication']['revision']), 'frozen inputs')
    cutoff = datetime.fromisoformat(proof['publication']['pushed']).timestamp() + 60
    sample = verified(OUT / 'e1-sample.json', 'HEAD')
    require(sha(sample) == freeze['sample'], 'sample changed')
    records = (TIMED / 'time.jsonl').read_bytes()
    rows = []
    windows = check_windows(list(map(parse, records.splitlines())))
    for index, (item, case, line) in enumerate(zip(parse(sample)['sample'], freeze['rows'], records.splitlines(), strict=True)):
        record = parse(line)
        require(record['case'] == case['case'] == item['case'] and record['index'] == index and
                record['admitted'] == case['admitted'] and datetime.fromisoformat(record['start']).timestamp() >= cutoff,
                'order, gate or timing drift')
        rows.append(assess(item, case, record, freeze))
    require(len(rows) == 272, 'incomplete run')
    groups = {name: dict(agree=sum(row['agree'] for row in rows if (row['research'] < 0) == gain), n=136)
              for name, gain in [('gain', True), ('loss', False)]}
    valid = [row for row in rows if 'gap' in row]
    agree = sum(row['agree'] for row in rows)
    tail = sum(comb(272, hits) * .9 ** hits * .1 ** (272 - hits) for hits in range(agree, 273))
    return dict(schema='sweep12p/e1-score/1', purpose='exposed verification; no coverage credit',
                publication=proof, captures=sha(records), windows=windows, by_label=groups, n=272, agree=agree,
                tail_at_90=tail, passed=agree >= 255, refusals=Counter(row['refusal'] for row in rows if 'refusal' in row),
                noisy=sum(row['noisy'] for row in valid), gap_n=len(valid),
                median_abs_log_gap=median(row['gap'] for row in valid) if valid else None, rows=rows)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    result = score()
    save(OUT / 'e1-result.json', compact(result), parser.parse_args().write)
    print({key: value for key, value in result.items() if key not in ('publication', 'rows', 'windows')})
