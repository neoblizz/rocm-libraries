"""Usage: from snap3/cpu11/polymorphic-tensile: tools/gfx1201_10/cpu.sh ABS_PATH/w_read.py w-timed|d25-gate."""

from pathlib import Path
from statistics import median
import sys
import tempfile

from cpu11 import w2
from graph_origami.evidence import encode
from receipts import DATA, checked_job, parse, receipt, require, sha, stamp
from w import CASES, PHASES


def clocks(samples):
    result = dict(samples=len(samples))
    for key in ('sclk_mhz', 'mclk_mhz'):
        values = [row[key] for row in samples if key in row]
        if values:
            result[key] = dict(n=len(values), minimum=min(values), median=median(values), maximum=max(values))
    return result


def passes(tag, target, callback=None):
    directory, plan, proof = checked_job(tag)
    pilot, cases, _ = w2.inputs()
    kind = plan['kind']
    mode = plan['commands'][tag][-1]
    require(plan['cases'] == list(cases) == CASES and plan['forecast'] == w2.FREEZE and plan['ordinals'] == ['0'],
            'exposure or forecast drift')
    previous = stamp(proof['start'])
    pids, hashes, samples = set(), {}, []
    for phase in PHASES[kind]:
        folder = target / phase
        folder.mkdir()
        for job in pilot['jobs']:
            key = job['id']
            path = directory / phase / key
            report, digest = receipt(directory, key, phase, job['stdin'][phase].encode(), plan['groups'][mode])
            require(previous <= stamp(report['start']) < stamp(report['end']) <= stamp(proof['end'])
                    and report['pid'] not in pids, 'process reuse or missing barrier')
            pids.add(report['pid'])
            previous = stamp(report['end'])
            hashes[phase + '/' + key] = digest
            samples.extend(map(parse, path.with_suffix('.clocks').read_bytes().splitlines()))
            (folder / (key + '.stdout')).symlink_to(path.with_suffix('.stdout'))
            if callback:
                callback(path, report, cases[key], folder / (key + '.jsonl'))
            else:
                (folder / (key + '.stderr')).symlink_to(path.with_suffix('.stderr'))
    proof.update(processes=hashes, clocks=clocks(samples))
    return proof, plan


def d25_gate(directory, gate, plan):
    from cpu11 import witness
    require(gate['tag'] == 'd25-gate' and plan['kind'] == 'gate' and
            plan['d25d']['witness'] == witness.D25D, 'wrong D25d gate')
    return dict(proof=gate, score=witness.read(directory, 'gate', plan['binding']))


def replay_gate():
    with tempfile.TemporaryDirectory(dir=DATA) as temporary:
        directory = Path(temporary)
        return d25_gate(directory, *passes('d25-gate', directory))


def audit(tag, callback=None, gate_tag='w-gate'):
    with tempfile.TemporaryDirectory(dir=DATA) as temporary:
        directory = Path(temporary)
        gate, first = passes(gate_tag, directory)
        proof, plan = passes(tag, directory, callback)
        require(first['binding'] == plan['binding'] and first['files'].items() <= plan['files'].items()
                and stamp(gate['end']) < stamp(proof['start']), 'gate or binding drift')
        for key in CASES:
            for suffix in ('.stdout', '.stderr'):
                name = 'gate/' + key + suffix
                require(sha((directory / name).read_bytes()) == plan['files'][f'jobs/{gate_tag}/' + name], 'gate digest')
        action = {'timed': 'events', 'counter': 'counters'}[plan['kind']]
        if 'd25d' in plan:
            from cpu11 import witness
            require(tag == 'd25-timed' and action == 'events' and first['d25d'] == plan['d25d']
                    and d25_gate(directory, gate, first) == plan['gate_replay'], 'changed D25d gate')
            score = witness.read(directory, action, plan['binding'])
        else:
            score = w2.read(directory, action)
    return dict(gate=gate, run=proof, score_sha256=sha(encode(score)), score=score)


if __name__ == '__main__':
    print(encode(replay_gate() if sys.argv[1] == 'd25-gate' else audit(sys.argv[1])).decode(), end='')
