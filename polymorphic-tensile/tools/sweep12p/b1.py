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
ALLOCATION = 'graph/edits/codex-cov12b-unreleased_allocation_bound.json'
HANDOFF = '04ab9f0d7a106a6f901965e943a38f36b83873a4'


def blob(name):
    return subprocess.check_output(['git', 'show', f'{PIN}:polymorphic-tensile/{name}'], cwd=ROOT.parent)


@lru_cache(maxsize=2)
def supply(group='P16'):
    name = {'P16': EDIT, 'P20': ALLOCATION}[group]
    git('merge-base', '--is-ancestor', PIN, 'origin/pt/codex-cov12b')
    registry = parse(blob('orchestration/ledger/frozen.json'))
    edit = blob(name)
    require(sha(edit) == registry['polymorphic-tensile/' + name]['sha256'], 'unfrozen B1')
    evidence = parse(edit)['evidence']
    raw = blob(evidence['supply'])
    offer = parse(raw)
    require(sha(raw) == evidence['sha256'] and not offer['registration'] and offer['extension'] == 'b1'
            and offer['abi'] == 'abi4m' and len(offer['rows']) == 1, 'wrong B1 offer')
    return offer, sha(raw)


def intake(proof):
    offer, digest = supply('P20')
    git('merge-base', '--is-ancestor', HANDOFF, proof['tips']['origin/pt/codex-sweep12s'])
    git('merge-base', '--is-ancestor', PIN, proof['tips']['origin/pt/codex-cov12b'])
    control = 'graph/codex-cov12b/b1ab-plan.json'
    require(proof['plans']['polymorphic-tensile/' + control] == sha(blob(control)), 'missing AB control')
    row, = offer['rows']
    decisions = offer['files'][row['logic_file']]['decisions']
    decision, = [item for item in decisions if item.get('id') == row['id']]
    require(row['id'] == 'cov12b-e6c32cdcc449ebb4' and sha(row['logic_file'].encode())[0] == 'b'
            and decision['reason'] == 'fresh' and decision['physical'] == row['stratum'] == 'F'
            and (decision['logical'], decision['padded']) == (134217728, 139460608)
            and offer['selector']['flags'] == {'11111': 2}, 'wrong S29 transfer')
    return offer['rows'], dict(pin=git('rev-parse', PIN), supply=digest, handoff=HANDOFF,
                               packets=offer['packet_hashes'], logical=decision['logical'], padded=decision['padded'])


def export(root, group):
    inputs = supply(group)[0]['inputs']
    folder = root / 'tools/cov12b'
    folder.mkdir(parents=True, exist_ok=True)
    for name, digest in [('fnuz.py', inputs['modules']['fnuz.py']), ('price.py', inputs['adapter'])]:
        raw = blob('tools/cov12b/' + name)
        require(sha(raw) == digest, 'B1 source drift')
        (folder / name).write_bytes(raw)
    return folder / 'fnuz.py'


def route(root, env, group):
    export(root, group)
    for name, digest in supply(group)[0]['inputs']['policy'].items():
        require(sha((root / name).read_bytes()) == digest, 'changed P1')
    env.update(PYTHONPATH=f'tools:tools/demand:{Path.home()}/pt-data/codex-busyrate9/native/py',
               HIP_VISIBLE_DEVICES='-1', ROCR_VISIBLE_DEVICES='')
    return ['python3', '-B', '-m', 'cov12b.price']


def serialize(frame, remote):
    group = frame['cohort']
    offer, _ = supply(group)
    with TemporaryDirectory() as directory:
        spec = importlib.util.spec_from_file_location('b1_wire', export(Path(directory), group))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with patch.dict(preflight.WIRES, {'b1': module}):
            raw, build, jobs = plan.serialize(frame, 'b1', remote)
    require(build == offer['build'] and sha(raw) == build['packets_sha256'] and
            {case: job['packets_sha256'] for case, job in jobs.items()} == offer['packet_hashes'], 'B1 packet drift')
    return raw, build, jobs
