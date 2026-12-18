"""Usage: imported by attr11.read and attr11.atlas. No fitted terms or latency forecasts."""

from math import isclose, log, log1p
from statistics import mean, median

from busyrate9 import gemm
from ga3_10 import clock_read
from graph_origami.evidence import require


def fabric(kind, counts):
    """SDK FETCH_SIZE and WRITE_SIZE in bytes before MALL, not measured HBM bytes."""
    if kind == 'R':
        total, wide, small = counts[4:7]
        if wide + small > total:
            return None
        return 128 * wide + 32 * small + 64 * (total - small - wide)
    require(kind == 'W', 'unknown traffic pass')
    total, wide = counts[6:8]
    return 32 * (total + wide) if total >= wide else None


def size_errors(kind, visits):
    return [[block, stage, 'size'] for block, pair in enumerate(visits) for stage, vector in pair.items()
            if fabric(kind, vector) is None]


def traffic_terms(kind, visits, calibrated):
    """Medians of stage counts and sizes; medians of paired differences include GA2 post."""
    require(len(visits) == 6, 'different traffic visits')
    stages = {key: list(map(median, zip(*(visit[key][:-1] for visit in visits), strict=True))) for key in visits[0]}
    sizes = {key: median(fabric(kind, visit[key]) for visit in visits) for key in stages} if calibrated else None
    result = dict(counts=stages, sizes=sizes)
    if kind == 'R':
        def counts(visit, arm):
            main, post = visit[arm], visit.get(arm + 'p', [0] * 8)
            reads, writes = main[4] + post[4], main[7] + post[7]
            return reads + writes, reads, writes, main[4], main[2] + post[2], main[3] + post[3]

        deltas = [[after - before for before, after in zip(counts(visit, 'S'), counts(visit, 'T'), strict=True)]
                  for visit in visits]
        result['change'] = list(map(median, zip(*deltas, strict=True)))
    return result


def clock_sample(vector, grid, calibration):
    """One main or helper: duration, CU-busy, GRBM sum, GUI sum, corrected cycles, refusal flags."""
    require(len(vector) == 26, 'unexpected XCD panel')
    groups, width = grid
    grbm, active, waves = vector[:8], vector[8:16], vector[16:24]
    work, duration = vector[24:]
    sample = dict(groups=groups, width=width, waves=waves, grbm=grbm, busy=active, cu=[work])
    reasons = [] if calibration['supported'] else ['instrument']
    corrected = None
    if not clock_read.raw_ok(sample):
        reasons.append('waves' if sum(waves) != groups * (width // 64) else 'counters')
    elif calibration['supported']:
        cycles = [raw - bias for raw, bias in zip(grbm, calibration['offsets'], strict=True)]
        corrected = mean(cycles)
        rates = dict(positive=min(cycles) > 0, corrected_cycles=corrected, ghz=corrected / duration,
                     duty=work / (304 * corrected) if corrected > 0 else None)
        reasons.extend(gemm.classify(rates, clock_read.FLOOR))
    return [duration, work, sum(grbm), sum(active), corrected, reasons]


def valid_count(sample):
    return not set(sample[-1]).intersection(('waves', 'counters', 'instrument'))


def clock_values(sample):
    duration, work, grbm, active, cycles, flags = sample
    require(not flags and cycles > 0 and grbm >= active, 'unsupported clock')
    return dict(ghz=cycles / duration, duty=work / (304 * cycles), raw=grbm / (8 * duration), gui=active / grbm)


def decompose(visit):
    """Additive log terms on the same profiled visit. Positive = cost of T."""
    require(all(valid_count(sample) for sample in visit.values()), 'unsupported counter')
    main_s, main_t = (visit[arm] for arm in 'ST')
    helper_s, helper_t = (visit.get(arm + 'p', [0])[0] for arm in 'ST')
    work = log(main_t[1] / main_s[1])
    main = log(main_t[0] / main_s[0])
    post = log1p(helper_t / main_t[0]) - log1p(helper_s / main_s[0])
    total = log((main_t[0] + helper_t) / (main_s[0] + helper_s))
    service = log((main_s[1] / main_s[0]) / (main_t[1] / main_t[0]))
    require(isclose(total, work + service + post, abs_tol=1e-12), 'work decomposition')
    result = dict(work=work, service=service, post=post, main=main, full=total)
    if not main_s[-1] and not main_t[-1]:
        before, after = map(clock_values, (main_s, main_t))
        result.update(clock=log(before['ghz'] / after['ghz']), duty=log(before['duty'] / after['duty']))
        require(isclose(service, result['clock'] + result['duty'], abs_tol=1e-12), 'clock decomposition')
    return result


def clock_terms(visits):
    require(len(visits) == 6, 'different C visits')
    endpoints = {}
    for key in visits[0]:
        valid = [clock_values(visit[key]) for visit in visits if not visit[key][-1]]
        endpoints[key] = {'n': len(valid)}
        if len(valid) >= 4:
            endpoints[key].update({name: median(value[name] for value in valid) for name in valid[0]})
    valid = [visit for visit in visits if all(valid_count(sample) for sample in visit.values())]
    paired = [visit for visit in visits if not visit['S'][-1] and not visit['T'][-1]]
    both = [visit for visit in valid if not visit['S'][-1] and not visit['T'][-1]]
    endpoints.update(valid=len(valid), paired=len(paired), both=len(both))
    if len(paired) >= 4:
        endpoints['pair'] = {arm: median(clock_values(visit[arm])['ghz'] for visit in paired) for arm in 'ST'}
    for name, available, fields in [('bill', valid, ('work', 'service', 'post', 'main', 'full')),
                                     ('split', both, ('work', 'clock', 'duty', 'post', 'main', 'full'))]:
        if len(available) >= 4:
            values = [decompose(visit) for visit in available]
            endpoints[name] = {field: mean(row[field] for row in values) for field in fields}
    return endpoints
