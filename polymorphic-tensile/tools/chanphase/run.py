#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m chanphase.run register|issue SHA|run SHA TICKET HOST|publish SHA TICKET."""

from contextlib import ExitStack
from io import BytesIO
from pathlib import Path
import re
import subprocess
import sys
import tarfile

from chanphase import build, phase
from graph_origami.evidence import ROOT, git, verified
from guard import check, digest, encode, read, sha, stamp, utc, write
from kstart.worker import authorize, compact, issued
from usotail import reader, service
from usotail.pack import pack


BASE = '6cec8bbf141795f115aba95fe9242cb18c6d28be'
RESULT = 'cbd8eb1b83a18c5e8dc2fc988a067f0bed4cd87b'
INPUT = 'graph/origami/usotail/reader-result.json'
FOLDER = 'graph/origami/chanphase/'
FIRST = '6dc7bf9ac42c00d5f6d32d1e7c1673358a4b66c0'
FIRST_PLAN = FOLDER + 'reader.json'
REFUSAL = FOLDER + 'reader-prelaunch.json'
PLAN = FOLDER + 'reader-abi.json'
EDIT = 'graph/edits/codex-chanphase-reader-abi.json'
PERMIT = FOLDER + 'reader-abi-permit.json'
RAW = FOLDER + 'reader-raw.json'
DATA = Path.home() / 'pt-data/codex-chanphase'
STEERING = ROOT / 'sessions/codex-chanphase/ORCHESTRATOR.md'
FILES = ('orchestration/gpu-lock.sh', 'tools/demand/guard.py', 'tools/graph_origami/evidence.py',
         'tools/kstart/worker.py', 'tools/kstart/frame.py', 'tools/kstart/acquire.py',
         'tools/splitx/collect.py', 'tools/splitx/protocol.py', 'tools/usotail/worker.py', 'tools/usotail/frame.py',
         'tools/usotail/service.py', 'tools/usotail/pack.py', 'tools/usotail/reader.py', build.KERNEL, *build.HOST,
         'tools/chanphase/build.py', 'tools/chanphase/phase.py', 'tools/chanphase/run.py', PLAN, EDIT, REFUSAL)


def plan():
    return dict(schema='chanphase/reader/1', key=dict(id='pages', lane='bare', kernel='usotail_map', arch='gfx942'),
                path='kernel-independent/live-ABC/page-anchor/xcd-tcc', allocation=service.DEVICE,
                runtime=service.RUNTIME, sdk=reader.SDK, definitions=reader.DEFS,
                compiled=sha(build.source((ROOT / build.KERNEL).read_bytes())),
                binary='a54f0a04e29012e88bd624915228bda30c7e43e364c1ceae95c6ed5890b8773f',
                calibration=dict(path=INPUT, commit=RESULT, sha256='b0949204b0cebf2e11ff4470f96d19d750d60e633e4e417e1e85111ff5f522f8',
                                 byte_bits='2..20', xor=list(phase.MASKS)),
                registration_base=BASE, incumbent_keys=[], pages=phase.PAGES, page_bytes=phase.PAGE,
                geometry='Two fresh aligned 256 MiB regions: A +0, B +128 MiB; C +0 in the second.',
                program=sha(phase.program()), sites=len(phase.sites()), grid=[phase.GROUPS, 64],
                metrics=list(phase.METRICS), repeat=phase.REPEAT,
                validation='Every group returns 512 * ordinal. XCD-wise READ and REQ peaks agree at >=90% share each.',
                rule='First dword per page and XCD XOR low-bit masks. No inference from any other observation.',
                pass_if='No errors on distinct nonzero sites or repeated anchors. All 16 labels on every page and XCD.',
                stop='No pricing, address interaction, or GEMM work unless the entire reader passes.')


