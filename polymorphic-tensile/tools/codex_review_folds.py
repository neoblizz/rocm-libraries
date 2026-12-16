#!/usr/bin/env python3
"""Usage: codex_review_folds.py REV. CPU reproduction of frozen historical scores only."""

import argparse
from collections import Counter, defaultdict
import json
from math import ceil, comb, exp, expm1, gcd, log, log1p, log2, prod
import re
from statistics import mean, median

from codex_review_baselines import spearman
from codex_review_graphrows import PREFIX, Snapshot, audit, exact, match
from codex_review_queue import require


TERMS = 'pressure reuse locality traffic critical tickets'.split()


def shape(row):
    return tuple(row[name] for name in ('arch', 'rows', 'cols', 'depth', 'batch'))


def geometry(row):
    height, width, step = map(int, row['mt'].split('x'))
    return (ceil(int(row['rows']) / height), ceil(int(row['cols']) / width),
            ceil(int(row['depth']) / step), int(row['cu']))


def partitions(row):
    across, down, iterations, units = geometry(row)
    fill = across * down * int(row['batch']) / units
    occupancy = ['under', 'one-to-four', 'four-plus'][(fill >= 1) + (fill >= 4)]
    depth = ['short', 'medium', 'long'][(iterations > 16) + (iterations > 64)]
    size = int(row['cols'])
    token = (['small', 'transition', 'large'][(size >= 256) + (size >= 1024)]
             if row['arch'] == 'gfx1201' else 'not-token')
    return dict(case=row['case'], occupancy=occupancy, depth=depth, token=token,
                joint=f'{occupancy}:{depth}:{token}')


def bytes_per(row):
    sizes = dict(f8=1, f8n=1, bf8=1, bf8n=1, i8=1, bf16=2, f16=2, i32=4, f32=4,
                 f64=8, c32=8, c64=16)
    types = re.split('/|->', row['dtype'])
    return [sizes[name] for name in (types * 3 if len(types) == 1 else types)]


def cdna(row, edit):
    across, down, iterations, units = geometry(row)
    height, width, step = map(int, row['mt'].split('x'))
    left, right, dest = bytes_per(row)
    tiles = across * down * int(row['batch'])
    owned = edit == 'original'
    queue = edit in ('queue', 'steal')
    workers = tiles * int(row['gsu']) if owned else int(row['grid'])
    if queue and workers < tiles:
        serialized = ceil(tiles / min(units, workers)) * iterations
        parts = 1
    else:
        serialized = ceil(workers / units) * ceil(iterations * tiles / workers)
        parts = ceil(workers / tiles) if workers >= tiles else 1 + bool(tiles % workers)
    stages = 0 if parts == 1 else parts + 1 if owned or queue else 2 * ceil(log2(parts))
    service = step * serialized * (height * left + width * right)
    service += ceil(tiles / units) * height * width * (dest + stages * int(row['ws_bytes']))
    requests = (ceil(parts * tiles / 8) + (1 + (edit == 'steal')) * ceil(workers / 8)) if queue else 0
    return 0, 0, 0, 0, log(service), log1p(128 * requests / service)


def starts(row, axis, shift):
    count = int(row['stagger'])
    depth = int(row['depth']) // int(row['mt'].split('x')[2]) // int(row['gsu'])
    limit = depth >> shift
    maximum = 1 << (max(1, limit).bit_length() - 1)
    return max(1, min(count, geometry(row)[axis], maximum))


