"""Usage: tools/cover11/cpu.sh python3 -B -m cov12b.odd_live [--preview|--write]. B9G public jobs only."""

import argparse
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from cov12b import aux_control, checks, directory, odd, odd_control as control, odd_price, odd_scan, odd_service, route
from detaxis.registry import HOST, LIBRARIES
from eval12 import forecast, plan, preflight
from graph_origami.evidence import ROOT, encode, parse, require, sha, verified
from perfwave9 import schedule
from perfwave9.panel import compact, save
from tcov11 import releases


REGISTRATION = 'b7e6d19763a67d6f4df788ccea0c5f22e3a5eb6b'
PROBE = (checks.OWNER, odd.ABI)
ADDED = ('tools/cov12b/odd.py', 'tools/cov12b/odd_price.py')
identity, pack_input, bind, command = odd.identity, odd.pack_input, odd.bind, odd.command
folder = releases.folder


def receipt(frame, text, log):
    fields = Path(log).read_text().splitlines()
    require(len(fields) == 6 and all(len(bytes.fromhex(value)) == 32 for value in fields), 'incomplete pool receipt')
    with TemporaryDirectory() as scratch:
        source = Path(scratch) / 'src'
        subprocess.run([checks.TOOLS / 'odd-live.sh', 'source', source], check=True)
        require(fields[0] == sha((source / 'pack.cpp').read_bytes()) and fields[3] == sha((source / 'probe.cpp').read_bytes())
                and fields[2] == LIBRARIES['tensilelite/libtensilelite-host.so'], 'different B9 sources or host')
    images = {row['release']: frame['releases'][row['release']]['images'] for row in frame['rows']}
    require(images == {odd.RELEASE: route.images(odd.RELEASE)}, 'unbound gradient release')
    helpers = schedule.helpers(frame, text, releases={odd.RELEASE: folder(odd.RELEASE)})
    return dict(host=HOST, libraries=LIBRARIES, hip=fields[5], pack=fields[1], pack_source=fields[0], probe=fields[4],
                probe_source=fields[3], packets_sha256=sha(text.encode()), releases=images, helpers=helpers,
                input_sha256=sha(pack_input(frame)), probe_inputs=True)


def serialize(frame, cut):
    source = directory.DATA / (odd.EXT + '-src')
    require(sha((source / 'pack').read_bytes()) == cut['pack']['binary'] and
            all(row['uid'] in (odd.CONTROL, odd.OFFER) for row in frame['rows']), 'different B9 packer or row')
    with patch.dict(preflight.WIRES, {odd.EXT: sys.modules[__name__]}), patch.dict(plan.PROBES, {odd.EXT: PROBE}):
        stream, build, tasks = plan.serialize(frame, odd.EXT, False)
    require(all(cut['packet_hashes'][case] == task['packets_sha256'] for case, task in tasks.items()),
            'different gradient packets')
    return stream, build, tasks


def overlay(root):
    evidence = aux_control.seal(odd_service.EDIT, control.SERVICE)
    for name in ADDED:
        target = root / name
        raw = verified(name, control.SERVICE)
        require(not target.exists() and sha(raw) == evidence['inputs']['builder'][target.name], 'changed P1 overlay')
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)


