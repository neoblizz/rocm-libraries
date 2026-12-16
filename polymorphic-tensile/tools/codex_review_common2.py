#!/usr/bin/env python3
"""Usage: codex_review_common2.py MAG_REV SERVICE_REV [--recovery] [--support] — verify paired scores."""

import argparse
from collections import Counter, defaultdict
import json
import math
import re
from statistics import geometric_mean, mean, median

from codex_review_archive2 import OUT, equal, keyed, metrics, panel
from codex_review_corev3 import strict_json
from codex_review_disjoint import HISTORY
from codex_review_folds import bytes_per, shape
from codex_review_graphrows import Snapshot, exact
from codex_review_library import unique
from codex_review_mag import digest
from codex_review_mag_id import binding, close
from codex_review_mag_score import LEDGER, PRICES, replay
from codex_review_paired import ALIAS
from codex_review_pub3 import introduced
from codex_review_queue import require
from codex_review_streamrows import NAMES
from codex_review_support import partial


ROSTER = OUT + 'common-roster.csv'
LINKS = 'graph/codex/v3-prices.csv'
HASH = '0fba287aab89eb15aab932b66d2f009048088b82d6daa4a77286ad0d18aa8147'
MODELS = ('zero', 'id_anchored', 'id_structure', 'id_gated_anchored', 'p1_loco_anchored',
          'peer_prior', 'peer_identified', 'peer_interval')
TRIALS = {'uso_col_optb_ab', 'uso_col_optb4c_ab'}


def option(base, row, sample):
    source = sample['source']
    action = source['edit']
    parts = 1 if action == 'clamp' else int(action[1:].rstrip('crt'))
    edit = 'add_node(USO,mode=1)'
    if parts > 1:
        edit += f';add_node(SummationSplit,g={parts},GSUC={int(action == "b4c")},GA=2)'
    exact(row, solution=10613, edit=edit, n=2, tags='strict;' + ('runtime_gsu' if action == 'b8rt' else ''))
    exact(source, pin=729, count=2, reference='incumbent')
    repetitions = list(base.lines(source['source']))
    require(len(repetitions) == len({rep['rep'] for rep in repetitions}) == 2, row['mid'])
    for rep in repetitions:
        exact(rep, shape=row['shape'], tokens=row['N'], solution_index=729, strict=1, whole=1)
    field = ('uso1' if parts == 1 else action) + '_mean_pct'
    deltas = [float(rep[field]) for rep in repetitions]
    require(round(median(deltas), 3) == row['observed'], row['mid'])
    equal(sample['y'], geometric_mean(100 + amount for amount in deltas) - 100, row['mid'])
    equal(row['noise_pct'], median(abs(float(rep['null_pct'])) for rep in repetitions), row['mid'])


