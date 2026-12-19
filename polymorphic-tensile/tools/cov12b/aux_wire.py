"""Usage: register cov12b.aux_wire as eval12.preflight.WIRES['b4e'] for the two B6 releases only."""

from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from cov12b import checks, directory, outputs, route, side
from detaxis.registry import HOST, LIBRARIES
from eval12 import plan, preflight
from graph_origami.evidence import require, sha
from perfwave9 import schedule
from tcov11 import releases


pack_input, bind, command = side.pack_input, side.bind, side.command
PROBE = (checks.OWNER, side.ABI)


def receipt(frame, text, log):
    fields = Path(log).read_text().splitlines()
    require(len(fields) == 6 and all(len(bytes.fromhex(value)) == 32 for value in fields), 'incomplete pool receipt')
    with TemporaryDirectory() as scratch:
        source = Path(scratch) / 'src'
        subprocess.run([checks.TOOLS / 'aux-live.sh', 'source', source], check=True)
        require(fields[0] == sha((source / 'pack.cpp').read_bytes()) and fields[3] == sha((source / 'probe.cpp').read_bytes())
                and fields[2] == LIBRARIES['tensilelite/libtensilelite-host.so'], 'different B6 sources or host')
    images = {row['release']: frame['releases'][row['release']]['images'] for row in frame['rows']}
    require(images.keys() <= {side.HALF, side.FNUZ} and all(route.images(name) == files for name, files in images.items()),
            'unbound B6 release')
    helpers = schedule.helpers(frame, text, releases={name: releases.folder(name) for name in images})
    return dict(host=HOST, libraries=LIBRARIES, hip=fields[5], pack=fields[1], pack_source=fields[0], probe=fields[4],
                probe_source=fields[3], packets_sha256=sha(text.encode()), releases=images, helpers=helpers,
                input_sha256=sha(pack_input(frame)), probe_inputs=True)


def frame_for(report, rows):
    frame = outputs.frame_for(report['diagnostic'], rows)
    manifests = {}
    for row in rows:
        kernel = frame['kernels'][row['uid']]
        side.identity(row, kernel)
        name, prefix = row['release'], kernel['table']
        require(name in (side.HALF, side.FNUZ) and row in report['diagnostic']['rows'], 'not a B4 forward E key')
        header = report['files'][row['logic_file']]['header']
        images = route.images(name)
        require(header['table'] == images[prefix + '.dat.zlib'] and header['image'] == images[prefix + '.co'] and
                report['preflight']['images'][name] == images['Kernels.so-000-gfx942.hsaco'], 'changed B4 release')
        manifests.setdefault(name, dict(images=images, tables={}))['tables'][prefix] = header
    require(len(rows) == len(frame['kernels']), 'repeated E incumbent')
    return dict(frame, releases=manifests)


def d27(frame, preflight_cut):
    executable, build = outputs.binary('selector')
    require(build == preflight_cut['selector'], 'different selector')
    with TemporaryDirectory() as temporary:
        for name in frame['releases']:
            (Path(temporary) / name).symlink_to(releases.folder(name), target_is_directory=True)
        return dict(outputs.d27(frame, executable, temporary), build=build)


def serialize(frame, preflight_cut):
    packer, build = outputs.binary('pack')
    source = directory.DATA / (side.EXT + '-src')
    require(build == preflight_cut['pack'] and sha((source / 'pack').read_bytes()) == sha(packer.read_bytes()),
            'different B4 CPU packer')
    with patch.dict(preflight.WIRES, {side.EXT: sys.modules[__name__]}), patch.dict(plan.PROBES, {side.EXT: PROBE}):
        stream, build, tasks = plan.serialize(frame, side.EXT, False)
    require(all(preflight_cut['packet_hashes'][case] == task['packets_sha256'] for case, task in tasks.items()),
            'different B4 launch')
    return stream, build, tasks
