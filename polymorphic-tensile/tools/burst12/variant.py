"""Usage: tools/gfx1201_10/cpu.sh -m burst12.variant roster|jobs. See C10 for forecast."""

from collections import Counter
from math import ceil
import sys

from burst12 import controls
from cpu11 import wire
from eval11 import local_history as history, shadow
from graph_core import wgm_tile
from graph_origami.evidence import ROOT, encode, parse, require, sha
from perfwave9.panel import compact


PUBLIC = controls.PUBLIC
WGM = dict(N=8, B=1, G=2, H=4, J=1, U=8)
PAIRS = ('J/G', 'J/H')
PRIMARY = dict(pairs=list(PAIRS), methods=['total'], references=['zero', 'issue'], draws=10000, seed=1201202,
               minimum=32, controls=['U/N', 'J/B'], criterion='C10 all four paired 95% upper bounds < 0 and nulls clear')


def permutations(case):
    height, width, _ = case['mt']
    tiles = ceil(case['M'] / height), ceil(case['N'] / width)
    require(tiles[0] * tiles[1] == case['grid'], 'inconsistent geometry')
    paths = {value: [wgm_tile(index, *tiles, value) for index in range(case['grid'])] for value in (8, 4, 2, 1)}
    require(all(len(set(path)) == case['grid'] and sorted(path) == sorted(paths[1]) for path in paths.values()),
            'not a permutation')
    return {str(value): sha(encode(path)) for value, path in paths.items()}


def draw():
    from burst12 import panel

    support = parse(shadow.peer('support.json'))
    raw, paths = shadow.peer('supply.jsonl'), shadow.peer('paths.jsonl')
    require(sha(raw) == support['roster_sha256'] and sha(paths) == support['paths_sha256'], 'W support changed')
    directory, blocked, digest = shadow.closure(shadow.controls(support), support)
    _, prior, _, _ = panel.inputs('w')
    history.include(blocked, history.keys(prior.values(), directory))
    history.prior.expand(blocked, directory)
    proofs = {row['index']: row for row in map(parse, paths.splitlines())}
    initial = history.summary(blocked)
    require(len(proofs) == 439 and len(raw.splitlines()) == 837, 'basis')
    selected, schedules, cuts = [], {}, Counter()
    for row in sorted(map(parse, raw.splitlines()), key=lambda item: sha(('burst12-v1:' + item['id']).encode())):
        identity = history.identity(row, directory)
        if any(identity[key] in blocked[key] for key in history.AXES):
            cuts['closure'] += 1
            continue
        paths = permutations(row)
        if len(set(paths.values())) != 4:
            cuts['order_collision'] += 1
            continue
        proof = proofs[row['index']]
        require(row['index'] == row['solution_index'] and row['cohort'] == 'single' and row['starts'] == 1
                and proof['valu_slots'] == 33 and proof['code'] == row['code'] and row['budget'] in ('short', 'original')
                and proof['image'] == support['images'][row['file']]['shadow'], 'not W1 preflight')
        history.check([row], directory, blocked)
        history.include(blocked, history.keys([row], directory))
        history.prior.expand(blocked, directory)
        selected.append(row)
        schedules[row['id']] = paths
        if len(selected) == 48:
            break
    require(len(selected) and all(len(values) == len(selected) for values in history.keys(selected, directory).values()),
            'insufficient distinct launches')
    jobs = [job(row) for row in selected]
    return dict(schema='burst12/v1', history=digest, support=sha(shadow.peer('support.json')),
                order='SHA-256(burst12-v1: + id)', initial=initial, cuts=cuts, permutations=schedules,
                wire_seed=wire.SEED, primary=PRIMARY, WGM=WGM, n=len(selected), rows=selected,
                jobs_sha256=sha(compact(jobs)), repeat=[row['id'] for row in selected])


def job(case):
    streams = {}
    for phase in ('gate', *wire.EVENTS):
        argv, raw = wire.launch(case, wire.design(case), None, phase in wire.EVENTS)
        header, *lines = raw.decode().splitlines()
        require([line.split()[0] for line in lines] == list(wire.ARMS) and all(line.endswith(' - -') for line in lines),
                'non-native arm')
        streams[phase] = '\n'.join([header, *lines, ' '.join(map(str, wire.order(case, phase))), ''])
    return dict(id=case['id'], argv=argv[1:], image='-', stdin=streams,
                order={phase: wire.order(case, phase) for phase in streams})


