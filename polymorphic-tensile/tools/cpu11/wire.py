"""Usage: from cpu11.wire import job, receive, replay. Shared W1/W2 probe protocol, no launches."""

import re

from gfx1201_9.receipt import decode, packet, schedule
from gfx1201_9.worker import launch
from gfx1201_axis.worker import WARNING
from graph_origami.evidence import require, sha


SEED = 11008
ARMS = ('N', 'B', 'G', 'H', 'J')
LABELS = (*ARMS, 'U')
TRAVERSAL = dict(N=0x08010008, B=0x08010001, G=0x08010008, H=0x08010018, J=0x08010001, U=0x08010008)
PAIRS = ('B/N', 'J/G', 'H/G', 'J/H', 'G/N', 'J/B', 'U/N')
EVENTS = ('first', 'repeat')
COUNTERS = ('counter_first', 'counter_repeat')
PHASES = ('gate', *EVENTS, *COUNTERS)
BIND = re.compile(rb'^BIND (\d+) (\d+) (\d+) (-|[a-f0-9]{64}) ([a-f0-9]+)$', re.M)
SLOTS = tuple(schedule(len(LABELS)))


def order(case, phase):
    require(phase in PHASES, 'bad pass')
    prefix = f"cpu11|{SEED}|{case['code']}|{phase.removeprefix('counter_')}|"
    return sorted(range(len(LABELS)), key=lambda index: sha((prefix + str(index)).encode()))


def slots(case, phase):
    indices = order(case, phase)
    return [(block, slot, indices[arm]) for block, slot, arm in SLOTS]


def design(case):
    require(case['starts'] == 1 and case['prediction']['axis_su_on'] == ['rows', 'cols'] and
            case['grid'] > 1 and case['threads'] % 32 == 0, 'not W1')
    return dict(arms=list(ARMS), calls=1, traversal=TRAVERSAL['N'],
                ends={tag: dict(word=case['words'][0], axes=['rows', 'cols']) for tag in ARMS})


def job(case, proof):
    """argv excludes executable. Run in the directory of hash-named private images."""
    image = proof['image']
    require(case['code'] == proof['code'] and proof['valu_slots'] == 33 and re.fullmatch('[a-f0-9]{64}', image),
            'unbound WGM proof')
    price = design(case)
    streams = {}
    for phase in PHASES:
        args, stdin = launch(case, price, None, phase in EVENTS)
        header, *lines = stdin.decode().splitlines()
        require([line.split()[0] for line in lines] == list(ARMS) and lines[2].endswith(' - -'), 'probe drift')
        lines[2] = lines[2][:-4] + f' {image}.hsaco {image}'
        streams[phase] = '\n'.join((header, *lines, ' '.join(map(str, order(case, phase))), ''))
    return dict(id=case['id'], argv=args[1:], image=image, stdin=streams,
                order={phase: order(case, phase) for phase in PHASES})


def bindings(case, proof, header):
    price = design(case)
    rows = BIND.findall(header)
    require(len(rows) == len(ARMS), 'missing bindings')
    natural = bytes.fromhex(rows[0][-1].decode())
    digests = {}
    for number, ((arm, grid, threads, image, payload), tag) in enumerate(zip(rows, ARMS, strict=True)):
        require(int(arm) == number and int(threads) == case['threads'] and int(grid) == case['grid'] * int(threads)
                and image.decode() == ('-' if number < 2 else proof['image']), 'different kernel or module')
        raw = bytes.fromhex(payload.decode())
        packet(case, dict(price, traversal=TRAVERSAL[tag]), tag, payload.decode())
        require(raw == natural[:8] + bytes([TRAVERSAL[tag] & 255]) + natural[9:], 'non-WGM edit')
        digests[tag] = sha(raw)
    canonical = BIND.sub(lambda match: b' '.join((b'BIND', *match.groups()[:3], b'-', rows[0][-1])), header)
    return canonical, digests


def receive(case, proof, phase, stdout, stderr):
    require(proof['code'] == case['code'] and phase in PHASES and stdout.endswith(b'\nEND\n'), 'truncated W probe')
    header, mark, continuation = stdout[:-4].partition(b'SLOT ' if phase in EVENTS else b'SAMPLE ')
    canonical, digests = bindings(case, proof, header)
    lines = (mark + continuation).splitlines(keepends=True)
    require(len(lines) == (0 if phase == 'gate' else len(SLOTS)), 'incomplete slots')
    if lines:
        for line, observed, nominal in zip(lines, slots(case, phase), SLOTS, strict=True):
            if phase in COUNTERS:
                require(line == b'SAMPLE %d %d %d\n' % observed, 'counter order')
            else:
                expected = b'SLOT %d %d %d ' % observed
                require(line.startswith(expected), 'event order')
                canonical += (b'SLOT %d %d %d ' % nominal) + line[len(expected):]
    verdict = decode(case, design(case), None, canonical + b'END\n', stderr, phase in EVENTS)
    require(all(all(results[tag] == results['N'] for tag in ARMS) for results in verdict['gates'].values()),
            'different D digest')
    verdict.pop('images')
    verdict.pop('normalized')
    return dict(id=case['id'], uid=case['uid'], index=case['solution_index'], phase=phase, image=proof['image'],
                packets=digests, header=header.decode(), transcript=sha(stdout + b'\nSTDERR\n' + stderr), **verdict)


def replay(case, proof, row):
    phase = row['phase']
    parts = [row['header']]
    if phase in EVENTS:
        for slot, event, host in zip(slots(case, phase), row['event_us'], row['enqueue_us'], strict=True):
            parts.append('SLOT %d %d %d ' % slot + f'1 {event:.9f} {host:.9f}\n')
    if phase in COUNTERS:
        parts.extend('SAMPLE %d %d %d\n' % slot for slot in slots(case, phase))
    stdout = (''.join(parts) + 'END\n').encode()
    stderr = WARNING if row['stderr'] == 'two_signals' else b''
    decoded = receive(case, proof, phase, stdout, stderr)
    require(all(row[key] == value for key, value in decoded.items()), 'W receipt drift')
