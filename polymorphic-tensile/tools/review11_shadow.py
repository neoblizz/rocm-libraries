#!/usr/bin/env python3
"""Usage: python3 -B tools/review11_shadow.py [PUBLIC_W1B_REV | --qualification | --forecast | --gates | --custody [N] | --transport | --result PUBLIC_W_REV]."""

from datetime import datetime
import json
import math
from pathlib import Path
from statistics import median, stdev
from struct import pack
import sys

from detaxis.packet import uid_number
from review9_clock import blob, git, require, sha
from review10_timed import snapshot


def contrasts(case, row, slots=None):
    names = 'NBGHJU'
    values = row['event_us']
    require(len(values) == len(row['enqueue_us']) == 144 and all(value > 0 for value in values), 'slots')
    namespace = f"cpu11|11008|{case['code']}|{row['phase']}|"
    order = sorted(names, key=lambda arm: sha((namespace + str(names.index(arm))).encode()))
    jitter = {name: [] for name in names}
    centers = {name: [] for name in names}
    for block in range(12):
        events = list(map(math.log, values[block * 12:block * 12 + 12]))
        if slots is not None:
            for slot in range(12):
                position = min(slot, 11-slot) * (1 if block < 6 else -1)
                arm = order[(block + position) % 6]
                require(slots[12 * block + slot] == [block, slot, names.index(arm), 1], 'slot order')
        for offset in range(6):
            arm = order[(block + (offset if block < 6 else -offset)) % 6]
            left, right = events[offset], events[-offset-1]
            jitter[arm].append(abs(left - right))
            centers[arm].append((left + right) / 2)
    ratios = {key: [after - before for after, before in zip(centers[key[0]], centers[key[2]], strict=True)]
              for key in ('B/N', 'J/G', 'H/G', 'J/H', 'G/N', 'J/B', 'U/N')}
    floor = max(stdev(ratios['U/N']), median(map(abs, ratios['U/N'])))
    result = {key: dict(log_ratio=median(effects), floor=max(floor, median(jitter[key[0]]), median(jitter[key[2]])))
              for key, effects in ratios.items()}
    return result, stdev(ratios['U/N'])


def veto(passes):
    first, repeat = passes
    failures = []
    for key in ('G/N', 'J/B'):
        central = [median(row[key]['log_ratio'] for row in sample.values()) for sample in passes]
        if min(map(abs, central)) > .035 and math.prod(central) > 0:
            failures.append([key, 'panel'])
        gaps = {case: abs(first[case][key]['log_ratio'] - repeat[case][key]['log_ratio']) for case in first}
        for case in first:
            between = max(.035, median(gap for name, gap in gaps.items() if name != case))
            pair = [sample[case][key] for sample in passes]
            if math.prod(item['log_ratio'] for item in pair) > 0 and all(
                    abs(item['log_ratio']) > max(item['floor'], between) for item in pair):
                failures.append([key, case])
    return failures


def controls(pin='6d660d813b5'):
    root = 'graph/cpu11/w1b-'
    pilot = json.loads(blob(pin, 'graph/cpu11/w-pilot.json'))
    cases = {case['id']: case for case in pilot['cases']}
    release = blob(pin, root + 'release.json')
    score = blob(pin, root + 'score.json')
    require(sha(score) in blob('49b78b7a331', 'notes/codex-cpu11.md').decode(), 'score disclosure drift')
    report = json.loads(score)
    passes, headers = [], {}
    end = 0
    for phase, prefix in [('gate', '0471208dcd50'), ('first', 'fc8cccbfa4ad'), ('repeat', 'f3741d6bd38d')]:
        raw = blob(pin, root + phase + '.json')
        body = json.loads(raw)
        meta = body['meta']
        require(sha(raw).startswith(prefix) and meta['release_sha256'] == sha(release) and
                0 < meta['lock_s'] < 300 and meta['start_free_bytes'] >= 4 << 30, 'lock or commitment')
        for stage in ('before_gap', 'initial', 'final'):
            snapshot(meta[stage])
        rows = body['records']
        require(len(rows) == len(cases) == 4 and {row['id'] for row in rows} == cases.keys(), 'coverage')
        for row in rows:
            name = row['id']
            require(end < row['start_ns'] < row['end_ns'] and row['phase'] == phase and row['rc'] == 0 and
                    row['start_free_bytes'] >= 4 << 30, 'process')
            end = row['end_ns']
            gates = [row[field] for field in ('gates', 'identity', 'image', 'index', 'packets', 'uid')]
            require(headers.setdefault(name, gates) == gates, 'wire drift')
        if phase != 'gate':
            passes.append({row['id']: contrasts(cases[row['id']], row)[0] for row in rows})
            require(passes[-1] == {key: item['deltas'] for key, item in report['passes'][len(passes)-1].items()},
                    'contrast drift')
    failures = veto(passes)
    require(report['failures'] == failures and report['controls_clear'] == (not failures), 'veto')
    print('W1b', sha(score), 'slots', len(cases) * 288, 'control vetoes', len(failures))


