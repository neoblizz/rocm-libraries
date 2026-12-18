"""Usage: imported by attr11.atlas; request changes, calibrated intensities and pressure alignment."""

from attr11 import diagnostics as stats
from attr11 import released
from graph_origami.evidence import require
from graph_origami.score import spearman


def read(row, sample):
    if sample['invalid']:
        return
    counts = sample['counts']
    padded = row['padded']
    read_index = 6 if row['panel'] == 'L3' else 4
    for key, value in zip(released.PAIR, sample['change'], strict=True):
        row[key] = value * 1e6 / padded
    for column, key in ((read_index, 'post_reads'), (7, 'post_writes')):
        post = [counts.get(arm + 'p', [0] * 8)[column] for arm in 'ST']
        require(min(post) == 0, 'two post stages')
        row[key] = (post[1] - post[0]) * 1e6 / padded
    for arm in 'ST':
        row['main_requests_' + arm] = counts[arm][read_index] * 1e6 / padded
    if sample['sizes'] is None:
        return
    sizes = sample['sizes']
    for arm in 'ST':
        row['read_' + arm] = 512 * sizes[arm] / padded
    row['read_change'] = row['read_T'] - row['read_S']
    if 'input_change' in row:
        row['read_gap'] = row['read_change'] - row['input_change']
    row['post_read_change'] = 512 * (sizes.get('Tp', 0) - sizes.get('Sp', 0)) / padded


def write(row, sample):
    if sample['invalid']:
        return
    for arm in 'ST':
        hits, misses = sample['counts'][arm][4:6]
        if hits + misses:
            row['hit_' + arm] = hits / (hits + misses)
        row['tcc_miss_' + arm] = misses * 1e6 / row['padded']
    if 'hit_S' in row and 'hit_T' in row:
        row['hit_change'] = row['hit_T'] - row['hit_S']
    sizes = sample['sizes']
    if sizes is None:
        return
    for arm in 'ST':
        row['write_' + arm] = 512 * sizes[arm] / row['padded']
    row['write_change'] = row['write_T'] - row['write_S']
    row['post_write_change'] = 512 * (sizes.get('Tp', 0) - sizes.get('Sp', 0)) / row['padded']
    if 'read_change' in row:
        row['full_change'] = sum(row[key] for key in ('read_change', 'post_read_change', 'write_change',
                                                       'post_write_change'))


def bind(panel, rows, forecast):
    peer = None
    if panel == 'L3':
        requests, peer = released.add11(forecast)
        writes = None
    else:
        requests = released.counters(panel, 'R', forecast)
        writes = released.counters(panel, 'W', forecast)
    for row in rows:
        case = row['case']
        read(row, requests[case])
        if writes is not None:
            write(row, writes[case])
    return peer


def pressure(rows):
    result = {}
    for which in ('S', 'T', 'change'):
        predicted = [row['input_' + which] for row in rows]
        measured = [row['read_' + which] for row in rows]
        zeros = [actual for model, actual in zip(predicted, measured, strict=True) if model == 0]
        result[which] = dict(**stats.agreement(predicted, measured), at_zero=stats.directions(zeros))
    return result


def request_alignment(rows):
    """L3: different units on each axis. Rank without pricing a request or subtracting levels."""
    valid = [row for row in rows if 'ea_total' in row]
    result = dict(n=len(valid), cases_sha256=stats.support(valid))
    for axis, key in [('S', 'main_requests_S'), ('T', 'main_requests_T'), ('change', 'ea_main_read')]:
        pressure = [row['input_' + axis] for row in valid]
        requests = [row[key] for row in valid]
        zeros = [count for value, count in zip(pressure, requests, strict=True) if value == 0]
        result[axis] = dict(input=stats.med(pressure), requests=stats.med(requests),
                            rho=spearman(pressure, requests), at_zero=stats.directions(zeros))
    return result


def summary(rows):
    valid = [row for row in rows if 'ea_total' in row]
    result = dict(n=len(valid), cases_sha256=stats.support(valid),
                  active=sum(row['active'] for row in rows),
                  requests={key: stats.movement(rows, key) for key in [*released.PAIR, 'post_reads', 'post_writes']},
                  requests_main={arm: stats.movement(rows, 'main_requests_' + arm, False) for arm in 'ST'})
    if rows[0]['panel'] == 'L3':
        return result
    calibrated = [row for row in rows if 'read_change' in row]
    active = [row for row in calibrated if row['active']]
    result.update(pressure=pressure(calibrated),
                  endpoint={name: stats.movement(rows, name, False) for name in
                            ('write_S', 'write_T', 'hit_S', 'hit_T', 'tcc_miss_S', 'tcc_miss_T')},
                  change={key: stats.movement(rows, key) for key in ('input_change', 'read_change', 'read_gap',
                          'post_read_change', 'write_change', 'post_write_change', 'full_change', 'hit_change')})
    if rows[0]['panel'] == 'A':
        result['pressure_active'] = pressure(active)
    return result


def intervals(rows):
    requests = [row for row in rows if 'ea_total' in row]
    size = [row for row in rows if 'read_change' in row]
    methods = ['F0', 'Fp8', 'Fp-reuse']
    paired = {key: stats.bootstrap_rho(requests, key, methods) for key in ('ea_total', 'ea_main_read')}
    paired.update({key: stats.bootstrap_rho(size, key, methods) for key in ('read_change', 'read_gap')})
    alignment = {key: stats.bootstrap_rho(size, 'input_' + key, ['read_' + key])['read_' + key]
                 for key in ('S', 'T', 'change')}
    return dict(price_n=len(rows), request_n=len(requests), byte_n=len(size),
                price_contrast=stats.bootstrap_errors(rows), residual_rho=paired, pressure_rho=alignment)
