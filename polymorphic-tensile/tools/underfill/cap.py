"""Usage: CPU model shared by underfill.freeze, underfill.fit and underfill.test_cap. No timing files."""

from collections import Counter
from dataclasses import dataclass
import math
from statistics import median

from graph_origami.evidence import GRAPH, encode, parse, require, verified
from underfill.design import BASE, UNCAPPED, plan, roofs, series
from underfill.protocol import REGISTRATION


FLOOR = .02
TOL = 1.e-12
LOCAL = 'gfx1201'
PRIMARY = 'gfx942'


@dataclass(frozen=True)
class Curve:
    item: dict
    roof: object

    @property
    def share(self):
        return self.item['share']

    @property
    def peak(self):
        return self.item['terms']['peak_l2']

    @property
    def fair(self):
        return self.item['cycles'][UNCAPPED]

    def price(self, service):
        return self.roof.price(self.fair, service)

    @property
    def fastest(self):
        return self.price(self.peak)


def curves(frame, selected=None):
    from underfill import model

    require(encode(frame) == encode(plan()), 'not the F1 frame')
    for name in ('design.py', 'model.py', 'roof.cpp'):
        verified('tools/underfill/' + name, REGISTRATION)
    graph = parse(verified(GRAPH, BASE))
    previous = roofs()['rows']
    result = {}
    for row in frame['rows']:
        if selected and (row['arch'], row['role']) not in selected:
            continue
        key = row['id']
        result[key] = []
        for (item, roof), frozen in zip(model.endpoints(frame, row, graph), previous[key], strict=True):
            require(roof is not None, 'unpriced arm')
            curve = Curve(item, roof)
            require(0 < curve.fastest <= curve.fair == curve.price(curve.share), 'wrong price envelope')
            if row['role'] == 'probe':
                check = item | dict(peak_bound_cycles=curve.fastest, sensitive=not math.isclose(
                    curve.fair, curve.fastest, rel_tol=1.e-10))
            else:
                check = {key: value for key, value in item.items() if key not in ('cycles', 'native_post')}
            require(encode(check) == encode(frozen), 'F2 price or diagnostic drift')
            result[key].append(curve)
    return result


def probe_points(frame, prices, arch):
    points = {}
    for rows in series(frame, arch).values():
        control, = prices[rows[-1]['id']]
        require(control.fair == control.fastest, 'reference is cap-sensitive')
        for row in rows[:-1]:
            curve, = prices[row['id']]
            shift = abs(math.log((curve.fastest / control.fastest) / (curve.fair / control.fair)))
            require((control.share, control.peak) == (curve.share, curve.peak), 'mixed architecture')
            points[row['id']] = dict(row=row, curve=curve, reference=control.fair, leverage=shift)
    return points


def inverse(curve, target):
    require(type(target) in (int, float) and math.isfinite(target) and target > 0, 'invalid request')
    low, high = curve.share, curve.peak
    slowest, fastest = curve.fair, curve.fastest
    require(0 < low < high and 0 < fastest < slowest, 'no leverage')
    if target >= slowest / (1 + TOL):
        return dict(low=low, high=low, kind='below-share' if target > slowest * (1 + TOL) else 'at-share')
    unreachable = target < fastest / (1 + TOL)
    plateau = target <= fastest * (1 + TOL)
    match = fastest if plateau else target
    for _ in range(60):
        middle = (low + high) / 2
        if curve.price(middle) > match * (1 + TOL):
            low = middle
        else:
            high = middle
    require(curve.price(high) <= match * (1 + TOL), 'inverse failed')
    return dict(low=high, high=curve.peak if unreachable else high,
                kind='above-plateau' if unreachable else 'at-plateau' if plateau else 'interior')


def interval(inverses):
    return [median(item[side] for item in inverses) for side in ('low', 'high')]


def fit(points, ratios):
    require(points and ratios.keys() <= points.keys(), 'foreign target')
    groups = {}
    for key, point in points.items():
        row = point['row']
        require(key == row['id'] and row['arch'] == LOCAL and row['role'] == 'probe' and not row['reference'],
                'only the local unsplit probe may be fitted')
        groups.setdefault(row['series'], []).append(key)
    eligible = {}
    for keys in groups.values():
        require(len(keys) == 6 and {points[key]['row']['level'] for key in keys} == set(range(6)), 'partial roster')
        observed = set(keys).intersection(ratios)
        require(not observed or observed == set(keys), 'partial series cannot enter fit')
        if observed and all(points[key]['leverage'] >= FLOOR for key in keys):
            eligible.update({key: points[key] for key in keys})
    bodies = sorted({point['row']['body'] for point in eligible.values()})
    shapes = {(point['row']['cell']['MT0'], point['row']['cell']['MT1']) for point in eligible.values()}
    support = dict(points=len(eligible), bodies=len(bodies), shapes=len(shapes), series=len(eligible) // 6)
    if len(bodies) < 4 or len(shapes) < 2:
        return dict(support=support, stop=['not-identifiable'], service=None)
    (share, peak), = {(point['curve'].share, point['curve'].peak) for point in eligible.values()}
    rows = {}
    for key, point in eligible.items():
        ratio = ratios[key]
        require(type(ratio) in (float, int) and math.isfinite(ratio) and ratio > 0, 'invalid ratio')
        target = point['reference'] * ratio
        curve = point['curve']
        rows[key] = dict(body=point['row']['body'], target=target, observed_ratio=ratio,
                         inverse=inverse(curve, target), uncapped_q=curve.fair / target)
    folds = {}
    for body in bodies:
        train = [item['inverse'] for item in rows.values() if item['body'] != body]
        limits = interval(train)
        folds[body] = dict(training_points=len(train), interval=limits, service=limits[0])
        for key, item in rows.items():
            if item['body'] == body:
                item['held_out_q'] = eligible[key]['curve'].price(limits[0]) / item['target']
    before, after = [median(abs(math.log(item[key])) for item in rows.values())
                     for key in ('uncapped_q', 'held_out_q')]
    limits = interval([item['inverse'] for item in rows.values()])
    stop = []
    if not after < before:
        stop.append('no-held-out-shrinkage')
    if limits[0] <= share:
        stop.append('fair-share-boundary')
    if limits[1] >= peak:
        stop.append('peak-boundary')
    counts = Counter(item['inverse']['kind'] for item in rows.values())
    return dict(support=support, domain=[share, peak], rows=rows, folds=folds, uncapped_loss=before,
                held_out_loss=after, inverse_counts=dict(counts), median_inverse_interval=limits,
                stop=stop, service=None if stop else limits[0], interpretation='service-or-clock')
