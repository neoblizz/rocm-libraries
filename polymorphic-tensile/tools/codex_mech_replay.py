#!/usr/bin/env python3
"""Usage: python3 tools/codex_mech_replay.py [--check]  # CPU; requires the private raw archives.

Use the archived experiments' readers for their own acquisition formats only.
Do not fit or invoke any predictor. The portable receipt carries no private paths.
"""

import argparse
import csv
from hashlib import sha256
from io import StringIO
import math
from pathlib import Path
import re
from statistics import mean

from codex_mech import require
from codex_mech_graph import BASE, OUT, ROOT, publish, source
from codex_mech_remote import bench


RAW = Path.home() / 'pt-data'
SPLIT = 'data/graph_mag_split_{}_gfx1201.csv'
STREAM = 'data/graph_mag_sk_{}_gfx942.csv'
TRANSFER = 'data/feature_enable_p{}_{}_gfx942.csv'
P3 = {'v5a': ('3', '8', '11', '12'), 'v5b': ('14', '15', '19', '22'), 'v5c': ('26', '38', '41', '42')}
SUPPORTED = ('8', '11', '14', '15', '19', '22', '26')
ARMS = ['inc', 'sk3', 'sk4', 'sk4_ws']


def pinned(path, rev=BASE):
    raw = source(path, rev)
    require(raw == (ROOT / path).read_bytes(), 'file differs from pinned commit: ' + path)
    return raw


def parse(raw):
    require(raw.endswith(b'\n') and b'\0' not in raw, 'truncated CSV')
    reader = csv.reader(StringIO(raw.decode(), newline=''), strict=True)
    header = next(reader, [])
    require(header and all(header) and len(set(header)) == len(header), 'empty or duplicate columns')
    rows = [dict(zip(header, fields, strict=True)) for fields in reader]
    require(rows, 'empty archive')
    return rows


def table(path):
    return [dict(row, citation=f'{path}:{line}') for line, row in enumerate(parse(pinned(path)), 2)]


def index(rows, *fields):
    result = {}
    for row in rows:
        values = tuple(row[key] for key in fields)
        key = values[0] if len(values) == 1 else values
        require(key not in result and all(values), f'duplicate or empty key: {key}')
        result[key] = row
    require(result, 'empty roster')
    return result


def exact(row, **fields):
    for key, value in fields.items():
        require(row[key] == str(value), 'mismatch: ' + key)


def number(value, minimum=0):
    require(isinstance(value, str) and value.strip() == value, 'malformed number')
    result = float(value)
    require(math.isfinite(result) and result > minimum, 'number outside valid range')
    return result


def digest(data):
    return sha256(data).hexdigest()


def local():
    import graph_mag_split as original

    path = RAW / 'graph-mag/split'
    manifest = 'data/graph_mag_split_raw_manifest.txt'
    for file in ['tools/graph_mag_split.py', SPLIT.format('cells') + '.json',
                 *(SPLIT.format(name) for name in ('set', 'probe', 'cells'))]:
        pinned(file)
    result = dict(manifest=manifest, sha256=digest(pinned(manifest)), cells={})
    rows, options = original.load_cells(str(ROOT / SPLIT.format('cells')), str(path))
    require(options == dict(stat='mean', s2=False, reduction='pct'), 'unexpected reduction')
    retained = index(rows, 'cell_id', 'arm')
    probes = original.load_probe()
    for cell, design in original.set_rows().items():
        packet = original.parse_probe(str(path / f'probe_{cell}.txt'), design)
        exact(probes[cell], complete=1, why='', **packet)
        flags = {retained[cell, arm]['retained'] for arm in original.ARMS}
        require(len(flags) == 1, 'incomplete contrast')
        result['cells'][cell] = dict(index=packet['pin'], uid=original.PIN_UID[packet['pin']],
                                     symbol=digest(packet['kernel'].encode()), validated=5,
                                     admitted_slots=48 if flags == {'1'} else 0)
    return result


def problem(args, meta, row):
    requested, missing = bench.problem_from_args(args.split())
    require(not missing, 'incomplete problem')
    exact(requested, m=row['M'], n=row['N'], k=row['K'], batch_count=1)
    requested.update(bench.call_settings(meta['common'].split()))
    return requested


