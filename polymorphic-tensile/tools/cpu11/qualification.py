"""Usage: tools/gfx1201_10/cpu.sh -m cpu11.qualification BURST_PIN. Public command seals, no event access."""

import argparse
from datetime import datetime
from pathlib import Path
import re

from cpu11 import contrast, pilot_score, resolution, supply, w2, w2_replay, wire
from graph_origami.evidence import git, parse, require, sha, verified


D25C = '12082cce7e82d2233cc9142f65bdea89c1c80cea'
B12 = '275fb104f7e609e2f0c8f87cd50c7e01696bc214'
CRITERION = '2bbb9c1f54fc661171f17705f00e691b175e0d0f'
RULE = 'graph/eval11/w-qualification.json'
E56_SHA = 'dba8f586768233296cc76190af94a9c7ac571d698f8bcf4ac58d614d444540db'
BURST = 'origin/pt/codex-burst11'


def stamp(value):
    parsed = datetime.fromisoformat(value)
    require(parsed.utcoffset() is not None, 'missing time zone')
    return parsed.timestamp()


def sealed(pin, name):
    raw = supply.blob(pin, name)
    path = 'polymorphic-tensile/' + name
    entry = parse(supply.blob(pin, 'orchestration/ledger/frozen.json'))[path]
    require(entry['sha256'] == sha(raw), 'ptq seal mismatch: ' + name)
    return parse(raw), dict(prediction=path, commit=pin, sha256=sha(raw)), stamp(entry['time'])


def rule():
    git('merge-base', '--is-ancestor', D25C, 'origin/pt/claude-steer-11')
    git('merge-base', '--is-ancestor', resolution.E56, 'origin/pt/codex-eval11')
    record, prior, when = sealed(resolution.E56, RULE)
    require(prior['sha256'] == E56_SHA and resolution.LIMITS.items() <= record.items() and
            record['population'] == list(resolution.IDS) and record['pilot'] == w2.FREEZE, 'not E56')
    verified(Path(resolution.__file__), CRITERION)
    for module in (contrast, wire):
        verified(Path(module.__file__), record['method'])
    return dict(pin=resolution.E56, sha256=E56_SHA, criterion=CRITERION, attempts=1, rule=record), when


def digest(value):
    return isinstance(value, str) and re.fullmatch('[a-f0-9]{64}', value) is not None


def refusals(pin):
    lines = supply.blob(pin, 'orchestration/ledger/ledger.jsonl').splitlines()
    records = (parse(line) for line in lines if b'burst11_refusal' in line)
    return {(str(row['job']), row['receipt_sha256']) for row in records
            if row.get('kind') == 'burst11_refusal' and 'receipt_sha256' in row}


def continuation(selector, binding, previous_tag, ledger):
    old = selector.get('refused', {})
    current = binding.get('refused', {})
    require(binding == dict(selector, refused=current) and old.items() <= current.items() and
            len(current) == len(old) + 1 and selector['exclude_sha256'] not in current,
            'changed selector or skipped an allocation')
    node, = current.keys() - old.keys()
    refusal = current[node]
    require(digest(node) and refusal['tag'] == previous_tag and digest(refusal['receipt_sha256']),
            'different allocation or receipt')
    require(all(len({entry[key] for entry in current.values()}) == len(current) for key in ('job', 'receipt_sha256')),
            'reused guard receipt')
    require(all((entry['job'], entry['receipt_sha256']) in ledger for entry in current.values()),
            'unrecorded guard refusal')


def device(selector, binding):
    node = binding['node_sha256']
    require(digest(node) and node != selector['exclude_sha256'] and node not in selector.get('refused', {}),
            'not an untouched node')
    require(all(selector[key] == binding[key] for key in ('device', 'rocm', 'cu', 'hip_sha256')),
            'Q1 architecture or runtime drift')
    card = binding['devices']['0']
    require(digest(card['bus_sha256']) and card['product'] == 'AMD Radeon RX 9070 XT' and
            card['runtime'] == selector['runtime'] and card['power_cap_w'] == selector['power_cap_w'],
            'Q1 device drift')
    return dict(arch=binding['device'], gpu=card['product'], wgp=32, runtime=card['runtime'],
                driver=card['driver'], clock_khz=binding['max_mhz'] * 1000)