def qualification():
    root = Path.home() / 'pt-data/codex-burst11/jobs/d25-timed/out'
    audit = json.loads(blob('864ddfd758a', 'graph/burst11/d25-audit.json'))
    plan = blob('5976919a17a', 'graph/burst11/d25-timed.json')
    pilot = json.loads(blob('6d660d813b5', 'graph/cpu11/w-pilot.json'))
    rule = blob('5cdc9e09275', 'graph/eval11/w-qualification.json')
    require(sha(rule) == json.loads(plan)['d25']['sha256'] and sha(plan) == audit['run']['prior']['sha256'] and
            json.loads(plan)['binding'] == json.loads((root / 'receipt.json').read_bytes())['binding'], 'trial binding')
    end = datetime.fromisoformat(audit['run']['start'])
    require(datetime.fromisoformat('2026-12-18T00:56:41-08:00') < end, 'start before publication')
    passes, gaps, deviations = [], [], []
    for phase in ('first', 'repeat'):
        sample, noise = {}, []
        for case in pilot['cases']:
            name = case['id']
            folder = root / phase
            raw = (folder / (name + '.json')).read_bytes()
            proof = json.loads(raw)
            require(sha(raw) == audit['run']['processes'][phase + '/' + name] and proof['returncode'] == 0 and
                    end <= datetime.fromisoformat(proof['start']) < datetime.fromisoformat(proof['end']) and
                    all(sha((folder / file).read_bytes()) == value for file, value in proof['files'].items()), name)
            end = datetime.fromisoformat(proof['end'])
            out = (folder / (name + '.stdout')).read_bytes()
            err = (folder / (name + '.stderr')).read_bytes()
            require(sha(out + b'\nSTDERR\n' + err) == audit['score']['transcripts'][phase][name], name)
            events = [line.split() for line in out.splitlines() if line.startswith(b'SLOT ')]
            row = dict(phase=phase, event_us=[float(line[5]) for line in events],
                       enqueue_us=[float(line[6]) for line in events])
            sample[name], deviation = contrasts(case, row, [list(map(int, line[1:5])) for line in events])
            noise.append(deviation)
            require(sample[name] == audit['score']['passes'][len(passes)][name]['deltas'], name)
        passes.append(sample)
        gaps.append([item['U/N']['log_ratio'] for item in sample.values()])
        deviations.append(median(noise))
    absolute = [median(map(abs, values)) for values in gaps]
    paired = median(abs(left - right) for left, right in zip(*gaps, strict=True))
    signed = abs(median(gaps[0]) - median(gaps[1]))
    failures = veto(passes)
    clear = max(absolute) <= .01 and max(*deviations, paired, signed) <= .02 and not failures
    require(end <= datetime.fromisoformat(audit['run']['end']) < datetime.fromisoformat(json.loads(rule)['deadline'])
            and audit['decision'] == dict(endpoint_vetoes=failures, median_abs_log=absolute,
            median_abs_paired_gap=paired, median_block_sample_sd=deviations, numerical_gate=clear,
            signed_median_gap=signed), 'qualification')
    print('D25d qualification', clear, absolute, deviations, paired, signed)