def stages(text, meta, requested, arms, validate):
    sections = re.split(r'^## (.+)$', text, flags=re.M)
    labels = ['discover rc=0'] + [f'{stage} {arm} rc=0' for stage in
                                 (['summary', 'validate'] if validate else ['summary']) for arm in arms]
    require(not sections[0] and sections[1::2] == labels, 'incomplete probe/validation stages')
    for label, body in zip(labels[1:], sections[4::2], strict=True):
        stage, arm, _ = label.split()
        if arm not in ('inc', 'sk3'):
            continue
        validating = stage == 'validate'
        marker = 'TensileLite::StreamK LAUNCH SUMMARY'
        expected_summary = arm == 'sk3' and not validating
        require(body.count(marker) == int(expected_summary), 'missing or duplicate summary')
        out, _, tail = body.partition(marker)
        identity = {key: meta[arm + '_' + field] for key, field in
                    [('uid', 'uid'), ('name', 'kernel'), ('kernel', 'symbol')]}
        identity.update(index=int(meta[arm + '_index']))
        value, why = bench.check_call(0, out, identity, problem=requested, validate=validating)
        require(value is not None and not why, 'bad archived call: ' + why)
        if validating:
            record, issues = bench.parse_result(out)
            require(not issues and float(record['norm_error']) == float(meta[arm + '_norm_error']),
                    'validation norm mismatch')
        if expected_summary:
            fields, issues = bench.parse_sk_summary_strict(marker + tail)
            require(not issues and not bench.summary_problems(fields), 'invalid summary')
            exact(fields, kernel=meta['sk3_symbol'], **{key: meta['sk3_' + key] for key in (
                'effective', 'requested', 'changedBy', 'selected', 'final', 'tiles', 'skTiles', 'skSplit',
                'reduction', 'partials', 'totalItems', 'given', 'required', 'ideal', 'dpOnly', 'isDynamic')})


def static(meta):
    exact(meta, inc_rc=0, inc_probe_ok=1, inc_n_summaries=0, sk3_rc=0, sk3_probe_ok=1, sk3_n_summaries=1,
          sk3_requested='StaticGrid', sk3_effective='StaticGrid', sk3_changedBy='none', sk3_summary_ok=1,
          sk3_forceDPOnly='no', sk3_isDynamic='no', sk3_sk_ran=1, sk3_launched_ok=1, sk3_dpOnly='no',
          sk3_workspaceDPFallback='no', sk3_treeBoundsFallback='no', sk3_partials='yes',
          sk3_launched=meta['sk3_symbol'], sk3_strategy='StreamK', sk3_final=meta['sk3_selected'])
    require('_SKFTR0_' in meta['sk3_symbol'] and '_WASG_' in meta['sk3_symbol']
            and meta['sk3_symbol'].endswith('_WQS0'), 'not pure static linear fixup')
    return {key: meta[key] for key in ['inc_index', 'inc_uid', 'sk3_index', 'sk3_uid', 'sk3_skSplit',
                                       'sk3_skTiles', 'sk3_final', 'sk3_reduction', 'sk3_tiles']}


def stream():
    import graph_mag_sk as original

    path = RAW / 'graph-mag/sk'
    manifest = 'data/graph_mag_sk_raw_manifest.txt'
    pinned('tools/graph_mag_sk.py')
    result = dict(manifest=manifest, sha256=digest(pinned(manifest)), cells={})
    design, rows = [table(STREAM.format(name)) for name in ('idset', 'cells')]
    original.check_manifest(str(path))
    probes, _ = original.read_run(str(path), 'probe1', design)
    timings, slots = original.read_run(str(path), 'time1', design)
    for pos, (cell, probe, timed, row) in enumerate(zip(design, probes, timings, rows, strict=True)):
        key = cell['cell']
        require(not original.probe_problems(cell, probe) and not original.timed_problems(probe, timed),
                'archive admission failure: ' + key)
        receipt = static(probe)
        exact(row, cell=key, inc_uid=probe['inc_uid'], sk3_uid=probe['sk3_uid'], n_timings=24,
              n_expected=24, retained=1, why='', run='time1', prov=cell['probe_prov'])
        requested = problem(probe['args'], probe, cell)
        valid = probe['inc_valid'] == probe['sk3_valid'] == 'pass'
        stages((path / f'probe1/logs/cell{key}.log').read_text(), probe, requested, ['inc', 'sk3'], valid)
        preamble, marker, tail = (path / f'time1/logs/cell{key}.log').read_text().partition('## time ')
        stages(preamble, timed, requested, ['inc', 'sk3'], False)
        series = original.slots(cell, timed, slots[pos * 24:(pos + 1) * 24], (marker + tail).splitlines())
        values = original.contrast(series)
        exact(row, base_us=round(values['base_us'], 4), meas_pct=round(100 * values['mean_d'], 4),
              min_pct=round(100 * values['min_d'], 4), aa_null_pct=round(100 * values['ref_null'], 4),
              sk_null_pct=round(100 * values['edit_null'], 4))
        result['cells'][key] = dict(**receipt, admitted_slots=24 if valid else 0, validated=valid)
    return result


