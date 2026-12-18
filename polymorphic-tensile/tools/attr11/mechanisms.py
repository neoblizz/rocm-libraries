"""Usage: imported by attr11.atlas. Exposed clocks, work and signs; never returns a forecast."""

from collections import Counter
from math import expm1, isclose, log
from statistics import mean

from attr11 import diagnostics as stats
from attr11 import released
from graph_origami.evidence import require


MAIN = ('work', 'service', 'main', 'post', 'full')
SPLIT = ('work', 'clock', 'duty', 'main', 'post', 'full')
TRAFFIC = ('ea_total', 'ea_main_read', 'ea_write', 'read_gap', 'full_change', 'hit_change', 'tcp_read', 'tcp_write')


def frequencies(row, endpoint):
    return dict(nominal=2.1, **row['arms'][endpoint]['ghz'])


def attach(row, counter):
    stages = {'S', 'T'}
    if row['cell'].startswith('GA2/'):
        stages.add('Tp' if row['natural'] == 1 else 'Sp')
    require(stages == set(counter['refused']) and all(0 <= counter[key]['n'] <= 6 for key in stages),
            'unexpected C stages')
    require(0 <= counter['both'] <= min(counter['paired'], counter['valid']) and
            counter['paired'] <= min(counter[key]['n'] for key in 'ST') and counter['valid'] <= 6, 'C support')
    for count, key in [('valid', 'bill'), ('paired', 'pair'), ('both', 'split')]:
        require((counter[count] >= 4) == (key in counter), 'shared visits required')
    row['counter'] = counter
    for arm in 'ST':
        endpoint = counter[arm]
        require((endpoint['n'] >= 4) == ('ghz' in endpoint), 'clock support')
        if 'ghz' in endpoint:
            row['ghz_' + arm] = endpoint['ghz']
            row['duty_' + arm] = endpoint['duty']
    if 'pair' in counter:
        pair = counter['pair']
        row['ghz_change'] = log(pair['T'] / pair['S'])
    for key in ('bill', 'split'):
        if key not in counter:
            continue
        terms = counter[key]
        service = terms['service'] if key == 'bill' else terms['clock'] + terms['duty']
        require(isclose(terms['full'], terms['main'] + terms['post'], abs_tol=1e-12) and
                isclose(terms['main'], terms['work'] + service, abs_tol=1e-12), 'profile accounting')
        require((terms['post'] == 0) == row['cell'].startswith('GA3/') and
                (terms['post'] >= 0 if row['natural'] == 1 else terms['post'] <= 0), 'post direction')
        for name, value in terms.items():
            row[key + '_' + name] = value
    if 'bill' in counter:
        row['profile_gap'] = row['bill_full'] - row['observed']
        row['post_fraction'] = -expm1(-abs(row['bill_post']))


def bind(panel, rows, forecast):
    observations = released.counters(panel, 'C', forecast)
    for row in rows:
        attach(row, observations[row['case']])


def clock_levels(rows, methods, arm, threshold):
    selected = [row for row in rows if row['counter'][arm]['n'] >= threshold]
    measured = [row['ghz_' + arm] for row in selected]
    return dict(n=len(selected), duty=stats.med([row['duty_' + arm] for row in selected]),
                methods={key: stats.agreement([frequencies(row, arm)[key] for row in selected], measured,
                                              log_level=True) for key in methods})


def clock_pair(rows, methods, threshold):
    selected = [row for row in rows if row['counter']['paired'] >= threshold]
    result = dict(n=len(selected), cases_sha256=stats.support(selected), methods={})
    observed = [row['ghz_change'] for row in selected]
    for name in methods:
        before = [frequencies(row, 'S')[name] for row in selected]
        after = [frequencies(row, 'T')[name] for row in selected]
        predicted = [log(end / start) for start, end in zip(before, after, strict=True)]
        changes = stats.agreement(predicted, observed)
        changes['hits'] = sum(left * right > 0 for left, right in zip(predicted, observed, strict=True))
        changes['ties'] = predicted.count(0.)
        readings = {arm: [row['counter']['pair'][arm] for row in selected] for arm in 'ST'}
        result['methods'][name] = dict(change=changes,
                                       S=stats.agreement(before, readings['S'], log_level=True),
                                       T=stats.agreement(after, readings['T'], log_level=True),
                                       both=stats.agreement(before + after, readings['S'] + readings['T'],
                                                            log_level=True))
    return result


