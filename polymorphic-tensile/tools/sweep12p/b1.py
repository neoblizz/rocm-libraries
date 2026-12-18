"""Usage: imported by sweep12p.register; frozen B1 full Equality offer and adapter."""

from functools import lru_cache
import importlib.util
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest.mock import patch

from eval12 import plan, preflight
from graph_origami.evidence import ROOT, git, parse, require, sha


PIN = '9d039a876eb'
EDIT = 'graph/edits/codex-cov12b-unreleased_multiple_key_guards.json'


def blob(name):
    return subprocess.check_output(['git', 'show', f'{PIN}:polymorphic-tensile/{name}'], cwd=ROOT.parent)


@lru_cache(maxsize=1)
def supply():
    git('merge-base', '--is-ancestor', PIN, 'origin/pt/codex-cov12b')
    registry = parse(blob('orchestration/ledger/frozen.json'))
    edit = blob(EDIT)
    require(sha(edit) == registry['polymorphic-tensile/' + EDIT]['sha256'], 'unfrozen B1')
    evidence = parse(edit)['evidence']
    raw = blob(evidence['supply'])
    offer = parse(raw)
    require(sha(raw) == evidence['sha256'] and not offer['registration'] and offer['extension'] == 'b1'
            and offer['abi'] == 'abi4m' and len(offer['rows']) == 1, 'wrong B1 offer')
    return offer, sha(raw)


def export(root):
    inputs = supply()[0]['inputs']
    folder = root / 'tools/cov12b'
    folder.mkdir(parents=True, exist_ok=True)
    for name, digest in [('fnuz.py', inputs['modules']['fnuz.py']), ('price.py', inputs['adapter'])]:
        raw = blob('tools/cov12b/' + name)
        require(sha(raw) == digest, 'B1 source drift')
        (folder / name).write_bytes(raw)
    return folder / 'fnuz.py'


def route(root, env):
    export(root)
    for name, digest in supply()[0]['inputs']['policy'].items():
        require(sha((root / name).read_bytes()) == digest, 'changed P1')
    env.update(PYTHONPATH=f'tools:tools/demand:{Path.home()}/pt-data/codex-busyrate9/native/py',
               HIP_VISIBLE_DEVICES='-1', ROCR_VISIBLE_DEVICES='')
    return ['python3', '-B', '-m', 'cov12b.price']


def serialize(frame, remote):
    offer, _ = supply()
    with TemporaryDirectory() as directory:
        spec = importlib.util.spec_from_file_location('b1_wire', export(Path(directory)))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with patch.dict(preflight.WIRES, {'b1': module}):
            raw, build, jobs = plan.serialize(frame, 'b1', remote)
    require(build == offer['build'] and sha(raw) == build['packets_sha256'] and
            {case: job['packets_sha256'] for case, job in jobs.items()} == offer['packet_hashes'], 'B1 packet drift')
    return raw, build, jobs