def p3_slots(meta, slots, tail):
    exact(meta, arms=' '.join(ARMS), status='measured', n_timings=48, n_timings_expected=48, repeats=6)
    require(len(slots) == len(tail) == 48 and 10 <= int(meta['iters']) <= 2000, 'P3 partial slot frame')
    values = {arm: [] for arm in ARMS}
    for ordinal, (slot, line) in enumerate(zip(slots, tail, strict=True)):
        block, pos = divmod(ordinal, 8)
        half = ARMS[1:] + ['inc'] if block % 2 else ARMS
        arm = (half + half[::-1])[pos]
        pin, uid = meta[arm + '_index'], meta[arm + '_uid']
        require(pin.isdigit() and bench.uid_ok(uid), 'missing identity')
        duration = number(slot['us'])
        exact(slot, cell=meta['cell'], block=block, pos=pos, arm=arm, index=pin, uid=uid,
              iters=meta['iters'], us=repr(duration))
        expected = f'## time {arm} b{block} p{pos} ok index={pin} uid={uid} us={duration!r}'
        require(line == expected, 'slot/log disagreement')
        values[arm].append(duration)
    return values['inc'], values['sk3']


def p3():
    path = RAW / 'feature-enable-p3'
    args = [line.split('|') for line in (path / 'cells942.txt').read_text().splitlines()]
    commands = {fields[0]: fields[1] for fields in args}
    require(len(args) == len(commands), 'duplicate cell')
    archive = index([row for row in table(TRANSFER.format(3, 'measured')) if row['arm'] == 'sk3'], 'cell')
    result = dict(sha256={'commands': digest((path / 'cells942.txt').read_bytes())}, cells={})
    for run, roster in P3.items():
        directory = path / 'remote942v5' / run

        def take(filename):
            raw = (directory / filename).read_bytes()
            result['sha256'][run + '/' + filename] = digest(raw)
            return raw

        meta = parse(take('meta.csv'))
        slots = parse(take('timing.csv'))
        require([row['cell'] for row in meta] == list(roster) and
                [slot['cell'] for slot in slots] == [cell for cell in roster for _ in range(48)], 'P3 roster')
        for pos, entry in enumerate(meta):
            key = entry['cell']
            if key not in SUPPORTED:
                continue
            row = archive[key]
            identity = static(entry)
            exact(entry, inc_valid='pass', sk3_valid='pass', sk3_uid=row['edit_uid'], inc_kernel=row['inc_kernel'],
                  sk3_kernel=row['edit_kernel'], sk3_final=row['edit_final'], sk3_skTiles=row['edit_skTiles'],
                  sk3_tiles=row['edit_tiles'], sk3_given=row['edit_given'], sk3_required=row['edit_required'])
            prefix, marker, tail = take(f'logs/cell{key}.log').decode().partition('## time ')
            stages(prefix, entry, problem(commands[key], entry, row), ARMS, True)
            before, after = p3_slots(entry, slots[pos * 48:(pos + 1) * 48], (marker + tail).splitlines())
            blocks = [mean(after[start:start+2]) / mean(before[start:start+2]) - 1 for start in range(0, 12, 2)]
            exact(row, blocks=6, n_inc=12, n_edit=12, inc_mean_us=round(mean(before), 3),
                  edit_mean_us=round(mean(after), 3), meas_delta_mean=round(mean(after) / mean(before) - 1, 4),
                  block_deltas=' '.join(f'{value:+.4f}' for value in blocks))
            result['cells'][key] = dict(**identity, validated=True, admitted_slots=24,
                                        inc_us=before, sk3_us=after, source=row['citation'])
    require(tuple(result['cells']) == SUPPORTED, 'P3 contrast coverage')
    return result


def replay():
    pinned('bench/remote/fe2_run.py')
    return dict(archive_commit=BASE, split=local(), stream=stream(), transfer=p3())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    publish(OUT / 'replay.json', replay(), parser.parse_args().check)