def forecast():
    registration = '700da730c44'
    pin = 'b841f74aa34'
    raw = blob(registration, 'graph/eval11/w-plan.json')
    frame = json.loads(raw)
    venue = frame['venue']
    require(venue['binding'] == json.loads(blob('5976919a17a', 'graph/burst11/d25-timed.json'))['binding']
            and venue['hip'] == 0 and venue['audit_sha256'] == sha(blob('864ddfd758a', 'graph/burst11/d25-audit.json'))
            and venue['qualification_sha256'] == sha(blob('5cdc9e09275', 'graph/eval11/w-qualification.json')),
            'W venue drift')
    roster = blob('3a1b9fb43ac', 'graph/cpu11/w-supply.jsonl')
    require(sha(roster) == frame['roster_sha256'] and frame['primary']['seed'] == 11020 and frame['seed'] == 1201120,
            'roster or seed')
    rows = list(map(json.loads, roster.splitlines()))
    seen = {key: set() for key in ('body', 'code', 'index', 'problem', 'symbol', 'uid')}
    chosen = []
    for row in sorted(rows, key=lambda item: sha(f'[1201120,"{item["id"]}"]\n'.encode())):
        if any(row[key] in items for key, items in seen.items()):
            continue
        for key, items in seen.items():
            items.add(row[key])
        chosen.append(row)
        if len(chosen) == 96:
            break
    gf = json.loads(blob(registration, 'graph/eval11/gf-plan.json'))['rows']
    require(chosen == frame['rows'] and all(not items.intersection(row[key] for row in gf)
            for key, items in seen.items()), 'draw or GF overlap')
    path = 'graph/cpu11/held-w.json'
    registry = json.loads(blob(pin, 'orchestration/ledger/frozen.json'))
    price = blob(pin, path)
    doc = json.loads(price)
    require(sha(price) == registry['polymorphic-tensile/' + path]['sha256'] and doc['plan_sha256'] == sha(raw) and
            doc['rows'].keys() == {row['id'] for row in chosen} and doc['jobs_sha256'] == frame['jobs_sha256'] and
            doc['methods'] == ['zero', 'stock', 'issue', 'traffic', 'total'], 'incomplete prediction')
    for row in chosen:
        item = doc['rows'][row['id']]
        require(all(row[key] == item[key] for key in ('uid', 'index', 'code', 'id')) and
                set(frame['contrasts']) == item['contrasts'].keys(), 'identity or coverage')
        for pair, bill in item['contrasts'].items():
            left, right = (item['arms'][arm]['cycles'] for arm in pair.split('/'))
            for method in doc['methods']:
                after, before = (1, 1) if method == 'zero' else (left[method], right[method])
                require(min(after, before) > 0 and math.isclose(after - before, bill['delta_cycles'][method],
                        abs_tol=1e-10) and math.isclose(math.log(after / before), bill['log_ratio'][method],
                        abs_tol=1e-12), 'endpoint drift')
    print('W', len(rows), 'to', len(chosen), sha(price), 'all deltas matched')
    return frame, doc


def wire(case, image, raw):
    lines = iter(raw.decode().splitlines())
    require(next(lines) == 'DEVICE gfx1201 32 70125424 70125424 2400000 AMD Radeon Graphics', 'device')
    require(next(lines) == f"PICK {case['solution_index']} {uid_number(case['uid'])} {case['symbol']}", 'top one')
    rows, cols, depth = (case[key] for key in ('M', 'N', 'K'))
    left = depth if case['layout'][0] == 'T' else rows
    right = cols if case['layout'][1] == 'T' else depth
    threads, grid, word = case['threads'], case['grid'], case['words'][0]
    identity, sizes = '', set()
    for pattern in ('exact', 'rows', 'cols', 'mixed'):
        outputs = set()
        for arm, wgm in enumerate((8, 1, 8, 24, 1)):
            if pattern == 'exact':
                *prefix, payload = next(lines).split()
                require(prefix == ['BIND', str(arm), str(grid * threads), str(threads), '-' if arm < 2 else image],
                        'module or dimensions')
                data = bytes.fromhex(payload)
                sizes.add(len(data))
                expected = pack('<26I', 1, word, 0x08010000 + wgm, grid, rows, cols, 1, depth, 0, 0, 0, 0,
                                left, rows * depth, right, cols * depth, 0x3a800000, 0, 0, 0, 0, 0,
                                rows, rows * cols, rows, rows * cols)
                require(len(data) in (172, 176, 204, 208) and data == expected.ljust(len(data), b'\0'), 'packet')
                identity += str(word)
            *gate, count, digest = next(lines).split()
            require(gate == ['GATE', pattern, str(arm), '0'] and 0 < int(count) <= rows * cols and
                    (pattern != 'exact' or int(count) == rows * cols) and len(bytes.fromhex(digest)) == 32, 'gate')
            outputs.add((count, digest))
            identity += digest
        require(len(outputs) == len(sizes) == 1, 'arm mismatch')
    require(next(lines) == 'IDENTITY ' + sha(identity.encode()), 'identity')
    return list(lines)


