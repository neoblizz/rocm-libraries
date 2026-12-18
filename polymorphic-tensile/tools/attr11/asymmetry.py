"""Usage: imported by attr11.atlas. Reconcile L4 GA2 residuals against the *unchanged* native bills."""

from collections import defaultdict
from math import isclose, log, log1p
from statistics import mean, median

from attr11 import diagnostics as stats
from attr11 import released
from graph_origami.evidence import parse, require, sha, verified
from graph_origami.score import spearman


METHODS = ('F0', 'Fp-reuse', 'Fp8')


def costs(record, method):
    before, after = (record[arm]['total'][method] for arm in 'ST')
    post_s, post_t = (record[arm]['post'] for arm in 'ST')
    main_s, main_t = before - post_s, after - post_t
    require(min(main_s, main_t) > 0 and min(post_s, post_t) == 0 < max(post_s, post_t), 'bad native split')
    return dict(main=log(main_t / main_s), post=log1p(post_t / main_t) - log1p(post_s / main_s))


def attach(row, record):
    require(row['cell'].startswith('GA2/') and (record['S']['post'] > 0) == (row['natural'] > 1),
            'wrong helper endpoint')
    base = costs(record, 'F0')
    for method in METHODS:
        modeled = costs(record, method)
        require(isclose(sum(modeled.values()), row['predicted'][method], abs_tol=1e-12), 'not the frozen ratio')
        if 'bill_full' not in row:
            continue
        residual = row['residual'][method]
        main = row['bill_main'] - modeled['main']
        post = row['bill_post'] - modeled['post']
        gap = -row['profile_gap']
        require(isclose(residual, main + post + gap, abs_tol=1e-12), 'residual identity')
        row[method + '_costs'] = dict(billed_main=modeled['main'], billed_post=modeled['post'],
                                      shift_main=modeled['main'] - base['main'],
                                      shift_post=modeled['post'] - base['post'],
                                      observed_less_profile=gap, profile_main=row['bill_main'],
                                      profile_post=row['bill_post'], main_error=main, post_error=post,
                                      residual=residual)


def bind(data, forecast):
    raw = (released.OUT / 'l4-native.jsonl').read_bytes()
    receipt = parse((released.OUT / 'l4-native.json').read_bytes())
    evidence = parse(verified(released.FORECAST, released.PIN))['predicted_delta']['L4']['evidence']
    require(receipt['peer'] == evidence['forecast'] and receipt['rows'] == sha(raw) and
            receipt['verified_endpoints'] == 6000 and tuple(receipt['methods']) == METHODS, 'wrong native table')
    records = released.keyed(raw, 1000)
    require(records.keys() == {row['case'] for row in data if row['cell'].startswith('GA2/')}, 'GA2 coverage')
    for row in data:
        case = row['case']
        if case in records:
            require(records[case]['packets_sha256'] == forecast[case]['packets_sha256'], 'different GA2 launch')
            attach(row, records[case])


def summary(rows):
    available = [row for row in rows if 'bill_full' in row]
    results = dict(n=len(available), cases_sha256=stats.support(available), methods={})
    for method in METHODS:
        terms = defaultdict(list)
        key = method + '_costs'
        for row in available:
            for name, value in row[key].items():
                terms[name].append(value)
        stats_by_term = {name: dict(**stats.directions(values), mean=mean(values),
                                    median_abs=median(map(abs, values))) for name, values in terms.items()}
        associations = {}
        for feature in ('ea_total', 'ea_main_read', 'ea_write', 'read_gap', 'post_reads', 'partial'):
            pairs = [row for row in available if feature in row]
            values = [row[feature] for row in pairs]
            associations[feature] = dict(n=len(pairs), **{
                name: spearman(values, [row[key][name] for row in pairs])
                for name in ('main_error', 'post_error', 'observed_less_profile', 'residual')})
        results['methods'][method] = dict(terms=stats_by_term, rho=associations)
    return results
