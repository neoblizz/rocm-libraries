"""Usage: import cov12b.charge for the independent B5 writer rate and deterministic endpoint charge."""

from math import isfinite
from statistics import mean, median, stdev

from graph_origami.evidence import require


GRID = (1, 16, 128, 256, 304)
WRITERS = ((1, 128), (1, 256), (2, 256))
VISITS = 15
ELEMENTS = 32768
REFERENCE = 2100


def summarize(lines, width, threads):
    require((width, threads) in WRITERS and lines[0] == 'DEVICE gfx942 304 70226015 70226015 2100000'
            and lines[-1] == 'END' and len(lines) == VISITS * len(GRID) + 2, 'device or incomplete calibration')
    captures = {groups: [] for groups in GRID}
    for position, line in enumerate(lines[1:-1]):
        visit, step = divmod(position, len(GRID))
        groups = GRID[(step + visit) % len(GRID)]
        fields = line.split()
        require(len(fields) == 13 and fields[:5] == ['CELL', str(width), str(threads), str(groups), str(visit)]
                and list(map(int, fields[5::2])) == [slot ^ (visit & 1) for slot in (0, 1, 1, 0)], 'order drift')
        slots = list(map(float, fields[6::2]))
        require(all(isfinite(value) and value > 0 for value in slots), 'nonpositive event interval')
        pair = [mean((slots[0], slots[3])), mean(slots[1:3])]
        base, dual = pair[::-1] if visit & 1 else pair
        captures[groups].append((base, dual, dual - base, 100 * (dual / base - 1)))
    cells = []
    for groups, visits in captures.items():
        stats = {}
        for key, values in zip(('A_us', 'B_us', 'increment_us', 'delta_pct'), zip(*visits, strict=True), strict=True):
            center = median(values)
            stats[key] = dict(median=center, sd=stdev(values), mad=median(abs(value - center) for value in values))
        positives = sum(row[2] > 0 for row in visits)
        center = stats['increment_us']['median']
        valid = positives >= 12 and center > 0 and stats['increment_us']['mad'] <= .5 * center
        cells.append(dict(width=width, threads=threads, groups=groups, positive=positives, **stats,
                          elements_per_us=ELEMENTS * groups / center if valid else None))
    return cells


def endpoint(row, item, cells):
    """Charge only the final writer. One writer group/CU at saturation; no rate extrapolation."""
    width = {'f16': 2, 'fp8': 1}[row['out']]
    launches = item['launches']
    require(row['ga'] == 2 and item['gsu'] == len(launches) in (1, 2)
            and row['auxiliary'] == 'f16' and not row['gradient'] and row['epilogue'] == 'relu',
            'unpriced owner or output')
    writer = launches[-1]
    threads, groups = writer['width'], min(GRID[-1], writer['groups'])
    require((width, threads) in WRITERS and groups > 0, 'unsupported writer')
    curve = [cell for cell in cells if (cell['width'], cell['threads']) == (width, threads)]
    require([cell['groups'] for cell in curve] == list(GRID), 'incomplete rate curve')
    lower = next(cell for cell in reversed(curve) if cell['groups'] <= groups)
    upper = next(cell for cell in curve if cell['groups'] >= groups)
    require(all(cell['elements_per_us'] is not None and isfinite(cell['elements_per_us']) and
                cell['elements_per_us'] > 0 for cell in (lower, upper)), 'unsupported service measurement')
    share = 0. if lower == upper else (groups - lower['groups']) / (upper['groups'] - lower['groups'])
    rate = (1 - share) * lower['elements_per_us'] + share * upper['elements_per_us']
    logical = row['cell']['M'] * row['cell']['N']
    work = -(-logical // 64) * 64
    require(work > 0 and row['cell']['batch'] == 1, 'not a dense E writer')
    return dict(writer='post' if len(launches) == 2 else 'main', groups=writer['groups'], active=groups,
                threads=threads, d_bytes=width, e_bytes=2 * logical, billed=work, elements_per_us=rate,
                bracket=[lower['groups'], upper['groups']], cycles=REFERENCE * work / rate)
