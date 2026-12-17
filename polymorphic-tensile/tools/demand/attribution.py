#!/usr/bin/env python3
"""Usage: python3 -B tools/demand/attribution.py TABLE_SHA [--write]; seal an already published breakdown."""

from collections import Counter
import math
import subprocess
import sys

from guard import HERE, check, encode, read, sha, write
from probe import OUT, ROOT, pinned, revision_time


FROZEN = ROOT / 'graph/edits/codex-demand-freeze.json'
METHODS = ('stock', 'reuse', 'traffic', 'ext', 'demand')
IDENTITY = ('id', 'uid', 'index', 'symbol', 'text', 'problem', 'stratum', 'l2_label')


def decompose(off, on):
    for costs in (off, on):
        check(set(costs) == set(METHODS) and all(type(value) in (float, int) and math.isfinite(value)
              and 0 < value < sys.float_info.max for value in costs.values()), 'invalid price')
        check(costs['demand'] == costs['ext'], 'unidentified demand changed an endpoint')
    cycles = {name: on[name] - off[name] for name in METHODS}
    delta = {name: 100 * cycles[name] / off[name] for name in METHODS}
    delta['zero'] = cycles['zero'] = 0.
    mechanism = dict(reuse=delta['reuse'] - delta['stock'], concentration=delta['traffic'] - delta['reuse'],
                     schedule=delta['ext'] - delta['traffic'], demand=delta['demand'] - delta['ext'])
    difference = delta['ext'] - delta['stock']
    return dict(delta_cycles=cycles, delta_pct=delta, contribution_pp=mechanism,
                ext_minus_stock_pp=difference, ext_specific=difference != 0.)


def projection(frame):
    rows = []
    for row in frame['rows']:
        item = {key: row[key] for key in ('id', 'uid', 'problem', 'stratum', 'refusal')}
        if row['refusal'] is None:
            diff = decompose(row['off']['cycles'], row['on']['cycles'])
            check(encode(diff) == encode({key: row[key] for key in diff}), 'inconsistent forecast')
            item.update({key: diff[key] for key in ('ext_minus_stock_pp', 'ext_specific', 'contribution_pp')})
            item['mechanisms'] = sorted(name for name, amount in diff['contribution_pp'].items() if amount)
        rows.append(item)
    counts = Counter('refused' if row['refusal'] else 'distinct' if row['ext_specific'] else 'same' for row in rows)
    check(encode(dict(counts)) == encode(frame['counts']), 'incorrect forecast counts')
    return dict(schema='demand/attribution/1', gate=frame['gate'], panel=frame['panel'], model=frame['model'],
                forecast_sha256=sha(encode(frame)), units='percentage points of USO delta, sequential switch contrasts',
                order=['stock', '+reuse', '+concentration', '+schedule', '+demand'], counts=counts,
                primary='ext' if counts['distinct'] else 'stock', ext_vs_stock='ext_specific only', rows=rows)


def freeze(attribution_revision):
    revision_time(attribution_revision)
    frame = read(OUT / 'forecast.json')
    table = projection(frame)
    check(encode(table) == pinned(OUT / 'attribution.json', attribution_revision), 'different published table')
    check(sha(pinned(HERE / 'forecast.py', attribution_revision)) == frame['forecast_code_sha256'], 'forecaster')
    panel = read(OUT / 'panel.json')
    check(sha(pinned(OUT / 'panel.json', frame['panel'])) == frame['panel_sha256'] and
          sha(pinned(OUT / 'gate.json', frame['gate'])) == frame['gate_sha256'] and
          frame['mapping'] == frame['panel'] and frame['model'] == panel['native'] and
          frame['mappings_sha256'] == panel['device']['mappings_sha256'], 'unbound forecast')
    subprocess.run(['git', 'merge-base', '--is-ancestor', frame['gate'], attribution_revision], cwd=ROOT, check=True)
    prices = []
    for case, row in zip(panel['rows'], frame['rows'], strict=True):
        check(encode([row[key] for key in IDENTITY]) == encode([case[key] for key in IDENTITY]), 'wrong identity')
        item = dict(id=row['id'], uid=row['uid'], stratum=row['stratum'], refusal=row['refusal'])
        if row['refusal'] is None:
            item['delta_pct'] = {key: row['delta_pct'][key] for key in panel['models']}
            item['ext_specific'] = row['ext_specific']
        prices.append(item)
    evidence = {key: frame[key] for key in ('panel', 'panel_sha256', 'gate', 'gate_sha256', 'model', 'mapping',
                                            'mappings_sha256', 'constants', 'constants_sha256')}
    evidence.update(attribution=attribution_revision, attribution_sha256=sha(encode(table)),
                    forecast='graph/origami/demand/forecast.json', forecast_sha256=table['forecast_sha256'],
                    rules='notes/codex-demand.md:A6,A6b')
    return dict(schema='codex-demand/freeze/1', edit_ops=['add_node(USO,mode=1)', 'clamp StaggerU / mapping / shift'],
                nodes=['USO', 'StaggerU', 'K_START_SPREAD', 'PANEL_REUSE', 'DEMAND', 'CHANNEL_CAMPING', 'LATENCY'],
                edges=['USO1 -> StaggerU=0 -> single K start', 'K start -> per-XCD reuse -> L2 misses -> service',
                       'DEMAND x ROW_HEAD_C -> CHANNEL_CAMPING (unidentified; zero excess)',
                       'service -> MAIN_OVERLAP -> LATENCY'],
                regime='gfx942 scoped FP16 TN; GSU1, static fixed UID; cold price, hot packet test',
                predicted_delta=dict(path='closed graph and packed mapping -> Origami cycles(USO1) - cycles(OFF)',
                                     units=frame['units'], rows=prices), measured_delta=None,
                decision=dict(primary=table['primary'] + '-zero, pooled UID upper 95% bound < 0',
                              demand='identity only', specificity='15 of 20 inactive within floor'), evidence=evidence)


if __name__ == '__main__':
    check(sys.argv[2:] in ([], ['--write']), __doc__)
    result = freeze(sys.argv[1])
    if sys.argv[2:]:
        write(FROZEN, result)
    check(encode(result) == FROZEN.read_bytes(), 'different freeze edit')
    print(result['decision'], sha(encode(result)))
