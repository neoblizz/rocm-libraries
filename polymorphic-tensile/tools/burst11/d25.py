"""Usage: python3 -B tools/burst11/d25.py admit|gate|timed | (under cpu11 cpu.sh) d25.py check."""

import argparse
import json
from pathlib import Path

from receipts import checked_job, git, parse, read, require, sha, stamp


ROOT = Path(__file__).resolve().parents[2]
E56 = '5cdc9e092759afb683730560bb3ed26ccd188b22'
RULE = 'polymorphic-tensile/graph/eval11/w-qualification.json'
DIGEST = 'dba8f586768233296cc76190af94a9c7ac571d698f8bcf4ac58d614d444540db'
CRITERION = '2bbb9c1f54fc661171f17705f00e691b175e0d0f'


def rule():
    git('merge-base', '--is-ancestor', E56, 'origin/pt/codex-eval11')
    git('merge-base', '--is-ancestor', CRITERION, 'origin/pt/codex-cpu11')
    registry = parse(git('show', E56 + ':polymorphic-tensile/orchestration/ledger/frozen.json'))
    raw = git('show', E56 + ':' + RULE)
    require(sha(raw) == registry[RULE]['sha256'] == DIGEST, 'missing E56 seal')
    return parse(raw)


def freeze(action):
    from w_register import gate_files
    registration = read(ROOT / 'graph/burst11/w-gate.json')
    old = registration['binding']
    command = ['true'] if action == 'admit' else ['python3', '-B', '../../stage/w.py', action]
    registration.update(d25=dict(pin=E56, sha256=DIGEST, rule=rule(), attempts=1, criterion=CRITERION),
                        decision_sha256=sha(Path(__file__).read_bytes()),
                        worker_sha256=sha((ROOT / 'orchestration/slurm_worker.py').read_bytes()),
                        commands={'d25-' + action: command})
    if action == 'admit':
        registration['binding'] = dict(selector='D25c', exclude_sha256=old['node_sha256'], partition='default',
                                       device='gfx1201', cu=64, power_cap_w=304, rocm='7.1.0', runtime=70125424,
                                       hip_sha256=old['hip_sha256'])
    else:
        directory, discovery, evidence = checked_job('d25-admit')
        require(discovery == read(ROOT / 'graph/burst11/d25-admit.json') and
                discovery['binding']['exclude_sha256'] == old['node_sha256'], 'not the first allocation')
        registration['binding'] = read(directory / 'receipt.json')['binding']
        registration['files']['jobs/d25-admit/receipt.json'] = evidence['hashes']['receipt.json']
    if action == 'timed':
        _, gated, _ = checked_job('d25-gate')
        require(gated == read(ROOT / 'graph/burst11/d25-gate.json'), 'wrong gate')
        registration.update(kind='timed', groups={'timed': []})
        registration['files'].update(gate_files('d25-gate', registration['binding']))
    return registration


def check():
    from cpu11 import resolution
    from w_read import audit
    _, registration, evidence = checked_job('d25-timed')
    require(registration == read(ROOT / 'graph/burst11/d25-timed.json') and registration['d25']['rule'] == rule()
            and registration['decision_sha256'] == sha(Path(__file__).read_bytes()), 'D25 rule drift')
    require(stamp(evidence['end']) <= stamp(rule()['deadline']), 'D25 expired')
    require(Path(resolution.__file__).read_bytes() == git('show', CRITERION + ':polymorphic-tensile/tools/cpu11/resolution.py')
            and all(rule()[key] == value for key, value in resolution.LIMITS.items()), 'criterion drift')
    result = audit('d25-timed', gate_tag='d25-gate')
    result['decision'] = resolution.criterion(*result['score']['passes'])
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['admit', 'gate', 'timed', 'check'])
    args = parser.parse_args()
    print(json.dumps(check() if args.action == 'check' else freeze(args.action), sort_keys=True, indent=2, allow_nan=False))
