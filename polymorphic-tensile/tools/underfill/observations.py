"""Usage: shared by underfill.fit and underfill.score; only decode published, authorized one-shot evidence."""

import math
from statistics import mean, median, stdev

from graph_origami.evidence import ROOT, encode, require, sha, verified
from splitx.protocol import read
from underfill.audit import decode, introduction
from underfill.design import BASE, EDITS, OUT, identity, series
from underfill.protocol import ARMS, BOUNDS, PRIOR, locked_plan, path


F3 = 'fb82822d48b6891a309772a83accf9f5cc748b2d'


def frozen(file, pin, digest):
    require(sha(verified(file, pin)) == digest, 'prior digest mismatch')
    return read(file)


def evidence(stage, arch):
    frame = locked_plan()
    gate = decode(stage + '-gate', arch)
    summary = decode(stage, arch)
    require(summary['passed'].keys() | summary['refused'].keys() == gate['passed'].keys()
            and all(value == 'post-dispatch-interference' for value in summary['refused'].values()),
            'unexplained timing attrition')
    permit = read(path(stage, arch))
    require(permit['code_pin'] == F3 or (stage, arch) == ('panel', 'gfx1201'), 'wrong acquisition pin')
    attachments = (path(stage + '-gate', arch, 'summary'), path(stage, arch, 'request'), path(stage, arch),
                   path(stage, arch, 'raw'), path(stage, arch, 'summary'))
    intro, _ = introduction(attachments[-1], summary['raw_pin'])
    matched = {item.relative_to(ROOT).as_posix(): sha(verified(item, intro)) for item in attachments}
    devices = {encode(record['device']) for record in summary['passed'].values()}
    require(len(devices) == 1, 'runtime changed within stage')
    device = next(iter(summary['passed'].values()))['device']
    metadata = dict(baseline_commit=BASE, candidate_commit=BASE, gpu=arch, device=device,
                    benchmark_set=stage, repeat_count=frame['probe_blocks' if stage == 'probe' else 'blocks'],
                    clocks='unlocked; device property is not a measured clock', pattern_check_result='skipped',
                    permit_pin=summary['permit_pin'], forecast_pin=permit['code_pin'], raw_pin=summary['raw_pin'],
                    summary_pin=intro, inputs=matched)
    return frame, summary, metadata


def probe_ratios(blocks, level):
    require(type(level) is int and 0 <= level < 7 and len(blocks) == 7
            and all(len(block) == 7 and all(len(slots) == 2
                    and all(type(value) in (int, float) and math.isfinite(value) and 0 < value < 1.e6
                            for value in slots) for slots in block) for block in blocks), 'incomplete probe')
    means = [mean(block[level]) for block in blocks]
    ratios = [value / mean(block[6]) for value, block in zip(means, blocks, strict=True)]
    return dict(observed_ratio=median(ratios), measured_delta_pct=100 * (median(ratios) - 1),
                block_ratios=ratios, noise_sd_pp=100 * stdev(ratios), median_us=median(means), noise_sd_us=stdev(means),
                mirror_pp=100 * median(abs(block[level][0] - block[level][1]) / mean(block[level]) for block in blocks))


def probe_measurements(frame, summary, arch):
    groups = series(frame, arch)
    require(summary['arch'] == arch and summary['stage'] == 'probe'
            and summary['passed'].keys().isdisjoint(summary['refused'])
            and summary['passed'].keys() | summary['refused'].keys() == groups.keys(), 'wrong probe archive')
    result = {}
    for batch, rows in groups.items():
        for row in rows:
            if batch in summary['refused']:
                entry = dict(refused=summary['refused'][batch], measured_delta_pct=None)
            else:
                entry = probe_ratios(summary['passed'][batch]['blocks'], row['level'])
            result[row['id']] = entry
    return result


def predictions(frame, arch):
    frozen(OUT / 'bounds.json', F3, BOUNDS)
    file, checksum = ('arms', ARMS) if arch == 'gfx942' else ('probe', PRIOR)
    record = frozen(EDITS / f'codex-underfill-{file}-freeze.json', F3, checksum)
    index = {item['id']: item for item in record['rows']}
    rows = [row for row in frame['rows'] if row['arch'] == arch and (arch == 'gfx942' or row['role'] == 'probe')]
    require(len(index) == len(record['rows']), 'duplicate forecast')
    for row in rows:
        item = index[row['id']]
        require(encode({key: item[key] for key in identity(row)}) == encode(identity(row))
                and item['measured_delta_pct'] is None, 'forecast does not match F1')
    record['rows'] = [index[row['id']] for row in rows]
    return record