def projection(design):
    return dict(schema='codex-chanphase/reader/1',
                edit_ops=['add_node(PAGE_PHASE, allocation and XCD scoped)',
                          'rewire(virtual high bits -> PAGE_PHASE, POW2_K_ALIAS input only)'],
                nodes=['USO', 'StaggerU', 'K_START_SPREAD', 'PAGE_PHASE', 'POW2_K_ALIAS', 'L2_SERVICE', 'TIME'],
                edges=['clamp:USO1->StaggerU', 'perf:StaggerU->K_START_SPREAD', 'perf:StaggerU->POW2_K_ALIAS',
                       'PAGE_PHASE + low offset -> POW2_K_ALIAS -> L2_SERVICE -> TIME'],
                regime=dict(arch='gfx942', address='live aligned device operands; no phase reuse after free',
                            experiment='kernel-independent reader; no GEMM or time labels'),
                predicted_delta=dict(time=None, wrong_challenge_labels=0, wrong_anchor_rechecks=0,
                                     path='anchor XOR bits[2:20] -> per-XCD TCC -> natural vs padded max load -> '
                                          'after L2 service only -> Origami(USO1) - Origami(OFF), same incumbent'),
                measured_delta=None, evidence=dict(path=PLAN, sha256=sha(encode(design))))


def original():
    refusal = read(ROOT / REFUSAL)
    first = read(ROOT / FIRST_PLAN)
    check(refusal['registration'] == FIRST and refusal['dispatches'] == refusal['counter_records'] == 0
          and refusal['ready'] is False and refusal['exchange_started'] is False, 'not a pre-READY failure')
    check(sha(verified(FOLDER + 'reader-permit.json', refusal['permit'])) == refusal['permit_sha256'], 'first grant')
    check(encode(plan() | {'binary': first['binary']}) == verified(FIRST_PLAN, FIRST)
          and first['binary'] == refusal['diagnostics']['frame_sha256']
          and plan()['binary'] == refusal['rebuild']['binary_sha256'], 'more than an ABI change')
    for name in (build.KERNEL, *build.HOST, 'tools/chanphase/phase.py', 'tools/chanphase/build.py'):
        verified(name, FIRST)
    return first


def register():
    git('merge-base', '--is-ancestor', RESULT, BASE)
    git('merge-base', '--is-ancestor', BASE, 'origin/polymorphic-tensile')
    design = plan()
    check(sha(verified(INPUT, RESULT)) == design['calibration']['sha256']
          and read(ROOT / INPUT)['rule']['diagnostics']['xor_hypothesis'][:19] == list(phase.MASKS), 'prior law')
    original()
    check(digest(DATA / 'build2/frame') == design['binary'] and digest(DATA / 'build2/frame.cpp') == design['compiled']
          and (DATA / 'build1/frame.s').read_bytes() == (DATA / 'build2/frame.s').read_bytes(),
          'different build')
    (ROOT / FOLDER).mkdir(exist_ok=True)
    write(ROOT / PLAN, design)
    write(ROOT / EDIT, projection(design))


def steps(pin):
    return {'probe': pin, 'acquisition': pin}


def revision(pin):
    check(re.fullmatch('[0-9a-f]{40}', pin) and git('rev-parse', pin + '^{commit}') == pin, 'full commit required')
    git('merge-base', '--is-ancestor', BASE, pin)
    git('merge-base', '--is-ancestor', pin, 'origin/pt/codex-chanphase')
    return int(git('log', '-1', '--format=%ct', pin))


def permit(pin):
    check(not STEERING.with_name('STOP').exists(), 'stopped by steering')
    return authorize(steps(pin), STEERING.read_text().splitlines(), utc())


def ticket(pin, approval, sources):
    sequence = [approval['permits'][step][key] for step in steps(pin) for key in ('line', 'issued')]
    check(encode(approval) == encode(authorize(steps(pin), sequence, approval['checked'])), 'invalid grant')
    return dict(registration=pin, approval=approval, inputs=sources)


def bound(document, publication, approval):
    design = plan()
    pin = document['registration']
    check(encode(document) == encode(ticket(pin, document['approval'], document['inputs']))
          and approval['permits'] == document['approval']['permits']
          and stamp(approval['checked']) > stamp(document['approval']['checked']), 'different ticket')
    return dict(step='pages', registration=pin, publication=publication, ticket_sha256=sha(encode(document)),
                **{key: design[key] for key in ('key', 'path', 'allocation', 'runtime', 'binary', 'compiled', 'program')},
                sources=document['inputs'], approval=ticket(pin, approval, document['inputs'])['approval'],
                argv=['./frame', 'receipts/pages/counters', 'sites'])


