#!/usr/bin/env python3
"""Usage: python3 -B tools/demand/validate.py FREEZE_SHA [MEASUREMENT_SHA]; replay both gates before reducing."""

from datetime import datetime
import subprocess
import sys

from acquire import checked
from guard import check, encode, read, sha
from probe import OUT, ROOT, pinned, revision_time


def validate_pair(gate, timed, identity):
    keys = {'refusal', 'version', 'identity', 'packets', 'outputs', 'blocks', 'host'}
    check(set(gate) == set(timed) == keys and gate['refusal'] is None and gate['identity'] == identity,
          'invalid validation pair')
    check(len(timed['blocks']) == 10 and len(timed['host']) == 40, 'missing timing')
    check(encode(gate) == encode(dict(timed, blocks=[], host=[])), 'timed validation differs from pinned gate')


def permit_binding(stage, revision):
    records = read(OUT / (stage + '.json'))['attempts']
    issued = {item['receipt']['pins']['approval']['issued'] for item in records}
    check(len(issued) == 1, 'inconsistent issuance')
    timestamp = datetime.fromisoformat(issued.pop()[7:].replace('Z', '+00:00')).timestamp()
    check(revision_time(revision) <= timestamp, 'issuance before registration')


def pairs(freeze, publication=None):
    forecast = read(OUT / 'forecast.json')
    pinned(OUT / 'forecast.json', freeze)
    registration, gate = forecast['panel'], forecast['gate']
    subprocess.run(['git', 'merge-base', '--is-ancestor', gate, freeze], cwd=ROOT, check=True)
    prior = checked('gate', registration, gate)
    acquisitions = checked('measure', freeze, publication)
    permit_binding('gate', registration)
    permit_binding('measure', freeze)
    check(forecast['gate_sha256'] == sha(pinned(OUT / 'gate.json', gate)), 'different published gate')
    for row in forecast['rows']:
        identifier = row['id']
        if row['refusal'] is not None:
            check(identifier not in acquisitions, 'timed refusal')
        else:
            validate_pair(prior[identifier], acquisitions[identifier], row['identity'])
    return acquisitions


if __name__ == '__main__':
    print(len(pairs(*sys.argv[1:])), 'paired with exact gate identity')
