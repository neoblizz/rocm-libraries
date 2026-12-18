#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m eval11.calibration [--observe]  # first published FP8 profile, never labels"""

import argparse
import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory

from eval11 import registry, release
from graph_origami.evidence import git, parse, require, sha, verified
from perfwave9.panel import compact, save


BRANCH = 'origin/pt/codex-cover11'
DEFINITION = 'd711bbb93e656cee7690b894b5cb04f84e202727'
PLAN = 'polymorphic-tensile/graph/cover11/fp8-array.json'
PROFILE = 'polymorphic-tensile/graph/cover11/fp8-array-rates.json'
LEDGER = 'polymorphic-tensile/orchestration/ledger/busyrate9-fp8-array.jsonl'
PRICE = 'polymorphic-tensile/tools/cover11/price.py'
OBSERVATION = registry.OUT / 'fp8-observed.json'
FILLS = [76, 152, 228, 304]
PRESSURE = [0, .5, 1, 4]


def frozen(pin, file):
    manifest = parse(release.blob(pin, release.REGISTRY))
    raw = release.blob(pin, file)
    require(manifest[file]['sha256'] == sha(raw), 'unfrozen calibration')
    return raw


def definition(forecast):
    witness = release.push(BRANCH, DEFINITION)
    git('merge-base', '--is-ancestor', DEFINITION, forecast['revision'])
    require(release.chronology(witness)[1] <= release.chronology(forecast)[1], 'late profile contract')
    design = frozen(DEFINITION, PLAN)
    require(design == frozen(forecast['revision'], PLAN) and parse(design)['schema'] == 'cover11/fp8-array/1',
            'array contract changed before forecast')
    price = release.blob(DEFINITION, PRICE)
    require(release.blob(forecast['revision'], PRICE) == price, 'price definitions changed before L3')
    return dict(definition=DEFINITION, published=witness['pushed'], forecast=forecast['revision'],
                notes_sha256=sha(release.blob(DEFINITION, 'polymorphic-tensile/notes/codex-cover11.md')),
                design_sha256=sha(design), price_sha256=sha(price))


def verify_fields(profile, ledger):
    receipt = profile['receipt']
    require(profile['schema'] == 'cover11/fp8-array-rates/1' and profile['fills'] == FILLS
            and profile['pressure_knots'] == PRESSURE and profile['arch'] == 'gfx942'
            and profile['gpus'] == ['6', '7'] and profile['sku'] == 'M3000100' and profile['power_cap_w'] == 750
            and profile['units'] == 'GHz in fills order', 'wrong profile population')
    require(ledger and profile['receipt_sha256'] == receipt['sha256'] == sha(ledger)
            and receipt['post'] == {'6': 0, '7': 0} and 0 < receipt['seconds'] < 560, 'wrong calibration receipt')
    for rates, coverage, pressure, steps in zip(profile['profiles'], profile['coverage'], PRESSURE, (0, 8, 4, 1), strict=True):
        require(rates['pressure'] == coverage['pressure'] == pressure and coverage['steps'] == steps
                and coverage['attempted_per_fill'] == 15 and len(rates['ghz']) == len(coverage['valid_per_fill']) == 4
                and all(isinstance(count, int) and 7 <= count <= 15 for count in coverage['valid_per_fill'])
                and all(type(rate) in (int, float) and 0 < rate < 2.2 for rate in rates['ghz']), 'invalid clock or coverage')


