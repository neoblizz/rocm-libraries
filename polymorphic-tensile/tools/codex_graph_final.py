#!/usr/bin/env python3
"""Usage: python3 tools/codex_graph_final.py [--check] after fetching pt/graph-core.

Independent audit of graph-v2/3. Reuse only the pinned pricing primitives,
not the evaluator. Replay published constants; never fit on the comparison.
"""

import argparse
import json
import math
from collections import Counter, defaultdict
from statistics import mean, median
from tempfile import TemporaryDirectory

from codex_graph_audit import physical_lines, records, text
from codex_graph_compare import EVALUATION, V3, load_peer, matches
from codex_graph_evidence import OUT, check, collect, publish, table
from codex_graph_model import folds, metrics, spearman, widths
from codex_graph_revised import LEDGER, audit, geometry, validate_ids


LOCK = '11692bb7c61'
UNTRAINED = {'kernel_substitution', 'codegen_kring'}


def read_json(path, revision=V3):
    return json.loads(text(revision, 'graph/' + path + '.json'))


def expanded(raw):
    path, lines = raw.rsplit(':', 1)
    return {(path.rsplit(':', 1)[-1], line) for line in physical_lines(lines)}


def observed(log_ratio):
    return 100 * math.expm1(log_ratio)


class Sample:
    """Associate a verified acquisition with the peer graph without exposing its price to fitting."""

    def __init__(self, core, ingest, row, proof, published):
        self.core = core
        self.row = row
        self.key = row['mid']
        self.published = published
        self.problem = tuple(row[name] for name in ('arch', 'M', 'N', 'K', 'batch'))
        self.source = expanded(proof['evidence'])
        self.family = 'streamk+ws' if row['case'] in ('streamk', 'work_stealing') else row['case']
        self.ok = row['valid'] == 'yes' and not row['exclude']
        self.actual = math.log1p(float(row['meas_pct']) / 100)
        self.floor = bool(row['noise_pct']) and not row['noise_kind'].startswith(('proxy', 'treatment'))
        self.noise = 100 * (float(row['noise_pct'] or 1) / 100)
        tags = dict(part.split('=', 1) for part in row['tags'].split(';') if '=' in part)
        cell = ingest.row_cell(row)
        self.anchor = cell.pop('base_us', None)
        self.base, _, first = core.apply_edit(cell, core.parse_edit(row['base_edit']))
        self.edit, _, second = core.apply_edit(self.base, core.parse_edit(row['edit']))
        self.refused = bool(first or second)
        self.regime = core.regime(self.base)
        fill = self.regime['wg'] / core.arch_of(self.base)['cu']
        self.band = 'fill<1' if fill < 1 else 'fill1-4' if fill < 4 else 'fill4-16' if fill < 16 else 'fill>=16'
        if self.family == 'streamk+ws':
            self.queue_reference = row['edit_id'] in ('ws_SQ', 'p3_SQ')
            self.worker = core.streamk_structure(self.base if self.queue_reference else self.edit)
            if self.queue_reference:
                self.anchor = float(tags['anchor_A_us'])
        else:
            self.before = core.mechanism_state(self.base)
            self.after = core.mechanism_state(self.edit)
        check(self.ok == (published['usable'] == '1') and self.family == published['family'], 'eligibility ' + self.key)
        check(self.floor == (published['noise_is_floor'] == '1'), 'floor kind ' + self.key)
        check(all(row[field] == published[field] for field in ('edit_id', 'source', 'meas_pct', 'noise_pct')),
              'changed ledger entry ' + self.key)

    def price(self, constants, arm):
        anchor = self.anchor if arm == 'anchored' else None
        if self.family == 'streamk+ws':
            def worker_price(stealing):
                change = self.core.streamk_from_structure(self.worker, constants, stealing, anchor)
                return math.log1p(max(-0.99, change))

            return worker_price(bool(self.edit.get('WQS'))) - (worker_price(False) if self.queue_reference else 0)
        prior, _ = self.core.log_cost(self.base, constants, anchor, self.before)
        post, _ = self.core.log_cost(self.edit, constants, anchor, self.after)
        return sum(post.values()) - sum(prior.values())


def load(core, ingest, revision=V3, excluded=113):
    replay = list(audit(revision))
    validate_ids(revision, replay)
    invalid = {'delta-mismatch', 'noise-mismatch', 'P3-Q-uncited', 'P3-grid-tag', 'P3-reference', 'E2-output'}
    check(not any(invalid.intersection(item['flags'].split(';')) for item in replay), 'reconstruction failure')
    ledger = records(revision, LEDGER)
    predictions = {row['mid']: row for row in records(revision, 'graph/eval/predictions.csv').values()}
    omitted = {row['mid'] for row in records(revision, 'graph/eval/ledger.csv').values()}
    check(len(ledger) == len(predictions) == len(replay) == 1026, 'revised evidence count')
    samples = {}
    for item in replay:
        row = ledger[item['line']]
        key = row['mid']
        sample = Sample(core, ingest, row, item, predictions[key])
        check((key in omitted) != sample.ok, 'exclusion list drift')
        samples[key] = sample
    check(len(omitted) == excluded and not any(sample.ok and sample.refused for sample in samples.values()),
          'scored refusals or coverage mismatch')
    return samples