def clocks(rows):
    methods = list(frequencies(rows[0], 'S'))
    require(all(list(frequencies(row, arm)) == methods for row in rows for arm in 'ST'), 'incompatible profiles')
    refusal, reasons = {}, {}
    for stage in rows[0]['counter']['refused']:
        flags = Counter()
        for row in rows:
            flags.update(row['counter']['refused'][stage])
        refusal[stage] = sum(6 - row['counter'][stage]['n'] for row in rows)
        reasons[stage] = flags
    result = dict(n=len(rows), refused_visits=refusal, flags=reasons, active=sum(row['active'] for row in rows))
    for label, threshold in [('primary', 4), ('all_six', 6)]:
        result[label] = {arm: clock_levels(rows, methods, arm, threshold) for arm in 'ST'}
        result[label]['pair'] = clock_pair(rows, methods, threshold)
    result['first_us'] = {scope: [stats.med([row['first_us'][index] for row in rows
                                            if ('ghz_change' in row) == valid]) for index in range(2)]
                          for scope, valid in [('paired', True), ('unpaired', False)]}
    if rows[0]['panel'] == 'A':
        active = [row for row in rows if row['active']]
        result['pressure_active'] = {arm: clock_levels(active, methods, arm, 4) for arm in 'ST'}
        result['pressure_active']['pair'] = clock_pair(active, methods, 4)
    return result


def components(rows, key, six=False, rank=False):
    fields = MAIN if key == 'bill' else SPLIT
    count = 'valid' if key == 'bill' else 'both'
    usable = [row for row in rows if key in row['counter'] and (not six or row['counter'][count] == 6)]
    output = dict(n=len(usable), cases_sha256=stats.support(usable))
    for field in fields:
        name = key + '_' + field
        values = [row[name] for row in usable]
        output[field] = dict(**stats.movement(usable, name, rank), mean=mean(values) if values else None)
    return output


def signs(rows):
    available = [row for row in rows if 'bill_full' in row]
    gains = [row for row in available if row['bill_full'] < 0]
    result = dict(n=len(rows), profile_n=len(available), profile_gains=len(gains),
                  matching=sum(row['bill_full'] * row['observed'] > 0 for row in available),
                  main_not_faster_on_profile_gain=sum(row['bill_main'] >= 0 for row in gains),
                  observed=stats.movement(rows, 'observed', False),
                  bill=components(rows, 'bill'), split=components(rows, 'split'),
                  profile_gap=stats.movement(rows, 'profile_gap', False),
                  traffic={key: stats.movement(rows, key, False) for key in TRAFFIC},
                  geometry={key: stats.movement(rows, key, False) for key in ('grid_S', 'grid_T', 'partial')})
    return result


def summary(rows):
    profile = dict(bill=components(rows, 'bill', rank=True), split=components(rows, 'split', rank=True),
                   bill_six=components(rows, 'bill', six=True), split_six=components(rows, 'split', six=True),
                   post_fraction=stats.movement(rows, 'post_fraction'), gap=stats.movement(rows, 'profile_gap'))
    directions = {label: signs([row for row in rows if row['category'] == label])
                  for label in ('win', 'loss', 'unresolved')}
    require(sum(entry['n'] for entry in directions.values()) == len(rows), 'sign split')
    geometry = {field: stats.movement(rows, field) for field in ('grid_S', 'grid_T', 'input_S', 'input_T', 'partial')}
    return dict(profile=profile, signs=directions, geometry=geometry)
