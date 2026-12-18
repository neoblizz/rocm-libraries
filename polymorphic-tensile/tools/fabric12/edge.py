"""Usage: imported by fabric12.calibrate and fabric12.pricing; cycles at 2.1 GHz."""

from fractions import Fraction
from math import ceil, isfinite
from statistics import median

from graph_origami.evidence import require


CALIBRATION = 1 << 24
TRANSFER = 1 << 22
LAUNCH = 3520
CYCLES_PER_US = 2100
METHOD = 'F2+GA3+fabric'
BASELINE = 'F2+GA3'


def widths(write_bytes=64, read_bytes=128):
    result = {}
    for key, value in [('write', write_bytes), ('read', read_bytes)]:
        ratio = Fraction(value)
        require(ratio > 0, 'nonpositive effective width')
        result[key] = [ratio.numerator, ratio.denominator]
    return result


def demand(elements, effective):
    """Two FP32 planes in each direction. Direct and post final stores cancel."""
    require(isinstance(elements, int) and not isinstance(elements, bool) and elements > 0, 'invalid element count')
    requests = 0
    for direction in ('write', 'read'):
        numerator, denominator = effective[direction]
        require(numerator > 0 and denominator > 0, 'invalid effective width')
        requests += 2 * ceil(Fraction(4 * elements * denominator, numerator))
    return requests


def identify(control):
    """The only rate and width calibration. The smaller control is never an input."""
    require(control['elements'] == CALIBRATION, 'only the primary synthetic can calibrate')
    visits = control['visits']
    require(len(visits) == 6 and len(control['paired_us']) == 12, 'missing calibration blocks')
    writes = [item['T'][1] - item['S'][1] + item['Tp'][1] for item in visits]
    reads = [item['Tp'][0] for item in visits]
    requests = median([write + read for write, read in zip(writes, reads, strict=True)])
    cycles = CYCLES_PER_US * median(control['paired_us']) - LAUNCH
    require(min(median(writes), median(reads), requests) > 0 and isfinite(cycles) and cycles > 0,
            'nonpositive calibration, do not substitute a rate')
    effective = widths()
    nominal = demand(CALIBRATION, effective)
    if requests != nominal:
        effective = widths(Fraction(8 * CALIBRATION) / Fraction(median(writes)),
                           Fraction(8 * CALIBRATION) / Fraction(median(reads)))
    return dict(elements=CALIBRATION, measured_requests=requests, nominal_requests=nominal,
                write_requests=median(writes), read_requests=median(reads), effective_bytes=effective,
                replaced_widths=requests != nominal, cycles_per_request=cycles / requests)


def floor_cycles(elements, calibration):
    require(calibration['elements'] == CALIBRATION and isfinite(calibration['cycles_per_request'])
            and calibration['cycles_per_request'] > 0, 'wrong service profile')
    requests = demand(elements, calibration['effective_bytes'])
    return requests, LAUNCH + requests * calibration['cycles_per_request']


def charge(elements, calibration, *, direct_epilogue, split_epilogue, incremental_store, active_post):
    """Top up a single joint output bill, leaving all common terms and refill intact."""
    require(all(isfinite(value) and value > 0 for value in (direct_epilogue, split_epilogue, active_post))
            and isfinite(incremental_store) and incremental_store >= 0, 'invalid F2 debit')
    requests, floor = floor_cycles(elements, calibration)
    paid = split_epilogue + incremental_store + active_post - direct_epilogue
    require(isfinite(paid) and isfinite(floor), 'invalid payment')
    return dict(requests=requests, floor=floor, paid=paid, gap=max(0., floor - paid),
                direct_epilogue=direct_epilogue, split_epilogue=split_epilogue,
                incremental_store=incremental_store, active_post=active_post)