def inputs():
    frame = parse((PUBLIC / 'v-roster.json').read_bytes())
    cases = {row['id']: row for row in frame['rows']}
    jobs = [job(row) for row in cases.values()]
    require(0 < len(cases) == frame['n'] <= 48 and frame['repeat'] == list(cases) and frame['primary'] == PRIMARY
            and frame['WGM'] == WGM and frame['jobs_sha256'] == sha(compact(jobs)), 'C10 registration')
    paths = {row['index']: row for row in map(parse, shadow.peer('paths.jsonl').splitlines())}
    return frame, cases, {case['index']: paths[case['index']] for case in cases.values()}, jobs


def artifacts(gpu):
    folder, record = controls.inventory('r12-variant')
    require(record['node_sha256'] == gpu['node_sha256'] and record['cpu_only'] and not record['returncode'], 'build')
    files = {name: digest for digest, name in (line.split() for line in (folder / 'variant.sha256').read_text().splitlines())}
    source = (folder / 'events.cpp').read_bytes()
    require(len(files) == 4 and files['variant/events.cpp'] == sha(source) and b'0x08010002, 0x08010004' in source
            and b'trials[2]' not in source and b'arm >= 2' not in source and b'!trial.module' in source
            and files['variant/staging.hpp'] == parse((PUBLIC / 'r12-gate.json').read_bytes())['files']['kit/staging.hpp']
            and files['stage/variant.sh'] == sha((ROOT / 'tools/burst12/variant.sh').read_bytes()), 'variant compile')
    files['jobs/r12-variant/receipt.json'] = sha((folder / 'receipt.json').read_bytes())
    return files


def receive(case, phase, stdout, stderr):
    timed = phase in wire.EVENTS
    require((timed or phase == 'gate') and stdout.endswith(b'\nEND\n'), 'missing V end')
    header, separator, continuation = stdout[:-4].partition(b'SLOT ')
    rows = wire.BIND.findall(header)
    require(len(rows) == 5, 'missing native bindings')
    natural = bytes.fromhex(rows[0][-1].decode())
    design = wire.design(case)
    digests = {}
    for index, (row, tag) in enumerate(zip(rows, wire.ARMS, strict=True)):
        number, grid, threads, image, payload = row
        require(int(number) == index and int(threads) == case['threads'] and int(grid) == case['grid'] * int(threads)
                and image == b'-', 'geometry or module substitution')
        raw = bytes.fromhex(payload.decode())
        wire.packet(case, dict(design, traversal=0x08010000 | WGM[tag]), tag, payload.decode())
        require(raw == natural[:8] + bytes([WGM[tag]]) + natural[9:], 'changed non-WGM field')
        digests[tag] = sha(raw)
    canonical = wire.BIND.sub(lambda match: b' '.join([b'BIND', *match.groups()[:3], b'-', rows[0][-1]]), header)
    lines = (separator + continuation).splitlines(keepends=True)
    require(len(lines) == (len(wire.SLOTS) if timed else 0), 'incomplete event blocks')
    if timed:
        for line, observed, nominal in zip(lines, wire.slots(case, phase), wire.SLOTS, strict=True):
            prefix = b'SLOT %d %d %d ' % observed
            require(line.startswith(prefix), 'event permutation')
            canonical += (b'SLOT %d %d %d ' % nominal) + line[len(prefix):]
    verdict = wire.decode(case, design, None, canonical + b'END\n', stderr, timed)
    require(all(all(results[tag] == results['N'] for tag in wire.ARMS) for results in verdict['gates'].values()),
            'different D hashes')
    verdict.pop('images')
    verdict.pop('normalized')
    return dict(id=case['id'], uid=case['uid'], index=case['index'], phase=phase, image='-', packets=digests,
                header=header.decode(), transcript=sha(stdout + b'\nSTDERR\n' + stderr), **verdict)


if __name__ == '__main__':
    action = sys.argv[1]
    if action == 'roster':
        sys.stdout.buffer.write(encode(draw()))
    elif action == 'jobs':
        sys.stdout.buffer.write(compact(inputs()[-1]))
    else:
        raise ValueError(action)