def pair(base, row, sample):
    item = sample['source']
    require(row['problem'] == shape(item) and row['usable'] and sample['frame'] == 'predecessor', row['mid'])
    exact(item, mt='x'.join(row[key] for key in ('MT0', 'MT1', 'DU')), layout=row['transA'] + row['transB'],
          gsu=row['GSU_inc'] or 1, ws_bytes=row['ws_bpe'] or 4)
    exact(row, layoutA='natural', selection='pinned' if item['pin'] != '-1' else 'heuristic')
    tokens = re.split('/|->', item['dtype'])
    left, right, dest = (NAMES.get(name, name) for name in (tokens * 3 if len(tokens) == 1 else tokens))
    require((left, right) == (row['dtype'], row['dtypeB'] or row['dtype']), row['mid'])
    sources = row['source'].split('; ')
    require(sources[0] == item['source'], row['mid'])
    if item['study'] == 'ws':
        exact(row, solution='ws-cell' + item['cell'])
    elif item['study'] not in TRIALS:
        exact(row, solution='' if item['pin'] == '-1' else item['pin'])
    require(bool(row['base_edit']) == (item['reference'] == 'queue'), row['mid'])
    if sample['family'] == 'stream':
        require(len(sources) == 2 and sources[1] in item['geometry'].split(';') and
                f'dtypes={left}/{right}/{dest}' in row['tags'].split(';'), row['mid'])
        exact(row, bpe_d=bytes_per(item)[2])
        if item['study'] == 'ws':
            queue = f"add_node(StreamK,WA=queue,grid={item['grid']},parts={sample['parts']})"
            steal = 'add_node(WorkQueueStealing)'
            reference = queue if item['reference'] == 'queue' else ''
            action = {'queue': queue, 'steal': queue + ';' + steal, 'steal_increment': steal}[item['edit']]
            exact(row, base_edit=reference, edit=action)
        else:
            exact(row, edit='add_node(StreamK)', base_edit='')
            for field in ('planned_grid', 'final_grid'):
                require(field + '=' + item['grid'] in row['tags'].split(';'), row['mid'])
    else:
        require(len(sources) == 1 and dest == ('f32' if left in ('fp8', 'bf8') else left), row['mid'])
        exact(item, stagger=row['SU'], mapping=row['mapping'], shift=row['shift'])
        if item['study'] in TRIALS:
            option(base, row, sample)
            return
        clamp = 'add_node(USO,mode=1)'
        edits = dict(clamp=(clamp, 'remove_node(StaggerU)'), column=('add_node(USO,mode=2)',),
                     map0=('rewire_edge(StaggerUMapping,wg0)',), map1=('rewire_edge(StaggerUMapping,wg1)',),
                     panel=(clamp + ';add_node(PanelPitchA)',), strip=(clamp + ';add_node(StripA)',),
                     pitch=(clamp + ';add_node(PanelPitchA);add_node(PanelPitchB)',))
        require(row['edit'] in edits[item['edit']], row['mid'])
    edit = row['edit_id']
    origin = edit.rsplit('_', 1)[-1] if edit.startswith('remap_') else ALIAS[edit]
    exact(item, edit='clamp' if origin == 'off' else origin)
    equal(row['observed'], sample['y'], row['mid'], .00051)


def roster(core, peer):
    base = Snapshot(HISTORY)
    require(digest(peer, ROSTER) == HASH and digest(peer, OUT + 'scored.csv') ==
            'e14e4cfbadd5f8f63a624eabbcf61d3651297baa54df49b1cbdf4e541de7ba56', 'peer results')
    independent = panel(peer)
    canonical = base.csv(LEDGER)
    lines = {row['mid']: line for line, row in canonical.items()}
    archived = keyed(base.csv(LINKS).values(), 'key')
    require(len(archived) == 334 and len(lines) == 1026, 'pre-spec support')
    records = {}
    retired = []
    for (key,), link in archived.items():
        mid = link['mid']
        source = canonical[lines[mid]]
        entry = independent[key]['source']
        exact(link, prior_mid=source['mid_a5dd3377f7b'], evidence=entry['source'], family=entry['case'], reference=entry['reference'])
        if mid not in core:
            require(source['exclude'].startswith('singleton arm') and source['n'] == '4+1', mid)
            retired.append(mid)
            continue
        records[key] = mid, 'historical'
    options = keyed([row for row in core.values() if row['edit_id'].startswith('optb_')], 'source', 'edit_id')
    for key, sample in independent.items():
        item = sample['source']
        if item['study'] in TRIALS:
            action = 'optb_run_uso1' if item['edit'] == 'clamp' else 'optb_' + item['edit']
            records[key] = options.pop((item['source'], action))['mid'], 'option-B'
    require(not options and retired == ['m23298ba0c4'] and len(records) == len({mid for mid, _ in records.values()}) == 349,
            'retired or unmatched observations')
    reported = keyed(peer.csv(ROSTER).values(), 'key')
    scored = peer.csv(OUT + 'scored.csv')
    linked = []
    for key, (mid, name) in records.items():
        row, sample = core[mid], independent[key]
        pair(base, row, sample)
        item = sample['source']
        saved = reported.pop((key,))
        exact(scored[int(saved['scored_line'])], key=key)
        exact(saved, panel=name, mid=mid, canonical_line=lines[mid], family=sample['family'], scope=sample['scope'],
              reference=item['reference'], solution=row['solution'], edit_id=row['edit_id'], evidence=item['source'])
        equal(saved['canonical_pct'], row['observed'], key)
        equal(saved['local_pct'], sample['y'], key)
        equal(saved['local_prediction'], sample['prices']['identified'], key)
        prices = {label: row[label] for label in ('id_anchored', 'id_structure', 'id_gated_anchored', 'id_gated_structure',
                                                  'p1_loco_anchored', 'p1_loco_structure')}
        prices.update({'peer_' + label: value for label, value in sample['prices'].items() if label != 'zero'})
        linked.append(dict(mid=mid, key=key, panel=name, family=sample['family'], problem=row['problem'],
                           path=sample['path'], gsu=int(item['gsu']), band=row['rho_band'],
                           scope=sample['scope'], abstain=row['abstain_anchored'], zero=0., canonical=row['observed'],
                           local=float(item['delta_pct']), **prices))
    require(not reported, 'extra roster records')
    return linked


