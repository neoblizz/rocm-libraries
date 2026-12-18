#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m eval12.preflight x1|x3f [--write]. Native D27, no pricing."""

import argparse
from collections import Counter, defaultdict
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from cover11 import releases, wire as typed
from eval12 import census
from eval12.history import DATA, history, path
from graph_origami.evidence import ROOT, parse, require, sha, unique
from perfwave9.panel import compact, save
from tcov11 import mixed, preflight
from xcov11 import wire as native


WIRES = dict(x1=typed, x3f=native, x3s=native, x4m=mixed, x4e=mixed)


def probe(extension):
    require(Path('/dev/dxg').samefile('/dev/null'), 'mask HIP before D27')
    if extension in ('x4m', 'x4e'):
        return preflight.binary('abi4m')
    folder = DATA / ('selector-' + extension)
    source, binary, library = (folder / 'receipt').read_text().splitlines()
    expected = subprocess.check_output([ROOT / 'tools/eval12/selector.sh', extension, '--source']).decode().strip()
    require(source == expected and sha((folder / 'pack').read_bytes()) == binary and library == preflight.LOCAL_HOST
            == sha((releases.GENERATOR / 'tensilelite/libtensilelite-host.so').read_bytes()), 'changed selector')
    return folder / 'pack', dict(source=source, binary=binary, library=library)


def endpoints(rows, raw):
    expected = unique(((row['id'], arm), (row['index'], row[field])) for row in rows
                      for arm, field in [('S', 'natural'), ('T', 'parts')])
    refused, flags = defaultdict(list), Counter()
    for line in raw.decode('ascii').splitlines():
        case, arm, *numbers = line.split()
        index, picked, hardware, initial, endpoint, support, split = map(int, numbers)
        require((case, arm) in expected and expected.pop((case, arm)) == (index, split), 'unknown endpoint or split')
        bits = (hardware, initial, endpoint, support)
        require(set(bits) <= {0, 1}, 'invalid predicate return')
        result = (int(picked == index), *bits)
        signature = ''.join(map(str, result))
        flags[signature] += 1
        if signature != '11111':
            refused[case].append([arm, picked, signature])
    require(not expected, 'incomplete D27')
    return refused, flags


def eligible(frame, extension, executable, directory):
    wire = WIRES[extension]
    for row in frame['rows']:
        wire.identity(row, frame['kernels'][row['uid']])
    raw = wire.pack_input(frame)
    env = dict(os.environ, LD_LIBRARY_PATH=f'{releases.GENERATOR}/tensilelite:/opt/rocm/lib:/opt/rocm/llvm/lib')
    result = subprocess.check_output([executable, directory], input=raw, env=env)
    rejected, flags = endpoints(frame['rows'], result)
    accepted = [row for row in frame['rows'] if row['id'] not in rejected]
    return accepted, dict(inputs=sha(raw), output=sha(result), flags=flags, refusals=len(rejected),
                          refused_sha256=sha(compact(rejected)), examples=sorted(rejected.items())[:4])


def load(name, stage):
    report = parse(path(name, stage + '.json').read_bytes())
    kind = 'leads' if stage == 'census' else 'eligible'
    raw = (DATA / f'{name}-{kind}.json').read_bytes()
    require(sha(raw) == report[kind + '_sha256'], 'different ' + stage)
    return report, parse(raw)


def screen(extension, source, rows, manifests):
    require(rows and source['extension'] == extension, 'empty or wrong structural screen')
    executable, receipt = probe(extension)
    by_file = defaultdict(list)
    for row in rows:
        by_file[row['logic_file']].append(row)
    results, accepted, returns = {}, [], Counter()
    with TemporaryDirectory() as directory:
        for job in census.tables(extension, manifests):
            name, folder, _ = job
            file, header, items, _ = census.read(extension, job, manifests)
            link = Path(directory) / name
            if not link.exists():
                link.symlink_to(folder, target_is_directory=True)
            batch = by_file.pop(file, [])
            evidence = source['files'][file]
            require(link.resolve() == folder.resolve() and evidence['table'] == header['table'] and
                    sha(compact(batch)) == evidence['leads_sha256'], 'unbound D27 input')
            if not batch:
                continue
            kernels = {row['uid']: items[row['index']] for row in batch}
            valid, check = eligible(dict(rows=batch, kernels=kernels), extension, executable, directory)
            accepted.extend(valid)
            returns.update(check['flags'])
            results[file] = dict(table=header['table'], tested=len(batch), accepted=len(valid), **check)
            print(file, len(batch), '->', len(valid), flush=True)
    require(not by_file and sum(returns.values()) == 2 * len(rows), 'untested candidates')
    raw = compact(accepted)
    (DATA / f'{extension}-eligible.json').write_bytes(raw)
    return dict(schema='eval12/D27/1', census=sha(compact(source)), extension=extension, build=receipt,
                flags='top1, hardware, initial problem, endpoint problem, software', endpoints=returns,
                tested=len(rows), accepted=len(accepted), files=results, eligible=census.summary(accepted),
                eligible_sha256=sha(raw))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('extension', choices=WIRES)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    report, leads = load(args.extension, 'census')
    result = screen(args.extension, report, leads, history()[2][args.extension])
    save(path(args.extension, 'd27.json'), compact(result), args.write)
    print(result['endpoints'], result['eligible'])
