"""Usage: python3 -B tools/burst11/d25.py admit|gate|timed --index 9 | (under cpu11 cpu.sh) d25.py check."""

import argparse
import json
from pathlib import Path
import runpy
import subprocess

from receipts import DATA, checked_job, git, parse, read, require, sha, stamp


ROOT = Path(__file__).resolve().parents[2]
E56 = '5cdc9e092759afb683730560bb3ed26ccd188b22'
RULE = 'polymorphic-tensile/graph/eval11/w-qualification.json'
DIGEST = 'dba8f586768233296cc76190af94a9c7ac571d698f8bcf4ac58d614d444540db'
CRITERION = '2bbb9c1f54fc661171f17705f00e691b175e0d0f'
WITNESS = '9fdcce6faa7ed760ea7f46978c5cc88d405d2f14'


def adapter(snapshot):
    git('merge-base', '--is-ancestor', WITNESS, 'origin/pt/codex-cpu11')
    path = 'tools/cpu11/witness.py'
    raw = (snapshot / path).read_bytes()
    require(git('show', WITNESS + ':polymorphic-tensile/' + path) == raw, 'D25d witness drift')
    return dict(pin=WITNESS, sha256=sha(raw), audit_sha256=sha(Path(__file__).with_name('w_read.py').read_bytes()))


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


def amended(old):
    tag = admission(8)
    folder = DATA / 'jobs' / tag
    previous = read(ROOT / f'graph/burst11/{tag}.json')
    raw = (folder / 'cancel-accounting').read_bytes()
    fields = raw.decode().strip().split('|')
    require(previous['binding']['refused'] == refused(8) and previous['binding']['exclude_sha256'] == old['node_sha256']
            and fields[:2] == [(folder / 'id').read_text().strip(), 'pt-' + tag] and fields[2].startswith('CANCELLED')
            and fields[4] == '00:00:00' and fields[6] == 'None'
            and sha(raw) == 'c2c3fb65ad2b4c60c10f7881e3149feba0a8d7f774a5e3ac21062396c1043e41', 'selector 8 not retired')
    witness = runpy.run_path(str(ROOT / 'orchestration/slurm_worker.py'))['D25D']
    selector = dict(selector='D25d', exclude_sha256=old['node_sha256'], partition='default', device='gfx1201',
                    cu=64, power_cap_w=304, rocm='7.1.0', runtime=70125424, hip_sha256=old['hip_sha256'], witness=witness)
    amendment = dict(authority='D25d 00:40 PST, 608ce6f1c4f:notes/codex-burst11.md:B21', witness=witness,
                     cancelled=dict(tag=tag, job=fields[0], receipt_sha256=sha(raw)),
                     rule='Exclude only B8. Next allocation, no selection or timed retry. HIP and rocminfo must agree. '
                          'Only exact generic fallback may use all PCI witnesses and the exact B5 heap. '
                          'Require whole-MiB sysfs VRAM between B5 usable heap and nominal 16 GiB. No missing fields.')
    return selector, amendment


def freeze(action, index):
    from w_register import SNAP, gate_digests
    registration = read(ROOT / 'graph/burst11/w-gate.json')
    old = registration['binding']
    command = ['true'] if action == 'admit' else ['python3', '-B', '../../stage/w.py', action]
    require(index == 9, 'D25d supersedes the earlier discovery plans')
    discover = admission(index)
    tag = discover if action == 'admit' else 'd25-' + action
    registration.update(d25=dict(pin=E56, sha256=DIGEST, rule=rule(), attempts=1, criterion=CRITERION),
                        decision_sha256=sha(Path(__file__).read_bytes()),
                        worker_sha256=sha((ROOT / 'orchestration/slurm_worker.py').read_bytes()),
                        commands={tag: command})
    selector, registration['d25d'] = amended(old)
    if action == 'admit':
        registration['binding'] = selector
    else:
        directory, discovery, evidence = checked_job(discover)
        require(discovery == read(ROOT / f'graph/burst11/{discover}.json') and
                discovery['binding'] == selector and discovery['d25d'] == registration['d25d'], 'not the first allocation')
        registration['binding'] = read(directory / 'receipt.json')['binding']
        registration['files'][f'jobs/{discover}/receipt.json'] = evidence['hashes']['receipt.json']
    if action == 'timed':
        folder, gated, gate_proof = checked_job('d25-gate')
        require(gated == read(ROOT / 'graph/burst11/d25-gate.json') and
                gated['binding'] == registration['binding'] and gated['files'] == registration['files'] and
                gated['d25d'] == registration['d25d'] and gated['d25'] == registration['d25'], 'wrong gate')
        registration.update(kind='timed', groups={'timed': []}, adapter=adapter(SNAP))
        replay = parse(subprocess.check_output(['tools/gfx1201_10/cpu.sh', ROOT / 'tools/burst11/w_read.py', 'd25-gate'],
                                               cwd=SNAP))
        require(gate_proof.items() <= replay['proof'].items(), 'D25d gate proof drift')
        registration['gate_replay'] = replay
        registration['files'].update(gate_digests('d25-gate', folder, replay['score']))
    return registration


def check():
    from cpu11 import resolution, witness
    from w_read import audit
    _, registration, evidence = checked_job('d25-timed')
    require(registration == read(ROOT / 'graph/burst11/d25-timed.json') and registration['d25']['rule'] == rule()
            and registration['adapter'] == adapter(Path(witness.__file__).parents[2])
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