def sensitivity(core, matches):
    indexed = {row['mid']: row for row in panels(matches)['historical-indexed']}
    require(len(indexed) == 330 and len(core) == 893 and indexed.keys() <= core.keys(), 'panel support')
    for name, keys in [('core', core), ('indexed', indexed)]:
        groups = defaultdict(list)
        for mid in keys:
            row = core[mid]
            groups['floor' if row['floor'] else 'no-floor'].append(row)
            if (row['floor'] and row['trainable'] and row['selection'] == 'pinned' and
                    row['solution'].isdigit() and not partial(row)):
                groups['screen'].append(row)
        require(set(groups) == {'floor', 'no-floor', 'screen'}, 'empty support')
        for scope, rows in groups.items():
            print('support', name, scope, len(rows), len({row['problem'] for row in rows}),
                  dict(Counter(row['family'] for row in rows)))
            models = ['id_anchored', 'id_structure', 'id_gated_anchored']
            if name == 'indexed':
                models += ['peer_prior', 'peer_identified']
            for model in models:
                inputs = []
                for row in rows:
                    price = (row if model in row else indexed[row['mid']])[model]
                    floor = float(row['noise_pct']) if row['floor'] else None
                    inputs.append((row['problem'], row['observed'], price, floor))
                table = metrics(inputs)
                hits = sum(abs(price-value) <= floor for _, value, price, floor in inputs if floor is not None)
                zero = sum(abs(value) <= floor for _, value, _, floor in inputs if floor is not None)
                print('sensitivity', name, scope, model,
                      *(round(table[field], 7) for field in ('med_abs_log', 'zero_med_abs_log', 'problem_log', 'problem_zero')),
                      *((hits, zero) if table['n_noise'] else ('-', '-')))


def wins(rows, left, right, observed='canonical'):
    def compare(row):
        def loss(label):
            return abs(math.log1p(row[label]/100) - math.log1p(row[observed]/100))
        difference = loss(left) - loss(right)
        return 'ties' if abs(difference) <= 1e-12 else 'wins' if difference < 0 else 'losses'
    counts = Counter(map(compare, rows))
    return {name: counts[name] for name in ('wins', 'ties', 'losses')}


def summary(rows):
    problems = defaultdict(list)
    for row in rows:
        problems[row['problem']].append(row)
    result = dict(n=len(rows), problems=len(problems))
    for label in MODELS:
        def loss(row):
            return abs(math.log1p(row[label]/100) - math.log1p(row['canonical']/100))
        result[label] = median(map(loss, rows))
        result[label + '_within_1pp'] = mean(abs(row[label] - row['canonical']) <= 1 for row in rows)
        result[label + '_problem'] = median(median(map(loss, group)) for group in problems.values())
        if label.startswith('peer_'):
            result['id_anchored_vs_' + label] = wins(rows, 'id_anchored', label)
        if label in ('zero', 'id_gated_anchored'):
            priced = [loss(row) for row in rows if not row['abstain']]
            result['id_gated_priced_n'] = len(priced)
            result['id_gated_priced' + ('_zero' if label == 'zero' else '')] = median(priced) if priced else None
    return result


