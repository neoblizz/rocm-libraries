"""Usage: import cov12b.route for B1 serialize(frame, remote) and prices(frame, text, power_cap_w=750, cus=304)."""

from math import isfinite
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from cov12b import checks, directory, fnuz, unreleased
from eval12 import history, plan, preflight
from graph_origami.evidence import parse, require, sha, unique, verified
from model12 import pricing
from tcov11 import preflight as selector, releases


CUT = 'ca5d62572af0276ca98d26cc8cd48715bb20cd7e'
PROBE = (checks.OWNER, fnuz.ABI)


def screen():
    raw = verified(unreleased.OUT, CUT)
    report = parse(raw)
    require(report['preflight']['d27']['flags'] == {'11111': 12} and not report['registration']
            and sha(raw) == parse(verified(unreleased.EDIT, CUT))['evidence']['screen'], 'wrong B1 cut')
    return report


def closure(revisions, recheck=None):
    aliases = parse(verified(checks.ALIASES, CUT))
    blocked, entries, proof = checks.close(revisions, aliases, recheck)
    require(not proof['joint_catalog']['bridges'] and len(entries) == 172011, 'unverified C19 components')
    return blocked, entries, proof


def rows_for(report, kind):
    frame = report['diagnostic']
    return [row for row in frame['rows'] if fnuz.kind(frame['kernels'][row['uid']]) == kind]


def images(name):
    return {path.name: sha(path.read_bytes()) for path in sorted(releases.folder(name).iterdir())}


def frame_for(report, rows):
    kernels, manifests = {}, {}
    for row in rows:
        kernel = report['diagnostic']['kernels'][row['uid']]
        fnuz.identity(row, kernel)
        require(fnuz.kind(kernel) in (fnuz.FULL, fnuz.AB) and row['uid'] not in kernels
                and row in report['diagnostic']['rows'], 'not an original B1 proof or supply row')
        kernels[row['uid']] = kernel
        name, prefix = row['release'], kernel['table']
        header = report['files'][row['logic_file']]['header']
        current = images(name)
        require(header['table'] == current[prefix + '.dat.zlib'] and header['image'] == current[prefix + '.co']
                and report['preflight']['images'][name] == current['Kernels.so-000-gfx942.hsaco'],
                'different table, main or PostGSU image')
        manifests.setdefault(name, dict(images=current, tables={}))['tables'][prefix] = header
    return dict(extension=fnuz.EXT, abi=fnuz.ABI, kernels=kernels, releases=manifests, rows=rows)


def d27(frame):
    """Repeat with the original, unmodified X4m host and the exact request used by the live probe."""
    executable, build = selector.binary(fnuz.ABI)
    with TemporaryDirectory() as folder, patch.dict(preflight.WIRES, {fnuz.EXT: fnuz}):
        for name in frame['releases']:
            (Path(folder) / name).symlink_to(releases.folder(name), target_is_directory=True)
        passed, decision = preflight.eligible(frame, fnuz.EXT, executable, folder)
    require(passed == frame['rows'] and decision['flags'] == {'11111': 2 * len(passed)}, 'not admitted by X4m')
    return dict(decision, build=build)


def serialize(frame, remote=False):
    """Use eval12's pinned probe and decoder; never dispatch through a replacement matcher."""
    require(all(images(name) == manifest['images'] for name, manifest in frame['releases'].items()),
            'different B1 release')
    source = directory.DATA / 'b1-src'
    digest, binary, host = (source / 'receipt').read_text().splitlines()
    require(digest == sha((source / 'pack.cpp').read_bytes()) and binary == sha((source / 'pack').read_bytes())
            and host == selector.LOCAL_HOST == sha((releases.GENERATOR / 'tensilelite/libtensilelite-host.so').read_bytes()),
            'different CPU packer')
    with patch.dict(preflight.WIRES, {fnuz.EXT: fnuz}), patch.dict(plan.PROBES, {fnuz.EXT: PROBE}):
        stream, receipt, jobs = plan.serialize(frame, fnuz.EXT, remote)
    hashes = screen()['preflight']['packet_hashes']
    require(all(hashes[case] == job['packets_sha256'] for case, job in jobs.items()), 'changed B1 packet')
    return stream, receipt, jobs


def prices(frame, text, *, power_cap_w, cus):
    bound = fnuz.bind(frame, text)
    result = unique((case, item) for case, item, _, _ in
                    pricing.calculate(frame, bound, power_cap_w=power_cap_w, cus=cus))
    require(result.keys() == bound.keys() and all(item['default'] == 'F0' and isfinite(item['predicted_delta'])
            and item['delta_pct']['F0'] == item['predicted_delta'] and item['delta_pct']['zero'] == 0
            for item in result.values()), 'wrong B1 tariff')
    return result


def confirm(frame, blocked, entries):
    receipt = history.check(frame['rows'], blocked, entries)
    require(receipt['components'] == len(frame['rows']), 'not disjoint')
    return receipt
