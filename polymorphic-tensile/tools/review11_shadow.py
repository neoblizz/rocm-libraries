#!/usr/bin/env python3
"""Usage: python3 -B tools/review11_shadow.py [PUBLIC_W1B_REV | --qualification | --forecast]. No device access."""

from datetime import datetime
import json
import math
from pathlib import Path
from statistics import median, stdev
import sys

from review9_clock import blob, require, sha
from review10_timed import snapshot


def contrasts(case, row, slots=None):
    names = 'NBGHJU'
    values = row['event_us']
    require(len(values) == len(row['enqueue_us']) == 144 and all(value > 0 for value in values), 'slots')
    namespace = f"cpu11|11008|{case['code']}|{row['phase']}|"
    order = sorted(names, key=lambda arm: sha((namespace + str(names.index(arm))).encode()))
    jitter = {name: [] for name in names}
    centers = {name: [] for name in names}
    for block in range(12):
        events = list(map(math.log, values[block * 12:block * 12 + 12]))
        if slots is not None:
            for slot in range(12):
                position = min(slot, 11-slot) * (1 if block < 6 else -1)
                arm = order[(block + position) % 6]
                require(slots[12 * block + slot] == [block, slot, names.index(arm), 1], 'slot order')
        for offset in range(6):
            arm = order[(block + (offset if block < 6 else -offset)) % 6]
            left, right = events[offset], events[-offset-1]
            jitter[arm].append(abs(left - right))
            centers[arm].append((left + right) / 2)
    ratios = {key: [after - before for after, before in zip(centers[key[0]], centers[key[2]], strict=True)]
              for key in ('B/N', 'J/G', 'H/G', 'J/H', 'G/N', 'J/B', 'U/N')}
    floor = max(stdev(ratios['U/N']), median(map(abs, ratios['U/N'])))
    result = {key: dict(log_ratio=median(effects), floor=max(floor, median(jitter[key[0]]), median(jitter[key[2]])))
              for key, effects in ratios.items()}
    return result, stdev(ratios['U/N'])


def veto(passes):
    first, repeat = passes
    failures = []
    for key in ('G/N', 'J/B'):
        central = [median(row[key]['log_ratio'] for row in sample.values()) for sample in passes]
        if min(map(abs, central)) > .035 and math.prod(central) > 0:
            failures.append([key, 'panel'])
        gaps = {case: abs(first[case][key]['log_ratio'] - repeat[case][key]['log_ratio']) for case in first}
        for case in first:
            between = max(.035, median(gap for name, gap in gaps.items() if name != case))
            pair = [sample[case][key] for sample in passes]
            if math.prod(item['log_ratio'] for item in pair) > 0 and all(
                    abs(item['log_ratio']) > max(item['floor'], between) for item in pair):
                failures.append([key, case])
    return failures


def controls(pin='6d660d813b5'):
    root = 'graph/cpu11/w1b-'
    pilot = json.loads(blob(pin, 'graph/cpu11/w-pilot.json'))
    cases = {case['id']: case for case in pilot['cases']}
    release = blob(pin, root + 'release.json')
    score = blob(pin, root + 'score.json')
    require(sha(score) in blob('49b78b7a331', 'notes/codex-cpu11.md').decode(), 'score disclosure drift')
    report = json.loads(score)
    passes, headers = [], {}
    end = 0
    for phase, prefix in [('gate', '0471208dcd50'), ('first', 'fc8cccbfa4ad'), ('repeat', 'f3741d6bd38d')]:
        raw = blob(pin, root + phase + '.json')
        body = json.loads(raw)
        meta = body['meta']
        require(sha(raw).startswith(prefix) and meta['release_sha256'] == sha(release) and
                0 < meta['lock_s'] < 300 and meta['start_free_bytes'] >= 4 << 30, 'lock or commitment')
        for stage in ('before_gap', 'initial', 'final'):
            snapshot(meta[stage])
        rows = body['records']
        require(len(rows) == len(cases) == 4 and {row['id'] for row in rows} == cases.keys(), 'coverage')
        for row in rows:
            name = row['id']
            require(end < row['start_ns'] < row['end_ns'] and row['phase'] == phase and row['rc'] == 0 and
                    row['start_free_bytes'] >= 4 << 30, 'process')
            end = row['end_ns']
            gates = [row[field] for field in ('gates', 'identity', 'image', 'index', 'packets', 'uid')]
            require(headers.setdefault(name, gates) == gates, 'wire drift')
        if phase != 'gate':
            passes.append({row['id']: contrasts(cases[row['id']], row)[0] for row in rows})
            require(passes[-1] == {key: item['deltas'] for key, item in report['passes'][len(passes)-1].items()},
                    'contrast drift')
    failures = veto(passes)
    require(report['failures'] == failures and report['controls_clear'] == (not failures), 'veto')
    print('W1b', sha(score), 'slots', len(cases) * 288, 'control vetoes', len(failures))


