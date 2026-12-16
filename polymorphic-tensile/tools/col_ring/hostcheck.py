#!/usr/bin/env python3
"""Usage: [COL_PANEL=square] python3 -B hostcheck.py [--acquire]. Default: verify published host probes (CPU)."""

import argparse
import json
import os
from pathlib import Path
import subprocess

from edits import QUALIFIED
from evidence import Trace, load
from layout import CELLS, SQUARE
from panel import BUILD, DATA, TOOLS, digest, ensure
from report import read_record, validate
from run import CLIENT, TEARDOWN, fingerprint


HOST = BUILD / 'handoff/tensilelite/libtensilelite-host.so.1'
HOST_SHA = '6f2eb8050f6532874ffca9318b2ca944c30f674d7e7d7ee6431253ac97584d96'
COLUMNS = BUILD / 'handoff/columns'
CONTROL = ('q512', 'kv8192', 'gate128')
NAMES = QUALIFIED if SQUARE else CONTROL
LABEL = 'cap' if SQUARE else 'unchanged'
OUT = TOOLS.parents[1] / f'data/codex_col_band_host_{LABEL}.json'
RAW = DATA / 'handoff-probes'
CALLS = (('A', 'general'), ('C', 'general'), ('C', 'columns'))


def build_column_probe():
    source = (TOOLS / 'client.cpp').read_text()
    for function in ('prepare', 'validate'):
        expression = f'tensors.{function}(problem, "general"'
        ensure(source.count(expression) == 1, 'probe source drift')
        source = source.replace(expression, expression.replace('general', 'columns'))
    library = BUILD / 'release/library'
    include = TOOLS.parents[2] / 'projects/hipblaslt/library/include'
    generated = COLUMNS.with_suffix('.cpp')
    generated.write_text(source)
    subprocess.run(['/opt/rocm/bin/hipcc', '--offload-arch=gfx1201', '-std=c++20', '-O3', '-DROCM_USE_FLOAT16',
                    '-I' + str(include), '-I/opt/rocm/include', generated, '-o', COLUMNS,
                    '-L' + str(library), '-lhipblaslt', f'-Wl,-rpath,{library}', '-lcrypto'],
                   check=True)


def invoke(name, item, arm, fill):
    case = CELLS[name]
    binary = COLUMNS if fill == 'columns' else CLIENT
    paths = [HOST.parent, BUILD / 'release/library', BUILD / 'release/origami', Path('/opt/rocm/lib')]
    env = dict(PATH=os.environ['PATH'], HOME=str(Path.home()), PANEL_UNDER_LOCK='1', TENSILE_DB='0x8040',
               LD_LIBRARY_PATH=':'.join(map(str, paths)), HIPBLASLT_TENSILE_LIBPATH=str(BUILD / 'base/library/gfx1201'))
    libraries = subprocess.check_output(['ldd', binary], env=env, text=True)
    ensure(libraries.count('libtensilelite-host.so.1 => ' + str(HOST) + ' ') == 1, 'wrong host link')
    frontend = BUILD / 'release/library/libhipblaslt.so.1'
    ensure(libraries.count('libhipblaslt.so.1 => ' + str(frontend) + ' ') == 1, 'wrong frontend link')
    args = [binary, 'probe', name, case.pin.dtype, item['symbol'], case.rows, case.columns, case.depth,
            case.pin.height, case.pin.width, case.pin.depth, case.threads, item['scoped'], case.pin.uid, arm]
    result = subprocess.run(list(map(str, args)), env=env, capture_output=True, text=True, timeout=45)
    ensure(result.returncode == 0 and result.stderr in ('', TEARDOWN), 'library probe refused or failed')
    return result.stdout


def check(name, lines, archive, panel):
    case = CELLS[name]
    item = archive['manifest'][str(case.index)]
    ensure(isinstance(lines, list) and len(lines) == len(CALLS), 'missing handoff call')
    for (arm, fill), text in zip(CALLS, lines, strict=True):
        ensure(isinstance(text, str) and text.count('$BUILD') == 2, 'missing scoped path')
        trace = Trace(text.replace('$BUILD', str(BUILD)), name, item, 'probe', archive['device'])
        result = trace.probe(arm, fill)
        expected = dict(archive['cells'][name]['probes'][arm], validation=list(panel[name][0][fill][arm]))
        ensure(result == expected, f'{name}/{arm}/{fill}: mismatched path or bytes')


def verify(rows, archive, panel):
    ensure(rows.keys() == set(NAMES), 'handoff panel')
    for name in NAMES:
        row = rows[name]
        ensure(set(row) == {'host', 'traces'} and row['host'] == HOST_SHA, 'host record')
        check(name, row['traces'], archive, panel)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--acquire', action='store_true')
    parser.add_argument('--locked', choices=NAMES, help=argparse.SUPPRESS)
    args = parser.parse_args()
    archive = read_record()
    panel = validate(archive)
    if args.acquire or args.locked:
        ensure(fingerprint() == (archive['manifest'], archive['build']), 'changed base library')
        ensure(digest(HOST.read_bytes()) == HOST_SHA, 'unrecognized transfer build')
    if args.locked:
        ensure(os.environ.get('PANEL_UNDER_LOCK') == '1' and not args.acquire, 'missing lock')
        name = args.locked
        item = archive['manifest'][str(CELLS[name].index)]
        lines = [invoke(name, item, arm, fill).replace(str(BUILD), '$BUILD') for arm, fill in CALLS]
        check(name, lines, archive, panel)
        with (RAW / (name + '.json')).open('x') as output:
            json.dump(dict(host=digest(HOST.read_bytes()), traces=lines), output)
        return
    if args.acquire:
        RAW.mkdir(parents=True, exist_ok=True)
        build_column_probe()
        rows = {}
        for name in NAMES:
            path = RAW / (name + '.json')
            if not path.exists():
                subprocess.run([TOOLS.parent / 'codex_remap/locked.sh', Path(__file__).resolve(), '--locked', name],
                               env={**os.environ, 'PATH': '/opt/rocm/bin:' + os.environ['PATH']}, check=True)
            row = load(path.read_text())
            ensure(row['host'] == digest(HOST.read_bytes()), 'stale handoff')
            check(name, row['traces'], archive, panel)
            rows[name] = row
        verify(rows, archive, panel)
        payload = json.dumps(rows, indent=1, sort_keys=True) + '\n'
        ensure(str(Path.home()) not in payload, 'absolute path in evidence')
        OUT.write_text(payload)
    rows = load(OUT.read_text())
    verify(rows, archive, panel)
    for name in NAMES:
        print(LABEL, name, 'A/C paths, general and column hashes match; host', HOST_SHA[:12])


if __name__ == '__main__':
    main()
