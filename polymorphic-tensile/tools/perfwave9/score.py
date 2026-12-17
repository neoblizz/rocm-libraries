#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m perfwave9.score dp|sk|c|d A|B|both|C|D [--write]"""

import argparse
from collections import Counter, defaultdict
import csv
import io
import math
from statistics import median

from graph_origami.evidence import encode, parse, require, sha, unique
from graph_origami.score import spearman
from perfwave9.inventory import OUT
from perfwave9.panel import compact, save
from perfwave9.protocol import BLOCKS, PANELS, plan
from perfwave9.trace import decode, trace_path
from perfwave9.worker import BLIND_LANES, digest, filenames
from splitx.score import paired


METHODS = ('stock', 'ext', 'zero')


def measure(samples, *, reverse=False):
    events, hosts = samples
    require(len(events) == len(hosts) == 4 * BLOCKS, 'missing samples')
    blocks = []
    for block in range(BLOCKS):
        first, second, third, fourth = events[4 * block:4 * block + 4]
        sides = [[first, fourth], [second, third]]
        blocks.append(sides[::-1] if bool(block % 2) != reverse else sides)
    result = paired(blocks, [host / event for host, event in zip(hosts, events)])
    del result['ratios']
    return result


def log_ratio(value):
    return math.log1p(value / 100.)


def contrasts(lane, mode):
    require(mode == lane.upper() if lane in BLIND_LANES else mode in ('A', 'B', 'both'),
            'cannot mix registration frames')
    jobs_path, prices_path, freeze_path = filenames(lane)
    jobs = parse(jobs_path.read_bytes())
    prices = parse(prices_path.read_bytes())
    freeze = parse(freeze_path.read_bytes())
    cohort = lane.upper() if lane in BLIND_LANES else 'AB'
    panel_sha = PANELS[cohort]
    require(tuple(prices['ordered_methods']) == METHODS and prices['plan_sha256'] == panel_sha
            and jobs['plan_sha256'] == freeze['plan_sha256'] == panel_sha and freeze['lane'] == lane
            and digest(prices_path) == jobs['price_sha256'] == freeze['price_sha256'], 'not the frozen predictor')
    panel = unique((row['id'], row) for row in plan(cohort)['rows'])
    records, logical, provenance = [], defaultdict(list), {}
    for tranche in ('AB' if mode == 'both' else mode):
        path = trace_path(lane, tranche)
        raw = path.read_bytes()
        provenance[tranche] = sha(raw)
        evidence = parse(raw)
        require(evidence['jobs_sha256'] == digest(jobs_path) and evidence['start']['freeze'] == digest(freeze_path)
                and evidence['start']['lane'] == lane and evidence['start']['prices'] == digest(prices_path)
                and evidence['start']['mode'] == tranche and set(freeze['admit'][tranche]) == evidence['rows'].keys(),
                'unregistered timing rows')
        for case, timing in evidence['rows'].items():
            row = panel[case]
            job = jobs['jobs'][case]
            quote = prices['rows'][case]
            identity, arms, required = decode(job['command'])
            require(identity == case and job['tranche'] == tranche and arms.keys() == timing['gates'].keys()
                    and set(required) == timing['pairs'].keys() and not timing['failed'], 'missing pair or gate')
            physical = {pair: measure(samples) for pair, samples in timing['pairs'].items()}
            labels = defaultdict(list)
            for edit, links in job['pairs'].items():
                for name, pair in links.items():
                    if pair:
                        labels[pair].append(edit + '.' + name)
                        result = physical[pair]
                        delta = quote['delta_pct'][edit][name]
                        require(result.setdefault('prices', delta) == delta and delta[-1] == 0,
                                f'{case} {pair}: different prices on shared measurement')
                        result['r'] = log_ratio(result['observed']) - log_ratio(delta[1])
                logical[edit].append(dict(row=row, action=job['action'][edit], gpu=timing['gpu'],
                                          queue_parts=quote['split']['Q'] if lane == 'sk' else None,
                                          **{name: physical[pair] if pair else None for name, pair in links.items()}))
            require(labels.keys() == physical.keys(), 'untagged probe')
            for pair, result in physical.items():
                if lane != 'sk':
                    split = [row['parts'] if arm in 'GHTU' else row['natural'] for arm in pair]
                else:
                    split = [quote['split'][arm] for arm in pair]
                records.append(dict(case=case, uid=row['uid'], pair=pair, labels=labels[pair], tranche=tranche,
                                    gpu=timing['gpu'], tiles=row['tiles'], ga=row['ga'], novel_macro=row['novel_macro'],
                                    g=split, workspace_bytes=[int(arms[arm][1]) for arm in pair],
                                    ext_cycles=[quote['cycles'][arm][1] for arm in pair], **result))
    return logical, records, provenance


