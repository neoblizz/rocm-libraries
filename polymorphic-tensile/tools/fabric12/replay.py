"""Usage: tools/fabric12/cpu.sh replay [--write] (exposed L7/L8 forecasts only)."""

import argparse
from collections import Counter
from statistics import median

from eval10 import panel
from fabric12 import edge, pricing, sign
from graph_origami.evidence import encode, parse, publish, require, sha, verified
from perfwave9.panel import compact


PATH = sign.OUT / 'replay.json'
RELEASED = ['F0', 'Fp', 'F2', edge.BASELINE, 'zero']


def exact(result, prior):
    """P1 also publishes F1; L7/L8 only released the other five comparators."""
    deltas, cycles = result['delta_pct'], result['cycles']
    require(set(deltas) == {*RELEASED, 'F1', edge.METHOD}
            and {key: deltas[key] for key in RELEASED} == prior
            and deltas['F1'] == 100 * (cycles['T']['F1'] / cycles['S']['F1'] - 1), 'comparator drift')


def exposed(group, count, profile):
    sources = {}

    def read(suffix):
        path = f'graph/eval11/{group.lower()}-{suffix}'
        raw = verified(path, sign.BASE)
        sources[path] = sha(raw)
        return raw

    plan, kernels, text = read('plan.json'), read('kernels.json'), read('packets.tsv')
    prior = parse(read('release.json'))
    frame = parse(plan)
    panel.attach_kernels(frame, kernels)
    require(prior['plan_sha256'] == sha(plan) and prior['packets_sha256'] == sha(text)
            and prior['methods'] == RELEASED, 'different release')
    selected, packets = pricing.bind(frame, text.decode('ascii'), exposed=group)
    rows = pricing.prices(selected, packets, profile, power_cap_w=750, cus=304)
    require(len(rows) == count, 'unexpected exposed roster')
    gaps, changes, routes = [], [], Counter()
    for case, result in rows.items():
        deltas = result['delta_pct']
        exact(result, prior['rows'][case])
        gap = result['fabric']['gap']
        change = deltas[edge.METHOD] - deltas[edge.BASELINE]
        require((gap == 0 and change == 0) or (gap > 0 and change > 0), 'wrong price direction')
        gaps.append(gap)
        changes.append(change)
        routes[result['native_fallback'] or 'profiled'] += 1
    binding = [gap for gap in gaps if gap > 0]
    return dict(complete_plan=len(frame['rows']), additions=len(rows), routes=routes,
                binding=len(binding), fraction=len(binding) / count, median_gap_cycles=median(gaps),
                binding_median_cycles=median(binding) if binding else None, median_change_pp=median(changes),
                max_change_pp=max(changes), prior_exact=prior['methods'], rows_sha256=sha(compact(rows)), sources=sources)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    profile, pins = pricing.inputs()
    panels = {group: exposed(group, count, profile) for group, count in [('L7', 384), ('L8', 1567)]}
    for group, result in panels.items():
        print(group, {key: value for key, value in result.items() if key != 'sources'})
    result = dict(schema='fabric12/replay/1', scope='Descriptive only; exposed forecasts, no outcomes',
                  deployment=False, base=sign.BASE, parent=pricing.PARENT, panels=panels, **pins)
    publish(PATH, encode(result), args.write)


if __name__ == '__main__':
    main()