def setup(pin, publication=None):
    start = revision(pin)
    original()
    sources = {name: sha(verified(name, pin)) for name in FILES}
    check(encode(plan()) == verified(PLAN, pin) and encode(projection(plan())) == verified(EDIT, pin), 'plan mismatch')
    if publication is None:
        document = ticket(pin, permit(pin), sources)
    else:
        published = revision(publication)
        git('merge-base', '--is-ancestor', pin, publication)
        verified(PERMIT, publication)
        document = read(ROOT / PERMIT)
        check(encode(document) == encode(ticket(pin, document['approval'], sources))
              and stamp(document['approval']['checked']) < published + 1, 'permit mismatch')
    check(all(start <= issued(item['issued']) for item in document['approval']['permits'].values()),
          'permit before publication of design')
    return document


def validate(record, expected, previous):
    from kstart.acquire import clock
    from usotail.acquire import device
    from usotail.natural import positive_clocks
    check(set(record) == {'begin', 'end', 'closing', 'stdout', 'pmc'}, 'record fields')
    begin, end = record['begin'], record['end']
    check(set(begin) == {'pins', 'opening', 'started'} and encode(begin['pins']) == encode(expected)
          and sha(encode(begin)) == end['begin_sha256'], 'unbound request')
    check(set(end) == {'ended', 'launched', 'status', 'outcome', 'before', 'after', 'stdout_sha256',
                       'stderr_sha256', 'begin_sha256', 'pmc_sha256'}, 'receipt fields')
    left, first, sent = clock(begin['opening'])
    received, last, right = clock(record['closing'])
    start, finish = stamp(begin['started']), stamp(end['ended'])
    check(previous < stamp(expected['approval']['checked']) < left < sent < received < right
          and first < start < finish < last, 'clock order')
    check(end['stderr_sha256'] == sha(b'') and end['stdout_sha256'] == sha(record['stdout'].encode('ascii')),
          'reader output hashes')
    if end['outcome'] == 'busy':
        check(all(end[key] is None for key in ('launched', 'status', 'before', 'after', 'pmc_sha256'))
              and not record['stdout'] and record['pmc'] is None, 'not a prelaunch deferral')
        return right, False
    check(start < stamp(end['launched']) < finish and end['outcome'] == 'complete'
          and phase.integer(end['status']) and end['status'] == 0, 'reader failed')
    for name in ('before', 'after'):
        device(end[name], 'bare')
    positive_clocks(record)
    check(end['before']['model'] == end['after']['model'] and record['stdout'] == phase.output()
          and record['pmc'] is not None and end['pmc_sha256'] == sha(encode(record['pmc'])), 'incomplete reader')
    return right, True


def execute():
    check(ROOT == Path.cwd() == DATA / 'work/pages-abi', 'wrong reader location')
    document = read(ROOT / PERMIT)
    design = plan()
    check(encode(design) == (ROOT / PLAN).read_bytes() and encode(projection(design)) == (ROOT / EDIT).read_bytes()
          and {name: digest(ROOT / name) for name in FILES} == document['inputs']
          and digest(ROOT / 'frame') == design['binary'] and (ROOT / 'sites').read_bytes() == phase.program(),
          'altered reader')
    env = dict(PATH='/opt/rocm/bin:/usr/bin:/bin', HOME=str(Path.home()), LD_LIBRARY_PATH='/opt/rocm/lib', LC_ALL='C')
    links = subprocess.check_output(['ldd', '-r', './frame'], env=env, stderr=subprocess.STDOUT, text=True)
    check(not re.search(r'not found|undefined symbol', links), 'unresolved reader')
    resolved = [Path(path).resolve() for path in re.findall(r' => (\S+) \(0x', links)]
    for lib, expected in [('libamdhip64.so', service.RUNTIME), ('librocprofiler-sdk.so', reader.SDK)]:
        path = Path('/opt/rocm/lib') / lib
        check(digest(path) == expected and resolved.count(path.resolve()) == 1, 'wrong linkage')
    check(digest(Path('/opt/rocm/share/rocprofiler-sdk/counter_defs.yaml')) == reader.DEFS, 'counter definitions')
    with ExitStack() as stack:
        service.resource(stack)
        print('READY', utc(), flush=True)
        line = sys.stdin.readline()
        from graph_origami.evidence import parse
        request = parse(line)
        pins = bound(document, request['publication'], request['approval'])
        check(line == compact(pins), 'unbound request')
        (ROOT / 'receipts').mkdir()
        record = service.attempt(ROOT / 'receipts/pages', pins, env, lambda folder: pack(folder / 'counters'))
        print(compact(record), end='', flush=True)


