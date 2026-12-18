"""Usage: imported by attr11.score27. T-only factorization and S→T decomposition on distinct supports."""

from math import isclose, log
from statistics import mean

from attr11 import physics
from graph_origami.evidence import require


CLOCK = 2.1


def check(left, right):
    require(isclose(left, right, rel_tol=1e-12, abs_tol=1e-12), 'T27 log identity')


def endpoint(arm, duration):
    """M/U with every modeled cycle charged to the clock. U is in ns, not a profiled time."""
    required = arm['total'] / duration
    return dict(first_ns=duration, level=required / CLOCK, required=required, grid=arm['grid'], waves=arm['waves'])


def factor(arm, duration, sample):
    require(physics.valid_count(sample) and arm['post'] == 0, 'unsupported or split T')
    elapsed, busy = sample[:2]
    groups, tile, total = arm['grid'], arm['tile'], arm['total']
    require(min(busy, elapsed, groups, duration, tile) > 0, 'nonpositive T observation')
    terms = dict(launch=log(total / tile), tile_work=log(tile * groups / busy),
                 normalized_service=log(busy / (groups * elapsed * CLOCK)), profile=log(elapsed / duration))
    level = log(total / (CLOCK * duration))
    check(sum(terms.values()), level)
    terms.update(log_level=level, busy=busy, busy_per_group=busy / groups, profiled_ns=elapsed)
    if not sample[-1]:
        reading = physics.clock_values(sample)
        clock = log(reading['ghz'] / CLOCK)
        fill = log(reading['duty'] * 304 / groups)
        check(clock + fill, terms['normalized_service'])
        terms.update(ghz_log=clock, duty_grid=fill)
    return terms


def average(samples, fields):
    if len(samples) < 4:
        return None
    return {key: mean(sample[key] for sample in samples) for key in fields}


def relative(arms, charge, observed, predicted):
    """Additive gaps in log T/S, including the S-only helper and the original minus profiled term."""
    before, after = (arms[key] for key in 'ST')
    require(after['post'] == 0 and 0 <= before['post'] < before['total'], 'wrong post endpoint')
    check(predicted, log(after['total'] / before['total']))
    main = log(after['total'] / (before['total'] - before['post']))
    post = log(1 - before['post'] / before['total'])
    check(main + post, predicted)
    check(charge['work'] + charge['service'] + charge['post'], charge['full'])
    check(charge['main'], charge['work'] + charge['service'])
    main_gap = charge['main'] - main
    post_gap = charge['post'] - post
    profile_gap = observed - charge['full']
    check(main_gap + post_gap + profile_gap, observed - predicted)
    return dict(**charge, billed_main=main, billed_post=post, main_gap=main_gap, post_gap=post_gap,
                main_minus_post=main_gap - post_gap, profile_gap=profile_gap, residual=observed - predicted)


def inspect(row, sample):
    arms, visits = row['arms'], sample['visits']
    parallel = row['kind'] == 'parallel'
    expected = {'S', 'Sp', 'T'} if parallel else {'S', 'T'}
    require(all(set(visit) == expected for visit in visits) and all(sample[key] == value for key, value in
            physics.clock_terms(visits).items()), 'changed paired support or stage order')
    for name, arm in arms.items():
        main, *post = sample['grids'][name]
        require(main[0] == arm['grid'] and main[1] % 64 == 0 and arm['waves'] == main[0] * (main[1] // 64)
                and (post == [[arm['post_grid'], 256]] if parallel and name == 'S' else not post)
                and (arm['post'] > 0) == (parallel and name == 'S'), 'launch or helper mismatch')
    accepted = [factor(arms['T'], row['T']['first_ns'], visit['T']) for visit in visits
                if physics.valid_count(visit['T'])]
    clocks = [terms for terms in accepted if 'ghz_log' in terms]
    require(len(clocks) == sample['T']['n'] and 0 <= sample['both'] <= sample['paired'] <= len(clocks),
            'invalid T clock denominator')
    row['support'] = dict(busy_T=len(accepted), S=sample['S']['n'], T=len(clocks),
                          wave_errors_T=sum('waves' in visit['T'][-1] for visit in visits),
                          valid=sample['valid'], paired=sample['paired'], both=sample['both'])
    for key, values in [('T_busy', accepted), ('T_clock', clocks)]:
        if len(values) >= 4:
            fields = ('launch', 'tile_work', 'normalized_service', 'profile', 'log_level', 'busy',
                      'busy_per_group', 'profiled_ns')
            if key == 'T_clock':
                fields += ('ghz_log', 'duty_grid')
            row[key] = average(values, fields)
    for name in 'ST':
        if sample[name]['n'] >= 4:
            row[name]['ghz'] = sample[name]['ghz']
            row[name]['duty'] = sample[name]['duty']
    if sample['paired'] >= 4:
        row['pair'] = sample['pair']
    if sample['valid'] >= 4:
        row['gaps'] = relative(arms, sample['bill'], row['observed'], row['predicted'])
    if sample['both'] >= 4:
        row['split'] = sample['split']