def split(samples, fold):
    label = fold['fold']
    if label.startswith('in-sample'):
        return 'in_sample', samples, samples
    group, name = label.split(':')
    if group == 'LOCO':
        column = 'loco'
        held = [item for item in samples if item.family == name]
    else:
        axis, value = name.split('=', 1)
        column = 'loso_' + axis
        held = [item for item in samples if (item.band if axis == 'fill_band' else item.row[axis]) == value]
    problems = {item.problem for item in held}
    sources = set().union(*(item.source for item in held))
    train = [item for item in samples if item.problem not in problems]
    check(fold['purged_same_problem'] == len(samples) - len(train) - len(held), 'problem purge ' + label)
    check(not fold['purged_shared_source'] and all(item.source.isdisjoint(sources) for item in train),
          'raw evidence overlap ' + label)
    return column, train, held


def score(test, forecast):
    actual = [observed(item.actual) for item in test]
    predicted = list(map(observed, forecast))
    errors = [abs(left - right) for left, right in zip(actual, predicted, strict=True)]
    direct = [error <= item.noise for item, error in zip(test, errors) if item.floor]
    wide = [error <= max(1, item.noise * 3) for item, error in zip(test, errors)]
    proxy = [hit for item, hit in zip(test, wide) if not item.floor]
    signs = [obs * pred > 0 for item, obs, pred in zip(test, actual, predicted) if abs(obs) > max(1, 3 * item.noise)]
    return dict(n=len(test), spearman=spearman(actual, predicted) if len(test) >= 5 else None,
                med_abs_log=median(abs(log_price - item.actual) for item, log_price in zip(test, forecast)),
                n_floor=len(direct), within_one_floor=mean(direct) if direct else None,
                within_lenient=mean(wide), n_proxy=len(proxy), within_lenient_proxy=mean(proxy) if proxy else None,
                n_resolved=len(signs), sign_acc=mean(signs) if signs else None)


def verify(expected, computed, label):
    check(expected.keys() == computed.keys(), 'different score fields')
    for key, value in expected.items():
        other = computed[key]
        check(value == other or None not in (value, other) and abs(value - other) < 1e-9,
              f'{label} {key}: {value} vs {other}')


def percentile80(errors):
    ordered = sorted(errors)
    index, remainder = divmod((len(ordered) - 1) * 4, 5)
    return ordered[index] + remainder / 5 * (ordered[index + 1] - ordered[index])


def replay_folds(samples, prior, revision=V3, *, exclude_null=False, decimals=3):
    results = []
    bounds = {key: meta['bounds'] for key, meta in read_json('constants-v2', revision)['constants'].items()}
    held_prices = {}
    for fold in read_json('eval/folds', revision):
        label = fold['fold']
        column, pool, held = split(list(samples.values()), fold)
        train = [item for item in pool if item.ok and item.family not in UNTRAINED and
                 not (exclude_null and 'null_failed' in item.row['tags'])]
        test = [item for item in held if item.ok]
        check(len(test) == fold['n_test'] and len(train) == fold['n_train_usable'], label)
        zero = score(test, [0] * len(test))
        verify(fold['zero'], zero, label)
        for arm, report in fold['arms'].items():
            check(len(train) == report['n_fit'], 'calibration count')
            supplied = report['constants']
            constants = {**prior, **supplied}
            near = [key for key, value in supplied.items() if
                    min(abs(value - edge) for edge in bounds[key]) < 1e-5 * (bounds[key][1] - bounds[key][0])]
            prices = {item.key: item.price(constants, arm) for item in held}
            for item in held:
                printed = item.published[f'{column}_{arm}_pct']
                check(f'{observed(prices[item.key]):.{decimals}f}' == printed, f'{label} {arm} price {item.key}')
            if column == 'loco' and arm == 'structure':
                held_prices.update(prices)
            actual = score(test, [prices[item.key] for item in test])
            verify(report['model'], actual, label)
            verify(report['untrained'], score(test, [item.price(prior, arm) for item in test]), label + ' prior')
            band = percentile80(abs(observed(item.price(constants, arm)) - observed(item.actual)) for item in train)
            check(abs(band - report['band_pp']) < 1e-8, 'training band ' + label)
            no_camping = dict(constants, kappa_camp=0.0)
            prior_only = label == 'LOCO:su_removal'
            prior_changes = sum(abs(prices[item.key] - item.price(no_camping, arm)) > 1e-10
                                for item in test) if prior_only else None
            results.append(dict(fold=label, arm=arm, fitted_rows=len(train), problems=len({item.problem for item in train}),
                                parameters=len(supplied), at_bound=';'.join(near), band_pp=band,
                                camping_prior_changes=prior_changes,
                                **actual, zero_log=zero['med_abs_log'], zero_within=zero['within_one_floor']))
    check(len(results) == 56 and len(held_prices) == len(samples), 'missing folds')
    return results, held_prices


