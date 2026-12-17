#!/usr/bin/env python3
"""Usage: tools/codex_review_pages8.py [--rejected SHA | --raw SHA [--invalid SHA | --score SHA] | --descriptive]."""

import argparse
from base64 import b64decode, b64encode
from collections import Counter, defaultdict
from datetime import datetime
import re
import zlib

import numpy as np

from codex_review_channels7 import DEVICE, METRICS, commit_time, decision, envelope, offsets, stamp, unpack
from codex_review_exposure8 import BASE, blob, encode, git, parse, pin, require, sha


REGISTRATION = '6dc7bf9ac42'
REBUILD = '2ed0010eb4b'
FENCED = '4c6e09ffbaf'
TARGET = 'codex-chanphase'
DIRECTORY = 'graph/origami/chanphase/'
PAGE = 2**21
EDIT = 'graph/edits/codex-chanphase-reader.json'
AMENDMENT = DIRECTORY + 'reader-abi.json'
AMENDED_EDIT = 'graph/edits/codex-chanphase-reader-abi.json'
REFUSAL = DIRECTORY + 'reader-prelaunch.json'
FILES = ('orchestration/gpu-lock.sh', 'tools/demand/guard.py', 'tools/graph_origami/evidence.py',
         'tools/kstart/worker.py', 'tools/kstart/frame.py', 'tools/kstart/acquire.py',
         'tools/splitx/collect.py', 'tools/splitx/protocol.py', 'tools/usotail/worker.py', 'tools/usotail/frame.py',
         'tools/usotail/service.py', 'tools/usotail/pack.py', 'tools/usotail/reader.py', 'tools/usotail/reader.cpp',
         'tools/chanphase/operands.hpp', 'tools/chanphase/driver.cpp', 'tools/chanphase/build.py',
         'tools/chanphase/phase.py', 'tools/chanphase/run.py', DIRECTORY + 'reader.json', EDIT)
ABI_FILES = FILES[:-2] + (AMENDMENT, AMENDED_EDIT, REFUSAL)
FIX = 'graph/edits/codex-chanphase-fenced.json'
FENCED_FILES = ABI_FILES + tuple('tools/chanphase/' + name for name in (
    'fence.hpp', 'fence.py', 'fenced.py', 'test_fence.cpp', 'test_fence.py', 'readout.py', 'replacement.py',
    'diagnostic.py')) + ('tools/usotail/acquire.py', 'tools/usotail/natural.py', DIRECTORY + 'reader-stop.json',
    DIRECTORY + 'reader-headers.json', DIRECTORY + 'ledger7.json', DIRECTORY + 'fenced-build.json',
    DIRECTORY + 'fenced.json', FIX)


def program():
    regions = [(role, number) for role, length in zip('ABC', (64, 64, 128), strict=True)
               for number in range(length)]
    anchors = [(role, page, 0) for role, page in regions]
    sites = anchors.copy()
    for pool in range(2):
        for address in offsets():
            offset = address + pool * (256 << 20)
            region, within = divmod(offset, 128 << 20)
            sites.append(('ABCC'[region], *divmod(within + (128 << 20 if region == 3 else 0), PAGE)))
    for number, (role, page) in enumerate(regions):
        origin = ((5 * number + 17) % 32) * 4096 + 172
        sites.extend((role, page, origin + lane * 131328) for lane in range(16))
        sites.append((role, page, PAGE - 4))
    return sites + anchors


def rank(words):
    pivots = {}
    for word in words:
        while word:
            high = word.bit_length()
            if high not in pivots:
                pivots[high] = word
                break
            word ^= pivots[high]
    return len(pivots)


def relative(offset):
    folded = ((offset >> 8) ^ (offset >> 15)) & 15
    return folded ^ ((folded & 8) >> 1)