def transport(pin, publication, host):
    from kstart.acquire import exchange
    check(re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_-]*', host), 'invalid endpoint')
    document = setup(pin, publication)
    check(permit(pin)['permits'] == document['approval']['permits'], 'steering changed')
    archive = DATA / 'pages-abi.tar'
    binary = (DATA / 'build2/frame').read_bytes()
    check(sha(binary) == plan()['binary'] and not (DATA / 'pages').exists(), 'wrong executable or repeat')
    with tarfile.open(archive, 'x') as bundle:
        for name, raw in [('frame', binary), ('sites', phase.program()), (PERMIT, encode(document)),
                          *((path, verified(path, pin)) for path in FILES)]:
            info = tarfile.TarInfo(name)
            info.mode, info.size = (0o700 if name == 'frame' else 0o600), len(raw)
            bundle.addfile(info, BytesIO(raw))
    ssh = ['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15', host]
    root = '~/pt-data/codex-chanphase/work/pages-abi'
    with archive.open('rb') as stream:
        subprocess.run([*ssh, 'umask 077; mkdir -p ~/pt-data/codex-chanphase/work && mkdir ' + root
                        + ' && cd ' + root + ' && tar xf -'], stdin=stream, check=True, start_new_session=True)
    command = 'cd ' + root + ' && PYTHONPATH=tools:tools/demand bash orchestration/gpu-lock.sh -w 30 '
    with subprocess.Popen([*ssh, command + 'python3 -u -B -m chanphase.run worker'], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, text=True, bufsize=1, start_new_session=True) as process:
        ready = process.stdout.readline().split()
        check(len(ready) == 2 and ready[0] == 'READY' and stamp(ready[1]) > 0, 'prelaunch failure')
        request = bound(document, publication, permit(pin))
        record = exchange(process, DATA / 'pages', request)
        process.stdin.close()
        check(not process.stdout.read() and process.wait() == 0, 'unexpected response')
        _, success = validate(record, request, revision(publication))
        check(success, 'prelaunch busy; no observation')
        print('Complete. Publish before decoding.')


def receipt(pin, publication, raw_pin=None):
    document = setup(pin, publication)
    if raw_pin:
        git('merge-base', '--is-ancestor', publication, raw_pin)
        verified(RAW, raw_pin)
        result = read(ROOT / RAW)
        check(set(result) == {'registration', 'ticket', 'attempts'} and result['registration'] == pin
              and result['ticket'] == publication, 'wrong publication')
        record, = result['attempts']
    else:
        folder = DATA / 'pages'
        check(not folder.is_symlink() and {item.name for item in folder.iterdir()} ==
              {'request.json', 'opening.json', 'closing.json', 'record.json'} and all(
                  item.is_file() and not item.is_symlink() and item.stat().st_nlink == 1 for item in folder.iterdir()),
              'irregular capture')
        record = read(folder / 'record.json')
        for name, expected in [('request', record['begin']['pins']), ('opening', record['begin']['opening']),
                               ('closing', record['closing'])]:
            check(encode(expected) == (folder / (name + '.json')).read_bytes(), 'unbound clock or request')
    expected = bound(document, publication, record['begin']['pins']['approval'])
    right, success = validate(record, expected, revision(publication))
    check(success, 'no complete reader')
    if raw_pin:
        check(right < revision(raw_pin) + 1, 'publication order')
        return record
    write(ROOT / RAW, dict(registration=pin, ticket=publication, attempts=[record]))


if __name__ == '__main__':
    action, *args = sys.argv[1:]
    if action == 'worker' and not args:
        execute()
    elif action == 'register' and not args:
        register()
    elif action == 'issue' and len(args) == 1:
        write(ROOT / PERMIT, setup(*args))
    elif action == 'run' and len(args) == 3:
        transport(*args)
    elif action == 'publish' and len(args) == 2:
        receipt(*args)
    else:
        raise SystemExit(__doc__)
