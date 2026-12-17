#!/usr/bin/env python3
"""Usage: python3 -B tools/demand/acquire.py gate|measure FULL_SHA run HOST BUILD [LIMIT] | capture | check."""

from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess
import sys

from guard import DATA, HERE, check, encode, read, sha, write
from probe import OUT, ROOT, pinned, revision_time
from protocol import bracket, check_receipt, parse_frame, permit, pins, scheduled


STEERING = ROOT / 'sessions/codex-demand/ORCHESTRATOR.md'
DATE = ['date', '--utc', '-Ins']
STAGE = 'pt-data/codex-demand/panel'


def clock(host):
    first = subprocess.check_output(DATE, text=True).strip()
    remote = subprocess.check_output(['ssh', '-o', 'BatchMode=yes', host, *DATE], text=True).strip()
    last = subprocess.check_output(DATE, text=True).strip()
    result = dict(workstation_before=first, remote=remote, workstation_after=last)
    bracket(result)
    return result


def setup(stage, revision):
    after = revision_time(revision)
    panel = read(OUT / 'panel.json')
    pinned(OUT / 'panel.json', revision)
    for name, value in panel['sources'].items():
        path = (ROOT / 'orchestration' / name if name == 'gpu-lock.sh' else
                ROOT / 'tools/graph_origami' / name if name == 'fresh_probe.cpp' else HERE / name)
        check(sha(pinned(path, revision)) == value, 'unsealed source ' + name)
    forecast = None
    if stage == 'measure':
        forecast = read(OUT / 'forecast.json')
        pinned(OUT / 'forecast.json', revision)
        check(sha(pinned(OUT / 'gate.json', revision)) == forecast['gate_sha256'], 'gate drift')
    cases = scheduled(panel, stage, forecast)
    return panel, cases, after, None if forecast is None else sha(encode(forecast))


def replay_attempt(item, panel, stage, revision, row, prior, ordinal, attempt, forecast_sha, previous):
    authorization = item['receipt']['pins']['approval']
    expected = pins(panel, stage, revision, row, prior, ordinal, attempt, authorization, forecast_sha)
    last = check_receipt(item, expected, previous)
    outcome = item['receipt']['outcome']
    if outcome == 'prelaunch_busy':
        return last, None
    if outcome == 'failed':
        return last, dict(refusal=item['stdout'].splitlines()[-1])
    return last, dict(refusal=None, **parse_frame(item['stdout'], row['launch'], prior))


def request(host, build, path, stage, expected):
    check(re.fullmatch(r'[A-Za-z0-9_-]+', host) and not host.startswith('-')
          and re.fullmatch(r'[A-Za-z0-9_./-]+', build), 'machine parameters')
    path.mkdir()
    before = clock(host)
    issued = datetime.fromisoformat(expected['approval']['issued'][7:].replace('Z', '+00:00')).timestamp()
    check(issued < bracket(before)[1], 'wait for remote clock to pass approval UTC')
    write(path / 'start.json', dict(clock_before=before, pins=expected))
    command = f'cd ~/{STAGE} && python3 -B collect.py {stage} ~/{build}'
    call = subprocess.run(['ssh', '-o', 'BatchMode=yes', host, command], input=encode(expected), capture_output=True)
    after = clock(host)
    write(path / 'transport.json', dict(clock_after=after, rc=call.returncode, stdout=sha(call.stdout),
                                        stderr=sha(call.stderr)))
    (path / 'remote').write_bytes(call.stdout)
    (path / 'errors').write_bytes(call.stderr)
    check(call.returncode == 0, 'transport or lock error; inspect and retain the attempt')


def retrieve(path):
    check(not path.is_symlink() and {file.name for file in path.iterdir()} ==
          {'start.json', 'transport.json', 'remote', 'errors'} and all(
              file.is_file() and not file.is_symlink() and file.stat().st_nlink == 1 for file in path.iterdir()),
          'incomplete transport')
    begin, end = read(path / 'start.json'), read(path / 'transport.json')
    check(encode(end) == encode(dict(rc=0, clock_after=end['clock_after'], stdout=sha((path / 'remote').read_bytes()),
                                     stderr=sha((path / 'errors').read_bytes()))), 'transport failure')
    item = read(path / 'remote')
    check(encode(begin) == encode(dict(clock_before=begin['clock_before'], pins=item['receipt']['pins'])),
          'wrong start record')
    return dict(item, clock_before=begin['clock_before'], clock_after=end['clock_after'])


def run(stage, revision, *remote):
    panel, cases, previous, forecast_sha = setup(stage, revision)
    folder = DATA / stage
    folder.mkdir(exist_ok=True)
    existing = set(folder.iterdir())
    attempts, count = [], 0
    limit = int(remote[2]) if len(remote) == 3 else len(cases)
    for ordinal, (row, prior) in enumerate(cases):
        attempt = 0
        while True:
            path = folder / f'{ordinal:03}.{attempt:03}'
            if path in existing:
                existing.remove(path)
            else:
                check(not existing and remote, 'missing or noncontiguous acquisition')
                if count >= limit:
                    return None
                authorization = permit(STEERING, stage, revision)
                expected = pins(panel, stage, revision, row, prior, ordinal, attempt, authorization, forecast_sha)
                request(*remote[:2], path, stage, expected)
                count += 1
            item = retrieve(path)
            attempts.append(item)
            previous, result = replay_attempt(item, panel, stage, revision, row, prior, ordinal, attempt,
                                              forecast_sha, previous)
            if result is not None:
                if count:
                    print(ordinal, stage, result['refusal'] or 'complete', flush=True)
                break
            if count:
                print(ordinal, 'prelaunch_busy; stop', flush=True)
                return None
            attempt += 1
    check(not existing, 'unaccounted attempts')
    return dict(registration=revision, attempts=attempts)


def checked(stage, revision, publication=None):
    panel, cases, previous, forecast_sha = setup(stage, revision)
    path = OUT / (stage + '.json')
    document = read(path)
    check(set(document) == {'registration', 'attempts'} and document['registration'] == revision, 'unbound attempts')
    records = iter(document['attempts'])
    parsed = {}
    for ordinal, (row, prior) in enumerate(cases):
        attempt = 0
        while True:
            item = next(records, None)
            check(item is not None, 'partial acquisition')
            previous, result = replay_attempt(item, panel, stage, revision, row, prior, ordinal, attempt,
                                              forecast_sha, previous)
            if result is not None:
                parsed[row['id']] = result
                break
            attempt += 1
    check(next(records, None) is None and len(parsed) == len(cases), 'extra or duplicate rows')
    if publication:
        pinned(path, publication)
        check(previous < revision_time(publication) + 1, 'receipt after publication')
        subprocess.run(['git', 'merge-base', '--is-ancestor', revision, publication], cwd=ROOT, check=True)
    return parsed


if __name__ == '__main__':
    stage, revision, command, *arguments = sys.argv[1:]
    check(stage in ('gate', 'measure') and command in ('run', 'capture', 'check'), __doc__)
    if command == 'run':
        check(len(arguments) in (2, 3), __doc__)
        run(stage, revision, *arguments)
    else:
        if command == 'capture':
            write(OUT / (stage + '.json'), run(stage, revision))
        results = checked(stage, revision, *arguments)
        print(sum(not row['refusal'] for row in results.values()), 'passed of', len(results))
