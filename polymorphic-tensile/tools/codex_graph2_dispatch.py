#!/usr/bin/env python3
"""Usage: python3 tools/codex_graph2_dispatch.py [--check] (post-score falsification, no fitting)."""

import argparse
import math
import re
from collections import defaultdict
from statistics import median

from codex_graph2 import stream_terms
from codex_graph2_archive import ARTIFACTS, joined
from codex_graph2_freeze import OUT, check, publish, records, table
from codex_graph2_identify import admitted, bound, estimate
from codex_graph_evidence import snapshot_bytes


def endpoints(base, edit, launches):
    check(all(0 < service < math.inf for service in (base, edit)) and len(launches) == 2
          and all(isinstance(count, int) and not isinstance(count, bool) and count in (1, 2)
                  for count in launches), 'bad dispatch path')
    return sorted([100 * (edit / base - 1), 100 * (launches[1] / launches[0] - 1)])


def price(base, edit, launches, dispatch):
    return 100 * ((edit + launches[1] * dispatch) / (base + launches[0] * dispatch) - 1)


def launch_counts(cell, mode, kernel, reduction):
    check(mode in ('sk3', 'hybrid_static', 'queue', 'steal', 'steal_increment'), 'unknown CDNA action')
    check(reduction in ('tree', 'parallel'), 'unresolved reduction')
    if mode == 'steal_increment':
        return 'queue', (1, 1)
    alg = 'direct'
    if cell.gsu > 1:
        algorithms = re.findall(r'_GSUA([^_]+)', kernel)
        check(len(algorithms) == 1 and algorithms[0] in ('MB', 'MBSK') and '_AGGSUA0_' in kernel,
              'ambiguous accumulation or adaptive GSUA')
        alg = algorithms[0]
    post = mode in ('sk3', 'hybrid_static') and reduction == 'parallel' and cell.grid >= 2 * cell.tiles
    return alg, (1 + int(alg == 'MB'), 1 + int(post))


def services_only(cell, mode, parts, services):
    terms = stream_terms(cell, mode, services, parts)
    count = 1 + int(mode == 'keep' and cell.gsu > 1)
    return terms['time'] - count * services.dispatch_us, count


def diagnostic():
    services = estimate(*admitted())[0]
    dispatch = services.dispatch_us
    sources = {}
    for number, (point, item, _, prices) in enumerate(joined(), 2):
        if item.case != 'stream':
            continue
        cell, action = item.regime, item.edit
        filename, lines = item.source.split(':')
        if filename not in sources:
            data = bound(filename, ARTIFACTS[filename]) if filename in ARTIFACTS else snapshot_bytes(filename)
            sources[filename] = dict(records(data))
        source = sources[filename][int(re.split('[-,]', lines)[-1])]
        check(source['cell'] == item.cell, 'source cell')
        if item.study == 'ws':
            check(cell.gsu == 1 and source['pair'] == item.detail, 'WS mode')
            kernel, reduction = '', 'tree'
        else:
            arm = dict(sk3='sk3', hybrid_static='sk5_ws', queue='sk4', steal='sk4_ws', steal_increment='sk4_ws')
            check(arm[action] == source['arm'] and source['solution'] == item.pin, 'source arm')
            kernel, reduction = source['inc_kernel'], source['reduction']
        ref, post = ('queue', 'steal') if action == 'steal_increment' else ('keep', action)
        base, old_ref = services_only(cell, ref, point.parts, services)
        edit, old_edit = services_only(cell, post, point.parts, services)
        original = old_ref, old_edit
        alg, conditional = launch_counts(cell, action, kernel, reduction)
        check(abs(price(base, edit, original, dispatch) - prices['identified']) < 1e-7, 'changed freeze')
        result = dict(scored_line=number, frame=point.frame, key=point.key, algorithm=alg,
                      static_reduction=reduction if post in ('sk3', 'hybrid_static') else '',
                      parts=point.parts, gsu=cell.gsu, base_nonlaunch_us=base, edit_nonlaunch_us=edit,
                      measured_pct=item.delta_pct, source_floor_pp=item.noise_pct)
        for model, counts in [('frozen', original), ('conditional', conditional)]:
            lower, upper = endpoints(base, edit, counts)
            gap = max(0, lower - item.delta_pct, item.delta_pct - upper)
            result.update({model + '_' + label: value for label, value in dict(
                ref=counts[0], edit=counts[1], predicted_pct=price(base, edit, counts, dispatch),
                lower_pct=lower, upper_pct=upper, outside_pp=gap, refuted=gap > item.noise_pct).items()})
        yield result


def report(rows):
    panels = defaultdict(list)
    for row in rows:
        for label in ('all', row['algorithm']):
            panels[row['frame'], label].append(row)
    for (frame, label), values in sorted(panels.items()):
        summary = dict(frame=frame, algorithm=label, n=len(values),
                       changed=sum(row['frozen_ref'] != row['conditional_ref'] or
                                   row['frozen_edit'] != row['conditional_edit'] for row in values))
        for model in ('frozen', 'conditional'):
            summary[model + '_refuted'] = sum(row[model + '_refuted'] for row in values)
            summary[model + '_log'] = median(abs(math.log((100 + row[model + '_predicted_pct']) /
                                                          (100 + row['measured_pct']))) for row in values)
        yield summary


def run(verify):
    rows = list(diagnostic())
    check(len(rows) == 150, 'incomplete dispatch panel')
    summary = table(list(report(rows)))
    publish(OUT / 'dispatch.csv', table(rows), verify)
    publish(OUT / 'dispatch-summary.csv', summary, verify)
    print(summary, end='')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    run(parser.parse_args().check)
