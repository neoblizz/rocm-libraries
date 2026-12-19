#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m cov12b.oracle jobs [--write]. Also the B7 eval12 wire."""

import argparse
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from cov12b import aux_archive, aux_control as control, aux_veto, aux_wire, census, checks, directory, route, side
from eval12 import plan, preflight
from graph_origami.evidence import encode, parse, require, sha, verified
from perfwave9 import schedule
from perfwave9.panel import compact, save
from tcov11 import releases


VETO = '4f640f1164f10f0d5d27ef028f671fc8097bc91f'
PROBE = (checks.OWNER + '/b7', side.ABI)
JOBS = census.OUT / 'b7e-jobs.json'
GATE = census.OUT / 'b7e-gate.json'
EDIT = checks.EDIT / 'codex-cov12b-oracle.json'
identity, pack_input, bind, command = side.identity, side.pack_input, side.bind, side.command
folder = releases.folder


def receipt(frame, text, log):
    fields = Path(log).read_text().splitlines()
    require(len(fields) == 6 and all(len(bytes.fromhex(value)) == 32 for value in fields), 'invalid B7 build')
    original = parse(verified(control.JOBS, aux_archive.PIN))['build']
    with TemporaryDirectory() as scratch:
        source = Path(scratch) / 'src'
        subprocess.run([checks.TOOLS / 'oracle.sh', 'source', source], check=True)
        require(fields[0] == original['pack_source'] == sha((source / 'pack.cpp').read_bytes()) and
                fields[1] == original['pack'] and fields[2] == original['libraries']['tensilelite/libtensilelite-host.so']
                and fields[3] == sha((source / 'probe.cpp').read_bytes()) != original['probe_source']
                and fields[4] != original['probe'] and fields[5] == original['hip'], 'not the independent B7 verifier')
    images = {row['release']: frame['releases'][row['release']]['images'] for row in frame['rows']}
    require(images and all(original['releases'][name] == files == route.images(name) for name, files in images.items()),
            'not the original B6 images')
    helpers = schedule.helpers(frame, text, releases={name: folder(name) for name in images})
    return dict(original, probe_source=fields[3], probe=fields[4], releases=images, helpers=helpers,
                packets_sha256=sha(text.encode()), input_sha256=sha(pack_input(frame)))


def serialize(frame, cut):
    source = directory.DATA / 'b7' / (side.EXT + '-src')
    require(sha((source / 'pack').read_bytes()) == cut['pack']['binary'], 'different B4 packer')
    with patch.dict(preflight.WIRES, {side.EXT: sys.modules[__name__]}), patch.dict(plan.PROBES, {side.EXT: PROBE}):
        stream, build, tasks = plan.serialize(frame, side.EXT, False)
    require(all(cut['packet_hashes'][case] == task['packets_sha256'] for case, task in tasks.items()),
            'not the B4 packet stream')
    return stream, build, tasks


def jobs():
    pin = aux_archive.PIN
    frame, digest = control.registered(pin)
    inputs = control.seal(control.EDIT, pin)
    cut = control.screen()['preflight']
    require(digest == inputs['plan'] and aux_wire.d27(frame, cut) == inputs['selector'], 'changed B6 selector')
    stream, build, tasks = serialize(frame, cut)
    original = parse(verified(control.JOBS, pin))
    require(tasks == original['jobs'] and build == dict(original['build'], probe=build['probe'],
            probe_source=build['probe_source']) and stream == verified(control.PACKETS, pin), 'changed B6 carrier')
    job = dict(original, build=build)
    veto = verified(aux_veto.OUT, VETO)
    require(not parse(veto)['admitted'], 'missing B6 veto')
    record = parse(verified(control.EDIT, pin))
    modules = {name: sha((checks.TOOLS / name).read_bytes()) for name in
               ('oracle.py', 'oracle.sh', 'oracle.patch', 'oracle_gate.py', 'aux_archive.py', 'aux_veto.py')}
    record.update(id=EDIT.stem, scope='B7 all-element proof only. B6 excluded. No panel or timing.',
                  evidence=dict(inputs, jobs=sha(compact(job)), previous=pin, veto=sha(veto), veto_pin=VETO,
                                archive=aux_archive.replay(), oracle_modules=modules, build=build))
    return {JOBS: compact(job), EDIT: encode(record)}


def verify_checks(gate, veto):
    from cover11.coverage import check_gate

    frame, _ = control.registered(aux_archive.PIN)
    check_gate(frame['rows'], gate, parse(JOBS.read_bytes()))
    require(not veto['admitted'] and gate['rows'].keys() == veto['checks'].keys(), 'different controls')
    for case, item in gate['rows'].items():
        for arm in 'ST':
            for new, old in zip(item['gates'][arm], veto['checks'][case]['gates'][arm], strict=True):
                require(new == [8, old[1]] and (len(old) == 2 or old[1] == old[3]), 'different sample digest')


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('step', choices=['jobs'])
    cli.add_argument('--write', action='store_true')
    args = cli.parse_args()
    if args.write:
        require((directory.DATA / 'b7.tsv').read_bytes() == verified(control.PACKETS, aux_archive.PIN)
                and (directory.DATA / 'b7.in').read_bytes() == pack_input(control.registered(aux_archive.PIN)[0]),
                'different pool serialization')
    for path, raw in jobs().items():
        save(path, raw, args.write)
        print(path.name, sha(raw))
