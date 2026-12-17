#!/usr/bin/env python3
"""Usage: tools/codex_review_channels7.py [--raw SHA [--result SHA]]. Replay reader counters entirely on CPU."""

import argparse
from base64 import b64decode, b64encode
from datetime import datetime
from itertools import combinations
import re
import zlib

import numpy as np

from codex_review_natural7 import (COMMON, DEVICE, DIRECTORY, PRIMARY, SINGLE, blob, commit_time, data, decision,
                                   encode, envelope, git, parse, require, revision, sha, stamp)


REGISTERED = 'ca9d2c3001b'
TAGGED = 'f3f0086ffe6'
PERMIT = 'ea59a4ce365'
ISSUED = '2026-12-17T13:02:16Z'
METRICS = ('TCC_READ', 'TCC_REQ')
REGIONS, SITES, DOMAINS, SLICES = 2, 480, 8, 16


def offsets():
    poles = [4 << bit for bit in range(26)]
    series = [0, *poles, *map(sum, combinations(poles, 2))]
    accumulator = 94206
    for _ in range(128):
        accumulator = (1664525 * accumulator + 1013904223) & 0xffffffff
        series.append((accumulator // 64) * 4)
    require(len(series) == len(set(series)) == SITES and max(series) + 4 <= 2**28, 'site set')
    return series


def registration(pin, name='reader'):
    plan = data(pin, name)
    graph = parse(blob(pin, 'graph/edits/codex-usotail-reader.json'))
    require(graph['evidence'] == dict(path=DIRECTORY + name + '.json', sha256=sha(encode(plan)))
            and graph['measured_delta'] is None and graph['predicted_delta']['time'] is None, 'reader graph')
    require(encode(plan['offsets']) == encode(offsets()) and plan['regions'] == REGIONS
            and plan['repeat'] == 512 and plan['alignment'] == 2**28 and plan['grid'] == [304, 64]
            and plan['allocation'] == DEVICE and plan['runtime'] == DEVICE['runtime']
            and plan['metrics'] == list(METRICS) and plan['compiled'] == sha(blob(pin, 'tools/usotail/reader.cpp'))
            and plan['key'] == dict(id='reader', lane='bare', kernel='usotail_map', arch=PRIMARY), 'unbound reader')
    return plan


def authorization():
    original, pin, publication = map(revision, (REGISTERED, TAGGED, PERMIT))
    git('merge-base', '--is-ancestor', original, pin)
    git('merge-base', '--is-ancestor', pin, publication)
    plan = registration(pin, 'tagged')
    prior = registration(original)
    change = blob(original, 'tools/usotail/reader.cpp').replace(b'1 + offset / 4 + attempt * 17', b'ordinal + 1')
    require(sha(change) == plan['compiled'] and plan == dict(prior, schema='usotail/channel-map/2',
            compiled=sha(change), binary=plan['binary'], validation='each group returns 512 times the one-based dispatch ordinal'),
            'changed experiment')
    paths = [*COMMON, DIRECTORY + 'tagged.json', 'tools/usotail/reader.cpp', 'tools/usotail/reader.py',
             'tools/usotail/service.py', 'tools/usotail/pack.py']
    sources = {path: sha(blob(pin, path)) for path in paths}
    inputs = sources | {'tools/usotail/' + name: sha(blob(pin, 'tools/usotail/' + name))
                        for name in ('ticket.py', 'channel.py', 'address.py')}
    doc = data(publication, 'tagged-permit')
    checked = doc['approval']['checked']
    approvals = {step: decision(step, pin, ISSUED) for step in ('probe', 'acquisition')}
    expected = dict(label='tagged', revisions=dict.fromkeys(approvals, pin), inputs=inputs,
                    approval=dict(checked=checked, permits=approvals))
    issued = datetime.fromisoformat(ISSUED.replace('Z', '+00:00')).timestamp()
    require(encode(doc) == encode(expected) and commit_time(pin) <= issued < stamp(checked) < commit_time(publication) + 1
            and all(sha(blob(publication, path)) == digest for path, digest in inputs.items()), 'wrong authorization')
    return plan, doc, sources


def reader_output():
    lines = ['READER gfx942 304 64 70226015']
    for pool in range(REGIONS):
        lines.append(f'ORIGIN {pool} 0')
        for index, offset in enumerate(offsets()):
            lines.append(f'CHECK {pool} {offset} {(pool * SITES + index + 1) << 9}')
    return SINGLE + '\n'.join(lines) + '\nEND\n'


def observation(at, result=None):
    raw_pin, pin, permit_pin = map(revision, (at, TAGGED, PERMIT))
    git('merge-base', '--is-ancestor', permit_pin, raw_pin)
    plan, ticket, sources = authorization()
    raw = data(raw_pin, 'reader-raw')
    require(set(raw) == {'registration', 'attempts'} and raw['registration'] == pin and len(raw['attempts']) == 1
            and data(raw_pin, 'tagged-permit') == ticket, 'unregistered or repeated reader')
    item, = raw['attempts']
    approval = dict(ticket['approval'], checked=item['begin']['pins']['approval']['checked'])
    pins = dict(step='tagged-map', registration=pin, key=plan['key'], path='kernel-independent/XCD/TCC/offsets',
                binary=plan['binary'], compiled=plan['compiled'], runtime=DEVICE['runtime'], allocation=DEVICE,
                sources=sources, approval=approval, argv=['./frame', 'receipts/reader/counters'])
    after = max(commit_time(permit_pin), stamp(ticket['approval']['checked']))
    envelope(item, pins, (after, 0), commit_time(raw_pin) + 1, counters=True)
    require(item['end']['status'] == 0 and item['stdout'] == reader_output(), 'missing group or stale tag')
    counts = decode(item['pmc'])
    summary = infer(counts)
    if result:
        summary['verified'] = compare_result(raw_pin, revision(result), summary, counts)
    return dict(sha256=sha(encode(raw)), opening=item['begin']['opening']['left'], closing=item['closing']['right'], **summary)


def unpack(pmc):
    size = pmc['size']
    require(set(pmc) == {'sha256', 'size', 'data'} and type(size) is int and 0 < size < 16 * 2**20, 'frame size')
    packed = b64decode(pmc['data'], validate=True)
    decoder = zlib.decompressobj()
    raw = decoder.decompress(packed, size + 1)
    require(decoder.eof and not decoder.unconsumed_tail and not decoder.unused_data and len(raw) == size
            and b64encode(packed).decode() == pmc['data'] and sha(raw) == pmc['sha256']
            and raw.endswith(b'\n') and b'\r' not in raw, 'wrong profiler archive')
    return iter(raw[:-1].decode('ascii').split('\n'))


def decode(pmc):
    lines = unpack(pmc)
    axes = {}
    for _ in METRICS:
        label, name, *entries = next(lines).split(' ')
        dimensions = [entry.upper().removeprefix('DIMENSION_') for entry in entries]
        require(label == 'METRIC' and name in METRICS and name not in axes and
                sorted(dimensions) == ['INSTANCE:16', 'XCC:8'], 'wrong metric or dimensions')
        axes[name] = dimensions[0] == 'INSTANCE:16'
    counts = np.full((REGIONS, SITES, len(METRICS), DOMAINS, SLICES), -1, dtype=np.int64)
    previous, fixed = -1, None
    for sequence in range(REGIONS * SITES):
        dispatch = next(lines)
        require(re.fullmatch(r'DISPATCH(?: (?:0|[1-9][0-9]*)){4}', dispatch), 'dispatch')
        identity, *handles = map(int, dispatch.split()[1:])
        require(identity > previous and (not fixed or fixed == handles), 'order, agent, queue or kernel changed')
        previous, fixed = identity, handles
        region, site = divmod(sequence, SITES)
        for metric, name in enumerate(METRICS):
            label, *tokens = next(lines).split(' ')
            require(label == name and len(tokens) == DOMAINS * SLICES, 'wrong event or partial matrix')
            matrix = counts[region, site, metric]
            for token in tokens:
                require(re.fullmatch(r'(?:(?:0|[1-9][0-9]?):){2}(?:0|[1-9][0-9]{0,8})', token), 'counter')
                first, second, value = map(int, token.split(':'))
                domain, column = (second, first) if axes[name] else (first, second)
                require(domain < DOMAINS and column < SLICES and matrix[domain, column] == -1, 'matrix coordinate')
                matrix[domain, column] = value
    require(counts.min() >= 0 and not list(lines), 'missing or extra observation')
    return counts


def infer(counts):
    require(counts.shape == (REGIONS, SITES, 2, DOMAINS, SLICES) and counts.dtype.kind in 'iu'
            and 0 <= counts.min() and counts.max() < 10**9, 'not the two complete regions')
    totals = counts.sum(axis=-1, dtype=np.int64)
    peaks = counts.argmax(axis=-1)
    largest = counts.max(axis=-1).astype(np.int64)
    dominance = largest / np.maximum(totals, 1)
    valid = (totals > 0) & (10 * largest >= 9 * totals)
    failure = ~valid.all(axis=2) | (peaks[:, :, 0] != peaks[:, :, 1])
    result = dict(min_dominance=float(dominance.min()), dominance_failures=int(failure.sum()),
                  identified=False, columns=None, diagnostics=None)
    if failure.any():
        return result
    relative = np.bitwise_xor(peaks[:, :, 0], peaks[:, :1, 0])
    basis = relative[0, 1:27, 0]
    bits = np.array(offsets())[:, None] & (4 << np.arange(26))
    expected = np.bitwise_xor.reduce((bits != 0) * basis, axis=1)
    wrong = relative != expected[None, :, None]
    mismatches = wrong.sum(axis=(1, 2))
    labels = len(np.unique(relative))
    result['diagnostics'] = dict(labels=labels, xor_hypothesis=basis.tolist(), errors=mismatches.tolist())
    result['descriptive'] = dict(equal_relative_per_xcd=bool((relative == relative[:, :, :1]).all()),
        different_pools=int(np.any(relative[0] != relative[1], axis=1).sum()),
        site_errors={label: wrong[:, first:last].any(axis=2).sum(axis=1).tolist()
                     for label, first, last in (('basis', 0, 27), ('two_bit', 27, 352), ('other', 352, SITES))},
        witness={str(offset): dict(predicted=int(expected[index]), observed=relative[:, index, 0].tolist())
                 for index, offset in enumerate(offsets()) if offset in (2**21, 2**23, 2**23 + 2**24)})
    if not mismatches.any() and labels == 16 and not basis[:4].any():
        result.update(identified=True, columns=basis.tolist())
    return result


def compare_result(raw, publication, summary, counts):
    git('merge-base', '--is-ancestor', raw, publication)
    report = data(publication, 'reader-result')
    edit = parse(blob(publication, 'graph/edits/codex-usotail-channel-result.json'))
    source = 'graph/edits/codex-usotail-reader.json'
    forecast = parse(blob(TAGGED, source))
    files = {source: TAGGED, DIRECTORY + 'tagged.json': TAGGED, DIRECTORY + 'tagged-permit.json': PERMIT,
             DIRECTORY + 'reader-raw.json': raw}
    require(set(files) == set(report['evidence']), 'wrong evidence files')
    for path, pin in files.items():
        digest = sha(blob(pin, path))
        require(report['evidence'][path] == dict(commit=revision(pin), sha256=digest)
                and sha(blob(publication, path)) == digest, 'readout evidence mismatch')
    require(report['dispatches'] == 960 and report['xcd_observations'] == 7680 and report['arch'] == PRIMARY
            and all(report['rule'][key] == summary[key] for key in ('columns', 'identified', 'diagnostics',
                'min_dominance', 'dominance_failures')), 'wrong decision inputs')
    details = report['descriptive']
    rates = np.min(counts.max(axis=-1) / counts.sum(axis=-1), axis=(0, 1, 3)).tolist()
    require(dict(zip(METRICS, rates, strict=True)) == details['min_dominance'], 'wrong minimum shares')
    labels = counts[:, :, 0].argmax(axis=-1)
    left, right = np.triu_indices(SITES, k=1)
    same = labels[:, left, :] == labels[:, right, :]
    changed = same[0] ^ same[1]
    require(len(left) == details['unordered_pairs_per_xcd'] and
            changed.sum(axis=0).tolist() == details['collision_status_changes_per_xcd'], 'pair counts')
    first = int(np.flatnonzero(changed.any(axis=1))[0])
    pair = [int(left[first]), int(right[first])]
    witness = dict(offsets=[offsets()[index] for index in pair], labels=labels[:, pair].tolist(),
                   same_channel=same[:, first].tolist(), dispatch_ordinals=[[index + 1 + SITES * region for index in pair]
                   for region in range(REGIONS)])
    require(witness == details['first_changed_pair'], 'wrong first collision')
    require(all(edit[key] == forecast[key] for key in ('nodes', 'edges', 'regime', 'predicted_delta', 'edit_ops'))
            and edit['evidence'] == dict(path=DIRECTORY + 'reader-result.json', sha256=sha(encode(report)),
                                        sources=report['evidence']), 'graph drift')
    require(summary['identified'] is False and not summary['columns'] and edit['constants'] is None
            and edit['eligible_for_pricing'] is False and edit['status'] == report['decision']
            and report['decision'] == 'unpriced: mechanism inputs unidentified'
            and edit['measured_delta'] == dict(time=None, wrong_xcd_labels=summary['diagnostics']['errors'],
                xcd_observations=7680, min_share=details['min_dominance'], witness=witness), 'incorrect qualification')
    return dict(report=sha(encode(report)), edit=sha(encode(edit)), changed_pairs=changed.sum(axis=0).tolist())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--raw')
    parser.add_argument('--result')
    args = parser.parse_args()
    require(not args.result or args.raw, 'supply the raw pin first')
    plan, ticket, sources = authorization()
    checks = [512 * (1 + site // 4) % 2**32 for site in offsets()]
    result = dict(tagged=sha(encode(plan)), ticket=sha(encode(ticket)), old_signatures=len(set(checks)),
                  old_repeated=sum(left == right for left, right in zip(checks, checks[1:])))
    if args.raw:
        result['reader'] = observation(args.raw, args.result)
    print(encode(result).decode(), end='')
