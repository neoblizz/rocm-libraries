#!/usr/bin/env python3
"""Usage: tools/attr11/cpu.sh python3 -B -m attr11.report [--panel L4 | --write]."""

import argparse
from collections import Counter, defaultdict

from attr11 import diagnostics, mechanisms, released, traffic as fabric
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


def confirmed_wins(rows):
    """Partition first-pass wins by the observed signs of the additive profile terms."""
    counts = Counter(no_profile=0, discordant=0, needs_post=0, work_only=0, service_only=0, both_better=0,
                     confirmed_r=0, confirmed_less_ea=0, confirmed_split=0, confirmed_faster_clock=0,
                     confirmed_better_duty=0)
    for row in rows:
        if row['category'] != 'win':
            continue
        if 'bill_full' not in row:
            counts['no_profile'] += 1
            continue
        if row['bill_full'] >= 0:
            counts['discordant'] += 1
            continue
        if row['bill_main'] >= 0:
            require(row['bill_post'] < 0, 'full gain without main or post saving')
            counts['needs_post'] += 1
        else:
            work, service = row['bill_work'] < 0, row['bill_service'] < 0
            require(work or service, 'main gain without work or service saving')
            counts['both_better' if work and service else 'work_only' if work else 'service_only'] += 1
        if 'ea_total' in row:
            counts['confirmed_r'] += 1
            counts['confirmed_less_ea'] += row['ea_total'] < 0
        if 'split_clock' in row:
            counts['confirmed_split'] += 1
            counts['confirmed_faster_clock'] += row['split_clock'] < 0
            counts['confirmed_better_duty'] += row['split_duty'] < 0
    return counts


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
    forecast, timing = released.prices(panel)
    bodies = diagnostics.bind(panel, forecast, timing)
    mechanisms.bind(panel, bodies, forecast)
    fabric.bind(panel, bodies, forecast)
    groups = diagnostics.groups(bodies)
    traffic, clocks, profiles = [table(panel, name) for name in ('traffic', 'clocks', 'mechanisms')]
    requests = table(panel, 'requests') if panel == 'L3' else [None] * len(traffic)
    return partition_cells(panel, plan, score['directions'], groups, traffic, clocks, profiles, requests)


def partition_cells(panel, plan, directions, groups, traffic, clocks, profiles, requests):
    labels = ('panel', 'cell', 'dtype', 'bodies')
    totals, partition, cells = Counter(), defaultdict(Counter), {}
    records = zip(traffic, clocks, profiles, requests, groups, strict=True)
    for line, (record, clock, profile, extra, (group, rows)) in enumerate(records, 1):
        require(record['panel'] == panel and all(record[key] == other[key] for key in labels
                for other in (clock, profile, extra, group) if other), 'unaligned dtype rows')
        cell, dtype = record['cell'], record['dtype']
        align = extra['alignment'] if extra else None
        if extra:
            require(align['cases_sha256'] == record['traffic']['cases_sha256'], 'different L3 pairs')
        result = summary(record['traffic'], record['price'], clock['clock'], profile['profile'], profile['signs'], align)
        require(record['bodies'] == result['counts']['bodies'] == clock['clock']['n'], 'inconsistent population')
        wins = result['signs']['win']['counts']
        wins.update(confirmed_wins(rows))
        require(wins['same_sign'] == sum(wins[key] for key in ('needs_post', 'work_only', 'service_only', 'both_better'))
                and wins['same_sign'] + wins['discordant'] + wins['no_profile'] == wins['n']
                and wins['needs_post'] == wins['main_not_faster_on_profile_gain'], 'profile win partition')
        if dtype != 'all':
            require(dtype not in cells[cell]['lines'], 'duplicate dtype')
            cells[cell]['lines'][dtype] = line
            if wins['n']:
                cells[cell]['winners'][dtype] = wins
            partition[cell].update(result['counts'])
            continue
        prior = directions[f'{panel}/{cell}']
        require(cell not in cells and record['bodies'] == plan['groups'][cell] and
                all(prior[key] == result['counts'][key] for key in ('bodies', 'resolved', 'wins')), 'cell counts')
        cells[cell] = dict(lines={'all': line}, winners={}, **result)
        totals.update(result['counts'])
    require(totals['bodies'] == plan['bodies'] and partition.keys() == cells.keys()
            and all(partition[cell] == row['counts'] for cell, row in cells.items()), 'dtype partition')
    for row in cells.values():
        require(sum(row['winners'].values(), Counter()) == row['signs']['win']['counts'], 'dtype wins')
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