def gates():
    root = Path.home() / 'pt-data/codex-burst11/jobs'
    frame, _ = forecast()
    path = 'graph/burst11/wh-gate.json'
    first, fourth = '2da70e82ab0', 'ce07ae85192'
    command = blob(first, path)
    plan = json.loads(command)
    frozen = 'orchestration/ledger/frozen.json'
    audit = blob('fb9c84bc1b0', 'graph/burst11/wh-gates.json')
    proof = json.loads(audit)
    pin = '40597fc501a'
    release_path = 'graph/eval11/w-release.json'
    seal = blob(pin, release_path)
    release = json.loads(seal)
    require(sha(seal) == json.loads(blob(pin, frozen))['polymorphic-tensile/' + release_path]['sha256'] and
            release['venue'] == frame['venue'] and release['attempts'] == 1 and release['slots_per_process'] == 144 and
            release['gate_command_sha256'] == sha(command) and release['runner_gates_sha256'] == sha(audit) and
            all(sha(blob(pin, f'graph/eval11/w-{key}.json')) == release[key + '_sha256']
                for key in ('plan', 'jobs', 'gate', 'forecast')), 'release drift')
    records = json.loads(blob(pin, 'graph/eval11/w-gate.json'))['records']['gate']
    roster = blob('700da730c44', 'graph/eval11/w-jobs.json')
    jobs = json.loads(roster)
    names = [case['id'] for case in frame['rows']]
    require([row['id'] for row in records] == names == release['repeat'] and
            sha(roster) == plan['files']['stage/w-jobs.json'] == frame['jobs_sha256'] == plan['jobs_sha256'] and
            plan['cases'] == names == [job['id'] for job in jobs] and plan['binding'] == frame['venue']['binding'] and
            plan['ordinals'] == ['0'] and plan['kind'] == 'gate' and proof['processes'].keys() == set(names) and
            sha(command) == json.loads(blob(first, frozen))['polymorphic-tensile/' + path]['sha256'], 'gate freeze')
    for file in (path, frozen, 'orchestration/bin/ptslurm', 'orchestration/slurm_worker.py', 'tools/burst11/w.py',
                 'tools/burst11/w_panel.py', 'tools/burst11/w_bind.py', 'tools/burst11/receipts.py'):
        require(blob(first, file) == blob(fourth, file), 'revision changed ' + file)
    end = datetime.fromisoformat('2026-12-18T01:09:30-08:00')
    for number, (batch, rev) in enumerate(zip(proof['jobs'], [first] * 3 + [fourth], strict=True)):
        tag = f'wh-gate-{number+1:02d}'
        folder = root / tag / 'out'
        group = names[number*24:number*24+24]
        prior = json.loads((folder / 'prior.json').read_bytes())
        receipt = json.loads((folder / 'receipt.json').read_bytes())
        require(prior == batch['prior'] and prior['commit'].startswith(rev) and batch['tag'] == tag and
                prior['sha256'] == sha(command) and (folder / 'freeze.json').read_bytes() == command and
                sha((folder / 'worker.py').read_bytes()) == plan['worker_sha256'] and
                all(sha((folder / name).read_bytes()) == digest for name, digest in batch['hashes'].items()) and
                receipt['binding'] == plan['binding'] and receipt['returncode'] == 0 and group == batch['cases'] and
                set(group) == {file.stem for file in (folder / 'gate').glob('*.json')}, tag)
        if number == 3:
            end = max(end, datetime.fromisoformat('2026-12-18T01:18:53-08:00'))
        require(end <= datetime.fromisoformat(receipt['start']), 'gate order')
        end = datetime.fromisoformat(receipt['start'])
        pids = set()
        for index, name in enumerate(group, number * 24):
            case, job, witness = frame['rows'][index], jobs[index], proof['processes'][name]
            base = folder / 'gate' / name
            raw = base.with_suffix('.json').read_bytes()
            record = json.loads(raw)
            out, err = (base.with_suffix(suffix).read_bytes() for suffix in ('.stdout', '.stderr'))
            admitted = records[index]
            view = out.replace(b'AMD Radeon Graphics\n', b'AMD Radeon RX 9070 XT\n', 1)
            require(sha(raw) == witness['process'] == admitted['receipt_sha256'] and record['returncode'] == 0 and
                    record['pid'] not in pids and record['case'] == name and record['phase'] == 'gate' and
                    record['stdin'] == sha(job['stdin']['gate'].encode()) and
                    end <= datetime.fromisoformat(record['start']) < datetime.fromisoformat(record['end']) and
                    all(sha((base.parent / file).read_bytes()) == digest for file, digest in record['files'].items()) and
                    witness['tag'] == tag and sha(out + b'\nSTDERR\n' + err) == witness['raw'] == admitted['raw_transcript'] and
                    sha(view + b'\nSTDERR\n' + err) == witness['reader'] == admitted['transcript'] and
                    view == admitted['header'].encode() + b'END\n' and
                    plan['files']['w-images/' + job['image'] + '.hsaco'] == job['image'] and
                    wire(case, job['image'], out) == ['END'], name)
            end = datetime.fromisoformat(record['end'])
            pids.add(record['pid'])
        require(end <= datetime.fromisoformat(receipt['end']), 'receipt end')
        end = datetime.fromisoformat(receipt['end'])
    print('W gates', len(names), 'packets', 5 * len(names), 'checks', 20 * len(names), 'last', end.isoformat())


