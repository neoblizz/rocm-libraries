#!/usr/bin/env python3
"""Usage: codex_review_counterguard5.py EXT_REV [--witness] — scratch-only standalone score replay."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from codex_review_counterplan5 import EDIT
from codex_review_freeze5 import parse
from codex_review_pub4 import PREFIX, git, published
from codex_review_queue import require


ORIGINAL = 'de795647f8b'
ALT = 'graph/edits/codex-origami-ext-layout.json'
SCORE = 'tools/origami_ext/counter_score.py'
RECEIPT = 'graph/origami/counter-gfx950.json'
FAULTS = ('price', 'plan', 'projection', 'drop', 'primary', 'agreement', 'partial', 'uid', 'rc')


def mutate(document, fault):
    if fault == 'partial':
        document['slots'].pop()
    elif fault == 'uid':
        document['slots'][0]['uid'] = document['slots'][1]['uid']
    elif fault == 'rc':
        document['slots'][0]['rc'] = 2
    elif fault == 'plan':
        document['predicted_delta']['plan_sha256'] = '0' * 64
    elif fault == 'projection':
        document['predicted_delta']['comparisons']['gfx942:22:slab']['busy_pct'] = 9999
    else:
        oracle = document['predicted_delta']['comparisons']
        report = document['measured_delta']['gfx950']
        key = 'gfx950:30:sk3'
        if fault == 'price':
            oracle[key]['busy_pct'] = 9999
        elif fault == 'drop':
            del oracle[key], report['contrasts'][key]
        elif fault == 'primary':
            require(report['primary'] is True, 'changed control')
            report['primary'] = 1
        elif fault == 'agreement':
            item = report['rows']['gfx950:11:inc']['agreement']
            require(item['mfma'] is True, 'changed agreement')
            item['mfma'] = 1
        else:
            raise ValueError(fault)


def snapshot_environment(target, directory):
    meta = str(directory / 'snapshot.git')
    objects = git('rev-parse', '--path-format=absolute', '--git-path', 'objects').decode().strip()
    subprocess.run(['git', 'init', '--quiet', '--bare', meta], check=True)
    env = dict(os.environ, GIT_DIR=meta, GIT_WORK_TREE=str(directory), GIT_OPTIONAL_LOCKS='0',
               GIT_ALTERNATE_OBJECT_DIRECTORIES=objects, PYTHONPATH='tools', ROCR_VISIBLE_DEVICES='',
               HIP_VISIBLE_DEVICES='-1')
    subprocess.run(['git', 'update-ref', '--no-deref', 'HEAD', target.rev], cwd=directory, env=env, check=True)
    return env


def challenge(target, directory, witness):
    project = directory / PREFIX
    names = git('ls-tree', '-r', '--name-only', target.rev, '--', PREFIX + 'tools/origami_ext',
                PREFIX + 'graph/origami', PREFIX + 'bench/remote').decode().splitlines()
    selected = [name[len(PREFIX):] for name in names if name.endswith('.py') or '/counter-' in name]
    for name in [EDIT, ALT, *selected]:
        path = project / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(git('show', f'{target.rev}:{PREFIX}{name}'))
    env = snapshot_environment(target, directory)

    def accepts():
        process = subprocess.run([sys.executable, '-B', SCORE], env=env, cwd=project,
                                 capture_output=True, text=True, timeout=30)
        if process.returncode == 0:
            require('primary 11 endpoints' in process.stdout and 'diagnostic ONLY 9 endpoints' in process.stdout,
                    'did not replay both devices')
            return True
        require('ValueError:' in process.stderr, 'unexpected replay failure: ' + process.stderr.splitlines()[-1])
        return False

    require(accepts(), 'clean report rejected')
    accepted = []
    for fault in FAULTS:
        path = project / (ALT if fault == 'projection' else RECEIPT if fault in FAULTS[6:] else EDIT)
        original = path.read_bytes()
        document = parse(original)
        mutate(document, fault)
        path.write_text(json.dumps(document, sort_keys=True, indent=2, allow_nan=False) + '\n')
        if accepts():
            accepted.append(fault)
        path.write_bytes(original)
    require(accepts(), 'control did not recover')
    print('accepted', len(accepted), '/', len(FAULTS), accepted)
    if witness:
        require(target.rev.startswith(ORIGINAL) and tuple(accepted) == FAULTS[:6], 'wrong R112 witness')
    else:
        require(not accepted, 'admitted bad evidence')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('--witness', action='store_true')
    args = parser.parse_args()
    with TemporaryDirectory() as scratch:
        challenge(published('codex-origami-ext', args.revision), Path(scratch), args.witness)
