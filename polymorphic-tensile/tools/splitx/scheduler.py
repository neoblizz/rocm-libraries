#!/usr/bin/env python3
"""Usage: ssh -o BatchMode=yes DEST 'python3 -B - JOB [--vacant]' < tools/splitx/scheduler.py

Read-only Slurm receipt for T15. JOB is the original request, even after a
second allocation. --vacant emits nothing unless the T15 preconditions hold.
This tool neither submits nor cancels a step. No job or machine names in JSON.
"""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess


SUBMITTED = '2026-12-17T07:57:44Z'
ISSUED = '2026-12-17T08:15:44Z'
PERMIT = 'ef98d1e47f4aafcfa76213a15f5fb597e7854a1a2d28eb2141152b81c6e657cf'
COMMAND = ('srun -p {partition} --gres=gpu:1 -N1 -n1 -c2 -t 00:04:00 --job-name={name} '
           'env PYTHONPATH=tools python3 -B -m splitx.collect measure scheduled')
TERMINAL = {'CANCELLED', 'COMPLETED', 'FAILED', 'TIMEOUT', 'NODE_FAIL', 'OUT_OF_MEMORY', 'BOOT_FAIL', 'DEADLINE'}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def query(*args):
    return subprocess.check_output(args, env=dict(os.environ, TZ='UTC'), text=True, timeout=30).splitlines()


def stamp(value):
    if value == 'Unknown':
        return None
    parsed = datetime.strptime(value, '%Y-%m-%dT%H:%M:%S').isoformat()
    require(value == parsed, 'malformed accounting time')
    return parsed + 'Z'


def accounting(job, stage):
    name, = query('sacct', '-X', '-nP', '-j', job, '-o', 'JobName%200')
    require(re.fullmatch('[A-Za-z0-9_.-]+', name), 'unknown request name')
    user = str(os.getuid())
    history = query('sacct', '-X', '-nP', '-S', SUBMITTED[:-1], '--user', user, '--name', name, '-o',
                    'JobIDRaw,Submit,Start,End,State%64,ExitCode,Partition%200,WorkDir%1024,SubmitLine%1024')
    require(1 <= len(history) <= 2, 'missing or extra request')
    jobs = []
    for line in history:
        number, submitted, started, ended, status, code, partition, path, command = line.split('|')
        submitted, started, ended = map(stamp, (submitted, started, ended))
        if not jobs:
            require(number == job and submitted == SUBMITTED and partition, 'wrong initial request')
            lane = partition
        else:
            require(re.fullmatch('[0-9]+', number) and number != job and partition == lane and submitted
                    and jobs[0]['state'] in TERMINAL and jobs[0]['ended_utc'] <= submitted and ISSUED < submitted,
                    'duplicate, overlapping or different lane')
        state = 'CANCELLED' if re.fullmatch('CANCELLED by [0-9]+', status) else status
        require(state in TERMINAL | {'PENDING', 'RUNNING', 'COMPLETING'} and re.fullmatch(r'\d+:\d+', code)
                and path == str(stage) and command == COMMAND.format(partition=partition, name=name),
                'unrecognized accounting record, command or stage')
        require((not started or submitted <= started) and (state not in TERMINAL or ended and (started or submitted) <= ended),
                'inconsistent allocation times')
        jobs.append(dict(submitted_utc=submitted, started_utc=started, ended_utc=ended, state=state, exit_code=code))
    active = query('squeue', '-h', '-u', user, '-n', name, '-o', '%i')
    return jobs, len(active)


def inventory(runs):
    require(all(path.is_dir() and not path.is_symlink()
                for path in (runs, runs / 'adjusted', runs / 'adjusted/scheduled')), 'missing scheduled gate')
    path = runs
    for child in ('measure', 'scheduled'):
        target = path / child
        if target not in path.iterdir():
            return 'absent', 0
        require(target.is_dir() and not target.is_symlink(), 'irregular timing directory')
        path = target
    return 'present', len(list(path.iterdir()))


def vacant(record):
    first, = record['jobs']
    require(record['permit_sha256'] == PERMIT and record['command'] == COMMAND and record['clock'] == 'scheduler UTC'
            and first['state'] in TERMINAL and first['submitted_utc'] == SUBMITTED and first['ended_utc']
            and SUBMITTED <= first['ended_utc'] <= record['checked_utc'] and record['checked_utc'] > ISSUED
            and record['directory'] in ('present', 'absent')
            and all(isinstance(count, int) and not isinstance(count, bool) and count == 0
                    for count in (record['entries'], record['active'])), 'T15 requires terminal state and zero files')


def snapshot(job):
    root = Path.home() / 'pt-data/codex-splitx'
    stage = root / 'timed-83247f9094f'
    permit = stage / 'graph/splitx/primary/permit.json'
    require(not root.is_symlink() and not stage.is_symlink() and not permit.is_symlink()
            and hashlib.sha256(permit.read_bytes()).hexdigest() == PERMIT, 'not the staged P permit')
    jobs, active = accounting(job, stage)
    directory, entries = inventory(root / 'runs')
    return dict(jobs=jobs, active=active, directory=directory, entries=entries, permit_sha256=PERMIT,
                command=COMMAND, clock='scheduler UTC',
                checked_utc=datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('job', type=int)
    parser.add_argument('--vacant', action='store_true')
    args = parser.parse_args()
    result = snapshot(str(args.job))
    if args.vacant:
        vacant(result)
    print(json.dumps(result, indent=2, sort_keys=True))