def profile(rows, estimates):
    """Sensitivity: one vote per problem, regardless of pin, dtype or number of edit arms."""
    panels = defaultdict(list)
    for row, estimate in zip(rows, estimates, strict=True):
        panels[row.regime.problem].append((math.log1p(row.delta_pct / 100), math.log1p(estimate / 100)))
    center = [tuple(map(median, zip(*panel))) for panel in panels.values()]
    errors = [median(abs(truth - price) for truth, price in panel) for panel in panels.values()]
    omissions = [spearman(*zip(*(center[:index] + center[index + 1:]))) for index in range(len(center))]
    valid = [value for value in omissions if value is not None]
    return dict(n=len(rows), problems=len(panels), rho=spearman(*zip(*center)), median_abs_log=median(errors),
                omit_one_defined=len(valid), omit_one_min=min(valid, default=None), omit_one_max=max(valid, default=None))


def common(samples, held_prices, retired=()):
    prices = {item['key']: item['predicted_pct'] for item in folds(collect())[1]}
    original = {row['mid']: row['key'] for row in records(LOCK, 'graph/codex/paired-priors.csv').values()}
    index = {item.row['mid_a5dd3377f7b']: item for item in samples.values() if item.row['mid_a5dd3377f7b']}
    pairs, outcomes, scores, profiles = defaultdict(list), [], [], []
    for _, local, old in matches(EVALUATION):
        key = old['mid']
        check(original.pop(key) == local.key, 'intersection drift')
        item = index[key]
        row = item.row
        if item.key in retired:
            check(not item.ok and row['exclude'].startswith('singleton arm'), 'unexpected retirement')
            continue
        check(item.ok and row['source'].split('; ')[0] == local.source and row['edit_id'] == old['edit_id'], key)
        check(abs(float(row['meas_pct']) - local.delta_pct) <= 0.00051, 'changed outcome')
        geometry(row, local.regime)
        check(tuple(item.regime[word] for word in ('bpe', 'bpe_b', 'bpe_d')) == widths(local.regime.dtype), key)
        if local.case == 'stream':
            check(item.worker['grid_used'] == local.regime.grid and item.worker['gsu_eff'] == local.regime.gsu
                  and int(item.edit.get('ws_bpe') or 4) == local.regime.ws_bytes, 'work assignment ' + key)
            check(item.queue_reference == (local.reference == 'queue'), 'wrong denominator')
            check((item.edit.get('WA') == 'queue') == (local.study == 'ws') and
                  bool(item.edit.get('WQS')) == local.edit.startswith('steal'), 'effective queue mode')
        else:
            check(tuple(int(row[field] or 1) for field in ('SU', 'shift', 'mapping', 'GSU_inc')) ==
                  (local.regime.stagger, local.regime.shift, local.regime.mapping, local.regime.gsu), key)
            check(not row['base_edit'] and row['edit'] == old['edit'], 'intervention ' + key)
        point = observed(held_prices[item.key])
        pairs[local.case].append((local, prices[local.key], point))
        outcomes.append(dict(key=local.key, mid=item.key, prior_mid=key, family=local.case,
                             independent_pct=prices[local.key], core_pct=point, observed_pct=local.delta_pct,
                             reference=local.reference, floor_pct=local.noise_pct, evidence=local.source))
    check(not original and sum(map(len, pairs.values())) == 334 - len(retired), 'missing matched comparisons')
    for case, subset in sorted(pairs.items()):
        rows, independent, core = zip(*subset)
        for label, estimates in [('independent', independent), ('core', core), ('zero', [0] * len(subset))]:
            scores.append(dict(case=case, model=label, **metrics(rows, estimates)))
            profiles.append(dict(case=case, model=label, **profile(rows, estimates)))
    return outcomes, scores, profiles


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    with TemporaryDirectory() as directory:
        core, ingest = load_peer(directory, V3)
        samples = load(core, ingest)
        results, held_prices = replay_folds(samples, core.load_constants(None))
        outcomes, paired, profiles = common(samples, held_prices)
    publish(OUT / 'v3-folds.csv', table(results), args.check)
    publish(OUT / 'v3-prices.csv', table(outcomes), args.check)
    publish(OUT / 'v3-common.csv', table(paired), args.check)
    publish(OUT / 'v3-profiles.csv', table(profiles), args.check)
    print(len(samples), 'records;', len(results), 'fold arms; 334 matched contrasts')
    print('Held-out at bounds:', Counter(key for row in results[2:] for key in row['at_bound'].split(';') if key))


if __name__ == '__main__':
    main()
