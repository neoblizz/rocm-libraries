"""Usage: in B24 cpu11 export: tools/gfx1201_10/cpu.sh ABS_PATH/w_events.py freeze|check [--chunks 1..8]."""

import argparse
import json

from graph_origami.evidence import encode
from receipts import DATA, git, parse, read, require, sha
from w_bind import E88, JOBS, PLAN, PUBLIC, gate, inputs
from w_gates import chunk, process, verify
from w_panel import chunks


E95 = '40597fc501a688216d7776d98bb0cbb5cd96e835'
RELEASE = 'c1f25f118dc5e6213fccc87178f0dc7ad7cc5bc316048868e12e0dbeaf89e94d'
W3C = 'b841f74aa3415b66a2237e05935ac57ce46d4234'
FORECAST = '5c5eb788ff86798909bb305b78073cd34e6ebc1ae4d0b3659ea3bbe0fe3f85ef'


def sealed(owner, pin, name, digest):
    git('merge-base', '--is-ancestor', pin, 'origin/pt/codex-' + owner)
    registry = parse(git('show', pin + ':polymorphic-tensile/orchestration/ledger/frozen.json'))
    path = f'polymorphic-tensile/graph/{owner}/{name}.json'
    raw = git('show', pin + ':' + path)
    require(sha(raw) == digest == registry[path]['sha256'], 'wrong release or forecast seal')
    return parse(raw)


def timed():
    approval = sealed('eval11', E95, 'w-release', RELEASE)
    forecast = sealed('cpu11', W3C, 'held-w', FORECAST)
    frame, cases, _, _ = inputs()
    commands = gate()
    published = read(PUBLIC / 'wh-gates.json')
    records = verify(4)
    original = records.pop('records')
    require(dict(records, audit_sha256=sha((DATA / 'wh-gate-audit.json').read_bytes())) == published,
            'different gate replay')
    peer = approval['peers']['codex-cpu11']
    require(approval['decision'] == 'released' and approval['attempts'] == 1 and approval['panel'] == 'W'
            and approval['registration']['revision'] == forecast['registration'] == E88
            and approval['jobs_sha256'] == forecast['jobs_sha256'] == JOBS
            and approval['plan_sha256'] == forecast['plan_sha256'] == PLAN
            and approval['primary'] == frame['primary'] and approval['venue'] == forecast['venue'] == frame['venue']
            and approval['phases'] == ['first', 'repeat'] and approval['slots_per_process'] == 144
            and approval['repeat'] == list(cases) and set(forecast['rows']) == cases.keys()
            and peer['revision'] == W3C and peer['sha256'] == FORECAST
            and approval['gate_command_sha256'] == sha((PUBLIC / 'wh-gate.json').read_bytes())
            and approval['runner_gates_sha256'] == sha((PUBLIC / 'wh-gates.json').read_bytes()), 'not E95')
    confirmed = git('show', E95 + ':polymorphic-tensile/graph/eval11/w-gate.json')
    accepted = parse(confirmed)['records']['gate']
    require(sha(confirmed) == approval['gate_sha256'] and [row['id'] for row in accepted] == list(cases), 'E94 gate')
    for job in published['jobs']:
        commands['files'][f"jobs/{job['tag']}/receipt.json"] = job['hashes']['receipt.json']
    for row in accepted:
        key = row['id']
        own = published['processes'][key]
        require(original[key].items() <= row.items() and row['raw_transcript'] == own['raw']
                and row['receipt_sha256'] == own['process'] and own['tag'] == row['tag'], 'gate replay disagreement')
        for suffix in ('stdout', 'stderr'):
            commands['files'][f"jobs/{own['tag']}/gate/{key}.{suffix}"] = own[suffix]
    return dict(commands, kind='timed', commands={tag: argv for tag, argv, _ in chunks(list(cases), 'timed')},
                release=dict(revision=E95, sha256=RELEASE), forecast=dict(revision=W3C, sha256=FORECAST),
                gates_sha256=approval['runner_gates_sha256'], evaluator_gates_sha256=approval['gate_sha256'],
                protocol='E95: HIP 0 on B23. Four contiguous groups of 24 first, full barrier, four repeat. '
                         'Same 96 E88 jobs, one process per arm set, unprofiled. No retries. Private to eval11.')


def check(limit):
    """Check integrity and order only. Never parse a slot, event, enqueue time or label."""
    plan = read(PUBLIC / 'wh-timed.json')
    gates = read(PUBLIC / 'wh-gates.json')
    cases = plan['cases']
    jobs = {row['id']: row for row in inputs()[3]}
    earlier = gates['jobs'][-1]['end']
    wires = []
    pin = git('log', '-1', '--format=%H', 'origin/pt/codex-burst11', '--', 'graph/burst11/wh-timed.json').decode().strip()
    for tag, argv, group in list(chunks(cases, 'timed'))[:limit]:
        folder, proof = chunk(tag, plan, earlier)
        prior = proof['prior']
        require(prior['commit'] == pin, 'changed W timing revision')
        git('merge-base', '--is-ancestor', pin, prior['submitted_from'])
        git('merge-base', '--is-ancestor', prior['submitted_from'], 'origin/pt/codex-burst11')
        phase = argv[-2]
        previous, pids = proof['start'], set()
        require(sorted(path.stem for path in (folder / phase).glob('*.json')) == sorted(group), 'unexpected process')
        for key in group:
            _, previous, _ = process(folder, jobs[key], phase, previous, proof['end'], pids)
            path = folder / phase / key
            gate_job = gates['processes'][key]['tag']
            raw = (DATA / 'jobs' / gate_job / 'out/gate' / (key + '.stdout')).read_bytes()
            require(sha(raw) == gates['processes'][key]['stdout'] and raw.endswith(b'\nEND\n'), 'wrong gate')
            output = path.with_suffix('.stdout').read_bytes()
            require(output.startswith(raw[:-4] + b'SLOT ') and output.endswith(b'\nEND\n'), 'different header')
            digest = sha(output + b'\nSTDERR\n' + path.with_suffix('.stderr').read_bytes())
            wires.append([phase, key, digest])
        earlier = proof['end']
    require(len(wires) == 24 * limit, 'incomplete W acquisition')
    return sha(encode(wires)) if limit == 8 else 'verified chunk ' + str(limit)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('freeze', 'check'))
    parser.add_argument('--chunks', type=int, choices=range(1, 9), default=8)
    args = parser.parse_args()
    print(json.dumps(timed(), indent=2, sort_keys=True, allow_nan=False) if args.mode == 'freeze' else check(args.chunks))
