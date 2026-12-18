"""Usage: tools/gfx1201_10/cpu.sh -m cpu11.w2_replay. Verify public W2 Linux gate without a GPU."""

from cpu11 import pilot_score, supply, w2, w2_graph, wire
from graph_origami.evidence import git, parse, require, sha, verified


B8 = '2015e2c7d1429e5204a3f9b5de3bea6c4f373e55'
B10 = 'ed5d7c768ea9f0559bba517784615192438f078b'
LOCAL_GATE = '6d92916d32406a41c425af6d66b4cfdfbbdb9e1b'
LINUX = '2c7b74e7d14d3ade7a16351ba93b7eb3f167306c'


def transcript(case, proof, row, device):
    """Change only the device line and omit the workstation's stderr diagnostic."""
    wire.replay(case, proof, row)
    require(row['phase'] == 'gate', 'expected an untimed control')
    header = 'DEVICE {arch} {wgp} {runtime} {driver} {clock_khz} {gpu}\n'.format(**device)
    stdout = (header + row['header'].split('\n', 1)[1] + 'END\n').encode()
    rebuilt = wire.receive(case, proof, 'gate', stdout, b'')
    require(all(row[key] == rebuilt[key] for key in ('packets', 'gates', 'identity')), 'different Linux binding')
    return sha(stdout), rebuilt['transcript']


def gate():
    git('merge-base', '--is-ancestor', B8, B10)
    git('merge-base', '--is-ancestor', B10, 'origin/pt/codex-burst11')
    public = parse(supply.blob(B8, 'graph/burst11/w-gate-verified.json'))
    registry = parse(supply.blob(B8, 'orchestration/ledger/frozen.json'))
    pilot, cases, proofs = w2.inputs()
    local = parse(verified(pilot_score.FILES['gate'], LOCAL_GATE))['records']
    require([row['id'] for row in local] == list(cases) and public['freeze'] == w2.FREEZE, 'different controls')
    files, hashes = {}, {}
    for row in local:
        key = row['id']
        output, hashes[key] = transcript(cases[key], proofs[key], row, public['device'])
        files[f'jobs/w-gate/gate/{key}.stdout'] = output
        files[f'jobs/w-gate/gate/{key}.stderr'] = sha(b'')
    require(public['transcripts'] == {'gate': hashes}, 'Linux probe transcript differs')
    files['kit/events.cpp'] = pilot['local']['assembled']
    files['kit/staging.hpp'] = pilot['local']['staging']
    plans = {}
    for kind in ('gate', 'timed', 'counter'):
        name = f'graph/burst11/w-{kind}.json'
        raw = supply.blob(B8, name)
        plan = parse(raw)
        require(sha(raw) == registry['polymorphic-tensile/' + name]['sha256'] and plan['kind'] == kind and
                plan['forecast'] == w2.FREEZE and plan['reader'] == w2_graph.READER and plan['cases'] == list(cases)
                and plan['ordinals'] == ['0'], 'unbound Linux command')
        if kind != 'gate':
            require(plan['binding'] == plans['gate']['binding'] and plan['counter_pin'] == LINUX and
                    plan['counter_forecast_sha256'] == sha(verified(w2_graph.EDIT, LINUX)) and
                    files.items() <= plan['files'].items() and plans['gate']['files'].items() <= plan['files'].items(),
                    'changed Linux gate')
        plans[kind] = plan
    binding = plans['gate']['binding']
    card = binding['devices']['0']
    require(public['device'] == dict(arch=binding['device'], gpu=card['product'], wgp=32, runtime=card['runtime'],
                                     driver=card['driver'], clock_khz=binding['max_mhz'] * 1000), 'wrong Linux device')
    name = 'graph/burst11/w-counter-r48.json'
    raw = supply.blob(B10, name)
    changed = parse(raw)
    worker = sha(supply.blob(B10, 'orchestration/slurm_worker.py'))
    seals = parse(supply.blob(B10, 'orchestration/ledger/frozen.json'))
    require(sha(raw) == seals['polymorphic-tensile/' + name]['sha256'] and
            changed == dict(plans['counter'], worker_sha256=worker), 'R48 changed more than the worker')
    plans['counter-r48'] = changed
    return public, plans


if __name__ == '__main__':
    public, plans = gate()
    print('Linux gate:', len(public['transcripts']['gate']), 'exact transcripts;', len(plans), 'ptq seals')
