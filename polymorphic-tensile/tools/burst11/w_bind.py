"""Usage: from the B24 cpu11 export: tools/gfx1201_10/cpu.sh ABS_PATH/w_bind.py > wh-gate.json."""

import json
from pathlib import Path

from cpu11 import wire, witness
from d25 import adapter
from receipts import DATA, ROOT, checked_job, git, parse, require, sha
from w_images import PILOT, SUPPORT, sources
from w_panel import JOBS, NODE, chunks, jobs_digest
from w_register import verified


E88 = '700da730c446caf9f6449c93e84d422aa229286a'
PLAN = '637714872acbf7ec098f66c3fcf6a9b06316f74f9d83ed56fe465ee8b955c29d'
DEADLINE = '2026-12-18T05:00:00-08:00'
PUBLIC = ROOT / 'graph/burst11'


def inputs():
    git('merge-base', '--is-ancestor', E88, 'origin/pt/codex-eval11')
    prefix = E88 + ':polymorphic-tensile/graph/eval11/w-'
    plan, jobs = (git('show', prefix + suffix + '.json') for suffix in ('plan', 'jobs'))
    require(sha(plan) == PLAN and sha(jobs) == JOBS and jobs == (DATA / 'w-jobs.json').read_bytes(), 'not E88')
    frame, roster = parse(plan), parse(jobs)
    cases = {row['id']: row for row in frame['rows']}
    images, paths = sources()
    by_index = {item['index']: item for item in paths}
    proofs = {case['index']: by_index[case['index']] for case in cases.values()}
    require(frame['seed'] == 1201120 and frame['wire_seed'] == wire.SEED == 11008 and frame['primary']['seed'] == 11020
            and frame['support_sha256'] == SUPPORT and frame['cases_sha256'] == jobs_digest(list(cases.values()))
            and frame['proofs_sha256'] == jobs_digest(proofs) and list(cases) == frame['replicate']
            and frame['jobs_sha256'] == jobs_digest(roster) == JOBS and len(cases) == len(proofs) == 96,
            'different W registration')
    require(Path(wire.__file__).read_bytes() == git('show', PILOT + ':polymorphic-tensile/tools/cpu11/wire.py')
            and [wire.job(row, proofs[row['index']]) for row in cases.values()] == roster, 'different W wires')
    require(all(row['solution_index'] == row['index'] and
                proofs[row['index']]['image'] == images[row['file']]['shadow'] for row in cases.values()), 'bad image')
    return frame, cases, proofs, roster


def gate():
    frame, cases, _, roster = inputs()
    venue = frame['venue']
    git('merge-base', '--is-ancestor', venue['review'], 'origin/pt/codex-review-12')
    _, control, proof = checked_job('d25-timed')
    audit = (PUBLIC / 'd25-audit.json').read_bytes()
    require(proof['prior']['commit'] == venue['freeze'] and proof['prior']['sha256'] == venue['command_sha256']
            and proof['job'] == venue['trial_job'] and proof['hashes']['receipt.json'] == venue['receipt_sha256']
            and sha(audit) == venue['audit_sha256'] and parse(audit)['decision']['numerical_gate'] is True
            and control['binding'] == venue['binding'] and venue['binding']['node_sha256'] == NODE and venue['hip'] == 0
            and venue['completion'] == DEADLINE and venue['adapter'] == adapter(Path(witness.__file__).parents[2]),
            'wrong venue or qualification')
    directory, job = verified('w-images')
    report = (directory / 'images.json').read_bytes()
    require(job['cpu_only'] and job['node_sha256'] == NODE and report == (PUBLIC / 'w-images.json').read_bytes()
            and {row['image'] for row in roster} == set(parse(report)['images']), 'wrong image kit')
    files = dict(control['files'])
    files.update({'jobs/d25-timed/receipt.json': venue['receipt_sha256'], 'jobs/w-images/images.json': sha(report),
                  'stage/w-jobs.json': JOBS, 'stage/w_panel.py': sha(Path(__file__).with_name('w_panel.py').read_bytes())})
    files.update({'w-images/' + image + '.hsaco': image for image in parse(report)['images']})
    worker = sha(git('show', '2da70e82ab04e7e8a38d0da70d342dda26980b2d:polymorphic-tensile/orchestration/slurm_worker.py'))
    require(worker == control['worker_sha256'], 'worker changed after qualification')
    return dict(kind='gate', cases=list(cases), binding=control['binding'], ordinals=['0'], deadline=DEADLINE,
                registration=E88, plan_sha256=PLAN, jobs_sha256=JOBS, qualification=venue, worker_sha256=worker,
                commands={tag: command for tag, command, _ in chunks(list(cases), 'gate')}, files=files,
                protocol='E88: B23 HIP 0 only. Four consecutive 24-case chunks, in E46 order. No retries or fallback.')


if __name__ == '__main__':
    print(json.dumps(gate(), indent=2, sort_keys=True, allow_nan=False))
