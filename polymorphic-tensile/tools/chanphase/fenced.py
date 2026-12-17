#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m chanphase.fenced register|issue SHA|run SHA TICKET HOST|publish SHA TICKET."""

from contextlib import ExitStack
from io import BytesIO
from pathlib import Path
import re
import subprocess
import sys
import tarfile

from chanphase import fence, phase, run
from graph_origami.evidence import ROOT, git, parse, verified
from guard import check, digest, encode, read, sha, stamp, utc, write
from kstart.worker import compact, issued
from usotail import reader, service
from usotail.pack import pack


REFUSAL = '94b6d19df871bc7d1533e493d2dc5ba801a76cce'
DIAGNOSIS = '10a2bc9023339f23f24f6a83f1442db1a4fbceed'
PLAN = run.FOLDER + 'fenced.json'
BUILD = run.FOLDER + 'fenced-build.json'
PERMIT = run.FOLDER + 'fenced-permit.json'
RAW = run.FOLDER + 'fenced-raw.json'
EDIT = 'graph/edits/codex-chanphase-fenced.json'
FILES = (*run.FILES, fence.HEADER, 'tools/chanphase/fence.py', 'tools/chanphase/fenced.py',
         'tools/chanphase/test_fence.cpp', 'tools/chanphase/test_fence.py', 'tools/chanphase/readout.py',
         'tools/chanphase/replacement.py', 'tools/chanphase/diagnostic.py',
         'tools/usotail/acquire.py', 'tools/usotail/natural.py', run.FOLDER + 'reader-stop.json',
         run.FOLDER + 'reader-headers.json', run.FOLDER + 'ledger7.json', BUILD, PLAN, EDIT)
FOLDER = run.DATA / 'fenced'


def plan():
    return run.plan() | dict(compiled=sha(fence.source()),
                             binary='9846b635f1e40e147a00f20420fa39b4d4d6b4b5828590fb69d91f1d31450918')


def projection():
    return run.projection(plan()) | dict(evidence=dict(path=PLAN, sha256=sha(encode(plan()))))


def amendment():
    from chanphase import metadata, quarantine, stop
    run.setup(quarantine.PIN, quarantine.TICKET)
    git('merge-base', '--is-ancestor', stop.PUBLICATION, REFUSAL)
    git('merge-base', '--is-ancestor', REFUSAL, DIAGNOSIS)
    previous = parse(verified(run.PLAN, quarantine.PIN))
    check(plan() == previous | {key: plan()[key] for key in ('compiled', 'binary')}
          and projection() | {'evidence': run.projection(previous)['evidence']} == run.projection(previous),
          'not a harness-only amendment')
    check(verified('tools/chanphase/phase.py', run.FIRST)
          and sha(verified(stop.RESULT, REFUSAL)) == '60089c3faea31af6913807bdb386f8f6cf389edce1655139f017d86e31bda33e'
          and sha(verified(metadata.PATH, DIAGNOSIS)) == '378990ec0421264a5cc73f58bf84ff64e74f6f1f326580ce1c351e3c3958c021',
          'prior refusal or diagnosis missing')
    return dict(previous=quarantine.PIN, refusal=REFUSAL, diagnosis=DIAGNOSIS,
                assembly='83aed9f1430cf1d3cce1b53910b3867d7f7deb159528764737ddcd323c48a9ea',
                kernel='c0eee065212d0bfe0691fff12ad65df51ecfe6453b4b2335cd59f121696ff6d2',
                compiled=plan()['compiled'], binary=plan()['binary'],
                change='Arm one ordinal, claim exact dispatch, flush, await completion before stop_context (2 s).',
                rule='T3 amendment, one fresh process and allocation. A second invalid capture stops item 3.',
                quarantine='No P7 matrix before independent publication and score. Descriptive subset only afterwards.')


def register():
    info = amendment()
    directory = run.DATA / 'build3'
    check((directory / 'frame.cpp').read_bytes() == fence.source() and digest(directory / 'frame') == info['binary']
          and digest(directory / 'kernel.s') == info['kernel'] and digest(directory / 'frame.s') == info['assembly']
          and (directory / 'frame.s').read_bytes() == (run.DATA / 'build2/frame.s').read_bytes(), 'build change')
    write(ROOT / BUILD, info)
    write(ROOT / PLAN, plan())
    write(ROOT / EDIT, projection())


