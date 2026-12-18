#!/usr/bin/env python3
"""Usage: tools/review12_snapshot.sh REV env PYTHONPATH=tools:tools/demand python3 -BP "$PWD/tools/review12_slurm.py" gate S01 [S02 ...]."""

from datetime import datetime
from pathlib import Path
import re
import subprocess
import sys

from graph_origami.evidence import git, parse, require, sha, verified
from perfwave9.panel import compact
from sweep12s import replay, stratum, transport
from sweep12s.register import DATA, OWN, path


def publication(branch, revision, *, containing=False):
    require(branch == OWN and re.fullmatch('[0-9a-f]{40}', revision), 'publication ref')
    git('merge-base', '--is-ancestor', revision, 'HEAD')
    git('merge-base', '--is-ancestor', 'HEAD', OWN)
    history = subprocess.check_output(['git', 'reflog', 'show', '--date=iso-strict', '--format=%H %gD %gs', OWN],
                                      cwd=Path(__file__).parent, text=True)
    events = re.findall(rf'^([0-9a-f]{{40}}) refs/remotes/{OWN}@\{{([^}}]+)\}} update by push$', history, re.M)
    if containing:
        ancestors = set(git('rev-list', '--ancestry-path', revision + '..' + OWN).splitlines()) | {revision}
        tip = next(tip for tip, _ in reversed(events) if tip in ancestors)
        git('merge-base', '--is-ancestor', revision, tip)
    else:
        tip = revision
    matches = [stamp for commit, stamp in events if commit == tip]
    require(len(matches) == 1, 'no unique push event')
    require(datetime.fromisoformat(git('show', '-s', '--format=%cI', revision)) <= datetime.fromisoformat(matches[0]),
            'committed after publication')
    return dict(pushed=matches[0])


def reveal(group, proof):
    def first(suffix):
        name = path(group, suffix).relative_to(replay.ROOT.parent).as_posix()
        revisions = git('log', '--format=%H', '--diff-filter=A', 'HEAD', '--', ':(top)' + name).splitlines()
        require(len(revisions) == 1, 'missing or reintroduced ' + name)
        verified(path(group, suffix), revisions[0])
        return revisions[0]

    seal = first('commitment.json')
    labels = first('labels.jsonl')
    require(first('trace.json') == labels, 'separate trace')
    git('merge-base', '--is-ancestor', proof['revision'], seal + '^')
    git('merge-base', '--is-ancestor', seal, labels + '^')
    pushed = [publication(OWN, pin, containing=True)['pushed'] for pin in (seal, labels)]
    end, sealed, public = map(datetime.fromisoformat, [proof['end'], *pushed])
    require(end <= sealed < public, 'not sealed before public labels')
    trace = {key: value for key, value in proof.items() if key not in ('rows', 'replicates')}
    require(compact(trace) == verified(path(group, 'trace.json'), 'HEAD'), 'trace drift')
    print(group, 'seal and reveal', *pushed)


def devices(folder, plan):
    record = parse((folder / 'receipt.json').read_bytes())
    binding = plan['binding']
    raw = transport.source('orchestration/slurm_worker.py')
    worker = stratum.variant(raw, binding['d21b']['sku'], True, binding['node_sha256'])
    require(record['matches'] and not record['cpu_only'] and record['device'] == 'mi300x' and
            worker == (folder / 'worker.py').read_bytes() and sha(worker) == plan['worker_sha256'], 'worker')
    pre = parse((folder / 'preflight.json').read_bytes())
    require(pre == {key: value for key, value in record.items() if key not in ('end', 'returncode')}, 'preflight')
    pairs = re.findall(r'GPU\[(\d+)\]\s*:\s*PCI Bus:\s*([\da-f:.]+)\s*$', (folder / 'bus').read_text(), re.I | re.M)
    buses = {index: address.lower() for index, address in pairs}
    require(len(pairs) == len(buses) == len(set(buses.values())) == 8 and buses.keys() == record['cards'].keys(),
            'SMI coverage')
    devices = binding['devices']
    require(binding['cu'] == 304 and len({item['smi'] for item in devices.values()}) == len(devices) and
            set(plan['ordinals']) == devices.keys(), 'logical devices')
    for slot, fixed in devices.items():
        address = buses[fixed['smi']]
        hip = parse((folder / ('hip' + slot)).read_bytes())
        require(hip['bus'] == address and sha(address.encode()) == fixed['bus_sha256'], 'bus translation')
        pci = parse((folder / f'pci{slot}.json').read_bytes())
        require([pci[key] for key in ('vendor', 'device', 'revision')] == ['0x1002', '0x74a1', '0x00'] and
                201310208 * 1024 <= pci['vram_bytes'] <= 192 * 2**30, 'PCI device or revision')
        card = record['cards'][fixed['smi']]
        require(card['power_cap_w'] == 750 and card['sku'] == binding['d21b']['sku'] and
                (card['compute_mode'], card['memory_mode']) == ('SPX', 'NPS1') and
                min(card['mclk_mhz'], card['sclk_mhz']) > 0, 'live cap, mode or clock')


def audit(group, kind):
    timed = kind == 'timed'
    plan = replay.read(group, kind + '-freeze')
    folder = DATA / 'jobs' / f's12-{group.lower()}-{kind}' / 'out'
    pin = parse((folder / 'prior.json').read_bytes())['commit']
    registry = parse(git('show', pin + ':polymorphic-tensile/orchestration/ledger/frozen.json').encode())
    for suffix in ([kind + '-freeze'] + (['prices'] if timed else [])):
        file = path(group, suffix + '.json')
        name = file.relative_to(replay.ROOT.parent).as_posix()
        require(sha(verified(file, pin)) == registry[name]['sha256'], 'ptq digest')
    devices(folder, plan)
    for name, digest in plan['files'].items():
        source = DATA if name.startswith('stage/') else transport.STASH
        if name.startswith(('d21/abi3f/', 'd21/abi3s/')):
            source = DATA / 'c20'
        require(sha((source / name).read_bytes()) == digest, 'staged input drift: ' + name)
    packets = verified(path(group, 'packets.tsv'), pin)
    require(sha(packets) == plan['files'][f'stage/{group}/packets.tsv'], 'packet drift')
    proof = replay.audit(group, timed)
    clocks = proof['utilization']['clocks']
    require(all(min(card['sclk_mhz'], card['mclk_mhz']) > 0 for sample in clocks for card in sample.values()),
            'missing payload clocks')
    if timed:
        reveal(group, proof)
        seal = replay.read(group, 'commitment')
        raw = replay.labels(replay.read(group, 'plan'), proof, replay.read(group, 'jobs')['jobs'])
        require(raw == verified(path(group, 'labels.jsonl'), 'HEAD') and sha(raw) == seal['labels_sha256'] and
                seal['timing_revision'] == pin and seal['receipt_sha256'] == proof['receipt_sha256'] and
                seal['forecast_sha256'] == plan['prices_sha256'], 'reveal drift')
    else:
        raw = compact(proof)
        require(raw == verified(path(group, 'gate.json'), 'HEAD'), 'gate drift')
    print(group, kind, proof['job'], sha(raw)[:16], len(proof['rows']), len(proof['batches']),
          'clock samples', len(clocks), 'margin_s', proof['after_push_s'])


if __name__ == '__main__':
    require(Path('/dev/dxg').samefile('/dev/null') and len(sys.argv) >= 3 and sys.argv[1] in ('gate', 'timed'),
            'use masked snapshot; specify gate or timed and panel(s)')
    replay.origin_push = publication
    for panel in sys.argv[2:]:
        audit(panel, sys.argv[1])
