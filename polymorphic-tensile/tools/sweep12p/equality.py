#!/usr/bin/env python3
"""Usage: imported by sweep12p.register and eval12.forecast for the frozen C3 Equality release."""

from functools import lru_cache
from pathlib import Path
import subprocess

from graph_origami.evidence import ROOT, git, parse, require, sha
from perfwave9 import worker


COV = '4f8659fc5d8'
WIRES = ('x4e', 'x4p')


def blob(name):
    return subprocess.check_output(['git', 'show', f'{COV}:polymorphic-tensile/{name}'], cwd=ROOT.parent)


@lru_cache(maxsize=None)
def supply(extension):
    require(extension in WIRES, 'unreleased interface')
    git('merge-base', '--is-ancestor', COV, 'origin/pt/codex-cov12')
    edit = f'graph/edits/codex-cov12-{extension}.json'
    registry = parse(blob('orchestration/ledger/frozen.json'))
    require(sha(blob(edit)) == registry['polymorphic-tensile/' + edit]['sha256'], 'unfrozen cov12 route')
    evidence = parse(blob(edit))['evidence']
    raw = blob(evidence['supply'])
    require(sha(raw) == evidence['sha256'], 'changed supply')
    offer = parse(raw)
    require(offer['extension'] == extension and sha(blob('tools/cov12/route.py')) ==
            offer['inputs']['builder']['route.py'], 'wrong binding')
    return offer


def place(jobs, extensions):
    require(extensions[-1] == 'x1' and len(extensions) <= 8, 'mixed panel layout')
    for index, extension in enumerate(extensions):
        lanes = list(range(index, 8)) if extension == 'x1' else [index]
        part = {case: job for case, job in jobs.items() if job['wire'] == extension}
        for gpu, shard in worker.partition(part, lanes).items():
            require(shard, 'empty ABI lane')
            for cases in shard.values():
                for case in cases:
                    jobs[case]['forced_gpu'] = gpu


def route(root, env, extension):
    offer = supply(extension)
    for name, expected in offer['inputs']['p1'].items():
        require(sha((root / name).read_bytes()) == expected, 'P1 price source drift')
    target = root / 'tools/cov12/route.py'
    target.parent.mkdir(exist_ok=True)
    target.write_bytes(blob('tools/cov12/route.py'))
    env.update(PYTHONPATH=f'tools:tools/demand:{Path.home()}/pt-data/codex-busyrate9/native/py',
               HIP_VISIBLE_DEVICES='-1', ROCR_VISIBLE_DEVICES='')
    return ['python3', '-B', '-m', 'cov12.route']