def registration():
    commit = pin(REGISTRATION, TARGET)
    raw = blob(commit, DIRECTORY + 'reader.json')
    doc = parse(raw)
    graph = parse(blob(commit, EDIT))
    prefix, _ = blob(commit, 'tools/usotail/reader.cpp').split(b'int main(int argc, char** argv)\n')
    require(sha(prefix + b'\n'.join(blob(commit, 'tools/chanphase/' + name) for name in ('operands.hpp', 'driver.cpp')))
            == doc['compiled'], 'different reader source')
    require(graph['evidence'] == dict(path=DIRECTORY + 'reader.json', sha256=sha(raw))
            and graph['predicted_delta']['time'] is graph['measured_delta'] is None
            and graph['predicted_delta']['wrong_challenge_labels'] == graph['predicted_delta']['wrong_anchor_rechecks'] == 0,
            'wrong graph or forecast')
    calibration = doc['calibration']
    git('merge-base', '--is-ancestor', calibration['commit'], BASE)
    old = blob(calibration['commit'], 'graph/origami/usotail/reader-result.json')
    require(sha(old) == calibration['sha256'] and calibration['xor'] == [relative(4 << bit) for bit in range(19)]
            == parse(old)['rule']['diagnostics']['xor_hypothesis'][:19], 'wrong masks')
    sites = program()
    challenge = [site for site in sites if site[2]]
    digest = sha(''.join('%s %d %d\n' % site for site in sites).encode())
    require(doc['program'] == digest and doc['sites'] == len(sites) == 5824
            and len(challenge) == len(set(challenge)) == 5254 and len(sites) * 512 < 2**32
            and doc['metrics'] == list(METRICS) and doc['grid'] == [304, 64] and doc['repeat'] == 512
            and doc['allocation'] == DEVICE and doc['incumbent_keys'] == [] and doc['page_bytes'] == PAGE,
            'schedule, tags or device')
    pages = defaultdict(set)
    for role, page, offset in challenge:
        require(0 < offset < PAGE and offset % 4 == 0, 'bad offset')
        pages[role, page].add(offset)
    require(len(pages) == 256 and all(len(set(map(relative, words))) == 16 for words in pages.values()),
            'incomplete predicted labels')
    return dict(sites=len(sites), program=digest, labels=len(challenge) * 8,
                checks=(len(sites) - len(challenge) - len(pages)) * 8,
                page_ranks=Counter(map(rank, pages.values())),
                equal_8_17=sum(all(not ((word >> 8 ^ word >> 17) & 1) for word in words) for words in pages.values()))


