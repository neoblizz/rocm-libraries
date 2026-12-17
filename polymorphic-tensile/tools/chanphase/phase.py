"""Usage: imported by chanphase.run and chanphase.score; schedule, frozen XOR law, counter test."""

from collections import Counter
from functools import lru_cache
import re

from guard import check
from usotail import reader
from usotail.pack import unpack


PAGE = 1 << 21
PAGES = {'A': 64, 'B': 64, 'C': 128}
METRICS = ('TCC_READ', 'TCC_REQ')
XCDS, CHANNELS = 8, 16
GROUPS, REPEAT = 304, 512
MASKS = (0, 0, 0, 0, 0, 0, 1, 2, 4, 12, 0, 0, 0, 1, 2, 4, 12, 0, 0)
ORIGINS = tuple((role, page) for role, count in PAGES.items() for page in range(count))


def integer(value):
    return isinstance(value, int) and not isinstance(value, bool)


def relative(within):
    check(integer(within) and 0 <= within < PAGE and within % 4 == 0, 'not a page-relative dword')
    result = 0
    while within:
        bit = within & -within
        result ^= MASKS[bit.bit_length() - 3]
        within -= bit
    return result


def channel(phases, role, offset, domain):
    check(role in PAGES and integer(offset) and 0 <= offset < PAGES[role] * PAGE
          and integer(domain) and 0 <= domain < XCDS, 'outside measured buffer or XCD')
    page, within = divmod(offset, PAGE)
    values = phases[role][page]
    check(len(values) == XCDS and integer(values[domain]) and 0 <= values[domain] < CHANNELS,
          'missing phase')
    return values[domain] ^ relative(within)


@lru_cache(maxsize=1)
def sites():
    result = [('origin', role, page, 0) for role, page in ORIGINS]
    for pool in range(2):
        for offset in reader.offsets():
            page, within = divmod(offset, PAGE)
            role = 'C' if pool else 'AB'[page // 64]
            result.append(('legacy', role, page % PAGES[role], within))
    for number, (role, page) in enumerate(ORIGINS):
        block = (37 * number + 17) % 32
        for lane in range(16):
            within = (lane << 17) | (block << 12) | (lane << 8) | 0xac
            result.append(('stripe', role, page, within))
        result.append(('last', role, page, PAGE - 4))
    result.extend(('close', role, page, 0) for role, page in ORIGINS)
    unique = {(role, page, within) for _, role, page, within in result if within}
    check(len(result) == 5824 and len(unique) == sum(bool(site[3]) for site in result) == 5254,
          'missing or overlapping challenges')
    return tuple(result)


def program():
    return ''.join(f'{role} {page} {within}\n' for _, role, page, within in sites()).encode('ascii')


def output():
    lines = ['SINGLE 1 BUS_MATCH 1', 'READER gfx942 304 64 70226015', 'BUFFERS 0 134217728 0']
    for ordinal, (_, role, page, within) in enumerate(sites(), 1):
        lines.append(f'CHECK {role} {page} {within} {ordinal * REPEAT}')
    return '\n'.join(lines) + '\nEND\n'


def decode(pmc):
    raw = unpack(pmc)
    check(raw.endswith('\n') and '\r' not in raw, 'counter line endings')
    lines = iter(raw[:-1].split('\n'))
    inventory = [reader.axes(next(lines, '')) for _ in METRICS]
    check(sorted(name for name, _ in inventory) == list(METRICS), 'metric inventory')
    axes = dict(inventory)
    identity = None
    for ordinal, site in enumerate(sites(), 1):
        fields = next(lines, '')
        check(re.fullmatch(r'DISPATCH(?: [1-9][0-9]*){4}', fields), 'missing dispatch')
        dispatch, *current = map(int, fields.split()[1:])
        check(dispatch == 3 * ordinal - 2 and (identity is None or current == identity),
              'changed dispatch sequence, kernel, queue or device')
        identity = current
        yield site, tuple(reader.matrix(next(lines, ''), name, axes[name]) for name in METRICS)
    check(next(lines, None) is None, 'extra counters')


def peaks(matrices, minima):
    check(len(matrices) == len(METRICS), 'expected both metrics')
    labels = []
    for name, matrix in zip(METRICS, matrices, strict=True):
        check(len(matrix) == XCDS, 'missing XCD')
        metric = []
        for counts in matrix:
            check(len(counts) == CHANNELS and all(integer(count) and count >= 0 for count in counts),
                  'invalid channel histogram')
            total, largest = sum(counts), max(counts)
            check(total > 0, 'empty counter')
            minima[name] = min(minima[name], largest / total)
            metric.append(counts.index(largest) if largest * 10 >= 9 * total else None)
        check(sum(map(sum, matrix)) >= GROUPS * REPEAT, 'fewer events than reader loads')
        labels.append(metric)
    return [left if left is not None and left == right else None
            for left, right in zip(*labels, strict=True)]


def score(records):
    minima = dict.fromkeys(METRICS, 1.)
    phases = {role: [] for role in PAGES}
    coverage = {key: [set() for _ in range(XCDS)] for key in ORIGINS}
    counts = {role: Counter() for role in PAGES}
    witnesses = []
    for ordinal, (expected, (site, matrices)) in enumerate(zip(sites(), records, strict=True), 1):
        check(expected == site, 'address order')
        purpose, role, page, within = site
        labels = peaks(matrices, minima)
        stats = counts[role]
        stats['dominance_failures'] += labels.count(None)
        if purpose == 'origin':
            phases[role].append(labels)
            continue
        kind = 'challenge' if within else 'anchor_recheck'
        stats[kind] += XCDS
        for domain, actual in enumerate(labels):
            origin = phases[role][page][domain]
            if actual is None or origin is None:
                stats['unscorable'] += 1
                continue
            predicted = channel(phases, role, page * PAGE + within, domain)
            if within:
                coverage[role, page][domain].add(actual)
            stats[kind + '_wrong'] += int(actual != predicted)
            if actual != predicted and len(witnesses) < 8:
                witnesses.append(dict(ordinal=ordinal, role=role, page=page, within=within,
                                      xcd=domain, predicted=predicted, actual=actual))
    minimum_labels = min(len(labels) for domains in coverage.values() for labels in domains)
    fields = ('dominance_failures', 'challenge', 'challenge_wrong', 'anchor_recheck', 'anchor_recheck_wrong',
              'unscorable')
    totals = {key: sum(values[key] for values in counts.values()) for key in fields}
    passed = minimum_labels == CHANNELS and not any(totals[key] for key in (
        'dominance_failures', 'unscorable', 'challenge_wrong', 'anchor_recheck_wrong'))
    return dict(identified=passed, totals=totals, by_role={role: {key: values[key] for key in fields}
                for role, values in counts.items()}, minima=minima, minimum_distinct_labels=minimum_labels,
                first_errors=witnesses, phases=phases if passed else None)