def custody(count='8', transport=False):
    root = Path.home() / 'pt-data/codex-burst11/jobs'
    pin = git('rev-parse', 'd5bff977b47').decode().strip()
    path = 'graph/burst11/wh-timed.json'
    command = blob(pin, path)
    plan = json.loads(command)
    roster = blob('700da730c44', 'graph/eval11/w-jobs.json')
    jobs = json.loads(roster)
    tags = [f'wh-{phase}-{index:02d}' for phase in ('first', 'repeat') for index in range(1, 5)]
    require(1 <= int(count) <= 8 and plan['commands'].keys() == set(tags) and plan['ordinals'] == ['0'] and
            len(jobs) == 96 and plan['cases'] == [job['id'] for job in jobs] and sha(roster) == plan['jobs_sha256'],
            'timed roster')
    previous = datetime.fromisoformat('2026-12-18T01:31:53-08:00')
    seen = set()
    windows, wires = [], []
    if transport:
        headers = json.loads(blob('40597fc501a', 'graph/eval11/w-gate.json'))['records']['gate']
    for index, tag in enumerate(tags[:int(count)]):
        phase = tag.split('-')[1]
        group = jobs[24 * (index % 4):24 * (index % 4 + 1)]
        folder = root / tag / 'out'
        prior = json.loads((folder / 'prior.json').read_bytes())
        receipt = json.loads((folder / 'receipt.json').read_bytes())
        head = prior['submitted_from']
        git('merge-base', '--is-ancestor', pin, head)
        git('merge-base', '--is-ancestor', head, 'origin/pt/codex-burst11')
        registry = json.loads(blob(head, 'orchestration/ledger/frozen.json'))
        start, finish = (datetime.fromisoformat(receipt[field]) for field in ('start', 'end'))
        committed = datetime.fromisoformat(git('show', '-s', '--format=%cI', head).decode().strip())
        require(committed <= start and previous <= start < finish <= datetime.fromisoformat(plan['deadline']) and
                (finish - start).total_seconds() <= 600 and prior['commit'] == pin and
                prior['prediction'] == 'polymorphic-tensile/' + path and prior['sha256'] == sha(command) ==
                registry[prior['prediction']]['sha256'] and command == blob(head, path) == (folder / 'freeze.json').read_bytes(),
                'submission ' + tag)
        require(receipt['id'] not in seen and receipt['idle'] and receipt['matches'] and not receipt['cpu_only'] and
                receipt['returncode'] == 0 and receipt['binding'] == plan['binding'] and receipt['worker'] ==
                sha((folder / 'worker.py').read_bytes()) == plan['worker_sha256'] and plan['commands'][tag][-2] == phase and
                sha(json.dumps(plan['commands'][tag]).encode()) == receipt['command_sha256'], tag)
        seen.add(receipt['id'])
        require({file.stem for file in (folder / phase).glob('*.json')} == {job['id'] for job in group}, 'batch')
        begin, end = map(json.loads, (folder / 'orchestration/ledger/ledger.jsonl').read_bytes().splitlines())
        lower, upper = (datetime.fromisoformat(event['time']) for event in (begin, end))
        require(start <= datetime.fromisoformat(begin['started']) <= lower < upper <= finish and
                begin['started'] == end['started'] and begin['kind'] == 'timed-start' and end['kind'] == 'timed-exit'
                and end['returncode'] == 0 and all(event['tag'] == tag and event['job'] == receipt['id'] and
                event['binding'] == plan['binding'] and event['gpu'] == '0' and event['meta'] == receipt['cards'] and
                prior.items() <= event.items() for event in (begin, end)), 'command ledger ' + tag)
        windows.append((lower, upper))
        previous, pids = lower, set()
        for job in group:
            record = json.loads((folder / phase / (job['id'] + '.json')).read_bytes())
            require(record['case'] == job['id'] and record['pid'] not in pids and record['phase'] == phase and
                    record['returncode'] == 0 and not record['metrics'] and
                    record['stdin'] == sha(job['stdin'][phase].encode()) and
                    previous <= datetime.fromisoformat(record['start']) < datetime.fromisoformat(record['end']) <= upper,
                    job['id'])
            if transport:
                name = job['id']
                gate = headers[len(wires) % len(jobs)]
                prefix = gate['header'].replace('AMD Radeon RX 9070 XT', 'AMD Radeon Graphics', 1).encode()
                files = {name + '.' + suffix: (folder / phase / (name + '.' + suffix)).read_bytes()
                         for suffix in ('stdout', 'stderr', 'clocks')}
                out = files[name + '.stdout']
                require(record['files'] == {file: sha(raw) for file, raw in files.items()} and gate['id'] == name
                        and out.startswith(prefix + b'SLOT ') and out.endswith(b'\nEND\n'), 'transport ' + name)
                wires.append([phase, name, sha(out + b'\nSTDERR\n' + files[name + '.stderr'])])
            previous = datetime.fromisoformat(record['end'])
            pids.add(record['pid'])
        previous = finish
        print(tag, head[:11], start.isoformat(), finish.isoformat(), len(group))
    if transport:
        digest = sha((json.dumps(wires, indent=2) + '\n').encode())
        require(len(wires) == 192 and digest.encode() in blob('dbdee98bad8', 'notes/codex-burst11.md'), 'B40 seal')
        print('transport', digest, 'command seconds', sum((end-start).total_seconds() for start, end in windows),
              'span', (windows[-1][1] - windows[0][0]).total_seconds())