def qualification():
    root = Path.home() / 'pt-data/codex-burst11/jobs/d25-timed/out'
    audit = json.loads(blob('864ddfd758a', 'graph/burst11/d25-audit.json'))
    plan = blob('5976919a17a', 'graph/burst11/d25-timed.json')
    pilot = json.loads(blob('6d660d813b5', 'graph/cpu11/w-pilot.json'))
    rule = blob('5cdc9e09275', 'graph/eval11/w-qualification.json')
    require(sha(rule) == json.loads(plan)['d25']['sha256'] and sha(plan) == audit['run']['prior']['sha256'] and
            json.loads(plan)['binding'] == json.loads((root / 'receipt.json').read_bytes())['binding'], 'trial binding')
    end = datetime.fromisoformat(audit['run']['start'])
    require(datetime.fromisoformat('2026-12-18T00:56:41-08:00') < end, 'start before publication')
    passes, gaps, deviations = [], [], []
    for phase in ('first', 'repeat'):
        sample, noise = {}, []
        for case in pilot['cases']:
            name = case['id']
            folder = root / phase
            raw = (folder / (name + '.json')).read_bytes()
            proof = json.loads(raw)
            require(sha(raw) == audit['run']['processes'][phase + '/' + name] and proof['returncode'] == 0 and
                    end <= datetime.fromisoformat(proof['start']) < datetime.fromisoformat(proof['end']) and
                    all(sha((folder / file).read_bytes()) == value for file, value in proof['files'].items()), name)
            end = datetime.fromisoformat(proof['end'])
            out = (folder / (name + '.stdout')).read_bytes()
            err = (folder / (name + '.stderr')).read_bytes()
            require(sha(out + b'\nSTDERR\n' + err) == audit['score']['transcripts'][phase][name], name)
            events = [line.split() for line in out.splitlines() if line.startswith(b'SLOT ')]
            row = dict(phase=phase, event_us=[float(line[5]) for line in events],
                       enqueue_us=[float(line[6]) for line in events])
            sample[name], deviation = contrasts(case, row, [list(map(int, line[1:5])) for line in events])
            noise.append(deviation)
            require(sample[name] == audit['score']['passes'][len(passes)][name]['deltas'], name)
        passes.append(sample)
        gaps.append([item['U/N']['log_ratio'] for item in sample.values()])
        deviations.append(median(noise))
    absolute = [median(map(abs, values)) for values in gaps]
    paired = median(abs(left - right) for left, right in zip(*gaps, strict=True))
    signed = abs(median(gaps[0]) - median(gaps[1]))
    failures = veto(passes)
    clear = max(absolute) <= .01 and max(*deviations, paired, signed) <= .02 and not failures
    require(end <= datetime.fromisoformat(audit['run']['end']) < datetime.fromisoformat(json.loads(rule)['deadline'])
            and audit['decision'] == dict(endpoint_vetoes=failures, median_abs_log=absolute,
            median_abs_paired_gap=paired, median_block_sample_sd=deviations, numerical_gate=clear,
            signed_median_gap=signed), 'qualification')
    print('D25d qualification', clear, absolute, deviations, paired, signed)


def forecast():
    registration = '700da730c44'
    pin = 'b841f74aa34'
    raw = blob(registration, 'graph/eval11/w-plan.json')
    frame = json.loads(raw)
    venue = frame['venue']
    require(venue['binding'] == json.loads(blob('5976919a17a', 'graph/burst11/d25-timed.json'))['binding']
            and venue['hip'] == 0 and venue['audit_sha256'] == sha(blob('864ddfd758a', 'graph/burst11/d25-audit.json'))
            and venue['qualification_sha256'] == sha(blob('5cdc9e09275', 'graph/eval11/w-qualification.json')),
            'W venue drift')
    roster = blob('3a1b9fb43ac', 'graph/cpu11/w-supply.jsonl')
    require(sha(roster) == frame['roster_sha256'] and frame['primary']['seed'] == 11020 and frame['seed'] == 1201120,
            'roster or seed')
    rows = list(map(json.loads, roster.splitlines()))
    seen = {key: set() for key in ('body', 'code', 'index', 'problem', 'symbol', 'uid')}
    chosen = []
    for row in sorted(rows, key=lambda item: sha(f'[1201120,"{item["id"]}"]\n'.encode())):
        if any(row[key] in items for key, items in seen.items()):
            continue
        for key, items in seen.items():
            items.add(row[key])
        chosen.append(row)
        if len(chosen) == 96:
            break
    gf = json.loads(blob(registration, 'graph/eval11/gf-plan.json'))['rows']
    require(chosen == frame['rows'] and all(not items.intersection(row[key] for row in gf)
            for key, items in seen.items()), 'draw or GF overlap')
    path = 'graph/cpu11/held-w.json'
    registry = json.loads(blob(pin, 'orchestration/ledger/frozen.json'))
    price = blob(pin, path)
    doc = json.loads(price)
    require(sha(price) == registry['polymorphic-tensile/' + path]['sha256'] and doc['plan_sha256'] == sha(raw) and
            doc['rows'].keys() == {row['id'] for row in chosen} and doc['jobs_sha256'] == frame['jobs_sha256'] and
            doc['methods'] == ['zero', 'stock', 'issue', 'traffic', 'total'], 'incomplete prediction')
    for row in chosen:
        item = doc['rows'][row['id']]
        require(all(row[key] == item[key] for key in ('uid', 'index', 'code', 'id')) and
                set(frame['contrasts']) == item['contrasts'].keys(), 'identity or coverage')
        for pair, bill in item['contrasts'].items():
            left, right = (item['arms'][arm]['cycles'] for arm in pair.split('/'))
            for method in doc['methods']:
                after, before = (1, 1) if method == 'zero' else (left[method], right[method])
                require(min(after, before) > 0 and math.isclose(after - before, bill['delta_cycles'][method],
                        abs_tol=1e-10) and math.isclose(math.log(after / before), bill['log_ratio'][method],
                        abs_tol=1e-12), 'endpoint drift')
    print('W', len(rows), 'to', len(chosen), sha(price), 'all deltas matched')
    return frame, doc


if __name__ == '__main__':
    if sys.argv[1:] == ['--qualification']:
        qualification()
    elif sys.argv[1:] == ['--forecast']:
        forecast()
    else:
        controls(*sys.argv[1:])