def validate(pin):
    raw = frozen(pin, PROFILE)
    profile = parse(raw)
    ledger = release.blob(pin, LEDGER)
    verify_fields(profile, ledger)
    receipt = profile['receipt']
    source = receipt['pin']
    git('merge-base', '--is-ancestor', DEFINITION, source)
    git('merge-base', '--is-ancestor', source, pin)
    design = frozen(DEFINITION, PLAN)
    require(frozen(source, PLAN) == design and receipt['forecast'] == sha(design), 'different array design')
    entries = list(map(parse, ledger.splitlines()))
    require(entries[0]['kind'] == 'busyrate9-pool' and entries[0]['sha256'] == sha(design)
            and entries[0]['commit'] == source and entries[-1]['kind'] == 'busyrate9-pool-end'
            and entries[-1]['codes'] == [0, 0], 'different calibration run')
    with TemporaryDirectory() as folder:
        script = Path(folder) / 'array.py'
        script.write_bytes(release.blob(DEFINITION, 'polymorphic-tensile/tools/cover11/array.py'))
        spec = importlib.util.spec_from_file_location('registered_array', script)
        array = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(array)
        measurements = array.measure([entry for entry in entries if entry['kind'] == 'busyrate9-capture'])
        certificate = array.certificate(measurements, entries)
    require(all(profile[name] == value for name, value in {**measurements, **certificate}.items()),
            'profile cannot be replayed from the measurement receipt')
    return dict(profile=PROFILE.removeprefix('polymorphic-tensile/'), sha256=sha(raw), receipt_sha256=sha(ledger),
                measurement=source, schema=profile['schema'], fills=FILLS, pressure_knots=PRESSURE,
                coverage=profile['coverage'], primary='Fp8')


def publication(tip):
    git('merge-base', '--is-ancestor', DEFINITION, tip)
    changes = git('log', '--format=%H', DEFINITION + '..' + tip, '--', PROFILE).splitlines()
    if not changes:
        require(not git('ls-tree', '--name-only', tip, '--', PROFILE), 'unexpected preexisting rates')
        return None
    require(len(changes) == 1 and git('diff', '--diff-filter=A', '--name-only', changes[0] + '^', changes[0], '--',
            PROFILE) == PROFILE, 'amended or withdrawn calibration')
    return changes[0]


def live():
    tip = git('ls-remote', '--exit-code', 'origin', 'refs/heads/' + BRANCH.split('/', 1)[1]).split()[0]
    observed = release.push(BRANCH, tip)
    require(tip == observed['verified_tip'], 'origin moved during profile observation')
    return observed


def observe():
    require(not OBSERVATION.exists(), 'first observation is immutable')
    observed = live()
    added = publication(observed['revision'])
    if not added:
        return None
    result = dict(first_observed=observed, revision=added, **validate(added))
    save(OBSERVATION, compact(result), True)
    return result


def decision():
    latest = live()
    added = publication(latest['revision'])
    if added is None:
        require(not OBSERVATION.exists(), 'lost observed profile')
        return dict(revision=latest['revision'], first_observed=latest, profile=None, primary='Fp-reuse')
    record = parse(verified(OBSERVATION, release.OWN))
    first = record['first_observed']
    witness = release.push(BRANCH, first['revision'])
    require(publication(first['revision']) == added and first['pushed'] == witness['pushed']
            and first['verified_tip'] == first['revision'] and first['branch'] == BRANCH
            and record == dict(first_observed=first, revision=added, **validate(added)), 'invalid first observation')
    release.chronology(first)
    return record


def check_at_issue(control, registration):
    observed = control['first_observed']
    require(release.chronology(observed)[2] <= release.chronology(registration)[0], 'observation after registration')
    added = publication(live()['revision'])
    witness = release.push(BRANCH, control['revision'])
    if control['profile']:
        require(control == decision() and added == control['revision'], 'wrong L4 profile')
    else:
        require(control['primary'] == 'Fp-reuse' and not publication(control['revision']), 'false fallback')
        if added:
            require(release.chronology(release.push(BRANCH, added))[1] > release.chronology(registration)[1],
                    'qualifying profile already available at L4 registration')
    require(release.chronology(witness)[1] <= release.chronology(registration)[1], 'late calibration choice')
    return witness


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--observe', action='store_true')
    record = observe() if parser.parse_args().observe else decision()
    print('not published' if record is None else (record['primary'], record['revision']))