def disclosure(pin):
    root = 'graph/eval11/w-'
    git('merge-base', '--is-ancestor', pin, 'origin/pt/codex-eval11')
    permission = json.loads(blob(pin, root + 'reveal.json'))
    seal = permission['commitment']['revision']
    git('merge-base', '--is-ancestor', seal, pin)
    private = [':(top)polymorphic-tensile/' + root + suffix for suffix in
               ('trace.json', 'labels.jsonl', 'score.json', 'reveal.json')]
    require(not git('ls-tree', '--name-only', seal, '--', *private), 'premature disclosure')
    registered = permission['all_registered']
    previous = json.loads(blob('f94efca888f', 'graph/eval11/l14-reveal.json'))['all_registered']
    paths = git('ls-tree', '--full-tree', '--name-only', pin + ':polymorphic-tensile/graph/eval11').decode().splitlines()
    panels = {path.removesuffix('-plan.json').upper() for path in paths if path.endswith('-plan.json')}
    require(previous.keys() <= registered.keys() == panels and previous['L12'] == registered['L12'], 'P7 history')
    published = datetime.fromisoformat(git('show', '-s', '--format=%cI', pin).decode().strip())
    for panel, owners in registered.items():
        if panel == 'L12':
            continue
        require(owners.keys() == json.loads(blob(pin, 'graph/eval11/' + panel.lower() + '-plan.json'))['forecasts'].keys(),
                'missing forecasts ' + panel)
        for witness in owners.values():
            require(datetime.fromisoformat(witness['pushed']) <= published and
                    sha(git('show', witness['revision'] + ':' + witness['path'])) == witness['sha256'], panel)
    digest = blob(seal, root + 'commitment.json')
    record = json.loads(digest)
    labels = blob(pin, root + 'labels.jsonl')
    events = blob(pin, root + 'trace.json')
    score = blob(pin, root + 'score.json')
    report = json.loads(score)
    graph = 'graph/edits/codex-eval11-w.json'
    edit = json.loads(blob(pin, graph))
    measured = edit['measured_delta']
    require(dict(edit, measured_delta=None) == json.loads(blob('40597fc501a', graph)) and
            measured['sha256'] == sha(labels) and measured['report_sha256'] == sha(score) and
            measured['primary'] == report['comparison'] and measured['passed'] == report['passed'] and
            not measured['dispatch'], 'graph drift')
    trace = json.loads(events)
    source = report['source']
    require(blob(pin, root + 'commitment.json') == digest and source['commitment_commit'] == seal and
            source['labels_sha256'] == record['labels_sha256'] == sha(labels) and source['trace_sha256'] == sha(events)
            and record['forecast_sha256'] == {'codex-cpu11': sha(blob('b841f74aa34', 'graph/cpu11/held-w.json'))}
            and record['receipt_sha256'] == sha(blob('40597fc501a', root + 'release.json')) and
            record['command_sha256'] == sha(blob('d5bff977b47', 'graph/burst11/wh-timed.json')), 'seal')
    stamp = datetime.fromisoformat
    for chunk in trace['chunks']:
        head = chunk['prior']['submitted_from']
        publication = trace['submitted_from'][head]
        folder = Path.home() / 'pt-data/codex-burst11/jobs' / chunk['tag'] / 'out'
        begin, end = map(json.loads, (folder / 'orchestration/ledger/ledger.jsonl').read_bytes().splitlines())
        require(publication['revision'] == head and stamp(publication['pushed']) <= stamp(chunk['start']) and
                chunk['start'] == begin['time'] and chunk['end'] == end['time'] and chunk['job'] == begin['job'] and
                chunk['prior'] == json.loads((folder / 'prior.json').read_bytes()) and
                all(sha((folder / file).read_bytes()) == digest for file, digest in chunk['hashes'].items()), 'job')
    require(stamp(trace['chunks'][-1]['end']) <= stamp(trace['transport']['pushed']) <=
            stamp(permission['commitment']['pushed']) <= published, 'P7 chronology')
    return trace, list(map(json.loads, labels.splitlines())), report


