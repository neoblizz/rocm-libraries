"""Usage: imported by sweep12p.register for the frozen C20 packed Equality adapter."""

from functools import lru_cache
import importlib.util
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from graph_origami.evidence import ROOT, git, parse, require, sha


PIN = 'a84d2f33630'
EDIT = 'graph/edits/codex-cov12-eqs.json'


def blob(name):
    return subprocess.check_output(['git', 'show', f'{PIN}:polymorphic-tensile/{name}'], cwd=ROOT.parent)


@lru_cache(maxsize=1)
def supply():
    git('merge-base', '--is-ancestor', PIN, 'origin/pt/codex-cov12')
    registry = parse(blob('orchestration/ledger/frozen.json'))
    edit = blob(EDIT)
    require(sha(edit) == registry['polymorphic-tensile/' + EDIT]['sha256'], 'unfrozen C20 edit')
    evidence = parse(edit)['evidence']
    raw = blob(evidence['supply'])
    offer = parse(raw)
    require(sha(raw) == evidence['sha256'] and offer['extension'] == 'x3s' and offer['abi'] == 'abi3s'
            and not offer['registration'] and offer['inputs'] == evidence['inputs'], 'C20 drift')
    return offer, sha(raw)


def export(root):
    offer, _ = supply()
    for name, digest in offer['inputs']['p1'].items():
        require(sha((root / name).read_bytes()) == digest, 'P1 builder drift')
    folder = root / 'tools/cov12'
    folder.mkdir(parents=True, exist_ok=True)
    for name in ['eqwire.py', 'prepare.sh', 'plain.patch']:
        content = blob('tools/cov12/' + name)
        require(sha(content) == offer['inputs']['builder'][name], 'C20 source drift')
        (folder / name).write_bytes(content)
    (folder / 'prepare.sh').chmod(0o700)
    return folder / 'eqwire.py'


def route(root, env):
    export(root)
    env.update(PYTHONPATH=f'tools:tools/demand:{Path.home()}/pt-data/codex-busyrate9/native/py',
               HIP_VISIBLE_DEVICES='-1', ROCR_VISIBLE_DEVICES='')
    return ['python3', '-B', '-m', 'cov12.eqwire']


def serialize(frame, remote):
    with TemporaryDirectory() as directory:
        root = Path(directory)
        (root / 'tools').mkdir()
        (root / 'graph').symlink_to(ROOT / 'graph')
        for name in ['model12', 'xcov11', 'cover11', 'eval10']:
            (root / 'tools' / name).symlink_to(ROOT / 'tools' / name)
        spec = importlib.util.spec_from_file_location('c20_wire', export(root))
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        try:
            spec.loader.exec_module(module)
            module.ROOT = root
            raw, build, tasks = module.serialize(frame, remote)
        finally:
            del sys.modules[spec.name]
    hashes = supply()[0]['packet_hashes']
    require(all(job['packets_sha256'] == hashes[case] for case, job in tasks.items()), 'C20 packet drift')
    return raw, build, tasks
