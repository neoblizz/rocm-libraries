"""Usage: python3 -B tools/burst11/d25.py admit|gate|timed | (under cpu11 cpu.sh) d25.py check."""

import argparse
import json
from pathlib import Path
import runpy

from receipts import DATA, checked_job, git, parse, read, require, sha, stamp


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


def admission(index):
    return 'd25-admit' + (str(index) if index > 1 else '')


def startup_failure(folder, tag):
    job = (folder / 'id').read_text().strip()
    accounting = (folder.parent / 'sacct').read_bytes()
    fields = accounting.decode().strip()
    startup = runpy.run_path(str(ROOT / 'orchestration/bin/ptslurm'))['startup_failure']
    require(job.isdigit() and startup(fields, job, tag) and
            {str(path.relative_to(folder)) for path in folder.rglob('*') if path.is_file()} ==
            {'id', 'batch.sh', 'worker.py', 'orchestration/bin/ptq', 'prior.json', 'freeze.json'},
            'not a failed batch startup')
    node = fields.split('|')[-1]
    return node, dict(tag=tag, job=job, refusal='FAILED before Q1; no batch start receipt',
                      receipt_sha256=sha(accounting), batch_sha256=sha((folder / 'batch.sh').read_bytes()))


def refused(index):
    result = {}
    for ordinal in range(1, index):
        tag = admission(ordinal)
        folder = DATA / 'jobs' / tag / 'out'
        prior = read(folder / 'prior.json')
        raw = (folder / 'freeze.json').read_bytes()
        git('merge-base', '--is-ancestor', prior['commit'], 'origin/pt/codex-burst11')
        require(sha(raw) == prior['sha256'] and raw == git('show', prior['commit'] + ':' + prior['prediction'])
                and parse(raw)['commands'] == {tag: ['true']} and parse(raw)['binding'].get('refused', {}) == result
                and sha((folder / 'worker.py').read_bytes()) == parse(raw)['worker_sha256'], 'changed admission')
        if not (folder / 'receipt.json').exists():
            name, entry = startup_failure(folder, tag)
            node = sha(name.encode())
            require(node not in result and node != parse(raw)['binding']['exclude_sha256'], 'reused node')
            result[node] = entry
            continue
        record = read(folder / 'receipt.json')
        node = sha((folder / 'node').read_bytes().strip())
        require(record['node_sha256'] == node and node not in result
                and 'returncode' not in record and (folder / 'result').read_text() != '0\n'
                and not (folder / 'orchestration/ledger/ledger.jsonl').exists(), 'not a prior guard refusal')
        products = sorted({item['product'].strip() for item in record['agents']})
        require(products and (any('9070 XT' not in item for item in products) or
                any(card['power_cap_w'] != 304 for card in record['cards'].values()) or
                any(item['cu'] != 64 for item in record['agents'])), 'no physical refusal evidence')
        result[node] = dict(tag=tag, job=record['id'], products=products, receipt_sha256=sha((folder / 'receipt.json').read_bytes()))
    return result


def freeze(action, index):
    from w_register import gate_files
    registration = read(ROOT / 'graph/burst11/w-gate.json')
    old = registration['binding']
    command = ['true'] if action == 'admit' else ['python3', '-B', '../../stage/w.py', action]
    require(1 <= index <= 21, 'admission index')
    discover = admission(index)
    tag = discover if action == 'admit' else 'd25-' + action
    registration.update(d25=dict(pin=E56, sha256=DIGEST, rule=rule(), attempts=1, criterion=CRITERION),
                        decision_sha256=sha(Path(__file__).read_bytes()),
                        worker_sha256=sha((ROOT / 'orchestration/slurm_worker.py').read_bytes()),
                        commands={tag: command})
    if action == 'admit':
        registration['binding'] = dict(selector='D25c', exclude_sha256=old['node_sha256'], partition='default',
                                       device='gfx1201', cu=64, power_cap_w=304, rocm='7.1.0', runtime=70125424,
                                       hip_sha256=old['hip_sha256'], refused=refused(index))
    else:
        directory, discovery, evidence = checked_job(discover)
        require(discovery == read(ROOT / f'graph/burst11/{discover}.json') and
                discovery['binding'].get('refused', {}) == refused(index) and
                discovery['binding']['exclude_sha256'] == old['node_sha256'], 'not the first allocation')
        registration['binding'] = read(directory / 'receipt.json')['binding']
        registration['files'][f'jobs/{discover}/receipt.json'] = evidence['hashes']['receipt.json']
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
    parser.add_argument('--index', type=int, default=1)
    args = parser.parse_args()
    print(json.dumps(check() if args.action == 'check' else freeze(args.action, args.index), sort_keys=True, indent=2, allow_nan=False))
