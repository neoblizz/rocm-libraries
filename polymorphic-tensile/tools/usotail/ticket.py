#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m usotail.ticket tagged-map PIN issue|run bare 1 HOST|publish|check RAW_SHA."""

import sys

from graph_origami.evidence import git, verified
from guard import check, encode, read, sha, stamp, write
from kstart.worker import authorize, issued
from usotail import acquire, natural, reader
from usotail.registry import DATA, RESULTS


def issue(label, revisions, inputs):
    approval = acquire.permit(revisions)
    previous = ''
    for pin in revisions.values():
        if previous:
            git('merge-base', '--is-ancestor', previous, pin)
        previous = pin
    write(RESULTS / (label + '-permit.json'), dict(label=label, revisions=revisions, approval=approval,
          inputs={path: sha(verified(path, pin)) for path, pin in inputs.items()}))


def checked(label, revisions, inputs, publication):
    path = RESULTS / (label + '-permit.json')
    verified(path, publication)
    document = read(path)
    approval = document['approval']
    lines = [approval['permits'][step][field] for step in revisions for field in ('line', 'issued')]
    expected = dict(label=label, revisions=revisions, approval=authorize(revisions, lines, approval['checked']),
                    inputs={path: sha(verified(path, pin)) for path, pin in inputs.items()})
    check(encode(document) == encode(expected), 'altered permit')
    for step, pin in revisions.items():
        git('merge-base', '--is-ancestor', pin, publication)
        check(acquire.revision(pin) <= issued(approval['permits'][step]['issued']), 'unpublished design')
    check(stamp(approval['checked']) < acquire.revision(publication) + 1, 'permit not published')
    return approval


def raw_reader(record, pins, previous):
    right = acquire.envelope(record, pins, previous)
    natural.positive_clocks(record)
    end = record['end']
    if end['outcome'] == 'busy':
        return right, dict(refusal='prelaunch_busy')
    check(end['status'] == 0 and end['outcome'] == 'complete' and end['stderr_sha256'] == sha(b'')
          and record['stdout'] == reader.outputs() and record['pmc'] is not None, 'invalid reader frame')
    return right, dict(refusal=None)


def controller(step, pin, action, *args):
    check(step == reader.STEP, 'only the independent reader')
    acquire.revision(pin)
    revisions = {'probe': pin, 'acquisition': pin}
    inputs = {name: pin for name in (*reader.FILES, 'tools/usotail/ticket.py', 'tools/usotail/channel.py',
                                     'tools/usotail/address.py')}
    if action == 'issue' and not args:
        issue('tagged', revisions, inputs)
        return
    permit = git('log', '-1', '--format=%H', 'origin/pt/codex-usotail', '--',
                 'polymorphic-tensile/graph/origami/usotail/tagged-permit.json')
    approval = checked('tagged', revisions, inputs, permit)
    sources = {name: sha(verified(name, pin)) for name in reader.FILES}
    check(encode(acquire.exposure.document()) == verified(RESULTS / 'ledger6.json', pin), 'not re-admitted')
    previous = max(acquire.revision(permit), stamp(approval['checked']))

    def binding(key, current):
        check(key == reader.KEY and current['permits'] == approval['permits'], 'permit changed')
        return reader.bound(pin, reader.design(), current, sources)

    if action == 'run':
        lane, count, host = args
        check(lane == 'bare' and count == '1' and not (DATA / 'capture' / step / reader.KEY).exists(), 'no repeats')
        acquire.session(step, lane, host, [reader.KEY], revisions, binding, raw_reader, previous, 'usotail.reader')
        return
    path = RESULTS / 'reader-raw.json'
    if action == 'publish' and not args:
        raw = acquire.capture(step, pin, {reader.KEY: None})
    else:
        check(action == 'check' and len(args) == 1, 'bad action')
        git('merge-base', '--is-ancestor', permit, args[0])
        verified(path, args[0])
        raw = read(path)
    check(raw['registration'] == pin and set(raw) == {'registration', 'attempts'}, 'registration')
    item, = raw['attempts']
    _, result = raw_reader(item, binding(reader.KEY, item['begin']['pins']['approval']), previous)
    check(result['refusal'] is None, 'not a reader observation')
    if not args:
        write(path, raw)
        return
    return reader.controller(pin, 'check', *args)


if __name__ == '__main__':
    controller(*sys.argv[1:])
