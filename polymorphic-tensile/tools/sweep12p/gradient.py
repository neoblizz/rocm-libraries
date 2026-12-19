"""Usage: tools/cover11/cpu.sh python3 -B -m sweep12p.register P19 (masked local preview)."""

from functools import lru_cache
from pathlib import Path
import subprocess
import sys

from eval10.timed import REGISTRY, blob
from eval12 import forecast
from graph_origami.evidence import git, parse, require, sha
from perfwave9.panel import compact


PIN = 'fd92a5cf1a6'
PREFIX = 'polymorphic-tensile/'
OWNER = 'origin/pt/codex-cov12b'
PEER = 'origin/pt/codex-sweep12s'
EDIT = PREFIX + 'graph/edits/codex-cov12b-gradient_B-odd.json'
CONTROL = PREFIX + 'graph/codex-cov12b/b9g-plan.json'


@lru_cache(maxsize=1)
def supply():
    raw = blob(PIN, EDIT)
    require(sha(raw) == parse(blob(PIN, REGISTRY))[EDIT]['sha256'], 'unsealed gradient offer')
    evidence = parse(raw)['evidence']
    data = blob(PIN, PREFIX + evidence['supply'])
    offer = parse(data)
    row, = offer['rows']
    require(sha(data) == evidence['sha256'] and offer['inputs'] == evidence['inputs'] and not offer['registration']
            and offer['selector']['flags'] == {'11111': 2} and offer['probe'] == ['codex-cov12b', 'abi9grad']
            and row['wire'] == offer['extension'] == 'b9g' and row['id'] == 'cov12b-a7391999e5d94c42'
            and offer['proof_case'] == 'cov12b-97bd4a8561144462', 'different B9 offer')
    handoff = evidence['handoff']
    require(offer['handoff'] == handoff and handoff['digit'] == sha(row['logic_file'].encode())[0] == 'b'
            and handoff['owner_at_offer'] == 'codex-sweep12p', 'wrong B9 owner')
    return offer, dict(pin=git('rev-parse', PIN), edit=sha(raw), supply=sha(data), handoff=handoff,
                       service=offer['inputs']['service'], packets=offer['packet_hashes'])


def intake(proof):
    offer, source = supply()
    git('merge-base', '--is-ancestor', source['pin'], proof['tips'][OWNER])
    git('merge-base', '--is-ancestor', source['handoff']['pin'], proof['tips'][PEER])
    require(proof['plans'][CONTROL] == offer['inputs']['proofs']['registration'] == sha(blob(PIN, CONTROL)),
            'missing B9G exclusion')
    return offer['rows'], source


def serialize(frame, remote):
    names = [*forecast.ARCHIVE, 'graph/codex-cov12b', 'graph/edits/codex-cov12b-*.json',
             'graph/codex-cov12/residual-census.json', 'graph/codex-tcov11/frontier.json',
             'graph/codex-tcov11/side-dense.json', 'graph/eval12/history.json', 'graph/edits/codex-model12-p1.json']
    with forecast.archive(PIN, names) as (root, env):
        screen = parse((root / 'graph/codex-cov12b/b9-screen.json').read_bytes())
        for name, digest in screen['inputs']['source_contract'].items():
            target = root.parent / name
            raw = blob(PIN, name)
            require(sha(raw) == digest and target.resolve().is_relative_to(root.parent), 'wrong B9 source')
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
        env.update(PYTHONPATH=f'tools:{Path.home()}/pt-data/codex-busyrate9/native/py',
                   HIP_VISIBLE_DEVICES='-1', ROCR_VISIBLE_DEVICES='')
        result = parse(subprocess.check_output([sys.executable, '-B', Path(__file__).resolve(), str(int(remote))],
                                               cwd=root, env=env, input=compact(frame)))
    offer, _ = supply()
    require(result['build'] == offer['build'] and result['selector'] == offer['selector'] and
            {case: job['packets_sha256'] for case, job in result['jobs'].items()} == offer['packet_hashes'],
            'changed B9 verifier or packet')
    return result['stream'].encode('ascii'), result['build'], result['jobs']


def route(root, env):
    offer, source = supply()
    for name in ('odd.py', 'odd_price.py'):
        path = 'tools/cov12b/' + name
        raw = blob(source['service'], PREFIX + path)
        require(sha(raw) == offer['inputs']['modules'][name] and not (root / path).exists(), 'B9 overlay drift')
        (root / path).parent.mkdir(exist_ok=True)
        (root / path).write_bytes(raw)
    env.update(PYTHONPATH=f'tools:tools/demand:{Path.home()}/pt-data/codex-busyrate9/native/py',
               HIP_VISIBLE_DEVICES='-1', ROCR_VISIBLE_DEVICES='')
    return ['python3', '-B', '-m', 'cov12b.odd_price']


if __name__ == '__main__':
    from cov12b import odd_control, odd_live, odd_scan
    from eval12 import plan, preflight

    frame = parse(sys.stdin.buffer.read())
    stream, cut = odd_scan.packets(frame)
    raw, build, jobs = odd_live.serialize(frame, odd_control.screen()['preflight'])
    require(raw == stream, 'different B9 selector and packer inputs')
    if sys.argv[1] == '1':
        preflight.WIRES['b9g'] = odd_live
        plan.PROBES['b9g'] = odd_live.PROBE
        require(plan.serialize(frame, 'b9g', True) == (raw, build, jobs), 'pool B9 mismatch')
    sys.stdout.buffer.write(compact(dict(stream=raw.decode('ascii'), build=build, jobs=jobs, selector=cut['d27'])))