def fraction(numerator, denominator):
    return numerator / denominator if denominator else None


def med(values):
    data = list(values)
    return median(data) if data else None


def evaluation(rows, name, *, methods=METHODS):
    entries = [row[name] for row in rows if row.get(name)]
    resolved = [item for item in entries if abs(item['observed']) > item['floor']]
    observed = [item['observed'] for item in entries]
    summary = dict(n=len(entries), resolved=len(resolved), fraction=fraction(len(resolved), len(entries)),
                   size=sum(abs(item['observed']) > 2 * item['floor'] for item in entries),
                   sensitivity=sum(abs(item['observed']) > max(item['floor'], item['sd_pp']) for item in entries),
                   observed_pct=med(observed), floor_pp=med(item['floor'] for item in entries),
                   sd_pp=med(item['sd_pp'] for item in entries), median_r=med(item['r'] for item in entries),
                   actual_losses=sum(item['observed'] > 0 for item in resolved),
                   host_limited=sum(item['host_at_least_event'] > 0 for item in entries))
    for index, method in enumerate(methods):
        forecast = [item['prices'][index] for item in entries]
        hits = sum(item['observed'] * item['prices'][index] > 0 for item in resolved)
        votes = sum(item['prices'][index] != 0 for item in resolved)
        summary[method] = dict(hits=hits, sign=fraction(hits, len(resolved)), directional=votes,
                               conditional=fraction(hits, votes),
                               sign_all=fraction(sum(item['observed'] * item['prices'][index] > 0 for item in entries),
                                                 len(entries)),
                               spearman=spearman(forecast, observed), predicted_pct=med(forecast),
                               error=med(abs(log_ratio(item['observed']) - log_ratio(item['prices'][index]))
                                         for item in entries),
                               within=sum(abs(item['observed'] - item['prices'][index]) <= item['floor']
                                          for item in entries),
                               optimistic=sum(item['observed'] - item['prices'][index] > item['floor'] for item in entries))
    return summary


def recovery(rows):
    proposed = [row for row in rows if row['action'] == 'propose']
    comparable = [row for row in proposed if row.get('repaired') and row.get('edit')]
    successful = [row for row in comparable if row['repaired']['observed'] <= row['repaired']['floor']]
    losses = [row for row in comparable if row['edit']['observed'] > row['edit']['floor']]
    rescues = [row for row in losses if row['repaired']['observed'] <= row['repaired']['floor']]
    return dict(proposals=len(proposed), compared=len(comparable), hits=len(successful),
                hit_rate=fraction(len(successful), len(comparable)), losses=len(losses),
                rescues=len(rescues), rescue_rate=fraction(len(rescues), len(losses)),
                parity=sum(abs(row['repaired']['observed']) <= row['repaired']['floor'] for row in comparable),
                verified_gain=sum(bool(row.get('incremental')) and row['incremental']['observed'] <
                                  -row['incremental']['floor'] for row in rescues))


def assess(rows, edit):
    primary = evaluation(rows, 'edit')
    if edit in ('gsu', 'gsu_strict'):
        primary['auto_vote'] = fraction(primary['actual_losses'], primary['resolved'])
    return dict(rows=len(rows), no_ops=len(rows) - primary['n'], action=Counter(row['action'] for row in rows),
                primary=primary, recovery=recovery(rows), repaired=evaluation(rows, 'repaired'),
                incremental=evaluation(rows, 'incremental'))


def groups(rows):
    cuts = defaultdict(list)
    for item in rows:
        row = item['row']
        dtype = row['cell']['dtype']
        tags = dict(dtype=dtype, layout=row['layout'], input_output=dtype + '/' + row['out'],
                    band=row['band'], input_layout=dtype + '/' + row['layout'], size=row['size_class'],
                    macro=row['macro'], ga=f"GA{row['ga']}", natural=str(row['natural']),
                    ga_split=f"GA{row['ga']}/" + ('g1' if row['natural'] == 1 else 'g>1'),
                    grid='full' if row['tiles'] >= 304 else 'under', gpu=str(item['gpu']),
                    novelty='new' if row['novel_macro'] else 'seen', starts='multi' if row['starts'] > 1 else 'one')
        if item.get('queue_parts'):
            tags['queue'] = 'whole' if item['queue_parts'] == 1 else 'split'
        for name, value in tags.items():
            cuts[name, value].append(item)
    return cuts


