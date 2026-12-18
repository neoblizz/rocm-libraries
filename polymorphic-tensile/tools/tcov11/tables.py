#!/usr/bin/env python3
"""Usage: tools/tcov11/disk.py tools/cover11/cpu.sh python3 -B -m tcov11.tables mixed|equality [--jobs 4]."""

import argparse
from collections import defaultdict
from pathlib import Path
import re
import shlex
import shutil
import subprocess
from tempfile import TemporaryDirectory

from graph_origami.evidence import ROOT, parse, require, sha, verified
from tcov11 import census, disk, frontier, releases, supply


PREFIX = {'mixed': 'Mixed', 'equality': 'EqFn', 'side': 'Aux', 'epilogue': 'Plain', 'double': 'Double',
          'converted': 'Convert', 'integer': 'IntDest'}
SMALL = {'converted': 'converted_mfma_type', 'integer': 'int8_dest'}


def groups(target):
    sources = parse(verified(census.RESIDUAL, supply.T0))['files']
    screen = parse(frontier.TARGET.read_bytes())['files']
    result = defaultdict(dict)
    for path, entry in screen.items():
        if target in SMALL and sources[path]['class_name'] != SMALL[target]:
            continue
        if entry['group'] != ('other' if target in SMALL else target):
            continue
        item = sources[path]
        require(item['class_name'] in frontier.FAMILIES[entry['group']], 'not in this source class')
        family = item['family']
        suffix = Path(path).name.split('_', 4)[4]
        release = PREFIX[target] + family[0] + sha(suffix.encode())[:10]
        require(family in ('Equality', 'GridBased') and item['layout'] not in result[release], 'ambiguous group')
        result[release][item['layout']] = dict(path=path, **item)
    require(result, 'no source tables')
    return dict(result)


def build(name, group, jobs):
    disk.admit()
    require(Path('/dev/dxg').samefile('/dev/null') and 1 <= jobs <= 4, 'masked CPU and bounded compile only')
    paths = {census.prior.BASE / entry['path']: entry['source'] for entry in group.values()}
    require(all(sha(path.read_bytes()) == digest for path, digest in paths.items()), 'different logic file')
    family, = {entry['family'] for entry in group.values()}
    target = census.DATA / name
    if not target.exists():
        recipe = (ROOT / 'tools/steer8/build_libs.sh').read_text()
        recipe = recipe.replace('family=aquavanjaram/gfx942/GridBased', 'family=aquavanjaram/gfx942/' + family)
        command = 'cp ' + shlex.join([str(path) for path in paths]) + ' "library/$family/"\n'
        recipe, count = re.subn(r'for t in BBS HSS BSS; do.*?\ndone\n', command, recipe, flags=re.S)
        require(count == 1, 'wave-2 recipe mismatch')
        with TemporaryDirectory(dir='/dev/shm', prefix='tcov11-') as scratch:
            temp = Path(scratch) / name
            with (census.DATA / (name + '.log')).open('wb') as log:
                subprocess.run(['bash', '-s', '--', temp, releases.GENERATOR, str(jobs)], input=recipe.encode(),
                               stdout=log, stderr=subprocess.STDOUT, check=True)
            shutil.copytree(temp / 'Tensile/library/gfx942', releases.folder(name))
            for receipt in ('logic.sha256', 'device.sha256'):
                shutil.copyfile(temp / receipt, target / receipt)
    recorded = {Path(path).name: digest for digest, path in
                (line.split() for line in (target / 'logic.sha256').read_text().splitlines())}
    require(recorded == {path.name: digest for path, digest in paths.items()}, 'different release')
    subprocess.run(['sha256sum', '-c', '--quiet', target / 'device.sha256'], cwd=releases.folder(name), check=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('target', choices=PREFIX)
    parser.add_argument('--jobs', type=int, default=4)
    args = parser.parse_args()
    for name, group in groups(args.target).items():
        print(name, len(group), sum(item['keys'] for item in group.values()), 'keys', flush=True)
        build(name, group, args.jobs)
