#!/usr/bin/env python3
"""Usage: PYTHONPATH=$F3B/tools:$EXT/py:$PWD/tools orchestration/gpu-lock.sh python3 -PBO tools/codex_review_fit8.py."""

from collections import Counter
from math import log
from statistics import median

from codex_review_bounds8 import checked_graph, model, roofs
from codex_review_underfill8 import (BOUNDS, CONTACT, DESIGN, FREEZE, IDENTITY, LOCAL, PLAN, PRIOR, batches, blob,
                                     edit, encode, git, observations, parse, probe_stats, read, require, sha)


FIT = 'eb0c7ef2f1e46c06e9ffbef41481c4924abb71ef'
STOP = '638eb8a515294603899eaee7cad9bfa76c35b864'
TOL = 1e-12


def inverse(price, target, share, peak, corrected):
    fair, fastest = price(share), price(peak)
    require(fair > fastest > 0 and target > 0 and peak > share > 0, 'invalid inverse')
    if target >= fair / (1 + TOL):
        return dict(low=share, high=share, kind='below-share' if target > fair * (1 + TOL) else 'at-share')
    plateau = target <= fastest * (1 + TOL)
    ceiling = (fastest if plateau else target) * (1 + TOL)
    lower, upper = share, peak
    for _ in range(60):
        candidate = (lower + upper) / 2
        if price(candidate) <= ceiling:
            upper = candidate
        else:
            lower = candidate
    require(price(lower) > ceiling >= price(upper), 'no first crossing')
    kind = 'above-plateau' if target < fastest / (1 + TOL) else 'at-plateau' if plateau else 'interior'
    censored = kind == 'above-plateau' or (corrected and kind == 'at-plateau')
    return dict(low=upper, high=peak if censored else upper, kind=kind)


def interval(records):
    return [median(record['inverse'][field] for record in records) for field in ('low', 'high')]


def losses(records):
    return [median(abs(log(record[key])) for record in records) for key in ('uncapped_q', 'held_out_q')]


def transfer(plan, graph, service, domain, constants):
    git('merge-base', '--is-ancestor', FIT, STOP)
    publication, digest = edit(STOP, 'local-stop')
    bounds = read(FREEZE, 'bounds')
    require(sha(encode(bounds)) == BOUNDS and bounds['leverage_floor'] == .02 == publication['leverage_floor']
            and publication['probe_pin'] == FIT and publication['service_or_clock'] == service
            and publication['candidate_price'] is publication['measured_delta_pct'] is None
            and publication['evidence']['graph/underfill/constants.json'] == constants, 'wrong stop inputs')
    frame = batches(plan, LOCAL, 'panel')
    registered = bounds['arches'][LOCAL]['pairs']
    require(registered.keys() == frame.keys(), 'partial transfer frame')
    rows, arms, pairs = [], [], []
    for key, (row,) in frame.items():
        movements = []
        for (item, roof), prior in zip(model.endpoints(plan, row, graph), registered[key]['arms'], strict=True):
            fair = item['cycles']['ext+cost']
            price = roof.price(fair, service)
            require([item['share'], item['terms']['peak_l2']] == domain and item['activity'] == prior['activity']
                    and 0 < prior['peak_cycles'] == roof.price(fair, domain[1]) <= price <= fair == prior['fair_cycles'],
                    'not the registered service domain')
            movements.append(log(price / fair))
        base, split = movements
        arms.extend(map(abs, movements))
        pairs.append(abs(split - base))
        rows.append(dict({field: row[field] for field in IDENTITY}, base_abs_log=abs(base), split_abs_log=abs(split),
                         pair_signed_log=split - base))
    summary = dict(max_arm_abs_log=max(arms), max_pair_abs_log=max(pairs), pairs_ge_001=sum(value >= .01 for value in pairs),
                   sensitive_pairs=sum(value >= .02 for value in pairs), sensitive_arms=sum(value >= .02 for value in arms))
    require(encode(rows) == encode(publication['rows']) and encode(summary) == encode(publication['summary'])
            and max(pairs) < .02 and max(arms) < .02, 'unverified transfer stop')
    return dict(summary, sha256=digest, pairs=len(rows), unchanged=pairs.count(0))