def panels(rows):
    historical = [row for row in rows if row['panel'] == 'historical']
    return {'historical-indexed': [row for row in historical if row['scope'] == 'indexed'],
            'historical-all': historical, 'option-B': [row for row in rows if row['panel'] == 'option-B']}


def compare(mag, peer, rows):
    published = strict_json(mag, 'graph-mag-vs-codex-graph-2')
    original = introduced(peer, ROSTER)
    require(published['peer_rev'] == '11e61e5753497c08f2560e0eb0cda5f492752d02', 'peer comparison revision')
    for path in (ROSTER, OUT + 'scored.csv'):
        require(digest(original, path) == digest(peer, path), path)
    require(published['roster_sha256'] == HASH and published['predictions'] == binding(mag, PRICES), 'cross binding')
    expected = {}
    for name, samples in panels(rows).items():
        groups = defaultdict(list)
        for row in samples:
            groups[row['family']].append(row)
        expected[name] = dict(all=summary(samples), families={key: summary(group) for key, group in groups.items()})
        print(name, len(samples), dict(Counter(row['family'] for row in samples)), 'largest label gap pp',
              max(abs(row['local'] - row['canonical']) for row in samples))
        for family, group in [('all', samples), *sorted(groups.items())]:
            if name == 'historical-all' and family != 'all':
                continue
            print(family, 'ID:A vs peer:ID', wins(group, 'id_anchored', 'peer_identified'))
            for label in ('id_anchored', 'id_gated_anchored', 'peer_identified', 'peer_prior'):
                table = metrics([(row['problem'], row['canonical'], row[label], None) for row in group])
                local = median(abs(math.log1p(row[label]/100) - math.log1p(row['local']/100)) for row in group)
                print(label, 'row/local/zero/problem/zero', *(round(value, 7) for value in
                      (table['med_abs_log'], local, table['zero_med_abs_log'], table['problem_log'], table['problem_zero'])))
    close(expected, published['panels'], 'paired scoreboard')
    print('checked 349 bindings and every matched graph-mag score')


def service_scores(mag, peer, rows):
    price_rows = mag.csv(PRICES)
    reported = keyed(peer.csv(OUT + 'peer-rows.csv').values(), 'mid')
    links = keyed(peer.csv(ROSTER).values(), 'mid')
    cohorts = defaultdict(list)
    for row in rows:
        mid = row['mid']
        record = reported.pop((mid,))
        exact(record, **links[mid,], peer_abstain=row['abstain'], band=row['band'])
        exact(price_rows[int(record['peer_line'])], mid=mid)
        for arm in ('structure', 'anchored', 'gated_structure', 'gated_anchored'):
            equal(record['peer_' + arm], row['id_' + arm], mid)
        for axis in ('all', row['family']):
            cohorts[row['panel'], axis].append(row)
        if row['panel'] == 'historical' and row['scope'] == 'indexed':
            for axis in ('all', row['family']):
                cohorts['indexed', axis].append(row)
            cohorts['indexed-mask', 'abstained' if row['abstain'] else 'priced'].append(row)
            if row['family'] == 'removal':
                cohorts['indexed-removal', row['band']].append(row)
            if row['family'] == 'stream':
                cohorts['indexed-stream', row['path']].append(row)
                cohorts['indexed-stream', 'g=1' if row['gsu'] == 1 else 'g>1'].append(row)
    results = keyed(peer.csv(OUT + 'peer-scores.csv').values(), 'panel', 'family', 'model')
    require(not reported and len(results) == 168 and len(cohorts) == 24, 'peer coverage')
    names = dict(zero='zero', prior='peer_prior', identified='peer_identified', peer_structure='id_structure',
                 peer_anchored='id_anchored', peer_gated_structure='id_gated_structure', peer_gated_anchored='id_gated_anchored')
    for (axis, family), group in cohorts.items():
        for label, model in names.items():
            key = axis, family, label
            result = results.pop(key)
            gated = model.startswith('id_gated_')
            table = metrics([(row['problem'], row['canonical'], row[model], None) for row in group])
            alternate = median(abs(math.log1p(row[model]/100) - math.log1p(row['local']/100)) for row in group)
            counts = wins(group, 'peer_identified', model)
            exact(result, n=len(group), problems=table['groups'], abstained=sum(row['abstain'] for row in group) if gated else 0,
                  local_better=counts['wins'], local_tied=counts['ties'], local_worse=counts['losses'])
            for field, value in [('med_abs_log', table['med_abs_log']), ('zero', table['zero_med_abs_log']),
                                 ('problem_log', table['problem_log']), ('problem_zero', table['problem_zero']),
                                 ('rho', None if gated else table['rho']), ('within_1pp', table['within_1pp']),
                                 ('local_reduction_log', alternate)]:
                equal(result[field], value, (key, field))
    require(not results, 'extra peer scores')
    print('checked 349 service bindings and all 168 matched service scores')


