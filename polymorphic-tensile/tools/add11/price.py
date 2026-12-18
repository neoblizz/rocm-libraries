#!/usr/bin/env python3
"""Usage: imported by add11.forecast; one static MI300X additions rule, operating on Origami components."""

from math import isfinite
from statistics import median

from add11 import attribution, capture
from add11.traffic import payload
from busyrate9 import reduction, traffic
from graph_origami.evidence import parse, require, sha, verified


CYCLES_PER_US = 2100


def bandwidth(level):
    require(level['bytes'] == 256 << 20, 'expected the largest independent streaming control')
    elapsed = level['consecutive']['median'] - 2 * level['control']['median']
    require(isfinite(elapsed) and elapsed > 0, 'invalid stream microbenchmark')
    return 2.25 * level['bytes'] / elapsed


def constants(pin):
    source = verified(attribution.REPORT, pin)
    record = parse(source)
    evidence = record['evidence']
    require(evidence['sha256'] == sha(verified(attribution.CASES, pin)) and
            record['predicted_delta']['sha256'] == sha(verified(capture.FROZEN, capture.ORIGINAL)) and
            set(evidence['runs']) == set(capture.PARTS), 'incomplete attribution')
    measured = record['measured_delta']
    require(measured['groups']['all']['n'] == 2648 and all(measured['groups'][ga][direction]['ea_per_64B'][1] > 0
            for ga in ('GA2', 'GA3') for direction in ('read', 'write')), 'no evidence for off-L2 streaming')
    launch = median(median(item['launch_us']) for chunk in evidence['runs'].values() for item in chunk['controls'].values())
    require(launch == measured['launch_us'][1] and isfinite(launch) and launch > 0, 'unexpected launch control')
    stream = traffic.TRAFFIC.read_bytes()
    require(sha(stream) == reduction.TABLES[traffic.TRAFFIC], 'different stream microbenchmark')
    return dict(attribution=pin, report_sha256=sha(source), stream_sha256=sha(stream),
                bytes_per_us=bandwidth(parse(stream)['stream_us'][-1]), launch_us=launch,
                cycles_per_us=CYCLES_PER_US)


def price(row, bills, rates):
    cell, ga = row['cell'], row['ga']
    require(row['arch'] == 'gfx942' and (row['natural'], row['parts']) == (1, 2) and ga in (2, 3)
            and all(isinstance(cell[key], int) and not isinstance(cell[key], bool) and cell[key] > 0
                    for key in ('M', 'N', 'K', 'batch'))
            and rates['cycles_per_us'] == CYCLES_PER_US and all(isfinite(rates[key]) and rates[key] > 0
            for key in ('bytes_per_us', 'launch_us')), 'outside PA')
    before, after = bills['S'], bills['T']
    for endpoint in (before, after):
        require(all(isfinite(endpoint[key]) and endpoint[key] >= 0 for key in ('fp', 'epilogue', 'post')) and
                0 < endpoint['epilogue'] < endpoint['fp'] - endpoint['post'], 'unreconciled native bill')
    require(before['post'] == 0 and (after['post'] > 0) == (ga == 2) and len(before['packet_sha256']) == 1 and
            len(after['packet_sha256']) == 1 + int(ga == 2), 'inconsistent reducer or helper')
    partial = payload(ga, 2, cell['M'] * cell['N'] * cell['batch'])
    write = partial['write_main'] / rates['bytes_per_us']
    read = (partial['read_main'] + partial['read_post']) / rates['bytes_per_us']
    launch = partial['post'] * rates['launch_us']
    debit = after['epilogue'] + after['post'] - before['epilogue']
    total = after['fp'] - debit + CYCLES_PER_US * (write + read + launch)
    require(isfinite(total) and total > 0, 'invalid PA endpoint')
    return dict(S=before['fp'], T=total, partial_bytes=partial, debit_cycles=debit, write_us=write,
                read_us=read, launch_us=launch, delta_us=(total - before['fp']) / CYCLES_PER_US)
