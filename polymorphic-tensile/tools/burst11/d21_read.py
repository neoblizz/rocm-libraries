"""Usage: d21_register.py PANEL gate|aa|st --check, in the pinned, GPU-hidden E41 export."""

from collections import defaultdict
import json
import math
from statistics import median

import d21
from receipts import DATA, parse, read, require, sha, stamp


def digest(value):
    return sha(json.dumps(value, separators=(',', ':'), sort_keys=True, allow_nan=False).encode())


def p90(values):
    ordered = sorted(values)
    require(ordered and ordered[0] >= 0 and all(map(math.isfinite, ordered)), 'invalid A/A sample')
    return ordered[math.ceil(.9 * len(ordered)) - 1]


def floors(evidence, assignments):
    from perfwave9.score import log_ratio, measure

    sample = defaultdict(list)
    for phase in ('rows', 'replicates'):
        require(evidence[phase].keys() == assignments.keys(), 'incomplete A/A')
        for case, row in evidence[phase].items():
            require(row['gpu'] == assignments[case] and row['gates']['S'] == row['gates']['T'], 'A/A device or fingerprint')
            sample[str(row['gpu'])].append(abs(log_ratio(measure(row['pairs']['ST'])['observed'])))
    require(all(len(values) == 2 * d21.CLONES for values in sample.values()), 'wrong A/A count')
    combined = [value for values in sample.values() for value in values]
    node = p90(combined)
    return dict(count=len(combined), median_log=median(combined), node_log=node,
                device_log={gpu: max(node, p90(values)) for gpu, values in sample.items()}, sample_sha256=digest(sample))


def conservative(label, limits):
    threshold = limits['device_log'][str(label['gpu'])]

    def above(run):
        return run is not None and abs(math.log1p(run['observed'] / 100)) > threshold

    return label['resolved'] and above(label['first']) and (not label['small'] or above(label['repeat']))


def chronology(folder, data, gpus, proof, timed):
    last_first, repeats = {}, []
    end = dict.fromkeys(gpus, stamp(proof['start']))
    for gpu, index, release, cases, repeat in d21.batches(data, gpus, timed):
        record = read(folder / f'gpu{gpu}-{index:04}.json')
        require(record['release'] == release and record['cases'] == cases and record['replicate'] == repeat,
                'unscheduled batch')
        if timed:
            start, finish = stamp(record['started']), stamp(record['finished'])
            require(end[gpu] <= start < finish <= stamp(proof['end']), 'batch outside lock or overlapping')
            end[gpu] = finish
            if repeat:
                repeats.append(start)
            else:
                last_first[gpu] = finish
    if timed:
        require(repeats and last_first.keys() == set(gpus), 'incomplete first or repeat wave')
        for gpu in gpus:
            marker = stamp(read(folder / f'primary{gpu}.json')['finished'])
            require(last_first[gpu] <= marker <= min(repeats), 'missing all-first barrier')


def clock_readings(folder, gpus):
    samples = {str(gpu): [] for gpu in gpus}
    for line in (folder / 'clocks.jsonl').read_bytes().splitlines():
        reading = parse(line)
        require(reading.keys() == samples.keys(), 'incomplete clock observation')
        for gpu, record in reading.items():
            samples[gpu].append(record)
    result = {}
    for gpu, values in samples.items():
        summary = dict(samples=len(values))
        for name in ('sclk_mhz', 'mclk_mhz'):
            readings = [sample[name] for sample in values if name in sample]
            if readings:
                summary[name] = dict(n=len(readings), minimum=min(readings), median=median(readings), maximum=max(readings))
        result[gpu] = summary
    return result


def replay(plan, folder, proof, jobs, frame=None, release=None, seal=False):
    from eval10 import gate, report

    action = plan['action']
    gpus = list(map(int, plan['ordinals']))
    timed = action != 'gate'
    binding = plan['binding']
    card = binding['devices'][plan['ordinals'][0]]
    header = f"DEVICE gfx942 304 {card['runtime']} {card['driver']} {binding['max_mhz'] * 1000}"
    require(d21.bus_map(plan, folder).keys() == set(gpus), 'missing PCI receipt')
    result = dict(proof=proof, groups={})
    for key in (['aa', 'st'] if not timed else [action]):
        data = d21.controls(jobs, gpus) if key == 'aa' else jobs
        group = folder / key
        require(plan['schedule'][action][key] == d21.schedule(data, gpus, timed), 'unregistered schedule')
        chronology(group, data, gpus, proof, timed)
        evidence, counts = gate.transcripts(group, data['jobs'], data['replicate'] if timed else (), timed=timed, gpus=gpus)
        require(evidence['device'] == header, 'different ROCm or clock property')
        if key == 'aa':
            require(all(row['gates']['S'] == row['gates']['T'] for row in evidence['rows'].values()), 'different clone')
        result['groups'][key] = dict(device=header, batches={str(gpu): count for gpu, count in counts.items()},
                                     transcripts_sha256=digest(evidence), clocks=clock_readings(group, gpus))
        if not timed:
            continue
        admission = plan['gate_receipt']
        previous = admission if key == 'aa' else plan['aa_receipt']
        require(stamp(previous['proof']['end']) < stamp(proof['start']), 'missing acquisition barrier')
        gate_dir = folder.parents[1] / admission['proof']['tag'] / 'out' / key
        blind, _ = gate.transcripts(gate_dir, data['jobs'], gpus=gpus)
        require(digest(blind) == admission['groups'][key]['transcripts_sha256'], 'different gate transcript')
        evidence['gate_fingerprint_changes'] = []
        report.check_gates(evidence, blind)
        if key == 'aa':
            result['floors'] = floors(evidence, plan['controls'])
        else:
            result.update(analyze(frame, release, data, evidence, previous['floors'], folder.parents[2], seal))
    return result


def analyze(frame, release, jobs, evidence, limits, directory=DATA, seal=False):
    require(evidence['rows'].keys() == jobs['jobs'].keys() == release['rows'].keys()
            and sorted(evidence['replicates']) == frame['replicate'] == jobs['replicate']
            and frame['primary'] == release['primary'], 'incomplete replication; descriptive only')
    from eval11 import audit, score

    raw = audit.labels(frame, evidence, jobs['jobs'])
    labels = list(map(parse, raw.splitlines()))
    require(len(labels) == len(jobs['jobs']), 'incomplete S/T')
    output = directory / ('d21-' + frame['cohort'].lower() + '-labels.jsonl')
    if output.exists():
        require(output.read_bytes() == raw, 'changed replication labels')
    else:
        with output.open('xb') as stream:
            stream.write(raw)
    if seal:
        return dict(labels_sha256=sha(raw))
    for label in labels:
        case = label['case']
        label.update(predicted_pct=release['rows'][case], post_fallback=jobs['post_fallback_reasons'].get(case))
    result = score.evaluate(frame, labels)
    return dict(labels_sha256=sha(raw), scores=result, original_resolved=sum(row['resolved'] for row in labels),
                conservative_resolved=sum(conservative(row, limits) for row in labels))
