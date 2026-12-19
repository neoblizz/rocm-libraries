"""Usage: masked python3 -B -m sweep12p.register P17 [--write]. B8 E offers only."""

from functools import lru_cache
from pathlib import Path
import subprocess
import sys

from eval10.timed import REGISTRY, blob
from eval12 import forecast
from graph_origami.evidence import git, parse, require, sha
from perfwave9.panel import compact


PIN = 'ee8d54c2f6f'
PREFIX = 'polymorphic-tensile/'
OWNER = 'origin/pt/codex-cov12b'
PEER = 'origin/pt/codex-sweep12s'


@lru_cache(maxsize=1)
def supply():
    registry = parse(blob(PIN, REGISTRY))

    def frozen(name):
        path = PREFIX + 'graph/edits/codex-cov12b-' + name + '.json'
        raw = blob(PIN, path)
        require(sha(raw) == registry[path]['sha256'], 'unsealed E edit')
        return parse(raw)['evidence'], sha(raw)

    link, digest = frozen('e-link')
    source = dict(pin=git('rev-parse', PIN), link=digest, handoff=link['handoff'], parents={},
                  rates=sha(blob(PIN, PREFIX + 'graph/codex-cov12b/ewriter-rates.json')))
    frame = dict(rows=[], releases={}, kernels={}, packet_hashes={})
    for name in ('auxiliary_E', 'fp8_E'):
        evidence, edit = frozen(name)
        raw = blob(PIN, PREFIX + evidence['supply'])
        offer = parse(raw)
        require(offer['inputs']['rates'] == source['rates'] and sha(raw) == evidence['sha256']
                and not offer['registration'] and offer['extension'] == 'b4e'
                and offer['abi'] == 'abi4aux', 'wrong E offer')
        source['parents'][name] = dict(edit=edit, supply=sha(raw), selector=sha(compact(offer['selector'])))
        frame['rows'].extend(offer['rows'])
        for key in ('releases', 'kernels', 'packet_hashes'):
            require(not frame[key].keys() & offer[key].keys(), 'overlapping E tranches')
            frame[key].update(offer[key])
    require(len(frame['rows']) == 3 and set(link['offers']) == {row['id'] for row in frame['rows']}, 'E roster')
    for row in frame['rows']:
        item = link['offers'][row['id']]
        require(item['digit'] == sha(row['logic_file'].encode())[0] and item['owner_at_B8'] == 'codex-sweep12p'
                and frame['packet_hashes'][row['id']] == item['packets_sha256'], 'wrong owner or packet')
    return frame, source


def intake(proof):
    frame, source = supply()
    git('merge-base', '--is-ancestor', source['handoff'], proof['tips'][PEER])
    git('merge-base', '--is-ancestor', source['pin'], proof['tips'][OWNER])
    controls = PREFIX + 'graph/codex-cov12b/b6e-plan.json'
    require(proof['plans'][controls] == sha(blob(PIN, controls)), 'missing B6/B7 exclusions')
    return frame['rows'], source


def export(*args, data=None):
    names = [*forecast.ARCHIVE, 'graph/codex-cov12b', 'graph/edits/codex-cov12b-*.json']
    with forecast.archive(PIN, names) as (root, env):
        env.update(PYTHONPATH='tools', HIP_VISIBLE_DEVICES='-1', ROCR_VISIBLE_DEVICES='')
        return subprocess.check_output([sys.executable, '-B', Path(__file__).resolve(), *args], cwd=root,
                                       env=env, input=data)


def serialize(frame, remote):
    answer = parse(export('pack', str(int(remote)), data=compact(frame)))
    require({case: job['packets_sha256'] for case, job in answer['jobs'].items()} == supply()[0]['packet_hashes'],
            'changed B8 packets')
    return answer['stream'].encode('ascii'), answer['build'], answer['jobs']


def route(root, env):
    export('overlay', root)
    env.update(PYTHONPATH=f'tools:tools/demand:{Path.home()}/pt-data/codex-busyrate9/native/py',
               HIP_VISIBLE_DEVICES='-1', ROCR_VISIBLE_DEVICES='')
    return ['python3', '-B', '-m', 'cov12b.aux_price']


if __name__ == '__main__':
    from cov12b import aux_archive, aux_control, aux_wire, oracle
    from eval12 import plan, preflight

    if sys.argv[1] == 'overlay':
        aux_archive.overlay(Path(sys.argv[2]))
    else:
        frame = parse(sys.stdin.buffer.read())
        cut = aux_control.screen()['preflight']
        require(aux_wire.d27(frame, cut)['flags'] == {'11111': 6}, 'not all E predicates passed')
        raw, build, jobs = oracle.serialize(frame, cut)
        if sys.argv[2] == '1':
            preflight.WIRES['b4e'] = oracle
            plan.PROBES['b4e'] = oracle.PROBE
            require(plan.serialize(frame, 'b4e', True) == (raw, build, jobs), 'pool B7 mismatch')
        require(build['probe'] == parse(oracle.JOBS.read_bytes())['build']['probe'], 'not the B7 oracle')
        sys.stdout.buffer.write(compact(dict(stream=raw.decode('ascii'), build=build, jobs=jobs)))