def recovery(peer, rows):
    base = Snapshot(HISTORY)
    roster_rows = keyed(peer.csv(ROSTER).values(), 'mid')
    contrasts = keyed(peer.csv(OUT + 'recovery.csv').values(), 'compensation_mid')
    graph = json.loads(peer.text('graph/edits/codex-graph-2-transfer.json'), object_pairs_hook=unique)
    samples = keyed(panels(rows)['option-B'], 'key')
    trials = []
    for (key,), after in samples.items():
        if after['family'] != 'split':
            continue
        stem, action = key.rsplit('/', 1)
        before = samples[stem + '/clamp',]
        mid = after['mid']
        split, trigger = roster_rows[mid,], roster_rows[before['mid'],]
        require(before['problem'] == after['problem'] and before['family'] == 'removal', key)
        exact(trigger, edit_id='optb_run_uso1', evidence=split['evidence'])
        line = contrasts.pop((mid,))
        exact(line, trigger_mid=before['mid'], action='optb_' + action, source=split['evidence'],
              problem='|'.join(after['problem']), split_line=split['scored_line'], trigger_line=trigger['scored_line'])
        ratios = [(100 + float(rep[action + '_mean_pct'])) / (100 + float(rep['uso1_mean_pct']))
                  for rep in base.lines(split['evidence'])]
        require(len(ratios) == 2 and min(ratios) > 0, key)

        def relative(field):
            return 100 * math.expm1(math.log1p(after[field]/100) - math.log1p(before[field]/100))

        labels = dict(canonical_pct=round(relative('canonical'), 3), within_repeat_pct=100 * (geometric_mean(ratios)-1))
        prices = dict(prior_pct=relative('peer_prior'), identified_pct=relative('peer_identified'))
        for field, expected in (labels | prices).items():
            equal(line[field], expected, (mid, field))
        trials.append(dict(problem=after['problem'], zero=0., **labels, **prices))
    require(not contrasts and len(trials) == 12 and len(samples) == 16, 'recovery coverage')
    errors = {}
    for label in ('canonical_pct', 'within_repeat_pct'):
        errors[label] = {}
        for model in ('zero', 'prior_pct', 'identified_pct'):
            result = metrics([(row['problem'], row[label], row[model], None) for row in trials])
            errors[label][model] = round(result['med_abs_log'], 8)
            print('recovery', label, model, 'row/problem', errors[label][model], round(result['problem_log'], 8),
                  'above/better/tied/worse', sum(row[model] > row[label] for row in trials),
                  result['better'], result['equal'], result['worse'])
    close(errors, graph['recovery_pattern']['median_abs_log'], 'service recovery')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('magnitude')
    parser.add_argument('service')
    parser.add_argument('--recovery', action='store_true')
    parser.add_argument('--support', action='store_true')
    args = parser.parse_args()
    magnitude, service = Snapshot(args.magnitude), Snapshot(args.service)
    canonical, _ = replay(magnitude)
    matches = roster(canonical, service)
    compare(magnitude, service, matches)
    service_scores(magnitude, service, matches)
    if args.recovery:
        recovery(service, matches)
    if args.support:
        sensitivity(canonical, matches)
