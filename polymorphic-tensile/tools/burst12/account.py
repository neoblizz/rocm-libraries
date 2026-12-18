"""Usage: PT_SLURM_HOST=... python3 -B -m burst12.account native|p5; then -m burst12.account report."""

from collections import Counter, defaultdict
import os
import re
import subprocess
import sys

from burst12 import profile
from graph_origami.evidence import ROOT, encode, parse, require, sha, unique


JOBS = profile.DATA / 'jobs'
REPORTS = profile.DATA / 'account'
GROUPS = {'native': ('r12-', 'd12-'), 'p5': ('m12-',)}
FIELDS = 'JobID,JobName,State,ExitCode,Elapsed,Submit,Start,End'


def read(path):
    return parse(path.read_bytes())


def catalog(group):
    ids = unique(((folder / 'id').read_text().strip(), folder.name) for folder in sorted(JOBS.iterdir())
                 if folder.name.startswith(GROUPS[group]))
    require(ids and all(re.fullmatch(r'[1-9][0-9]*', job) and re.fullmatch('[drm]12-[a-z0-9-]+', tag)
                        for job, tag in ids.items()), 'unknown submission')
    return ids


def collect(group):
    ids = catalog(group)
    machine = os.environ['PT_SLURM_HOST']
    require(re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_.-]*', machine), 'set the private scheduler first')
    pairs = ','.join(ids)
    names = ','.join('pt-' + tag for tag in ids.values())
    limit = f'--user="$(id -un)" --name={names}'
    script = f'''set -eu
sacct -D -Xpn {limit} -j {pairs} --format={FIELDS}
pending=$(squeue -h {limit} -o '%i|%j|%T')
test -z "$pending" || exit 2
'''
    REPORTS.mkdir(exist_ok=True)
    with (REPORTS / 'transport.log').open('ab') as log:
        status = subprocess.run(['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15', '--', machine, 'bash', '-s'],
                                input=script.encode(), stdout=subprocess.PIPE, stderr=log)
    require(status.returncode == 0, 'accounting transport failed or jobs still active; inspect private log')
    raw = status.stdout
    check_rows(ids, raw)
    (REPORTS / group).write_bytes(raw)
    print(group, len(ids), sha(raw))


def check_rows(ids, raw):
    terminal, unstarted = {}, {}
    for line in raw.decode().splitlines():
        job, name, state, code, elapsed, submitted, start, end, tail = line.split('|')
        require(name == 'pt-' + ids[job] and not tail and end not in ('None', 'Unknown')
                and state in ('COMPLETED', 'FAILED'), 'unknown or active allocation')
        if start == 'None':
            require(job not in unstarted and (state, code, elapsed, end) == ('FAILED', '1:0', '00:00:00', submitted),
                    'not a failed startup duplicate')
            unstarted[job] = submitted
        else:
            require(job not in terminal and submitted <= start <= end, 'nonunique job or unordered timestamps')
            terminal[job] = dict(state=state, code=code, elapsed=elapsed, submit=submitted, start=start, end=end)
    require(terminal.keys() == ids.keys() and all(terminal[job]['submit'] == stamp for job, stamp in unstarted.items()),
            'unreconciled job')
    return {job: dict(item, startup_duplicate=job in unstarted) for job, item in terminal.items()}


def audit(job, tag, accounting, events):
    folder = JOBS / tag / 'out'
    proof = read(folder / 'receipt.json')
    result = int((folder / 'result').read_text())
    require(job == proof['id'] == (folder / 'id').read_text().strip() == (folder / 'started').read_text().strip()
            and proof['node_sha256'] == sha((folder / 'node').read_bytes().strip())
            and proof['worker'] == profile.sha(folder / 'worker.py') and proof.get('returncode', result) == result
            and accounting['code'] == f'{result}:0' and accounting['state'] == ('FAILED' if result else 'COMPLETED'),
            'unmatched markers: ' + tag)
    ledger = folder / 'orchestration/ledger/ledger.jsonl'
    if events:
        require([parse(line) for line in ledger.read_bytes().splitlines()] == events and len(events) == 2
                and events[0]['kind'] in ('timed-start', 'gate-start', 'counter-start')
                and events[1]['kind'] == events[0]['kind'].replace('-start', '-exit') and events[1]['returncode'] == result
                and all(event['job'] == job and event['binding'] == proof['binding'] for event in events), 'ledger mismatch')
        action = events[0]['kind'].removesuffix('-start')
    else:
        require(not ledger.exists(), 'missing ledger import')
        action = 'cpu' if proof['cpu_only'] else 'refusal' if (folder / 'freeze.json').exists() else 'inventory'
    require(proof['cpu_only'] or (proof['pci_only'] and ('binding' in proof or result != 0)), 'no hardware proof')
    evidence = {}
    for path in sorted(folder.glob('pci*.json')):
        ordinal = path.stem[3:]
        pci = read(path)
        bus = sha(read(folder / ('hip' + ordinal))['bus'].encode())
        card = proof.get('binding', {}).get('devices', {}).get(ordinal)
        if card:
            require(card['bus_sha256'] == bus and pci.items() <= card['pci'].items(), 'PCI witness drift')
        evidence[ordinal] = dict(bus=bus, device=pci['device'], revision=pci['revision'], sha256=profile.sha(path))
    require(not events or evidence.keys() >= proof['binding']['devices'].keys(), 'unattested GPU')
    return dict(accounting, job=job, action=action, result=result, ledger_entries=len(events),
                receipt=profile.sha(folder / 'receipt.json'), node=proof['node_sha256'], pci=evidence,
                prior=read(folder / 'prior.json') if (folder / 'prior.json').exists() else None)


def report():
    events = defaultdict(list)
    for line in (ROOT / 'orchestration/ledger/ledger.jsonl').read_bytes().splitlines():
        event = parse(line)
        if event.get('tag', '').startswith(('d12-', 'r12-', 'm12-')) and event.get('transport') == 'slurm':
            events[event['tag']].append(event)
    groups, rows = {}, {}
    for group in GROUPS:
        ids = catalog(group)
        raw = (REPORTS / group).read_bytes()
        checked = check_rows(ids, raw)
        groups[group] = dict(allocations=len(ids), accounting_sha256=sha(raw), startup_duplicates=len(raw.splitlines()) - len(ids))
        for job, tag in ids.items():
            rows[tag] = audit(job, tag, checked[job], events.pop(tag, []))
    require(not events and {path.name for path in JOBS.iterdir()} == rows.keys(), 'untracked or missing receipt')
    return dict(schema='burst12/slurm/1', groups=groups, jobs=rows, count=len(rows),
                clocks='scheduler-local timestamps; no cross-cluster duration comparison',
                states=Counter(row['state'] for row in rows.values()), actions=Counter(row['action'] for row in rows.values()),
                ledger_entries=sum(row['ledger_entries'] for row in rows.values()))


if __name__ == '__main__':
    if sys.argv[1:] == ['report']:
        sys.stdout.buffer.write(encode(report()))
    else:
        collect(*sys.argv[1:])