def timed(case, row, gate, label, phase, tag):
    name = case['id']
    folder = Path.home() / 'pt-data/codex-burst11/jobs' / tag / 'out' / phase
    proof = (folder / (name + '.json')).read_bytes()
    raw = json.loads(proof)
    out, err = [(folder / (name + '.' + ext)).read_bytes() for ext in ('stdout', 'stderr')]
    require(row['id'] == label['case'] == name and row['phase'] == phase and row['tag'] == tag and
            row['receipt_sha256'] == sha(proof) and all(row[field] == raw[field] for field in ('start', 'end')) and
            all(sha((folder / file).read_bytes()) == digest for file, digest in raw['files'].items()) and
            row['raw_transcript'] == sha(out + b'\nSTDERR\n' + err) and
            all(row[field] == gate[field] for field in ('uid', 'image', 'header', 'packets', 'gates', 'identity')) and
            out.startswith(gate['header'].replace('AMD Radeon RX 9070 XT', 'AMD Radeon Graphics', 1).encode()), name)
    lines = wire(case, gate['image'], out)
    slots = [line.split() for line in lines[:-1]]
    require(lines[-1] == 'END' and all(len(slot) == 7 and slot[0] == 'SLOT' for slot in slots) and
            [float(slot[5]) for slot in slots] == row['event_us'] and
            [float(slot[6]) for slot in slots] == row['enqueue_us'], name)
    values, noise = contrasts(case, row, [list(map(int, slot[1:5])) for slot in slots])
    require(label[phase]['deltas'] == values and label[phase]['noise_sd'] == noise, name)
    return values


