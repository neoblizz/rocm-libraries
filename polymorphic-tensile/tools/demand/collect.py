#!/usr/bin/env python3
"""Usage: python3 -B collect.py verify|gate|measure BUILD; acquire.py supplies each authorized request."""

import json
from pathlib import Path
import re
import subprocess
import sys

import guard
from guard import HERE, check, digest, encode, read, stamp, utc
from protocol import pins, scheduled


def runtime(build, panel):
    device = panel['device']
    library = HERE / 'Tensile/library/gfx942'
    check({path.name: digest(path) for path in library.iterdir()} == device['images'], 'different device release')
    check(all(digest(HERE / name) == expected for name, expected in panel['sources'].items()), 'driver drift')
    check(digest(HERE / 'frame') == device['binary_sha256'] and digest(HERE / 'frame.cpp') == device['compiled_sha256'],
          'binary drift')
    env = guard.environment()
    env.update(LD_LIBRARY_PATH=f'{build}/library:{build}/tensilelite:/opt/rocm/lib',
               HIPBLASLT_TENSILE_LIBPATH=str(library), PT_DEMAND_LOCKED='1')
    linked = subprocess.check_output(['ldd', '-r', str(HERE / 'frame')], env=env, text=True,
                                     stderr=subprocess.STDOUT)
    check(not re.search(r'not found|undefined symbol', linked), 'unresolved dependency')
    resolved = [Path(path).resolve() for path in re.findall(r' => (\S+) \(0x', linked)]
    for name, expected in device['host'].items():
        path = (Path('/opt/rocm/lib') if '/' not in name else build) / name
        check(path.resolve() in resolved and digest(path) == expected, 'host release mismatch')
    return env


def collect(stage, build):
    request = sys.stdin.buffer.read()
    identity = json.loads(request)
    panel = read(HERE / 'panel.json')
    frozen = HERE / 'forecast.json'
    forecast = read(frozen) if stage == 'measure' else None
    ordinal, attempt = identity['ordinal'], identity['attempt']
    check(type(ordinal) is int and ordinal >= 0 and type(attempt) is int and attempt >= 0, 'invalid ordinal')
    row, prior = scheduled(panel, stage, forecast)[ordinal]
    expected = pins(panel, stage, identity['registration'], row, prior, ordinal, attempt,
                    identity['approval'], None if forecast is None else digest(frozen))
    check(encode(expected) == request and stamp(utc()) > stamp(identity['approval']['issued'][7:26] + '.000000+00:00'),
          'different approval or stage')
    environment = runtime(build, panel)
    folder = HERE / stage
    folder.mkdir(exist_ok=True)
    for earlier in range(attempt):
        path = folder / f'{ordinal:03}.{earlier:03}'
        start, end = read(path / 'start.json'), read(path / 'end.json')
        check({entry.name for entry in path.iterdir()} == {'start.json', 'end.json'}
              and encode(start) == encode(dict(started=end['started'], pins=end['pins'], rc=None, before=None,
                                              after=None, outcome='failed'))
              and encode(end) == encode(dict(start, outcome='prelaunch_busy', ended=end['ended']))
              and stamp(start['started']) < stamp(end['ended']) < stamp(utc())
              and encode(dict(end['pins'], approval=identity['approval'], attempt=attempt)) == request
              and end['pins']['attempt'] == earlier, 'cannot repeat previous execution')
    target = folder / f'{ordinal:03}.{attempt:03}'
    command = [str(HERE / 'frame'), stage, *map(str, row['launch']), prior]
    try:
        guard.run(target, expected, command, environment)
    except (BlockingIOError, subprocess.CalledProcessError):
        pass
    record = read(target / 'end.json')
    if record['outcome'] == 'prelaunch_busy':
        check(not (target / 'stdout').exists() and not (target / 'stderr').exists(), 'launched busy')
        stdout = None
    else:
        guard.capture(target)
        stdout = (target / 'stdout').read_bytes().decode('ascii')
    sys.stdout.buffer.write(encode(dict(receipt=record, stdout=stdout)))


if __name__ == '__main__':
    operation, release = sys.argv[1:3]
    if operation == 'verify':
        runtime(Path(release), read(HERE / 'panel.json'))
        print('CPU release preflight passed')
    else:
        with guard.locked():
            collect(operation, Path(release))