def gate_transcripts(files, expected_device):
    _, cases, proofs = w2.inputs()
    local = parse(verified(pilot_score.FILES['gate'], w2_replay.LOCAL_GATE))['records']
    hashes = {}
    for row in local:
        key = row['id']
        output, hashes[key] = w2_replay.transcript(cases[key], proofs[key], row, expected_device)
        prefix = 'jobs/d25-gate/gate/' + key
        require(files[prefix + '.stdout'] == output and files[prefix + '.stderr'] == sha(b''),
                'trial gate differs from the frozen bindings')
    require(list(hashes) == list(resolution.IDS), 'incomplete gate')
    return hashes


def sequence(tip):
    prefix = 'polymorphic-tensile/graph/burst11/'
    files = git('ls-tree', '-r', '--name-only', tip, '--', prefix).splitlines()
    tags = {Path(path).stem for path in files if re.fullmatch(prefix + r'd25-(admit\d*|gate|timed)\.json', path)}
    count = sum(tag.startswith('d25-admit') for tag in tags)
    order = ['d25-admit'] + ['d25-admit' + str(index) for index in range(2, count + 1)]
    order += ['d25-gate', 'd25-timed'][:len(tags) - count]
    require(set(order) == tags, 'nonsequential D25c plans')
    for tag in order:
        path = prefix + tag + '.json'
        yield tag, git('log', '-1', '--format=%H', tip, '--', path)


def commands(revision):
    """Audit the selector, exact allocation, and unprofiled command seals, never the B8 event job output."""
    require(re.fullmatch('[0-9a-f]{11,40}', revision), 'pin a burst11 revision')
    tip = git('rev-parse', revision + '^{commit}')
    git('merge-base', '--is-ancestor', B12, tip)
    git('merge-base', '--is-ancestor', tip, BURST)
    contract, previous = rule()
    _, original = w2_replay.gate()
    base = original['gate']
    excluded = base['binding']
    selector = dict(selector='D25c', exclude_sha256=excluded['node_sha256'], device='gfx1201',
                    partition='default', cu=64, power_cap_w=304, rocm='7.1.0', runtime=70125424,
                    hip_sha256=excluded['hip_sha256'])
    previous_pin, previous_tag = B12, None
    plans, priors = {}, {}
    result = dict(d25=contract, priors=priors)
    for tag, pin in sequence(tip):
        git('merge-base', '--is-ancestor', previous_pin, pin)
        action = tag.removeprefix('d25-').rstrip('0123456789')
        plan, prior, when = sealed(pin, 'graph/burst11/' + tag + '.json')
        require(previous <= when <= stamp(contract['rule']['deadline']), 'D25c freeze chronology')
        previous = when
        kind = 'gate' if action == 'admit' else action
        command = ['true'] if action == 'admit' else base['commands']['w-gate'][:-1] + [action]
        files = plan['files']
        require(plan['d25'] == contract and plan['commands'] == {tag: command} and plan['kind'] == kind
                and plan['groups'] == {kind: []} and base['files'].items() <= files.items()
                and all(plan[key] == base[key] for key in ('reader', 'forecast', 'cases', 'ordinals'))
                and sha(supply.blob(pin, 'tools/burst11/d25.py')) == plan['decision_sha256']
                and sha(supply.blob(pin, 'orchestration/slurm_worker.py')) == plan['worker_sha256']
                and sha(supply.blob(pin, 'tools/burst11/w.py')) == files['stage/w.py'], 'different D25c command')
        binding = plan['binding']
        if action == 'admit':
            if previous_tag:
                continuation(selector, binding, previous_tag, refusals(pin))
            else:
                require(binding == selector and pin == B12, 'wrong B8 exclusion or allocation rule')
            selector = binding
        elif action == 'gate':
            receipt = files[f'jobs/{previous_tag}/receipt.json']
            require(digest(receipt), 'missing allocation receipt')
            result.update(binding=binding, device=device(selector, binding), admission_sha256=receipt)
        else:
            require(binding == result['binding'] and plans['gate']['files'].items() <= files.items(),
                    'node, bus, admission receipt or kit changed after gate')
            result['gate'] = gate_transcripts(files, result['device'])
        priors[tag] = prior
        plans[action] = plan
        previous_tag, previous_pin = tag, pin
    result['selector'] = selector
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    for tag, prior in commands(parser.parse_args().revision)['priors'].items():
        print(tag, prior['commit'], prior['sha256'])