def authorization(revision, ticket, publication, path, files):
    git('merge-base', '--is-ancestor', revision, ticket)
    git('merge-base', '--is-ancestor', ticket, publication)
    permit = parse(blob(ticket, path))
    sources = {name: sha(blob(revision, name)) for name in files}
    require(all(sha(blob(commit, name)) == expected for commit in (ticket, publication)
                for name, expected in sources.items()) and blob(publication, path) == encode(permit), 'input drift')
    approval = permit['approval']
    permits = {}
    last = commit_time(revision)
    for step in ('probe', 'acquisition'):
        issued = approval['permits'][step]['issued'].removeprefix('issued ')
        require(re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ', issued, re.ASCII), 'approval timestamp')
        instant = datetime.fromisoformat(issued[:-1] + '+00:00').timestamp()
        require(last <= instant, 'premature or unordered approval')
        last = instant
        permits[step] = decision(step, revision, issued)
    checked = stamp(approval['checked'])
    expected = dict(approval=dict(permits=permits, checked=approval['checked']), inputs=sources, registration=revision)
    require(last < checked < commit_time(ticket) + 1 and encode(permit) == encode(expected), 'incorrect permit')
    return permit


def amendment():
    original, ticket, rebuild = (pin(value, TARGET) for value in (REGISTRATION, '543a8302097', REBUILD))
    permit = authorization(original, ticket, ticket, DIRECTORY + 'reader-permit.json', FILES)
    git('merge-base', '--is-ancestor', ticket, rebuild)
    first = parse(blob(original, DIRECTORY + 'reader.json'))
    second = parse(blob(rebuild, AMENDMENT))
    fact = parse(blob(original, EDIT))
    fact['evidence'] = dict(path=AMENDMENT, sha256=sha(encode(second)))
    stop = parse(blob(rebuild, REFUSAL))
    require(stop['registration'] == original and stop['permit'] == ticket
            and stop['permit_sha256'] == sha(encode(permit)) and stop['ready'] is stop['exchange_started'] is False
            and stop['dispatches'] == stop['counter_records'] == 0 and stop['clock_brackets'] is None
            and stop['diagnostics']['frame_sha256'] == first['binary'] != second['binary']
            and stop['rebuild']['binary_sha256'] == second['binary']
            and stop['rebuild']['source_sha256_both'] == second['compiled'], 'incorrect refusal or ABI record')
    require(encode(first | {'binary': second['binary']}) == encode(second) and blob(rebuild, AMENDED_EDIT) == encode(fact)
            and all(blob(rebuild, name) == blob(original, name) for name in FILES if name != 'tools/chanphase/run.py'),
            'changed registration or reader')
    return second


def replacement():
    original = amendment()
    after, before = pin(FENCED, TARGET), pin(REBUILD, TARGET)
    metadata = parse(blob(after, DIRECTORY + 'fenced-build.json'))
    plan = parse(blob(after, DIRECTORY + 'fenced.json'))
    graph = parse(blob(before, AMENDED_EDIT))
    graph['evidence'] = dict(path=DIRECTORY + 'fenced.json', sha256=sha(encode(plan)))
    require(all(blob(before, path) == blob(after, path) for path in ABI_FILES)
            and len(set(FENCED_FILES)) == 38 and blob(after, FIX) == encode(graph)
            and metadata['previous'] == before and metadata['assembly'] ==
            '83aed9f1430cf1d3cce1b53910b3867d7f7deb159528764737ddcd323c48a9ea'
            and metadata['compiled'] == '3781dcb6449cd55ccd427f01a719b2e107469b274ee0c6e4cd136f1512aafeb6'
            and encode(original | {name: metadata[name] for name in ('compiled', 'binary')}) == encode(plan),
            'changed experiment or source')
    return plan


def receipt(publication, rejected=False):
    revision = pin(REBUILD if rejected else FENCED, TARGET)
    plan = amendment() if rejected else replacement()
    path = DIRECTORY + ('reader-rejected.json' if rejected else 'fenced-raw.json')
    raw = parse(blob(publication, path))
    ticket = pin(raw['ticket'], TARGET)
    require(raw['ticket'] == ticket and raw['registration'] == revision, 'unregistered reader')
    if rejected:
        require(set(raw) == {'registration', 'ticket', 'schema', 'rejected', 'orphaned_bytes', 'retrieval_log'}
                and raw['schema'] == 'chanphase/quarantine/1', 'not a quarantine')
        record = raw['rejected']
    else:
        require(set(raw) == {'registration', 'ticket', 'attempts'}, 'unexpected observations')
        record, = raw['attempts']
    permit_name = 'reader-abi-permit.json' if rejected else 'fenced-permit.json'
    permit = authorization(revision, ticket, publication, DIRECTORY + permit_name, ABI_FILES if rejected else FENCED_FILES)
    sources, permits = permit['inputs'], permit['approval']['permits']
    checked = stamp(permit['approval']['checked'])
    check = record['begin']['pins']['approval']['checked']
    pins = dict(step='pages', registration=revision, publication=ticket, ticket_sha256=sha(encode(permit)),
                key=dict(id='pages', lane='bare', kernel='usotail_map', arch='gfx942'), allocation=DEVICE,
                path='kernel-independent/live-ABC/page-anchor/xcd-tcc', runtime=DEVICE['runtime'],
                binary=plan['binary'], compiled=plan['compiled'], program=plan['program'], sources=sources,
                argv=['./frame', 'receipts/pages/counters', 'sites'], approval=dict(permits=permits, checked=check))
    envelope(record, pins, (max(checked, commit_time(ticket)), 0), commit_time(publication) + 1, counters=not rejected)
    headers = ['SINGLE 1 BUS_MATCH 1', 'READER gfx942 304 64 70226015', 'BUFFERS 0 134217728 0']
    checks = [f'CHECK {role} {page} {offset} {number * 512}' for number, (role, page, offset)
              in enumerate(program(), 1)]
    if rejected:
        require(record['end']['status'] == 1 and record['end']['outcome'] == 'rejected'
                and record['stdout'] == '\n'.join(headers + checks[:422] + ['REJECT dispatch sequence', '']),
                'different rejection or wrong prefix')
        return raw
    require(record['end']['status'] == 0 and record['stdout'] == '\n'.join(headers + checks + ['END', '']),
            'reader output or group check failed')
    return record


def refusal(publication):
    raw = receipt(pin(publication, TARGET), rejected=True)
    record = raw['rejected']
    archive = raw['orphaned_bytes']
    require(set(archive) == {'size', 'data', 'sha256'} and archive['size'] == 774144, 'wrong quarantine size')
    packed = b64decode(archive['data'], validate=True)
    decoder = zlib.decompressobj()
    content = decoder.decompress(packed, archive['size'] + 1)
    require(decoder.eof and not decoder.unconsumed_tail and not decoder.unused_data and len(content) == archive['size']
            and b64encode(packed).decode() == archive['data'] and sha(content) == archive['sha256']
            and not content.endswith(b'\n') and content.count(b'\n') == 1264
            and content.count(b'\nDISPATCH ') == 421, 'different partial file')
    headers = re.findall(rb'^DISPATCH .*$', content, re.MULTILINE)
    require(headers == [f'DISPATCH {3 * index + 1} 11 1 37188'.encode() for index in range(421)],
            'different available dispatch metadata')
    digests = {name + '.json': sha(encode(record[name])) for name in ('begin', 'end', 'closing')}
    digests.update(stdout=sha(record['stdout'].encode('ascii')), stderr=sha(b''), counters=sha(content))
    retrieved = Counter(line for line in raw['retrieval_log'].splitlines() if re.match('[0-9a-f]{64} ', line))
    require(retrieved == {f'{digest}  {name}': 3 if name == 'counters' else 2 for name, digest in digests.items()},
            'retrieval hashes')
    return dict(raw_sha256=sha(encode(raw)), orphan_sha256=sha(content), first_unchecked=program()[422],
                accepted=0, errors=None, time=None, scored=0,
                workstation=[record['begin']['opening']['left'], record['closing']['right']])


def histograms(archive):
    lines = unpack(archive)
    instance_first = {}
    for _ in METRICS:
        label, metric, *dimensions = next(lines).split(' ')
        axes = [value.upper().removeprefix('DIMENSION_') for value in dimensions]
        require(label == 'METRIC' and metric in METRICS and metric not in instance_first
                and sorted(axes) == ['INSTANCE:16', 'XCC:8'], 'metric dimensions')
        instance_first[metric] = axes[0] == 'INSTANCE:16'
    result = np.full((len(program()), 2, 8, 16), -1, dtype=np.int64)
    identity = None
    cell = re.compile(r'((?:0|[1-9][0-9]?)):((?:0|[1-9][0-9]?)):(0|[1-9][0-9]{0,8})')
    for position, dispatch in enumerate(result):
        line = next(lines)
        require(re.fullmatch(r'DISPATCH(?: [1-9][0-9]*){4}', line), 'missing dispatch')
        number, *handles = line.split(' ')[1:]
        require(int(number) == position * 3 + 1 and identity in (None, handles), 'dispatch or device changed')
        identity = handles
        for name, grid in zip(METRICS, dispatch, strict=True):
            label, *entries = next(lines).split(' ')
            require(label == name and len(entries) == grid.size, 'partial histogram')
            for entry in entries:
                match = cell.fullmatch(entry)
                require(match, 'bad count field')
                first, second, count = map(int, match.groups())
                domain, channel = (second, first) if instance_first[name] else (first, second)
                require(domain < 8 and channel < 16 and grid[domain, channel] == -1, 'bad or repeated coordinate')
                grid[domain, channel] = count
    require(next(lines, None) is None and result.min() >= 0, 'partial or extra counts')
    return result


def evaluate(counts):
    sites = program()
    require(counts.shape == (len(sites), 2, 8, 16) and counts.dtype == np.int64 and 0 <= counts.min()
            and counts.max() < 10**9, 'incomplete or invalid reader')
    totals = counts.sum(axis=-1)
    require(totals.min() > 0 and totals.sum(axis=2).min() >= 304 * 512, 'missing events')
    peaks = counts.argmax(axis=-1)
    maxima = counts.max(axis=-1)
    invalid = (10 * maxima < 9 * totals).any(axis=1) | (peaks[:, 0] != peaks[:, 1])
    labels = peaks[:, 0]
    anchors = {(role, page): idx for idx, (role, page, _) in enumerate(sites[:256])}
    origin = np.array([anchors[role, page] for role, page, _ in sites])
    predicted = labels[origin] ^ np.array([relative(offset) for _, _, offset in sites])[:, None]
    wrong = labels != predicted
    usable = ~(invalid | invalid[origin])
    checks = np.arange(len(sites)) >= len(anchors)
    challenge = np.array([offset != 0 for _, _, offset in sites])
    by_role = {}
    for region in 'ABC':
        relevant = np.array([role == region for role, _, _ in sites])
        fields = dict(dominance_failures=int(invalid[relevant].sum()), unscorable=int((~usable[checks & relevant]).sum()))
        for name, mask in [('challenge', challenge), ('anchor_recheck', checks & ~challenge)]:
            selected = mask & relevant
            fields[name] = int(selected.sum()) * 8
            fields[name + '_wrong'] = int((wrong & usable)[selected].sum())
        by_role[region] = fields
    aggregate = {field: sum(items[field] for items in by_role.values()) for field in by_role['A']}
    witnesses = []
    for position, domain in np.argwhere(wrong & usable)[:8].tolist():
        role, page, offset = sites[position]
        witnesses.append(dict(ordinal=position + 1, role=role, page=page, within=offset, xcd=domain,
                              predicted=int(predicted[position, domain]), actual=int(labels[position, domain])))
    reached = np.zeros((len(anchors), 8, 16), dtype=bool)
    addresses, dies = np.nonzero(usable & challenge[:, None])
    reached[origin[addresses], dies, labels[addresses, dies]] = True
    minimum = int(reached.sum(axis=2).min())
    passed = minimum == 16 and not invalid.any() and not wrong.any()
    phases = {role: labels[start:stop].tolist() for role, start, stop in [('A', 0, 64), ('B', 64, 128), ('C', 128, 256)]}
    return dict(totals=aggregate, by_role=by_role, first_errors=witnesses, minimum_distinct_labels=minimum,
                identified=passed, phases=phases if passed else None,
                minima=dict(zip(METRICS, (maxima / totals).min(axis=(0, 2)).tolist(), strict=True)))


def validate_sources(result, graph, path, published, revision):
    require(result['evidence'][DIRECTORY + 'fenced-raw.json']['commit'] == published
            and graph['evidence'] == dict(path=path, sha256=sha(encode(result)), sources=result['evidence'])
            and graph['predicted_delta'] == parse(blob(FENCED, FIX))['predicted_delta']
            and graph['eligible_for_pricing'] is False, 'wrong graph provenance')
    for source, evidence in result['evidence'].items():
        git('merge-base', '--is-ancestor', evidence['commit'], revision)
        require(sha(blob(evidence['commit'], source)) == evidence['sha256'] == sha(blob(revision, source)),
                'source drift: ' + source)


def invalid(publication, record, counts, revision):
    git('merge-base', '--is-ancestor', publication, revision)
    minimum = 304 * 512
    xcd = counts.sum(axis=-1)
    totals = xcd.sum(axis=-1)
    require(xcd.min() > 0 and np.argwhere(totals < minimum).tolist() == [[5435, 1]], 'different support')
    metrics = {name: dict(dispatches=len(values), minimum=int(values.min()), maximum=int(values.max()),
                          below_floor=int((values < minimum).sum()))
               for name, values in zip(METRICS, totals.T, strict=True)}
    role, page, within = program()[5435]
    short = dict(ordinal=5436, purpose='stripe', role=role, page=page, within=within,
                 deficits={'TCC_REQ': minimum - int(totals[5435, 1])},
                 per_xcd=dict(zip(METRICS, xcd[5435].tolist(), strict=True)),
                 totals=dict(zip(METRICS, totals[5435].tolist(), strict=True)))
    support = dict(floor_per_metric=minimum, metrics=metrics, invalid_dispatches=[short])
    path = DIRECTORY + 'fenced-invalid.json'
    result = parse(blob(revision, path))
    graph = parse(blob(revision, 'graph/edits/codex-chanphase-fenced-stop.json'))
    validate_sources(result, graph, path, publication, revision)
    expected = dict(raw_sha256=record['pmc']['sha256'], checked_outputs=len(program()), exit_status=0,
                    refusal='fewer events than reader loads', counts=support)
    require(encode(result['replacement']) == encode(expected) and result['incumbent_keys'] == []
            and result['original']['first_unchecked']['ordinal'] == 423
            and result['evaluation'] is result['first_label_errors'] is result['old_rule_diagnostic'] is None
            and graph['measured_delta'] == dict.fromkeys(('time', 'labels', 'minimum_share', 'minimum_labels'))
            and graph['constants'] is None and graph['permits_next_design'] is result['permits_next_design'] is False,
            'wrong refusal or admission')
    return dict(invalid=short, time=None, errors=None, verified=sha(encode(result)))


def descriptive():
    """Audit P17 only, after P13; never return phases, pricing inputs or success eligibility."""
    published, refused, restriction, result = (pin(commit, TARGET) for commit in
        ('c757f3efc25', 'e288d1b1890', 'ba04e36be21', '7b4d050057f'))
    git('merge-base', '--is-ancestor', refused, restriction)
    git('merge-base', '--is-ancestor', restriction, result)
    record = receipt(published)
    counts = histograms(record['pmc'])
    invalid(published, record, counts, refused)
    path = DIRECTORY + 'p10-descriptive-plan.json'
    rule = parse(blob(restriction, path))
    report = parse(blob(result, DIRECTORY + 'p10-descriptive.json'))
    sites = program()
    excluded = [index for index, site in enumerate(sites, 1) if site[:2] == ('C', 120)]
    require(rule['excluded_ordinals'] == excluded and len(excluded) == 20
            and report['restriction'] == dict(commit=restriction, path=path, sha256=sha(encode(rule)))
            and report['eligible_for_pricing'] is report['permits_next_design'] is False,
            'different restriction or attempt to price')
    labels, coverage, minima = {}, defaultdict(set), dict.fromkeys(METRICS, 1.0)
    by_role = {role: dict.fromkeys(('challenge', 'anchor_recheck', 'challenge_wrong', 'anchor_recheck_wrong',
                                    'dominance_failures', 'unscorable'), 0) for role in 'ABC'}
    for ordinal, ((role, page, within), matrices) in enumerate(zip(sites, counts, strict=True), 1):
        if ordinal in excluded:
            continue
        for name, matrix in zip(METRICS, matrices, strict=True):
            share = (matrix.max(axis=1) / matrix.sum(axis=1)).min()
            require(share >= .9, 'non-dominant retained metric')
            minima[name] = min(minima[name], float(share))
        first, second = matrices.argmax(axis=-1)
        require(np.array_equal(first, second), 'metric disagreement')
        if ordinal <= 256:
            labels[role, page] = first
            continue
        require(np.array_equal(first ^ labels[role, page], np.full(8, relative(within))), 'incorrect page label')
        by_role[role]['challenge' if within else 'anchor_recheck'] += 8
        if within:
            for domain, actual in enumerate(first):
                coverage[role, page, domain].add(int(actual))
    totals = {name: sum(values[name] for values in by_role.values()) for name in by_role['A']}
    expected = dict(totals=totals, by_role=by_role, minima=minima, minimum_distinct_labels=16, first_errors=[])
    require(len(labels) == 255 and len(coverage) == 2040 and all(len(values) == 16 for values in coverage.values())
            and encode(expected) == encode(report['scorer']) and report['original_first_errors'] == [],
            'different restricted description')
    return dict(descriptive_only=totals, eligible_for_pricing=False, time=None, verified=sha(encode(report)))


def replay(raw_revision, score_revision, invalid_revision):
    publication = pin(raw_revision, TARGET)
    record = receipt(publication)
    counts = histograms(record['pmc'])
    if invalid_revision:
        return invalid(publication, record, counts, pin(invalid_revision, TARGET))
    summary = evaluate(counts)
    if score_revision:
        score_commit = pin(score_revision, TARGET)
        git('merge-base', '--is-ancestor', publication, score_commit)
        path = DIRECTORY + 'fenced-result.json'
        result = parse(blob(score_commit, path))
        graph = parse(blob(score_commit, 'graph/edits/codex-chanphase-fenced-result.json'))
        validate_sources(result, graph, path, publication, score_commit)
        measurements = dict(labels=summary['totals'], time=None, minimum_share=summary['minima'],
                            minimum_labels=summary['minimum_distinct_labels'])
        require(encode(summary) == encode(result['evaluation'])
                and result['fitted_labels'] == 2048 and result['dispatches'] == 5824
                and encode(measurements) == encode(graph['measured_delta'])
                and graph['permits_next_design'] is summary['identified'],
                'reader score or eligibility mismatch')
        summary['verified'] = sha(encode(result))
    summary['phase_sha256'] = sha(encode(summary.pop('phases')))
    summary['workstation'] = [record['begin']['opening']['left'], record['closing']['right']]
    return summary


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--raw')
    mode.add_argument('--rejected')
    mode.add_argument('--descriptive', action='store_true')
    result = parser.add_mutually_exclusive_group()
    result.add_argument('--score')
    result.add_argument('--invalid')
    args = parser.parse_args()
    require(args.raw or not (args.score or args.invalid), 'result needs raw data')
    report = registration()
    if args.descriptive:
        report.update(descriptive())
    elif args.rejected:
        report.update(refusal(args.rejected))
    elif args.raw:
        report.update(replay(args.raw, args.score, args.invalid))
    else:
        report['amended_reader_sha256'] = sha(encode(replacement()))
    print(encode(report).decode(), end='')
