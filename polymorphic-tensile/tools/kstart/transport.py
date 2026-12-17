#!/usr/bin/env python3
"""Usage: python3 -B -m kstart.transport HOST {before,after} (read-only T11 snapshot)."""

from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys


DATA = Path.home() / 'pt-data/codex-kstart'
JOB_HASH = '5be456be1089c56f02787b177bacb820b1c7e1f089804a5f3f4b00182fd08051'
PANEL_HASH = 'f90742a14758d356319768a6a35d03e628cba6472eb7ffbaa2785f8ff394b747'
SUBMIT = '2026-12-17T08:34:31'
QUERY = '%i|%V|%S|%e|%T|%r|%l'
ACCOUNT = 'JobIDRaw,Submit,Start,End,State%64,ExitCode,TimelimitRaw,ElapsedRaw,AllocNodes'
FILTERS = dict(dispatch=r'^[^ ]*python[^ ]* .*kstart\.dispatch gate .* run scheduled',
               transport=r'^[^ ]*ssh .*kstart\.worker gate scheduled')


def require_original(job):
    if not re.fullmatch('[0-9]+', job) or sha256(job.encode()).hexdigest() != JOB_HASH:
        raise ValueError('not the original request')


def scheduler(job):
    require_original(job)
    panel = DATA / 'graph/origami/kstart/panel.json'
    if panel.is_symlink() or sha256(panel.read_bytes()).hexdigest() != PANEL_HASH:
        raise ValueError('wrong stage')

    def query(*args):
        return subprocess.check_output(args, text=True, env=dict(os.environ, TZ='UTC'), timeout=20).splitlines()

    active = [line for line in query('squeue', '-h', '--me', '-p', 'mi300x', '-o', QUERY)
              if line.startswith(job + '|')]
    fields = ACCOUNT + ',Partition%128,WorkDir%1024,SubmitLine%1024'
    line, = query('sacct', '-X', '-nP', '-u', str(os.getuid()), '-j', job, '-o', fields)
    account, partition, folder, command = line.rsplit('|', 3)
    expected = ('srun -p mi300x --gres=gpu:1 -c 2 -t 00:05:00 -N 1 -n 1 '
                'bash orchestration/gpu-lock.sh -w 30 python3 -u -B -m kstart.worker gate scheduled')
    if (not account.startswith(job + '|' + SUBMIT + '|') or partition != 'mi300x'
            or folder != str(DATA) or command != expected):
        raise ValueError('wrong request, command or lane')
    account = account.replace(f'|CANCELLED by {os.getuid()}|', '|CANCELLED|')
    folder = DATA / 'receipts/gate'
    for path in (DATA, folder.parent, folder):
        if path.is_symlink() or (path.exists() and not path.is_dir()):
            raise ValueError('irregular receipt path')
    return dict(squeue=active, sacct=account, directory=folder.exists(),
                entries=sorted(item.name for item in folder.iterdir()) if folder.exists() else [])


def snapshot(host, phase):
    from guard import check, utc, write

    check(phase in ('before', 'after') and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', host), 'usage')
    job = (DATA / 'gate-job.private').read_text()
    require_original(job)
    check(f'srun: job {job} queued and waiting for resources' in (DATA / 'scheduled-gate.stderr').read_text(),
          'not the submission transcript')
    left = utc()
    matches = {}
    for label, pattern in FILTERS.items():
        result = subprocess.run(['pgrep', '-u', str(os.getuid()), '-f', pattern], capture_output=True, text=True)
        check(result.returncode in (0, 1) and not result.stderr, 'process lookup failed')
        matches[label] = result.stdout.splitlines()
    local = dict(left=left, matches=matches, entries=sorted(item.name for item in (DATA / 'gate').iterdir()),
                 right=utc())
    left = utc()
    remote = subprocess.check_output(['ssh', '-o', 'BatchMode=yes', host, 'python3 -B - scheduler ' + job],
                                     input=Path(__file__).read_bytes(), stderr=subprocess.PIPE, timeout=55)
    capture = dict(job=job, workstation=local, scheduled=dict(left=left, right=utc(), **json.loads(remote)))
    write(DATA / ('transport-' + phase + '.json'), capture)
    print(phase, local['matches'], len(local['entries']), 'local entries;', capture['scheduled']['sacct'].split('|')[4],
          len(capture['scheduled']['entries']), 'scheduled entries')


if __name__ == '__main__':
    if sys.argv[1] == 'scheduler':
        print(json.dumps(scheduler(sys.argv[2])))
    else:
        snapshot(*sys.argv[1:])
