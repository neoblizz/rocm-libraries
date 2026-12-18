"""Usage: from cpu11.contrast import measure, panel. W1 mirrored contrasts, same math on both regimes."""

import math
from statistics import median, stdev

from cpu11 import wire
from gfx1201_10.score import classify
from graph_origami.evidence import require


CONTROLS = ('G/N', 'J/B')
BETWEEN = .035


def mirrors(case, phase, values):
    groups = {label: [[] for _ in range(12)] for label in wire.LABELS}
    for (block, _, arm), value in zip(wire.slots(case, phase), values, strict=True):
        require(math.isfinite(value), 'invalid observation')
        groups[wire.LABELS[arm]][block].append(value)
    centers = {tag: [(left + right) / 2 for left, right in pairs] for tag, pairs in groups.items()}
    jitter = {tag: median(abs(left - right) for left, right in pairs) for tag, pairs in groups.items()}
    delta = {}
    for pair in wire.PAIRS:
        after, before = pair.split('/')
        delta[pair] = [end - start for end, start in zip(centers[after], centers[before], strict=True)]
    for total, work, order in zip(delta['J/G'], delta['J/H'], delta['H/G'], strict=True):
        require(math.isclose(total, work + order, abs_tol=1e-14), 'broken mirror identity')
    return centers, jitter, delta


def measure(case, row):
    require(case['id'] == row['id'] and row['phase'] in wire.EVENTS and
            len(row['event_us']) == len(row['enqueue_us']) == 144, 'incomplete W1 observations')
    centers, jitter, delta = mirrors(case, row['phase'], map(math.log, row['event_us']))
    null = delta['U/N']
    noise = stdev(null)
    absolute = median(map(abs, null))
    result = {}
    for pair, values in delta.items():
        after, before = pair.split('/')
        result[pair] = dict(log_ratio=median(values), floor=max(noise, absolute, jitter[after], jitter[before]))
    host = [enqueue / event for enqueue, event in zip(row['enqueue_us'], row['event_us'], strict=True)]
    return dict(id=case['id'], phase=row['phase'], deltas=result, repeat_count=len(null), noise_sd=noise,
                median_us={label: math.exp(median(values)) for label, values in centers.items()}, mirror=jitter,
                enqueue_over_event=median(host), null_median_abs=absolute)


def panel(first, repeat):
    require(first.keys() == repeat.keys() and len(first) >= 2, 'incomplete independent passes')
    failures, summary = [], {}
    rows = {key: {} for key in first}
    for pair in wire.PAIRS:
        passes = [{key: row['deltas'][pair] for key, row in sample.items()} for sample in (first, repeat)]
        gaps = {key: abs(passes[0][key]['log_ratio'] - passes[1][key]['log_ratio']) for key in first}
        medians = [median(item['log_ratio'] for item in sample.values()) for sample in passes]
        panel_shift = medians[0] * medians[1] > 0 and min(map(abs, medians)) > BETWEEN
        if pair in CONTROLS and panel_shift:
            failures.append([pair, 'panel'])
        for key in first:
            floor = max(BETWEEN, median(value for other, value in gaps.items() if key != other))
            primary, replica = (sample[key] for sample in passes)
            grade = classify(primary, replica, floor)
            both = grade['resolved'] and grade['replica_confirms']
            rows[key][pair] = dict(grade, both=both, repeat=replica)
            if pair in CONTROLS and both:
                failures.append([pair, key])
        summary[pair] = dict(median_log=medians, median_abs_gap=median(gaps.values()),
                             resolved=sum(row[pair]['resolved'] for row in rows.values()),
                             both=sum(row[pair]['both'] for row in rows.values()))
    return dict(n=len(rows), controls_clear=not failures, failures=failures, summary=summary, rows=rows)