def setup(pin, publication=None):
    start = run.revision(pin)
    git('merge-base', '--is-ancestor', DIAGNOSIS, pin)
    sources = {name: sha(verified(name, pin)) for name in FILES}
    check(encode(plan()) == verified(PLAN, pin) and encode(projection()) == verified(EDIT, pin)
          and encode(amendment()) == verified(BUILD, pin), 'registration mismatch')
    if publication is None:
        document = run.ticket(pin, run.permit(pin), sources)
    else:
        published = run.revision(publication)
        git('merge-base', '--is-ancestor', pin, publication)
        document = parse(verified(PERMIT, publication))
        check(encode(run.ticket(pin, document['approval'], sources)) == verified(PERMIT, publication)
              and stamp(document['approval']['checked']) < published + 1, 'different ticket')
    check(all(start <= issued(item['issued']) for item in document['approval']['permits'].values()),
          'premature grant')
    return document


def bound(document, publication, approval):
    pins = run.bound(document, publication, approval)
    design = plan()
    return pins | {key: design[key] for key in ('compiled', 'binary')}


def execute():
    check(ROOT == Path.cwd() == run.DATA / 'work/fenced', 'wrong staging directory')
    document = read(ROOT / PERMIT)
    design = plan()
    check(encode(design) == (ROOT / PLAN).read_bytes() and encode(projection()) == (ROOT / EDIT).read_bytes()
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
    check(run.permit(pin)['permits'] == document['approval']['permits'], 'steering changed')
    archive = run.DATA / 'fenced.tar'
    binary = (run.DATA / 'build3/frame').read_bytes()
    check(sha(binary) == plan()['binary'] and not FOLDER.exists(), 'wrong executable or repeat')
    with tarfile.open(archive, 'x') as bundle:
        for name, raw in [('frame', binary), ('sites', phase.program()), (PERMIT, encode(document)),
                          *((path, verified(path, pin)) for path in FILES)]:
            info = tarfile.TarInfo(name)
            info.mode, info.size = (0o700 if name == 'frame' else 0o600), len(raw)
            bundle.addfile(info, BytesIO(raw))
    ssh = ['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15', host]
    root = '~/pt-data/codex-chanphase/work/fenced'
    with archive.open('rb') as stream:
        subprocess.run([*ssh, 'umask 077; mkdir -p ~/pt-data/codex-chanphase/work && mkdir ' + root
                        + ' && cd ' + root + ' && tar xf -'], stdin=stream, check=True, start_new_session=True)
    command = 'cd ' + root + ' && PYTHONPATH=tools:tools/demand bash orchestration/gpu-lock.sh -w 30 '
    with subprocess.Popen([*ssh, command + 'python3 -u -B -m chanphase.fenced worker'], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, text=True, bufsize=1, start_new_session=True) as process:
        ready = process.stdout.readline().split()
        check(len(ready) == 2 and ready[0] == 'READY' and stamp(ready[1]) > 0, 'prelaunch failure')
        request = bound(document, publication, run.permit(pin))
        record = exchange(process, FOLDER, request)
        process.stdin.close()
        check(not process.stdout.read() and process.wait() == 0, 'unexpected response')
        _, success = run.validate(record, request, run.revision(publication))
        check(success, 'prelaunch busy; no observation')
        print('Complete. Publish before decoding.')


def receipt(pin, publication, raw_pin=None):
    from chanphase.quarantine import regular
    document = setup(pin, publication)
    if raw_pin:
        git('merge-base', '--is-ancestor', publication, raw_pin)
        verified(RAW, raw_pin)
        result = read(ROOT / RAW)
        check(set(result) == {'registration', 'ticket', 'attempts'} and result['registration'] == pin
              and result['ticket'] == publication, 'wrong publication')
        record, = result['attempts']
    else:
        regular(FOLDER, {'request.json', 'opening.json', 'closing.json', 'record.json'})
        record = read(FOLDER / 'record.json')
        for name, expected in [('request', record['begin']['pins']), ('opening', record['begin']['opening']),
                               ('closing', record['closing'])]:
            check(encode(expected) == (FOLDER / (name + '.json')).read_bytes(), 'unbound clock or request')
    expected = bound(document, publication, record['begin']['pins']['approval'])
    right, success = run.validate(record, expected, run.revision(publication))
    check(success, 'no complete reader')
    if raw_pin:
        check(right < run.revision(raw_pin) + 1, 'publication order')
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