def replay(frame, stream, prices):
    row, = frame['rows']
    require(row['uid'] == odd.CONTROL and set(prices) == {row['id']}, 'no held-out replay')
    parent = aux_control.seal(ROOT.parent / forecast.EDIT, forecast.P1)
    plan_data = frame.copy()
    kernels = compact(plan_data.pop('kernels'))
    payload = [compact(dict(plan_data, kernels_sha256=sha(kernels))), kernels, stream]
    with forecast.archive(forecast.P1, forecast.ARCHIVE) as (root, env):
        require(all(sha((root / name).read_bytes()) == digest for name, digest in parent['builder_sha256'].items()),
                'different P1 builder')
        overlay(root)
        paths = [root.parent / name for name in ('plan.json', 'kernels.json', 'packets.tsv')]
        for path, data in zip(paths, payload, strict=True):
            path.write_bytes(data)
        invoke = [sys.executable, '-B', '-m', 'cov12b.odd_price', *paths, '--power-cap-w', '750', '--cus', '304']
        raw = subprocess.check_output(invoke, cwd=root, env=env)
        expected = dict(schema='model12/prices/1', deployment=False, policy_sha256=sha((root / forecast.POLICY).read_bytes()),
                        plan_sha256=sha(payload[0]), packets_sha256=sha(payload[2]), rows=prices)
        require(raw == compact(expected), 'different P1 archive forecast')
        return dict(inputs=list(map(sha, payload)), output_sha256=sha(raw), overlay=ADDED, pin=control.SERVICE,
                    model=forecast.P1)


def jobs():
    frame, digest = control.registered(REGISTRATION)
    raw, cut = odd_scan.packets(frame)
    require(frame['preflight'] == cut and frame['packets'] == sha(raw), 'not the registered B9 packet')
    stream, build, tasks = serialize(frame, cut)
    require(stream == raw == (directory.DATA / 'b9.tsv').read_bytes()
            and build['input_sha256'] == sha((directory.DATA / 'b9.in').read_bytes()), 'different pool packet stream')
    job = dict(schema='cover11/jobs/1', plan_sha256=digest, build=build, jobs=tasks)
    row, = frame['rows']
    case = row['id']
    prices = odd_price.prices(frame, stream.decode('ascii'), power_cap_w=750, cus=304)
    forecast.check_price(row, prices[case], tasks[case], False, expected_method=odd_price.METHOD)
    archive = replay(frame, stream, prices)
    modules = {name: sha((checks.TOOLS / name).read_bytes()) for name in
               ('odd_live.py', 'odd-live.sh', 'odd-live.patch', 'odd_gate.py', 'aux_veto.py', 'aux_probe.py')}
    inherited = {name: sha(verified('tools/' + name, REGISTRATION)) for name in
                 ('eval10/gate.py', 'eval12/plan.py', 'eval12/forecast.py', 'perfwave9/worker.py', 'perfwave9/stage.py',
                  'perfwave9/trace.py', 'perfwave9/panel.py', 'cover11/coverage.py')}
    record = dict(schema='cov12b/exposed/1', id=control.EDIT.stem, regime='gfx942 304 CU 750 W, Half B-gradient TN K511',
                  ops=['USO1; incumbent GA2 GSU 1->2', 'price dot2, LDS, FP32 partials and final Half bias writer'],
                  structural_changes=[], nodes=['GlobalSplitU', 'GRID_FILL', 'WORKSPACE', 'POSTGSU', 'EPILOGUE', 'TIME'],
                  edges=['perf:SummationSplit->GRID_FILL', 'perf:GRID_FILL->TIME', 'perf:EPILOGUE->TIME'],
                  graph_path=prices[case]['path'], predicted_delta=prices, measured_delta=None,
                  scope='One registered public control; correctness only. No held-out forecast.',
                  evidence=dict(registration=REGISTRATION, plan=digest, jobs=sha(compact(job)), packets=sha(stream),
                                inputs=frame['inputs'], preflight=cut, closure=frame['closure']['closed'], modules=modules,
                                inherited=inherited, archive=archive))
    return {control.PACKETS: stream, control.JOBS: compact(job), control.EDIT: encode(record)}


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument('--preview', action='store_true')
    mode.add_argument('--write', action='store_true')
    args = cli.parse_args()
    outputs = jobs()
    for file, data in outputs.items():
        if not args.preview:
            save(file, data, args.write)
        print(file.name, sha(data), len(data))
    price, = parse(outputs[control.EDIT])['predicted_delta'].values()
    print({key: price['delta_pct'][key] for key in ('F0', 'zero', odd_price.METHOD)})
