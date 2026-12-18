"""Usage: tools/gfx1201_10/cpu.sh -m burst12.refusal95 m12-eq-gate > refusal.json (offline, no subprocess launch)."""

import json
import os
from pathlib import Path
import re
import runpy
import sys
from unittest.mock import patch

from burst11 import receipts
from burst12 import profile, transfer, transfer_audit
from graph_origami.evidence import ROOT, encode, require, sha


def verify(tag):
    phase, = [step for step in transfer_audit.PHASES if tag in transfer_audit.tags(step)]
    folder = profile.DATA / 'jobs' / tag / 'out'
    plan, checksum = transfer.frozen(transfer_audit.tag(phase) + '.json')
    check = transfer_audit.prior_refusal(folder, plan)
    prior = receipts.read(folder / 'prior.json')
    proof = receipts.read(folder / 'preflight.json')
    code = ROOT / 'orchestration/slurm_worker.py'
    require(prior['sha256'] == checksum and profile.sha(code) == plan['worker_sha256']
            and receipts.git('show', prior['commit'] + ':polymorphic-tensile/orchestration/slurm_worker.py') == code.read_bytes()
            and receipts.git('show', prior['commit'] + ':' + prior['prediction']) == encode(plan), 'different worker or plan')
    command = plan['commands'][tag]
    require(proof['command_sha256'] == sha(json.dumps(command).encode()) and not proof['cpu_only']
            and not any((folder / name).exists() for name in ('clocks.jsonl', 'links', 'batches', 'clocks-after')),
            'unexpected command or payload marker')
    log = (folder / 'job.log').read_text()
    stack = re.findall(r'worker\.py", line (\d+), in (\S+)', log)
    require(stack[-3:] == [('398', 'main'), ('308', 'execute'), ('277', 'check_freeze')], 'unexpected failure site')
    codepath = runpy.run_path(str(code))
    here = Path.cwd()
    try:
        os.chdir(folder)
        with patch('subprocess.run', side_effect=AssertionError('unexpected ledger or payload')) as run:
            try:
                codepath['execute'](proof, tag, command)
            except ValueError as exc:
                require(str(exc) == 'not the registered measurement', 'different failure')
            else:
                raise ValueError('did not refuse')
            run.assert_not_called()
    finally:
        os.chdir(here)
    expected, actual = (source['binding']['devices']['0'] for source in (plan, proof))
    return dict(check, prior=prior, stack=stack, worker=plan['worker_sha256'], command=proof['command_sha256'],
                expected_bus=expected['bus_sha256'], allocated_bus=actual['bus_sha256'], pci=actual['pci'],
                markers={key: (folder / key).exists() for key in ('batches', 'orchestration/ledger/ledger.jsonl', 'links')},
                hashes={key: profile.sha(folder / key) for key in ('preflight.json', 'job.log', 'hip0', 'pci0.json')},
                offline_subprocess_calls=run.call_count, case_attempts=0, timing_attempts=0)


if __name__ == '__main__':
    sys.stdout.buffer.write(encode(verify(*sys.argv[1:])))