def rdna(row, edit):
    exact(row, arch='gfx1201', layout='TN', batch=1)
    rows, cols, depth = (int(row[key]) for key in ('rows', 'cols', 'depth'))
    across, down, iterations, units = geometry(row)
    height, width, step = map(int, row['mt'].split('x'))
    left, right, dest = bytes_per(row)
    sizes = (rows * depth * left, cols * depth * right)
    total = sum(sizes) + rows * cols * dest
    action, _, pack = edit.partition('+')
    axis = {'map0': 0, 'column': 0, 'map1': 1}.get(action, int(row['mapping']))
    shift = int(action[-1]) if action.startswith('shift') else int(row['shift'])
    padded = action in ('pitch', 'panel', 'strip')
    split = int(re.match(r'b(\d+)', action)[1]) if action.startswith('b') else 1
    disabled = padded or split > 1 or action == 'clamp' or (action == 'extent_rule' and cols > 16)
    span = 1 if disabled else starts(row, axis, shift)
    pressure = 0
    for side, (extent, tile, word, opposite) in enumerate(((across, height, left, down),
                                                           (down, width, right, across))):
        stride = depth * word + 256 * (side == 1 and action == 'pitch')
        tile_bytes = stride * tile + 256 * (side == 0 and padded)
        offset = (step << shift) * word if axis == side else 0
        part_bytes = step * word * (ceil(iterations / split) if action == 'b4c' else 1)
        bins = Counter(((index * tile_bytes + (index % span) * offset + part * part_bytes) // 256) % 16
                       for index in range(min(units, extent)) for part in range(split))
        pairs = comb(sum(bins.values()), 2)
        same = sum(comb(frequency, 2) for frequency in bins.values()) / max(1, pairs)
        pressure += sizes[side] / total * (gcd(stride, 4096) / 4096) * same / opposite
    shared = sizes[1 - axis]
    reuse = shared / total * min(1, (span - 1) * shared / 2**26) / ceil(across * down / units)
    extra = (across - ceil(across / 16)) * 4096 if padded else 0
    extra += 256 * (cols - 1) if action == 'pitch' else 0
    extra -= sizes[0] / iterations if action == 'strip' else 0
    transfer = 2 * sum(size for key, size in zip('AB', sizes) if key in pack)
    transfer += 2 * rows * cols * int(row['ws_bytes']) * split if split > 1 else 0
    return pressure, log1p(reuse), log1p(extra / total), log1p(transfer / total), 0, 0


def contrast(row):
    edit = row['edit']
    if row['arch'] != 'gfx1201':
        before, after = ('queue', 'steal') if edit == 'steal_increment' else ('original', edit)
        ref, new = cdna(row, before), cdna(row, after)
    else:
        ref = rdna(row, 'original')
        if edit.startswith('su0_'):
            alternative = dict(row, mt=row['alternative_mt'])
            def work(item):
                across, down, iterations, units = geometry(item)
                return ceil(across * down / units) * prod(map(int, item['mt'].split('x'))) * iterations
            new = (*rdna(alternative, 'clamp')[:4], log(work(alternative) / work(row)), 0)
        else:
            new = rdna(row, edit)
    return tuple(target - base for target, base in zip(new, ref, strict=True))


def predict(terms, scale):
    return 100 * expm1(sum(terms[1:], terms[0] * scale))


def metrics(held, data, observed, predicted):
    actual = [observed[key] for key in held]
    residual = [abs(log((100 + obs) / (100 + pred))) for obs, pred in zip(actual, predicted, strict=True)]
    gaps = [abs(obs - pred) for obs, pred in zip(actual, predicted)]
    noise = [gap <= float(data[key]['noise_pct']) for key, gap in zip(held, gaps) if data[key]['noise_pct']]
    rho = None if min(len(set(actual)), len(set(predicted))) < 2 else spearman(list(zip(actual, predicted)))
    return dict(n=len(held), groups=len({shape(data[key]) for key in held}), rho=rho,
                med_abs_log=median(residual), factor=exp(median(residual)), within_noise=mean(noise) if noise else None,
                n_noise=len(noise), within_1pp=mean(gap <= 1 for gap in gaps),
                zero_med_abs_log=median(abs(log1p(value / 100)) for value in actual),
                zero_within_1pp=mean(abs(value) <= 1 for value in actual))


def indexed(snapshot, table, fields):
    rows = snapshot.csv(PREFIX + table + '.csv')
    result = {'/'.join(item[name] for name in fields.split()): item for item in rows.values()}
    require(len(result) == len(rows), 'duplicate ' + table + ' key')
    return result


def folds(snapshot, data, observed, terms, replay=None):
    splits = defaultdict(list)
    for key, row in data.items():
        if row['scope'] in ('test', 'intent'):
            for axis, label in partitions(row).items():
                splits[axis, label].append(key)
        elif row['scope'] in ('history', 'repeat') and row['alternative_mt']:
            splits['case', row['case']].append(key)
    scores = indexed(snapshot, 'folds', 'axis fold model')
    predictions = indexed(snapshot, 'predictions', 'key')
    calibrators = [key for key, row in data.items() if row['scope'] == 'test'
                   and row['study'] == 'r2' and row['edit'] == 'clamp']
    require(len(calibrators) == 168, 'calibration frame')
    scales = {}
    for (axis, label), held in sorted(splits.items()):
        excluded = {shape(data[key]) for key in held}
        train = [key for key in calibrators if shape(data[key]) not in excluded]
        require(all(partitions(data[key])[axis] != label for key in train), (axis, label))
        require(not {data[key]['source'] for key in train}.intersection(data[key]['source'] for key in held), label)
        norm = sum(terms[key][0] ** 2 for key in train)
        cross = sum(terms[key][0] * (log1p(observed[key] / 100) - sum(terms[key][1:])) for key in train)
        fitted = max(0, min(1, cross / norm)) if norm else .5
        if replay is not None:
            replay[axis, label] = (fitted, train)
        for model, scale in [('no-fit', .5), ('purged', fitted)]:
            frame = scores.pop(f'{axis}/{label}/{model}')
            predicted = [predict(terms[key], scale) for key in held]
            values = metrics(held, data, observed, predicted)
            match(frame, train_n=len(train) if model == 'purged' else 0, exposure=scale, **values)
        if axis == 'case':
            scales[label] = fitted
            for key in held:
                row, record = data[key], predictions.pop(key)
                exact(record, **partitions(row), scope=row['scope'], noise_pct=row['noise_pct'])
                match(record, exposure=fitted, **dict(zip(TERMS, terms[key])), observed_pct=observed[key],
                      predicted_pct=predict(terms[key], fitted), no_fit_pct=predict(terms[key], .5))
            print(label, 'test/train:', len(held), len(train), 'shapes:', len(excluded),
                  'rho:', round(values['rho'], 6), 'med-log:', round(values['med_abs_log'], 6))
            if label in ('selection', 'stream'):
                matched = [key for key in held if not re.fullmatch(r'(\d+)>\1', data[key]['pin'])
                           and data[key]['realized_grid'] in ('', data[key]['grid'])]
                filtered = metrics(matched, data, observed, [predict(terms[key], fitted) for key in matched])
                print('  existing prices, matched only:', len(matched), 'rho:', round(filtered['rho'], 6),
                      'med-log:', round(filtered['med_abs_log'], 6))
    require(not scores and not predictions, 'extra scores or predictions')
    print(len(splits), 'folds x 2, zero repeated training problems or source rows across a held boundary')
    return scales


def decisions(snapshot, data, observed, terms, scales):
    counts = defaultdict(Counter)
    decisions = snapshot.csv(PREFIX + 'decisions.csv')
    seen = set()
    for item in decisions.values():
        fold, prefix = item['fold'], item['study'] + '/' + item['cell'] + '/'
        actions = item['ranked'].split('>')
        baseline, first = item['baseline'], actions[0]
        signature = (fold, prefix, item['requirement'], tuple(sorted(actions)))
        require(signature not in seen and len(set(actions)) == len(actions) >= 2 and baseline in actions, signature)
        seen.add(signature)
        edited = [prefix + arm for arm in actions if arm != 'keep']
        require(all(data[key]['scope'] in ('test', 'control') for key in edited), signature)
        require(len({shape(data[key]) for key in edited}) == len({data[key]['pin'] for key in edited}) == 1, signature)
        prices = [0 if arm == 'keep' else predict(terms[prefix + arm], scales[fold]) for arm in actions]
        require(prices == sorted(prices), signature)
        outcomes = [0 if arm == 'keep' else observed[prefix + arm] for arm in actions]
        rank = outcomes.index(min(outcomes))
        gain = outcomes[actions.index(baseline)] - outcomes[rank]
        regret = outcomes[0] - outcomes[rank]
        error = abs(prices[0] - outcomes[0])
        failed = any('null CI fails' in data[key]['detail'] for key in edited)
        floor = '' if first == 'keep' else data[prefix + first]['noise_pct']
        near = not failed and gain > 1 and regret <= 1
        priced = near and first != 'keep' and error <= 1
        source = near and bool(floor) and error <= float(floor)
        exact(item, tie=prices[0] == prices[1], choice=first, best=actions[rank], best_rank=rank + 1,
              improvement=gain > 1, null_failed=failed, choice_noise_pct=floor, hit_noise=source, hit_1pp=priced)
        match(item, predicted_pct=prices[0], observed_pct=outcomes[0], best_pct=outcomes[rank],
              available_pp=gain, regret_pp=regret)
        counts[fold].update(dict(total=1, opp=not failed and gain > 1, near=near, priced=priced, source=source))
    for fold, totals in sorted(counts.items()):
        print(fold, 'menus:', dict(totals))
    require(len(seen) == len(decisions), 'menu coverage')


def role(row):
    edit, axis = row['edit'], int(row['mapping'])
    if row['scope'] == 'repeat':
        require(re.fullmatch(r'(\d+)>\1', row['pin']), row['pin'])
        return 'repeat clamp'
    if row['scope'] == 'intent':
        require(row['realized_grid'] and row['realized_grid'] != row['grid'], row['cell'])
        return 'grid mismatch'
    active = starts(row, axis, int(row['shift'])) > 1
    if edit == 'clamp':
        return 'live removal' if active else 'inert removal'
    if edit in ('map0', 'map1', 'column'):
        if axis == int(edit == 'map1'):
            return 'mapping identity'
        return 'axis repair' if active else 'previously safe flip'
    if edit == 'sk3':
        return 'auto GSU' if row['auto_gsu'] == 'True' and int(row['gsu']) > 1 else 'static edit'
    if edit == 'extent_rule':
        return 'clamp bypass' if int(row['cols']) <= 16 else 'repeated clamp'
    return edit


def sensitivity(snapshot, data, observed, prices):
    subsets = defaultdict(list)
    revised = any(row['scope'] == 'repeat' for row in data.values())
    for key, row in data.items():
        if key not in prices:
            continue
        if revised and row['scope'] == 'history':
            require(not re.fullmatch(r'(\d+)>\1', row['pin']), row['pin'])
            subsets['genuine-selection'].append(key)
        if revised and row['scope'] == 'test' and row['case'] == 'stream':
            require(row['realized_grid'] in ('', row['grid']), row['cell'])
            subsets['stream-as-proposed'].append(key)
        study, edit = row['study'], row['edit']
        label = role(row)
        if edit == 'clamp':
            if study == 'r2':
                subsets['r2-clamp'].append(key)
            if label == 'live removal':
                subsets['live-clamp'].append(key)
            if study.startswith('graph_edit_v1'):
                subsets['v1-and-v1b'].append(key)
                if int(row['count']) == 4:
                    subsets['v1-and-v1b-intact'].append(key)
        elif edit in ('column', 'map0', 'map1'):
            category = {'mapping identity': 'identity', 'axis repair': 'live-repair',
                        'previously safe flip': 'previously-safe'}[label]
            subsets['mapping-' + category].append(key)
            if edit == 'column' and label == 'axis repair':
                subsets['column-live-repair'].append(key)
        elif row['case'] == 'remap':
            subsets['per-call' if '+' in edit else 'prepacked'].append(key)
            if edit == 'strip':
                subsets['strip-only'].append(key)
        elif row['case'] == 'split' and edit != 'b8rt':
            subsets['split-without-runtime-duplicate'].append(key)
        elif edit == 'sk3':
            subsets['static'].append(key)
            if row['realized_grid'] == row['grid']:
                subsets['static-grid-as-proposed'].append(key)
        elif edit in ('hybrid_static', 'queue', 'steal_increment'):
            subsets[{'hybrid_static': 'static-fallback', 'queue': 'queue-vs-incumbent',
                     'steal_increment': 'steal-increment'}[edit]].append(key)
    records = indexed(snapshot, 'sensitivity', 'subset')
    for key, members in subsets.items():
        match(records.pop(key), **metrics(members, data, observed, [prices[item] for item in members]))
    require(not records, 'unaccounted sensitivity records')
    print(len(subsets), 'overlapping sensitivity panels')


def projection(snapshot, data, observed, terms, scales):
    graph = json.loads(snapshot.text('graph/edits/codex-graph-recovery.json'))
    exact(graph, schema_version='codex.delta/1')
    collections = {}
    for kind in ('nodes', 'edges', 'edits', 'patterns'):
        collections[kind] = {entry['id']: entry for entry in graph[kind]}
        require(len(collections[kind]) == len(graph[kind]), kind)
    for node in graph['nodes']:
        require(node['kind'] and node['label'], node['id'])
    for edge in graph['edges']:
        require({edge['source'], edge['target']} <= collections['nodes'].keys(), edge['id'])
        require(edge['regime'] and edge['magnitude'] and edge['provenance'], edge['id'])
        if edge['type'] in ('performance', 'substitution'):
            require(edge['sign'] in ('+', '-', '+/-'), edge['id'])
    prices = {key: predict(vector, scales[data[key]['case']]) for key, vector in terms.items()
              if data[key]['scope'] != 'control'}
    frames = defaultdict(set)
    for key in prices:
        frames[data[key]['edit'], role(data[key])].add(key)
    patterns = {entry['compensation_edit_id']: entry for entry in graph['patterns']}
    require(len(patterns) == len(graph['patterns']), 'duplicate pattern target')
    for entry in graph['edits']:
        linked = {collections['edges'][name][field] for name in entry['edge_ids'] for field in ('source', 'target')}
        require(set(entry['node_ids']) == linked, entry['id'])
        keys = entry['row_keys']
        require(len(keys) == len(set(keys)) == entry['n'] and
                set(keys) == frames.pop((entry['edit'], entry['regime_filter'])), entry['id'])
        require(entry['null_failed'] == sum('null CI fails' in data[key]['detail'] for key in keys), entry['id'])
        for name, values in [('predicted_pct', [prices[key] for key in keys]),
                             ('measured_pct', [observed[key] for key in keys]),
                             ('median_standalone_pack_us', [float(data[key]['pack_us']) for key in keys
                                                            if data[key]['pack_us']])]:
            require(not values or abs(entry[name] - median(values)) <= .00005001, (entry['id'], name))
        if 'scope' in entry:
            require({data[key]['scope'] for key in keys} == {entry['scope']}, entry['id'])
        if (data[keys[0]]['case'] in ('removal', 'selection') or entry['edit'] == 'b8rt'
                or data[keys[0]]['scope'] == 'intent'):
            continue
        pattern = patterns.pop(entry['id'])
        require(pattern['trigger_edge_id'] in collections['edges'], entry['id'])
        require(pattern['node_ids'] == entry['node_ids'] and pattern['edge_ids'] == entry['edge_ids'], entry['id'])
        expected, actual, paired = [], [], []
        for key in keys:
            row = data[key]
            if row['case'] == 'stream':
                exact(pattern, baseline=row['reference'])
                expected.append(prices[key])
                actual.append(observed[key])
                continue
            exact(pattern, baseline='clamp')
            ref = key.rsplit('/', 1)[0] + '/clamp'
            if ref not in data:
                require(row['study'] == 'panel-384', key)
                continue
            require(shape(row) == shape(data[ref]) and row['pin'] == data[ref]['pin'], key)
            clamp = predict(terms[ref], scales[row['case']])
            expected.append(100 * ((100 + prices[key]) / (100 + clamp) - 1))
            actual.append(100 * ((100 + observed[key]) / (100 + observed[ref]) - 1))
            if row['vs_clamp_pct']:
                paired.append(float(row['vs_clamp_pct']))
        require(len(actual) == pattern['n'] and len(paired) == pattern['paired_vs_clamp_n'], entry['id'])
        for name, values in [('predicted_vs_fallback_pct', expected), ('measured_vs_fallback_pct', actual),
                             ('paired_vs_clamp_pct', paired)]:
            require(not values or abs(pattern[name] - median(values)) <= .00005001, (entry['id'], name))
    require(not frames and not patterns, 'orphan projections')
    print({kind: len(items) for kind, items in collections.items()})
    sensitivity(snapshot, data, observed, prices)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rev')
    snapshot = Snapshot(parser.parse_args().rev)
    observed = audit(snapshot)
    data = indexed(snapshot, 'measurements', 'study cell edit')
    terms = {key: contrast(row) for key, row in data.items() if row['scope'] in ('test', 'control', 'intent')
             or (row['scope'] in ('history', 'repeat') and row['alternative_mt'])}
    scales = folds(snapshot, data, observed, terms)
    decisions(snapshot, data, observed, terms, scales)
    projection(snapshot, data, observed, terms, scales)


if __name__ == '__main__':
    main()
