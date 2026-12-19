"""Usage: PT_SLURM_HOST=... python3 -B -m burst12.account native|p5|cutoff TAG ID; then -m burst12.account report."""

from collections import Counter, defaultdict
from datetime import datetime, timezone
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
CUTOFF = datetime.fromisoformat('2026-12-18T14:45:00-08:00')
WIND_DOWN = datetime.fromisoformat('2026-12-18T10:54:00-08:00')
WIND_DOWN_GATES = {'d12-a-gate': '68907975', 'm12-eq-gate-b': '40651'}


def deadline(tag, job):
    return WIND_DOWN if WIND_DOWN_GATES.get(tag) == job else CUTOFF


def read(path):
    return parse(path.read_bytes())


def catalog(group):
    ids = unique(((folder / 'id').read_text().strip(), folder.name) for folder in sorted(JOBS.iterdir())
                 if folder.name.startswith(GROUPS[group]))
    require(ids and all(re.fullmatch(r'[1-9][0-9]*', job) and re.fullmatch('[drm]12-[a-z0-9-]+', tag)
                        for job, tag in ids.items()), 'unknown submission')
    return ids


def control(script):
    machine = os.environ['PT_SLURM_HOST']
    require(re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_.-]*', machine), 'set the private scheduler first')
    REPORTS.mkdir(exist_ok=True)
    with (REPORTS / 'transport.log').open('ab') as log:
        status = subprocess.run(['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15', '--', machine, 'bash', '-s'],
                                input=script.encode(), stdout=subprocess.PIPE, stderr=log)
    require(status.returncode == 0, 'scheduler guard or transport failed; inspect private log')
    return status.stdout


def no_start(tag, job):
    require(re.fullmatch(r'd12-(?:a|l[3-7])-(?:gate|aa|st)|m12-eq-(?:gate|first|repeat)(?:-[bc])?', tag)
            and re.fullmatch('[1-9][0-9]*', job), 'not a campaign panel job')
    return f'''test "$(cat pt-data/codex-burst12/jobs/{tag}/id)" = {job}
for marker in started result result.tmp job.log receipt.json preflight.json orchestration/ledger/ledger.jsonl; do
    test ! -e "pt-data/codex-burst12/jobs/{tag}/$marker"
done'''


def cutoff(tag, job):
    now = datetime.now(timezone.utc)
    require(now >= deadline(tag, job), 'before the pending cutoff')
    check = no_start(tag, job)
    require(catalog('native' if tag.startswith('d12-') else 'p5').get(job) == tag, 'local submission mismatch')
    folder = JOBS / tag
    target = folder / 'cancel-request'
    require(not target.exists() and not (folder / 'out').exists(), 'already stopped or fetched')
    expected = f'{job}|pt-{tag}|PENDING'
    response = control(f'''set -eu
{check}
owner=$(id -un)
state=$(squeue -h --user="$owner" --jobs={job} --name=pt-{tag} -o '%i|%j|%T|%u')
test "$state" = "{expected}|$owner"
{check}
scancel --user="$owner" --name=pt-{tag} --state=PENDING {job}
printf '%s\\n' "$state"
''')
    require(response.startswith((expected + '|').encode()) and len(response.splitlines()) == 1, 'unexpected cutoff reply')
    with target.open('xb') as stream:
        stream.write(encode(dict(time=now.isoformat(), pending=expected, confirmation_sha256=sha(response))))
    print(tag, job, 'cancellation requested; check terminal accounting separately')


def collect(group):
    ids = catalog(group)
    pairs = ','.join(ids)
    names = ','.join('pt-' + tag for tag in ids.values())
    limit = f'--user="$(id -un)" --name={names}'
    script = f'''set -eu
sacct -D -Xpn {limit} -j {pairs} --format={FIELDS}
pending=$(squeue -h {limit} -o '%i|%j|%T')
test -z "$pending" || exit 2
'''
    raw = control(script)
    for job, row in check_rows(ids, raw).items():
        if row['state'] == 'CANCELLED':
            tag = ids[job]
            require(not control('set -eu\n' + no_start(tag, job) + '\n'), 'unexpected batch evidence')
    (REPORTS / group).write_bytes(raw)
    print(group, len(ids), sha(raw))


def check_rows(ids, raw):
    terminal, unstarted = {}, {}
    for line in raw.decode().splitlines():
        job, name, state, code, elapsed, submitted, start, end, tail = line.split('|')
        if re.fullmatch(r'CANCELLED(?: by [0-9]+)?', state):
            state = 'CANCELLED'
        require(job in ids and name == 'pt-' + ids[job] and not tail and end not in ('', 'None', 'Unknown')
                and state in ('COMPLETED', 'FAILED', 'CANCELLED'), 'unknown or active request')
        if state == 'CANCELLED':
            require(start == 'None' and code == '0:0' and elapsed == '00:00:00' and submitted <= end,
                    'not a pending cancellation')
            start = None
        elif start == 'None':
            require(job not in unstarted and (state, code, elapsed, end) == ('FAILED', '1:0', '00:00:00', submitted),
                    'not a failed startup duplicate')
            unstarted[job] = submitted
            continue
        else:
            require(submitted <= start <= end, 'unordered timestamps')
        require(job not in terminal, 'nonunique job')
        terminal[job] = dict(state=state, code=code, elapsed=elapsed, submit=submitted, start=start, end=end)
    require(terminal.keys() == ids.keys() and all(terminal[job]['submit'] == stamp for job, stamp in unstarted.items()),
            'unreconciled job')
    return {job: dict(item, startup_duplicate=job in unstarted) for job, item in terminal.items()}


def audit(job, tag, accounting, events):
    folder = JOBS / tag / 'out'
    if accounting['state'] == 'CANCELLED':
        request = folder.parent / 'cancel-request'
        record = read(request)
        require(not events and not folder.exists() and record['pending'] == f'{job}|pt-{tag}|PENDING'
                and datetime.fromisoformat(record['time']) >= deadline(tag, job) and accounting['start'] is None,
                'inconsistent cancellation')
        return dict(accounting, job=job, action='unallocated', result=None, ledger_entries=0,
                    request=profile.sha(request), requested_at=record['time'], node=None, pci={}, prior=None)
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
        groups[group] = dict(requests=len(ids), allocations=sum(row['start'] is not None for row in checked.values()),
                             accounting_sha256=sha(raw), startup_duplicates=len(raw.splitlines()) - len(ids))
        for job, tag in ids.items():
            rows[tag] = audit(job, tag, checked[job], events.pop(tag, []))
    require(not events and {path.name for path in JOBS.iterdir()} == rows.keys(), 'untracked or missing receipt')
    return dict(schema='burst12/slurm/1', groups=groups, jobs=rows, count=len(rows),
                clocks='scheduler-local timestamps; no cross-cluster duration comparison',
                states=Counter(row['state'] for row in rows.values()), actions=Counter(row['action'] for row in rows.values()),
                ledger_entries=sum(row['ledger_entries'] for row in rows.values()))


if __name__ == '__main__':
    os.umask(0o077)
    if sys.argv[1:] == ['report']:
        sys.stdout.buffer.write(encode(report()))
    elif sys.argv[1:2] == ['cutoff']:
        cutoff(*sys.argv[2:])
    else:
        collect(*sys.argv[1:])