def stratum(edit, cut, value, rows):
    metrics = evaluation(rows, 'edit')
    result = dict(edit=edit, cut=cut, stratum=value, rows=len(rows))
    for name in ('n', 'resolved', 'fraction', 'observed_pct', 'floor_pp', 'median_r', 'actual_losses'):
        result[name] = metrics[name]
    for method in METHODS:
        for name in ('sign', 'conditional', 'sign_all', 'spearman', 'error', 'within'):
            result[method + '_' + name] = metrics[method][name]
    result.update(recovery(rows))
    return result


def table(rows):
    stream = io.StringIO()
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]), delimiter='\t', lineterminator='\n')
    writer.writeheader()
    for row in rows:
        writer.writerow({key: format(value, '.9g') if isinstance(value, float) else value for key, value in row.items()})
    return stream.getvalue().encode()


def score(lane, mode, write):
    logical, records, provenance = contrasts(lane, mode)
    destinations = {}
    prefix = lane + '-' + mode
    if mode != 'both':
        destinations[prefix + '-pairs.jsonl'] = b''.join(map(compact, records))
    summary = dict(schema='perfwave9/score/1', lane=lane, mode=mode, traces=provenance,
                   measured_pairs=len(records), methods=METHODS,
                   plan_sha256=PANELS[mode if lane in BLIND_LANES else 'AB'], edits={})
    if lane in BLIND_LANES:
        refused = parse(filenames(lane)[2].read_bytes())['exclusions']
        summary.update(submitted=len(plan(mode)['rows']), abstentions=refused)
    if lane == 'sk':
        frame = plan()['rows']
        tranches = parse((OUT / 'tranches.json').read_bytes())
        submitted = set(tranches[mode]) if mode != 'both' else {row['id'] for row in frame}
        refused = set(parse((OUT / 'sk-registry.json').read_bytes())['refused']) & submitted
        excluded = groups([dict(row=row, gpu='unassigned') for row in frame if row['id'] in refused])
        summary.update(submitted=len(submitted), abstentions=sorted(refused))
    strata = []
    for edit, rows in sorted(logical.items()):
        by_group = groups(rows)
        result = summary['edits'][edit] = {cut: assess(selected, edit) for cut, selected in
                [('all', rows), ('new', by_group['novelty', 'new'])]}
        if lane == 'sk':
            require({row['row']['id'] for row in rows} == submitted - refused, 'queue attrition mismatch')
            for cut, detail in result.items():
                abstentions = len(refused) if cut == 'all' else len(excluded['novelty', 'new'])
                total = detail['rows'] + abstentions
                primary = detail['primary']
                detail.update(submitted=total, abstentions=abstentions, timed_fraction=detail['rows'] / total,
                              resolved_per_submitted=primary['resolved'] / total,
                              hits_per_submitted={key: primary[key]['hits'] / total for key in METHODS})
        for cut, data in result.items():
            metrics, repair = data['primary'], data['recovery']
            print(edit, cut, *(metrics[key] for key in ('n', 'resolved')), metrics['ext']['hits'],
                  *(round(value, 5) if value is not None else '-' for value in
                    (metrics['ext']['spearman'], metrics['ext']['error'], metrics['zero']['error'])),
                  repair['hits'], '/', repair['compared'], 'rescues', repair['rescues'], '/', repair['losses'])
        if mode == 'both' or lane in BLIND_LANES:
            for key, selected in sorted(by_group.items()):
                group = stratum(edit, *key, selected)
                if lane == 'sk':
                    total = len(selected) + len(excluded[key])
                    group.update(submitted=total, abstentions=len(excluded[key]),
                                 resolved_per_submitted=group['resolved'] / total)
                strata.append(group)
    if strata:
        destinations[prefix + '-strata.tsv'] = table(strata)
    summary['artifacts'] = {name: sha(data) for name, data in destinations.items()}
    destinations[prefix + '-score.json'] = encode(summary)
    for name, data in destinations.items():
        require(len(data) < 5_000_000, 'oversized metrics')
        save(OUT / name, data, write)
    return summary


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('lane', choices=('dp', 'sk', 'c', 'd'))
    parser.add_argument('mode', choices=('A', 'B', 'both', 'C', 'D'))
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    score(args.lane, args.mode, args.write)
