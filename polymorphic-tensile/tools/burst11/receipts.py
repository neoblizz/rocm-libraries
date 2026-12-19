"""Usage: from receipts import checked_job, receipt; offline audit for ptslurm --freeze."""

from datetime import datetime
import hashlib
import json
from pathlib import Path
import runpy
import subprocess


ROOT = Path(__file__).resolve().parents[2]
DATA = Path.home() / 'pt-data/codex-burst11'


def require(condition, why):
    if not condition:
        raise ValueError(why)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def unique(pairs):
    result = dict(pairs)
    require(len(pairs) == len(result), 'duplicate field')
    return result


def parse(raw):
    return json.loads(raw, object_pairs_hook=unique)


def read(path):
    return parse(path.read_bytes())


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT)


def stamp(text):
    return datetime.fromisoformat(text).timestamp()


def checked_job(tag):
    campaign = 'codex-burst12' if tag.startswith(('r12-', 'd12-', 'm12-')) else 'codex-burst11'
    directory = DATA.with_name(campaign) / 'jobs' / tag / 'out'
    record = read(directory / 'receipt.json')
    prior = read(directory / 'prior.json')
    plan = read(directory / 'freeze.json')
    commit = prior['commit']
    git('merge-base', '--is-ancestor', commit, 'origin/pt/' + campaign)
    prediction = prior['prediction']
    registry = parse(git('show', commit + ':polymorphic-tensile/orchestration/ledger/frozen.json'))
    require(git('show', commit + ':' + prediction) == (directory / 'freeze.json').read_bytes()
            and sha((directory / 'freeze.json').read_bytes()) == registry[prediction]['sha256'] == prior['sha256']
            and stamp(git('log', '-1', '--format=%cI', commit).decode().strip()) <= stamp(record['start']),
            'invalid or late registration')
    matches = runpy.run_path(str(ROOT / 'orchestration/slurm_worker.py'))['binding_matches']
    require(record['idle'] and record['matches'] and not record['cpu_only'] and record['returncode'] == 0
            and (directory / 'result').read_text() == '0\n' and matches(plan, record['binding'], plan['commands'][tag])
            and record['id'] == (directory / 'id').read_text().strip() == (directory / 'started').read_text().strip()
            and record['node_sha256'] == sha((directory / 'node').read_bytes().strip())
            and record['worker'] == sha((directory / 'worker.py').read_bytes()) == plan['worker_sha256']
            and record['command_sha256'] == sha(json.dumps(plan['commands'][tag]).encode()), 'wrong job')
    require(read(directory / 'preflight.json') == {key: value for key, value in record.items()
                                                   if key not in ('end', 'returncode')}, 'admission changed')
    entries = list(map(parse, (directory / 'orchestration/ledger/ledger.jsonl').read_bytes().splitlines()))
    started, ended = entries
    require(started['kind'] == plan['kind'] + '-start' and ended['kind'] == plan['kind'] + '-exit'
            and ended['returncode'] == 0 and started['started'] == ended['started']
            and all(event['job'] == record['id'] and event['tag'] == tag and event['binding'] == record['binding']
                    and event['gpu'] == ','.join(plan['ordinals']) and event['meta'] == record['cards']
                    and all(event[key] == value for key, value in prior.items()) for event in entries), 'bad ptq ledger')
    require(stamp(record['start']) <= stamp(started['started']) <= stamp(started['time']) < stamp(ended['time'])
            <= stamp(record['end']) <= stamp(record['start']) + 600, 'timing boundary')
    evidence = {key: sha((directory / key).read_bytes()) for key in (
        'receipt.json', 'preflight.json', 'orchestration/ledger/ledger.jsonl', 'use', 'pids', 'bus', 'cards',
        'mode', 'driver', 'info', 'use-after', 'clocks-after')}
    proof = dict(tag=tag, job=record['id'], prior=prior, start=started['time'], end=ended['time'], hashes=evidence,
                 cards=record['cards'])
    return directory, plan, proof


def receipt(directory, key, phase, payload, metrics):
    folder = directory / phase
    raw = (folder / (key + '.json')).read_bytes()
    report = parse(raw)
    paths = [*folder.glob(key + '.*'), *(folder / key).rglob('*')]
    files = {str(path.relative_to(folder)): sha(path.read_bytes()) for path in paths
             if path.is_file() and path.name != key + '.json'}
    require(report['case'] == key and report['phase'] == phase and report['metrics'] == metrics
            and report['stdin'] == sha(payload) and report['returncode'] == 0 and report['files'] == files,
            'per-process receipt mismatch: ' + key)
    return report, sha(raw)
