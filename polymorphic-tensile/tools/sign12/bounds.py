"""Usage: tools/cover11/cpu.sh python3 -B -m sign12.bounds [--write]. Exposed SG, no SG2 input."""

import argparse
from collections import Counter, defaultdict
from statistics import median

from graph_origami.evidence import encode, publish, require, sha, verified
from sign12 import exposed, pricing, sg_replay


def envelope(values):
    buckets = defaultdict(list)
    for (parts, width, tiles, words), premium in values.items():
        buckets[parts, width].append(premium)
    return {key: (min(group), max(group)) for key, group in buckets.items()}


def bound(price, limits):
    """Outer bound allowing any convex average at fixed split and output width, not a price."""
    control = price['delta_pct'][pricing.CONTROL] < 0
    call = price['delta_pct'][pricing.EDGE] < 0
    if price['abstain'] is not None:
        require(price['delta_pct'][pricing.CONTROL] == price['delta_pct'][pricing.EDGE], 'changed fallback')
        return dict(call=call, possible=control, necessary=control, inactive=price['abstain'])
    shape = price['proxy']
    low, high = limits[shape['parts'], shape['output_bytes']]
    premium = price['premium_us']
    before, after = (price['cycles'][arm][pricing.CONTROL] for arm in 'ST')
    gap = after - (before - price['removed_cycles'])
    scale = pricing.CYCLES_PER_US
    require(low <= premium <= high and (premium * scale > gap) == call, 'invalid range or sign')
    return dict(call=call, possible=high * scale > gap, necessary=low * scale > gap, inactive=None,
                critical_us=gap / scale, shortfall_us=gap / scale - premium,
                beyond_max_us=gap / scale - high, native_us=price['removed_cycles'] / scale)


def describe(items):
    active = [item for item in items if not item['inactive']]
    stats = {}
    for name in ('critical_us', 'shortfall_us', 'beyond_max_us', 'native_us'):
        values = [item[name] for item in active]
        if values:
            stats[name] = dict(min=min(values), median=median(values), max=max(values))
    return dict(n=len(items), active=len(active), inactive=Counter(item['inactive'] for item in items if item['inactive']),
                actual=sum(item['call'] for item in items), upper=sum(item['possible'] for item in items),
                lower=sum(item['necessary'] for item in items), active_only=stats)


def certificate(rows, limits):
    groups = defaultdict(list)
    for row in rows:
        value = bound(row['price'], limits)
        groups['all'].append(value)
        control = row['predicted_pct'][pricing.CONTROL] < 0
        if row['resolved'] and row['observed'] < 0:
            groups['gains'].append(value)
            name = 'P1_wins' if control else 'P1_misses'
        elif control:
            name = 'P1_losses' if row['resolved'] else 'P1_unresolved'
        else:
            name = 'other'
        groups[name].append(value)
        groups[f"g{row['natural']}/{name}"].append(value)
    return {name: describe(group) for name, group in groups.items()}


def replay():
    report, rows = sg_replay.replay()
    raw = verified(sg_replay.DEST, 'bb4a3646827')
    require(encode(report) == raw, 'exposed CLI replay drift')
    limits = envelope(pricing.Premium().values)
    return dict(schema='sign12/sg-bounds/1', policy=report['policy'], control_replay=sha(raw),
                calibration=pricing.CALIBRATION, scope='Exposed SG GA3 removals only; not a new predictor',
                formula='H > (P1_T - (P1_S - R))/2100; compare to all measured knot extrema at fixed g,D',
                counts='Necessary <= actual <= possible gain calls; fixed fallback signs included. Active-only times.',
                range_us={f'g{parts}/D{width}': pair for (parts, width), pair in limits.items()},
                groups=certificate(rows, limits))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    result = replay()
    publish(exposed.OUT / 'bounds.json', encode(result), args.write)
    for group in ('all', 'gains', 'P1_misses', 'P1_wins', 'P1_losses'):
        print(group, result['groups'][group])
