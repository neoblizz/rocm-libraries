"""Usage: PT_INV03_HOST=... PT_INV05_HOST=... masked python3 -B -m sweep12s.account [--final]."""

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
import os
import re
import subprocess

from graph_origami.evidence import parse, require, verified
from perfwave9.panel import compact, save
from sweep12s.register import DATA, OUT, OWN, path
from sweep12s.transport import SSH


def submissions():
    result = {'03': {}, '05': {}}
    files = [DATA / 'alt01.id', *DATA.glob('s12-inv*/id'), *DATA.glob('jobs/s12-*/id')]
    required = {DATA / f's12-inv{index:02}/id' for index in range(1, 6)}
    required.update(DATA / f'jobs/s12-s{index:02}-gate/id' for index in range(1, 10))
    required.update(DATA / f'jobs/s12-s{index:02}-timed/id' for index in (*range(1, 7), 8, 9))
    if path('S07', 'timed-freeze.json').exists():
        required.add(DATA / 'jobs/s12-s07-timed/id')
    require(required.issubset(files), 'missing submission ID')
    for file in files:
        name = 's12-alt01' if file.suffix else file.parent.name
        require(re.fullmatch('s12-(alt01|inv0[1-5]|s0[1-9]-(gate|timed))', name), 'unexpected job')
        queue = '03' if name.startswith(('s12-inv01', 's12-inv02', 's12-inv03', 's12-s07-')) else '05'
        job = file.read_text().strip()
        require(job.isdecimal() and job not in result[queue], 'bad or duplicate submission')
        result[queue][job] = 'pt-' + name
    require(result['05'].get('624166') == 'pt-s12-s08-timed' and
            result['05'].get('624167') == 'pt-s12-s09-timed', 'S08/S09 submission drift')
    return result


def reconcile(expected, active, accounting, zone):
    tasks = {f'{job}_{index}': name for job, name in expected.items()
             for index in range(2 if name.startswith('pt-s12-inv') else 1)}
    live = {}
    for line in active.splitlines():
        task, name = line.split()
        require(tasks.get(task) == name and task not in live, 'unexpected live task')
        live[task] = name
    records = defaultdict(list)
    for line in accounting.splitlines():
        task, physical, name, state, code, start, end = line.split('|')
        task = task.replace('_[0]', '_0')
        require(tasks.get(task) == name and physical.isdecimal(), 'unexpected accounting task')
        state = state.split()[0]
        require(re.fullmatch('[A-Z_]+', state) and re.fullmatch('[0-9]+:[0-9]+', code), 'invalid status')
        def stamp(value):
            return None if value in ('Unknown', 'None') else datetime.fromisoformat(value).replace(tzinfo=zone).astimezone(
                timezone(timedelta(hours=-8))).isoformat()
        records[task].append(dict(job=physical, name=name, state=state, exit=code, start=stamp(start), end=stamp(end)))
    require(records.keys() == tasks.keys(), 'missing task')
    result = {}
    for task, rows in records.items():
        if len(rows) == 2:
            rows.sort(key=lambda row: row['state'] == 'PENDING')
            terminal, shadow = rows
            require(task not in live and terminal['start'] and terminal['end'] and
                    shadow == dict(terminal, state='PENDING', exit='0:0', start=None, end=None), 'ambiguous duplicate')
            rows = [dict(terminal, duplicate_unstarted=True)]
        require(len(rows) == 1, 'ambiguous accounting')
        row = result[task] = rows[0]
        require((task in live) == (row['state'] in ('RUNNING', 'PENDING', 'CONFIGURING', 'COMPLETING')),
                'queue changed; retry')
    return result


def check_receipt(task, row):
    name = row['name'].removeprefix('pt-')
    require(row['end'] and row['state'] in ('COMPLETED', 'FAILED', 'CANCELLED'), 'not terminal')
    if name == 's12-alt01':
        require(row['state'] == 'COMPLETED' and row['exit'] == '0:0' and
                (DATA / 'alt01/result').read_text().strip() == '0', 'alternate inventory')
        return
    if name.startswith('s12-inv'):
        record = parse(verified(OUT / (name + '.json'), OWN))['tasks'][task.split('_')[1]]
        require(row['exit'] == f"{record['exit']}:0" and
                row['state'] == ('FAILED' if record['exit'] else 'COMPLETED'), 'inventory status mismatch')
    else:
        _, group, kind = name.split('-')
        file = path(group.upper(), 'gate.json' if kind == 'gate' else 'trace.json')
        if row['state'] == 'CANCELLED':
            require(task == '68908490_0' and name == 's12-s07-gate' and not row['start'] and
                    all(not path(group.upper(), suffix).exists() for suffix in
                        ('gate.json', 'prices.json', 'timed-freeze.json', 'labels.jsonl', 'trace.json')),
                    'started or credited cancellation')
            revocation = parse(verified(path('S07', 'revocation.json'), OWN))
            require(revocation['task'] == task and revocation['status'] == 'revoked' and
                    revocation['after']['end'] == row['end'], 'revocation mismatch')
            return
        require(row['state'] == 'COMPLETED' and row['exit'] == '0:0', 'payload failure needs review')
        record = parse(verified(file, OWN))
    require(record['job'] == row['job'], 'physical job mismatch')
    row['receipt_sha256'] = record['receipt_sha256']


def main(final):
    tasks = {}
    for queue, expected in submissions().items():
        host = os.environ[f'PT_INV{queue}_HOST']
        command = ("set -e; date +%z; queue=$(squeue --me -r -h -o '%i %j'); "
                   "printf '%s\\n' \"$queue\" | awk '$2 ~ /^pt-s12-/'; echo ---; "
                   f"sacct -D -X -nP -j {','.join(expected)} -o JobID,JobIDRaw,JobName,State,ExitCode,Start,End")
        raw = subprocess.check_output([*SSH, host, command], text=True)
        offset, rest = raw.split('\n', 1)
        active, accounting = rest.split('---\n')
        rows = reconcile(expected, active, accounting, datetime.strptime(offset, '%z').tzinfo)
        require(not tasks.keys() & rows.keys(), 'task collision')
        tasks.update(rows)
    print(len(tasks), 'tasks', dict(Counter(row['state'] for row in tasks.values())))
    for task, row in tasks.items():
        if not final and not row['end']:
            print(task, row['name'], row['state'])
        else:
            check_receipt(task, row)
    if final:
        save(OUT / 'slurm.json', compact(dict(schema='sweep12s/slurm/1', tasks=tasks)), True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--final', action='store_true', help='require terminal dispositions and save once')
    main(parser.parse_args().final)
