"""Usage: usotail.design imports recover for the registered, kernel-independent map test."""

from usotail import address, reader
from usotail.frame import check


def recover(records):
    check([offset for offset, _ in records] == reader.offsets() * 2, 'wrong offset order')
    observations, minimum_fraction, failures = [], 1., 0
    for offset, fields in records:
        reads, requests = fields
        observed = []
        check(len(reads) == len(requests) == 8, 'XCD count')
        for pair in zip(reads, requests, strict=True):
            peaks = []
            for counts in pair:
                check(len(counts) == 16 and all(type(count) is int and count >= 0 for count in counts), 'TCC count')
                fraction = max(counts) / max(1, sum(counts))
                minimum_fraction = min(minimum_fraction, fraction)
                peaks.append(counts.index(max(counts)) if fraction >= .9 else None)
            failures += int(None in peaks or peaks[0] != peaks[1])
            observed.append(peaks[0])
        observations.append(observed)
    result = dict(identified=False, dominance_failures=failures, min_dominance=minimum_fraction,
                  columns=None, diagnostics=None, reason='not uniquely concentrated')
    if failures:
        return result
    columns = [observations[0][0] ^ observation[0] for observation in observations[1:27]]
    errors = [0, 0]
    size = len(reader.offsets())
    labels = set()
    for index, ((offset, _), peaks) in enumerate(zip(records, observations, strict=True)):
        pool = index // size
        relative = [peak ^ start for peak, start in zip(peaks, observations[pool * size], strict=True)]
        predicted = address.channel(columns, offset)
        labels.update(relative)
        errors[pool] += sum(value != predicted for value in relative)
    result['diagnostics'] = dict(xor_hypothesis=columns, errors=errors, labels=len(labels))
    if len(labels) != 16 or any(errors) or any(columns[:4]):
        result['reason'] = 'XOR/coverage/sector check failed'
        return result
    return result | dict(identified=True, columns=columns, reason=None)