def result(pin):
    import numpy as np

    trace, labels, report = disclosure(pin)
    custody(transport=True)
    frame, prices = forecast()
    gates = json.loads(blob('40597fc501a', 'graph/eval11/w-gate.json'))['records']['gate']
    passes, transport = [], []
    for phase in ('first', 'repeat'):
        sample = {}
        records = trace['records'][phase]
        for index, (case, row, gate, label) in enumerate(zip(frame['rows'], records, gates, labels, strict=True)):
            tag = f'wh-{phase}-{index // 24 + 1:02d}'
            sample[case['id']] = timed(case, row, gate, label, phase, tag)
            transport.append([phase, case['id'], row['raw_transcript']])
        passes.append(sample)
    digest = sha((json.dumps(transport, indent=2) + '\n').encode())
    require(trace['transport']['sha256'] == digest and digest.encode() in
            blob(trace['transport']['revision'], 'notes/codex-burst11.md'), 'transport')
    failures = veto(passes)
    require(report['control_failures'] == failures and report['controls_clear'] == (not failures), 'endpoint veto')
    draws = np.random.default_rng(11020).integers(96, size=(10000, 96))
    for pair in frame['contrasts']:
        actual = np.array([[values[pair]['log_ratio'] for values in sample.values()] for sample in passes])
        summary = report['contrasts'][pair]
        gaps = abs(actual[0] - actual[1])
        between = np.array([max(.035, np.median(np.delete(gaps, index))) for index in range(len(gaps))])
        within = np.array([[values[pair]['floor'] for values in sample.values()] for sample in passes])
        exceeds = abs(actual) > np.maximum(within, between)
        confirmed = exceeds[1] & (actual[0] * actual[1] > 0)
        resolved = exceeds[0] & ((abs(np.expm1(actual[0])) >= .03) | confirmed)
        require(np.median(actual, axis=1).tolist() == summary['median_log'] and
                np.median(gaps) == summary['median_abs_gap'] and resolved.sum() == summary['resolved'] and
                (resolved & confirmed).sum() == summary['both'] and
                np.percentile(np.median(actual[0][draws], axis=1), [2.5, 97.5]).tolist() == summary['median_log_ci95'], pair)
        costs = {}
        for method in prices['methods']:
            estimate = np.array([prices['rows'][name]['contrasts'][pair]['log_ratio'][method] for name in passes[0]])
            costs[method] = abs(actual[0] - estimate)
            metrics = summary['methods'][method]
            require(np.median(costs[method]) == metrics['median_abs_error'] and
                    (estimate < 0).sum() == metrics['calls'] and
                    ((estimate < 0) & resolved & (actual[0] < 0)).sum() == metrics['wins'] and
                    (resolved & (estimate * actual[0] > 0)).sum() == metrics['sign_hits'], pair + ' ' + method)
        if pair != 'B/N':
            continue
        print('B/N', summary['median_log'], 'resolved', summary['resolved'], 'both', summary['both'])
        passed = not failures
        for key in ('zero', 'issue'):
            gap = np.median(costs['total']) - np.median(costs[key])
            samples = np.median(costs['total'][draws], axis=1) - np.median(costs[key][draws], axis=1)
            interval = np.percentile(samples, [2.5, 97.5]).tolist()
            require(report['comparison'][key] == dict(gap=gap, interval=interval, passed=interval[1] < 0), key)
            passed = passed and interval[1] < 0
            print('total minus', key, gap, interval)
    require(report['passed'] == passed and not report['dispatch'], 'disposition')
    print('W slots', len(transport) * 144, 'endpoint vetoes', len(failures), 'pass', passed)


if __name__ == '__main__':
    if sys.argv[1:] == ['--qualification']:
        qualification()
    elif sys.argv[1:] == ['--forecast']:
        forecast()
    elif sys.argv[1:] == ['--gates']:
        gates()
    elif sys.argv[1:2] == ['--custody']:
        custody(*sys.argv[2:])
    elif sys.argv[1:] == ['--transport']:
        custody(transport=True)
    elif sys.argv[1:2] == ['--result']:
        result(*sys.argv[2:])
    else:
        controls(*sys.argv[1:])
