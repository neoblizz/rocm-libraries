#!/usr/bin/env python3
"""Usage: tools/attr11/cpu.sh python3 -B -m attr11.atlas [--traffic] [--panel L4] [--write]."""

import argparse

from attr11 import diagnostics as stats
from attr11 import asymmetry, mechanisms, released, traffic
from graph_origami.evidence import encode, publish, require
from perfwave9.panel import compact


def rounded(value):
    if isinstance(value, dict):
        return {key: rounded(item) for key, item in value.items()}
    if isinstance(value, list):
        return list(map(rounded, value))
    return round(value, 12) if isinstance(value, float) else value


def save(name, data, write, out=released.OUT):
    path = out / name
    raw = b''.join(map(compact, rounded(data))) if name.endswith('.jsonl') else encode(rounded(data))
    require(len(raw) < 5_000_000, 'oversized export ' + name)
    publish(path, raw, write and not path.exists())


def by_panel(panel, write, traffic_only):
    forecast, labels = released.prices(panel)
    data = stats.bind(panel, forecast, labels)
    peer = traffic.bind(panel, data, forecast)
    if not traffic_only:
        mechanisms.bind(panel, data, forecast)
        if panel == 'L4':
            asymmetry.bind(data, forecast)
    records, main, draws = [], {}, {}
    clocks, profiles, charges, requests = [], [], [], []
    for group, rows in stats.groups(data):
        measured = traffic.summary(rows)
        price = stats.prices(rows)
        if group['dtype'] == 'all':
            cell = group['cell']
            main[cell] = measured
            print(panel, cell, 'EA', measured['n'], '/', len(rows), 'wins', price['wins'],
                  'rho', {key: round(value, 3) if value is not None else None
                          for key, value in measured['requests']['ea_total']['rho'].items()}, flush=True)
            if panel == 'L4':
                draws[cell] = traffic.intervals(rows)
        records.append(dict(**group, traffic=measured, price=price))
        if panel == 'L3':
            requests.append(dict(**group, alignment=traffic.request_alignment(rows)))
        if not traffic_only:
            clocks.append(dict(**group, clock=mechanisms.clocks(rows)))
            profiles.append(dict(**group, **mechanisms.summary(rows)))
            if panel == 'L4' and group['cell'].startswith('GA2/'):
                charges.append(dict(**group, **asymmetry.summary(rows)))
    if draws:
        save('l4-bootstrap.json', dict(seed=stats.SEED, draws=stats.DRAWS, cells=draws), write)
    if peer:
        released.check_add11(main, peer)
        save('l3-requests.jsonl', requests, write)
    save(panel.lower() + '-traffic.jsonl', records, write)
    if not traffic_only:
        save(panel.lower() + '-clocks.jsonl', clocks, write)
        save(panel.lower() + '-mechanisms.jsonl', profiles, write)
        if charges:
            save('l4-ga2.jsonl', charges, write)
    return labels


def run(args):
    cases = []
    for panel in [args.panel] if args.panel else released.PASSES:
        labels = by_panel(panel, args.write, args.traffic)
        cases.extend(labels.values())
    if not args.panel:
        require(len(cases) == len({row['body'] for row in cases}) == len({row['case'] for row in cases}) == 8203
                and sum(row['resolved'] for row in cases) == 8064, 'population drift')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--traffic', action='store_true', help='only traffic and prices; do not require C')
    parser.add_argument('--panel', choices=list(released.PASSES))
    run(parser.parse_args())
