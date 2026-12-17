"""Usage: imported by underfill.score for F3 descriptive arm identification. Durations in ns unless marked."""

import math
from statistics import mean, median, stdev

from graph_origami.evidence import require
from underfill.design import UNCAPPED


METHODS = ('stock', UNCAPPED)


def spread(values):
    require(values and all(type(value) in (int, float) and math.isfinite(value) and value > 0 for value in values),
            'nonpositive or malformed physical observation')
    return dict(median=median(values), minimum=min(values), maximum=max(values))


def arm(record, position, prediction):
    probe = record['hot'] == 24
    count, width = (7, 7) if probe else (8, 2)
    require(record['device']['arch'] == 'gfx942' and record['hot'] in (24, 48) and 0 <= position < width
            and len(record['blocks']) == len(record['busy']) == count and len(record['host_slots']) == 2 * width * count
            and all(len(block) == width and all(len(slots) == 2 for slots in block) for block in record['blocks'])
            and all(len(readings) == width for readings in record['busy']), 'incomplete arm acquisition')
    reported = record['device']['clock_khz'] / 1.e6
    limits = [reported * .5, reported * 1.10]
    ndispatch = 1 if probe else 1 + position
    require((prediction['parts'] == 1) == (ndispatch == 1), 'wrong model arm')
    pairs = [block[position] for block in record['blocks']]
    readings = [block[position] for block in record['busy']]
    require(all(len(block) == ndispatch for block in readings), 'wrong dispatch count')
    per_part = []
    for part in range(ndispatch):
        observed = [block[part] for block in readings]
        require(all(set(item) == {'cycles', 'ns'} and type(item['cycles']) is int and type(item['ns']) is int
                    and 0 < item['cycles'] < 10**12 and item['ns'] > 0 for item in observed), 'invalid busy dispatch')
        rates = spread([item['cycles'] / item['ns'] for item in observed])
        per_part.append(dict(busy_cycles=spread([item['cycles'] for item in observed]),
                             counter_ns=spread([item['ns'] for item in observed]), busy_per_counter_ns=rates,
                             plausible=limits[0] <= rates['median'] <= limits[1]))
    busy = [sum(item['cycles'] for item in block) for block in readings]
    duration = [sum(item['ns'] for item in block) for block in readings]
    event = [1000 * slots[0] for slots in pairs]
    mirror_us = [mean(slots) for slots in pairs]
    per_counter = [value / ns for value, ns in zip(busy, duration, strict=True)]
    per_event = [value / ns for value, ns in zip(busy, event, strict=True)]
    replay = [value / ns for value, ns in zip(duration, event, strict=True)]
    require(all(math.isclose(value, rate * scope, rel_tol=1.e-12)
                for value, rate, scope in zip(per_event, per_counter, replay, strict=True)), 'scope decomposition')
    reasons = [f'dispatch-{pos}-busy-per-counter-ns' for pos, part in enumerate(per_part) if not part['plausible']]
    if not limits[0] <= median(per_event) <= limits[1]:
        reasons.append('busy-per-event-ns')
    values = dict(busy_cycles=spread(busy), counter_ns=spread(duration), first_event_ns=spread(event),
                  busy_per_counter_ns=spread(per_counter), busy_per_event_ns=spread(per_event),
                  counter_over_event=spread(replay), observed_us=median(mirror_us), noise_sd_us=stdev(mirror_us),
                  parts=per_part, limits=limits, invalid=reasons, identified=not reasons, models={})
    for method in METHODS:
        elapsed_ratio = prediction['reference_us'][method] / median(mirror_us)
        cycle_ratio = prediction['cycles'][method] / median(busy) if not reasons else None
        values['models'][method] = dict(pred_over_event=elapsed_ratio, abs_relative_time=abs(elapsed_ratio - 1),
                                        pred_over_busy=cycle_ratio,
                                        abs_relative_busy=None if reasons else abs(cycle_ratio - 1))
    return values


def paired_errors(before, after):
    result = {}
    for method in METHODS:
        base, split = (item['models'][method] for item in (before, after))
        identified = before['identified'] and after['identified']
        result[method] = dict(time=base['abs_relative_time'] - split['abs_relative_time'],
                              busy=base['abs_relative_busy'] - split['abs_relative_busy'] if identified else None,
                              time_quotient=base['pred_over_event'] / split['pred_over_event'],
                              busy_quotient=base['pred_over_busy'] / split['pred_over_busy'] if identified else None)
    return result