def replay():
    evidence, meta = observations('probe', LOCAL, FIT)
    plan, graph, diagnostic = model.plan(), checked_graph(), roofs()
    require(encode(plan) == encode(read(PLAN, 'plan')), 'F1 drift')
    prior = blob(DESIGN, 'graph/edits/codex-underfill-probe-freeze.json')
    require(sha(prior) == PRIOR, 'wrong probe control')
    records = {item['id']: item for item in parse(prior)['rows'] if item['arch'] == LOCAL}
    groups = batches(plan, LOCAL, 'probe')
    require(len(records) == 84 and not evidence['passed'].keys() & evidence['refused'].keys()
            and groups.keys() == evidence['passed'].keys() | evidence['refused'].keys(), 'incomplete frame')
    observed, prices, domains, shapes = {}, {}, set(), set()
    for batch, group in groups.items():
        reference = group[-1]['id']
        control, = diagnostic['rows'][reference]
        full = control['cycles']['ext+cost']
        require(full == control['peak_bound_cycles'], 'moving reference')
        for level, row in enumerate(group):
            key = row['id']
            item = records[key]
            require(item['reference'] == reference and level == row['level'] == item['level']
                    and row['reference'] is (level == 6) and item['measured_delta_pct'] is None, 'incorrect level')
            if batch in evidence['refused']:
                item['refused'] = evidence['refused'][batch]
                continue
            item.update(probe_stats(evidence['passed'][batch]['blocks'], level))
            if row['reference']:
                continue
            (endpoint, roof), = model.endpoints(plan, row, graph)
            share, peak = endpoint['share'], endpoint['terms']['peak_l2']
            domains.add((share, peak))
            fair = endpoint['cycles']['ext+cost']
            require(log(fair / roof.price(fair, peak)) >= .02 and endpoint['parts'] == 1
                    and endpoint['input_sha256'] == diagnostic['rows'][key][0]['input_sha256'], 'wrong probe')
            shapes.add((row['cell']['MT0'], row['cell']['MT1']))
            prices[key] = lambda service, curve=roof, base=fair: curve.price(base, service)
            ratio = item['observed_ratio']
            target = ratio * full
            original, corrected = [inverse(prices[key], target, share, peak, policy) for policy in (False, True)]
            require(original == corrected and corrected['kind'] != 'at-plateau', 'contact requires separate folds')
            observed[key] = dict(body=row['body'], observed_ratio=ratio, target=target, uncapped_q=fair / target,
                                 inverse=corrected)
    (share, peak), = domains
    bodies = sorted({record['body'] for record in observed.values()})
    support = dict(bodies=len(bodies), points=len(observed), shapes=len(shapes), series=len(evidence['passed']))
    require(len(bodies) >= 4 and len(shapes) >= 2 and len(observed) == 6 * len(evidence['passed']), 'insufficient probe')
    folds, body_loss = {}, {}
    for body in bodies:
        train = [item for item in observed.values() if item['body'] != body]
        test = {key: item for key, item in observed.items() if item['body'] == body}
        limits = interval(train)
        folds[body] = dict(training_points=len(train), interval=limits, service=limits[0])
        for key, entry in test.items():
            quotient = prices[key](limits[0]) / entry['target']
            entry['held_out_q'] = quotient
            records[key].update(uncapped_q=entry['uncapped_q'], held_out_q=quotient, held_out_service=limits[0],
                                held_out_delta_pct=100 * (quotient * entry['observed_ratio'] - 1))
        body_loss[body[:8]] = losses(test.values())
    low, high = interval(observed.values())
    before, after = losses(observed.values())
    require(share < low <= high < peak and after < before, 'probe did not pass')
    counts = Counter(item['inverse']['kind'] for item in observed.values())
    result = dict(rows=observed, folds=folds, domain=[share, peak], support=support, stop=[], service=low,
                  interpretation='service-or-clock', uncapped_loss=before, held_out_loss=after,
                  inverse_counts=counts, median_inverse_interval=[low, high])
    digest = sha(encode(result))
    contact = dict(at_plateau=0, original_pin=FREEZE, contact_correction_pin=CONTACT,
                   original_sha256=digest, corrected_sha256=digest)
    report = dict(result, schema='underfill/fit/1', arch=LOCAL, data='probe only', timing=meta, prior_sha256=PRIOR,
                  bounds_sha256=BOUNDS, contact_replay=contact)
    require(encode(report) == encode(read(FIT, 'constants')), 'fit, contact replay or data pin mismatch')
    publication, graph_digest = edit(FIT, 'local')
    require(encode(publication['rows']) == encode(list(records.values())) and publication['timing'] == meta
            and publication['cap_service'] == low and publication['stop'] == [] and publication['support'] == support
            and publication['evidence']['graph/underfill/constants.json'] == sha(encode(report)),
            'fit to graph drift')
    return dict(sha256=sha(encode(report)), graph_sha256=graph_digest, fit_sha256=digest, support=support,
                counts=counts, loss=[before, after], service=low, body_loss=body_loss,
                median_body_loss=list(map(median, zip(*body_loss.values(), strict=True))),
                transfer=transfer(plan, graph, low, [share, peak], sha(encode(report))))


if __name__ == '__main__':
    print(encode(replay()).decode(), end='')
