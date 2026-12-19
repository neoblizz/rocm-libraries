"""Usage: masked python3 -B -m sweep12s.x3eq (C20 packet preview, not registration)."""

from contextlib import contextmanager
from functools import lru_cache
import importlib.util
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from graph_origami.evidence import ROOT, git, parse, require, sha
from perfwave9.panel import compact


PIN = 'a84d2f33630'
WIRES = {'x3f': ('eqf', 'abi3f', 4), 'x3s': ('eqs', 'abi3s', 8)}


def blob(name):
    return subprocess.check_output(['git', 'show', f'{PIN}:polymorphic-tensile/{name}'], cwd=ROOT.parent)


@lru_cache(maxsize=2)
def supply(extension):
    tag, abi, _ = WIRES[extension]
    git('merge-base', '--is-ancestor', PIN, 'origin/pt/codex-cov12')
    registry = parse(blob('orchestration/ledger/frozen.json'))
    name = f'graph/edits/codex-cov12-{tag}.json'
    edit = blob(name)
    require(sha(edit) == registry['polymorphic-tensile/' + name]['sha256'], 'unfrozen C20 edit')
    evidence = parse(edit)['evidence']
    raw = blob(evidence['supply'])
    offer = parse(raw)
    require(sha(raw) == evidence['sha256'] and offer['extension'] == extension and offer['abi'] == abi
            and not offer['registration'] and offer['inputs'] == evidence['inputs'], 'C20 drift')
    return offer, sha(raw)


def shard(extension):
    offer, _ = supply(extension)
    rows = [row for row in offer['rows'] if sha(row['logic_file'].encode())[0] in '89abcdef']
    require(len(rows) == WIRES[extension][2], 'wrong Slurm shard')
    return rows


def export(root, extension):
    offer, _ = supply(extension)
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


@contextmanager
def adapter(extension):
    require(Path('/dev/dxg').samefile('/dev/null'), 'mask dxg')
    with TemporaryDirectory() as directory:
        root = Path(directory)
        (root / 'tools').mkdir()
        (root / 'graph').symlink_to(ROOT / 'graph')
        for name in ['model12', 'xcov11', 'cover11', 'eval10']:
            (root / 'tools' / name).symlink_to(ROOT / 'tools' / name)
        spec = importlib.util.spec_from_file_location('c20_wire', export(root, extension))
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        try:
            spec.loader.exec_module(module)
            module.ROOT = root
            yield module
        finally:
            del sys.modules[spec.name]


def serialize(frame):
    extension = frame['extension']
    with adapter(extension) as module:
        raw, build, tasks = module.serialize(frame, remote=False)
    hashes = supply(extension)[0]['packet_hashes']
    require(tasks.keys() == {row['id'] for row in frame['rows']} and
            all(job['packets_sha256'] == hashes[case] for case, job in tasks.items()), 'C20 packet drift')
    return raw, build, tasks


def parts(frame, kernels, packets, builds):
    from eval12.plan import frame_for

    require(frame['extensions'] == list(WIRES) and frame['history']['C20'] == git('rev-parse', PIN), 'wrong C20 plan')
    for extension in WIRES:
        part = frame_for(dict(frame, kernels=kernels), extension)
        require(part['rows'] == shard(extension), 'different Equality panel')
        build = builds[extension]
        size = 3 * len(part['rows'])
        stream = b''.join(packets.splitlines(keepends=True)[:size])
        require(sha(stream) == build['packets_sha256'], 'different C20 packet split')
        packets = packets[len(stream):]
        with adapter(extension) as module:
            request = module.pack_input(part)
            require(sha(request) == build['input_sha256'], 'C20 input drift')
            yield module, part, stream, request
    require(not packets, 'trailing packets')


def forecast(frame, payload, builds):
    rows, calls = {}, {}
    for module, part, stream, _ in parts(frame, parse(payload[1]), payload[2], builds):
        result = module.prices(part, stream.decode('ascii'), power_cap_w=750, cus=304)
        require(rows.keys().isdisjoint(result), 'duplicate C20 case')
        rows.update(result)
        calls[part['extension']] = dict(revision=frame['history']['C20'], packets_sha256=sha(stream),
                                        output_sha256=sha(compact(result)))
    return rows, calls


if __name__ == '__main__':
    for extension in WIRES:
        offer, digest = supply(extension)
        rows = shard(extension)
        frame = dict(offer, rows=rows, kernels={row['uid']: offer['kernels'][row['uid']] for row in rows},
                     releases={row['release']: offer['releases'][row['release']] for row in rows})
        raw, build, jobs = serialize(frame)
        print(extension, len(jobs), digest, sha(raw))
