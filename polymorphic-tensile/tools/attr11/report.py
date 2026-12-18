#!/usr/bin/env python3
"""Usage: tools/attr11/cpu.sh python3 -B -m attr11.report [--panel L4 | --write]."""

import argparse
from collections import Counter, defaultdict

from attr11 import mechanisms, released
from attr11.atlas import save
from graph_origami.evidence import parse, require, sha, verified


def table(panel, name):
    path = released.OUT / f'{panel.lower()}-{name}.jsonl'
    return list(map(parse, path.read_bytes().splitlines()))


def sign_counts(sign):
    bill, traffic = sign['bill'], sign['traffic']['ea_total']
    return Counter(n=sign['n'], profile=sign['profile_n'], same_sign=sign['matching'],
                   profile_gains=sign['profile_gains'],
                   main_not_faster_on_profile_gain=sign['main_not_faster_on_profile_gain'],
                   less_work=bill['work']['negative'], better_service=bill['service']['negative'],
                   faster_main=bill['main']['negative'], post_saved=bill['post']['negative'],
                   ea_pairs=traffic['n'], fewer_requests=traffic['negative'])


def count_support(traffic, price, clock, profile):
    changes = traffic.get('change', {})
    primary = clock['primary']
    return Counter(bodies=price['n'], resolved=price['resolved'], wins=price['wins'], requests=traffic['n'],
                   with_width_passes=price['n'] if changes else 0, read_bytes=changes.get('read_change', {}).get('n', 0),
                   write_bytes=changes.get('write_change', {}).get('n', 0), both_bytes=changes.get('full_change', {}).get('n', 0),
                   profile=profile['bill']['n'], profile_six=profile['bill_six']['n'], split=profile['split']['n'],
                   clock_S=primary['S']['n'], clock_T=primary['T']['n'], clock_pair=primary['pair']['n'],
                   clock_six=clock['all_six']['pair']['n'])


def summary(traffic, price, clock, profile, signs, align):
    pair = clock['primary']['pair']['methods']
    require(align is not None or 'pressure' in traffic, 'missing read alignment')
    align = align if align is not None else traffic['pressure']
    support = count_support(traffic, price, clock, profile)
    require(sum(group['profile_n'] for group in signs.values()) == support['profile']
            and signs['win']['matching'] == signs['win']['profile_gains']
            and signs['win']['n'] == support['wins'] and signs['loss']['n'] == price['always_slower']
            and signs['unresolved']['n'] + price['resolved'] == price['n'], 'sign denominators')
    outcomes = {key: dict(counts=sign_counts(sign),
                          median={field: sign['bill'][field]['median'] for field in mechanisms.MAIN},
                          ea_median=sign['traffic']['ea_total']['median']) for key, sign in signs.items()}
    return dict(counts=support, pressure_active=traffic['active'],
                median_observed_log=price['methods']['F0']['measured'],
                median_abs_log_error={key: method['abs_gap'] for key, method in price['methods'].items()},
                rho_input_main={key: align[key]['rho'] for key in ('S', 'T', 'change')},
                ea=traffic['requests']['ea_total'],
                measured_ghz={key: pair['F0'][key]['measured'] for key in ('S', 'T', 'change')},
                clocks={key: dict(level_error=entry['both']['abs_gap'], change_error=entry['change']['abs_gap'],
                                  rho_change=entry['change']['rho'],
                                  **{axis: entry[axis]['predicted'] for axis in ('S', 'T', 'change')})
                        for key, entry in pair.items()},
                profile_mean={key: profile['bill'][key]['mean'] for key in mechanisms.MAIN}, signs=outcomes)


def by_panel(panel, plan, score):
    labels = ('panel', 'cell', 'dtype', 'bodies')
    traffic, clocks, profiles = [table(panel, name) for name in ('traffic', 'clocks', 'mechanisms')]
    requests = table(panel, 'requests') if panel == 'L3' else [None] * len(traffic)
    totals, partition, cells = Counter(), defaultdict(Counter), {}
    records = zip(traffic, clocks, profiles, requests, strict=True)
    for line, (record, clock, profile, extra) in enumerate(records, 1):
        require(record['panel'] == panel and all(record[key] == other[key] for key in labels
                for other in (clock, profile, extra) if other), 'unaligned dtype rows')
        cell, dtype = record['cell'], record['dtype']
        align = extra['alignment'] if extra else None
        if extra:
            require(align['cases_sha256'] == record['traffic']['cases_sha256'], 'different L3 pairs')
        result = summary(record['traffic'], record['price'], clock['clock'], profile['profile'], profile['signs'], align)
        require(record['bodies'] == result['counts']['bodies'] == clock['clock']['n'], 'inconsistent population')
        if dtype != 'all':
            require(dtype not in cells[cell]['lines'], 'duplicate dtype')
            cells[cell]['lines'][dtype] = line
            partition[cell].update(result['counts'])
            continue
        prior = score['directions'][f'{panel}/{cell}']
        require(cell not in cells and record['bodies'] == plan['groups'][cell] and
                all(prior[key] == result['counts'][key] for key in ('bodies', 'resolved', 'wins')), 'cell counts')
        cells[cell] = dict(lines={'all': line}, **result)
        totals.update(result['counts'])
    require(totals['bodies'] == plan['bodies'] and partition.keys() == cells.keys()
            and all(partition[cell] == row['counts'] for cell, row in cells.items()), 'dtype partition')
    print(panel, 'cells', len(cells), 'dtypes', len(traffic) - len(cells), dict(totals))
    return dict(counts=totals, cells=cells)


def build(args):
    frozen = verified(released.FORECAST, released.PIN)
    score = parse((released.OUT / 'scorecard.json').read_bytes())
    require(score['forecast'] == sha(frozen), 'scorecard pin')
    plan = parse(frozen)['predicted_delta']
    panels, totals, counts = {}, Counter(), defaultdict(lambda: defaultdict(Counter))
    for panel in [args.panel] if args.panel else released.PASSES:
        panels[panel] = by_panel(panel, plan[panel], score)
        totals.update(panels[panel]['counts'])
        for cell, record in panels[panel]['cells'].items():
            for key, sign in record['signs'].items():
                counts[cell][key].update(sign['counts'])
    if args.panel:
        return
    require(totals['bodies'] == 8203 and totals['with_width_passes'] == 6203
            and totals['resolved'] == 8064 and totals['wins'] == score['totals']['all']['wins'], 'total support')
    save('atlas.json', dict(schema='attr11/atlas/1', forecast=sha(frozen), panels=panels, counts=totals,
                            sign_counts=counts, units='README.md; L3 request ranks only; no pooled estimates',
                            lines='1-based in aligned traffic, clocks, mechanisms and L3 requests JSONL'), args.write)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--write', action='store_true')
    mode.add_argument('--panel', choices=list(released.PASSES), help='audit one panel, no publication')
    build(parser.parse_args())
