"""Usage: from snap3/cpu11/polymorphic-tensile: tools/gfx1201_10/cpu.sh ABS_PATH/w_counters.py w-GROUP."""

from collections import Counter
import csv
import gzip
import json
import re
import sys

from cpu11 import wire
from graph_origami.evidence import encode
from receipts import DATA, read, require, sha
from w_read import audit


LAUNCH = 'hipExtModuleLaunchKernel'
SEQUENCE = ['hipMemset'] * 3 + ['hipMemsetAsync', LAUNCH] * 760
FUNCTIONS = set(SEQUENCE)
TABLES = {'agent_info', 'kernel_trace', 'hip_api_trace', 'counter_collection'}


def table(path, name):
    with gzip.open(path / ('run_' + name + '.csv.gz'), 'rt', newline='') as stream:
        return list(csv.DictReader(stream, strict=True))


def diagnostic(path):
    raw = path.with_suffix('.stderr').read_bytes()
    job, tag, local, phase, case = path.relative_to(DATA).parts
    require(job == 'jobs' and local == 'out', 'not a fetched job')
    expected = {f'jobs/{tag}/{phase}/{case}/run_{name}.csv' for name in TABLES}
    opened = []
    for line in raw.decode().splitlines():
        match = re.fullmatch(r'E\d{8} \d\d:\d\d:\d\d\.\d+ \d+ output_stream\.cpp:111\] Opened result file: '
                             r'/\S+/pt-data/codex-burst11/(\S+)', line)
        require(match, 'unexpected profiler or probe diagnostic')
        opened.append(match[1])
    require(len(opened) == len(expected) and set(opened) == expected, 'different profiler files')


def device(path, inventory=None):
    bus = read((inventory or path.parents[1]) / 'hip0')['bus']
    domain, slot, device_id, function = map(lambda part: int(part, 16), re.split('[:.]', bus))
    location = (slot << 8) | (device_id << 3) | function
    agent, = [row for row in table(path, 'agent_info') if row['Agent_Type'] == 'GPU' and
              int(row['Domain']) == domain and int(row['Location_Id']) == location]
    require(agent['Name'] == 'gfx1201' and agent['Cu_Count'] == '64', 'agent')
    if inventory is None:
        require('9070 XT' in agent['Product_Name'], 'product')
    else:
        card = read(inventory / 'preflight.json')['binding']['devices']['0']
        require(card['bus_sha256'] == sha(bus.encode()) and card['pci']['device'] == '0x7550' and
                card['pci']['revision'] == '0xc0' and card['pci']['vendor'] == '0x1002', 'profiler PCI binding')
    return 'Agent ' + agent['Node_Id']


def joined(path, report, reader, inventory=None):
    agent = device(path, inventory)
    pid = str(report['pid'])
    calls = table(path, 'hip_api_trace')
    api = {row['Correlation_Id']: row for row in calls}
    require(len(api) == len(calls) and {row['Process_Id'] for row in calls} == {pid}, 'ambiguous HIP API trace')
    traces = sorted(table(path, 'kernel_trace'), key=lambda row: int(row['Dispatch_Id']))
    sequence = [row['Correlation_Id'] for row in traces]
    expected = sorted((row for row in calls if row['Function'] in FUNCTIONS), key=lambda row: int(row['Start_Timestamp']))
    require(sequence == [row['Correlation_Id'] for row in expected] and
            [row['Function'] for row in expected] == SEQUENCE, 'unexplained dispatch or missing launch')
    metrics = report['metrics']
    pmc = table(path, 'counter_collection')
    panel = {row['Dispatch_Id']: row['Correlation_Id'] for row in traces}
    require(len(panel) == len(traces) and len(pmc) == len(traces) * len(metrics) and all(
        row['Process_Id'] == pid and row['Correlation_Id'] == panel[row['Dispatch_Id']]
        and api[row['Correlation_Id']]['Thread_Id'] == row['Thread_Id'] for row in pmc), 'counter correlation')
    rows = sorted(reader.csv_rows(path / 'run_counter_collection.csv.gz', metrics), key=lambda row: row['id'])
    gemms = []
    for index, (item, trace) in enumerate(zip(rows, traces, strict=True)):
        require(item['id'] == index + 1 == int(trace['Dispatch_Id']) and item['agent'] == trace['Agent_Id'] == agent
                and item['queue'] == int(trace['Queue_Id']) and item['kernel'] == int(trace['Kernel_Id'])
                and item['start'] == int(trace['Start_Timestamp']) and item['end'] == int(trace['End_Timestamp'])
                and item['width'] == int(trace['Workgroup_Size_X'])
                and item['width'] * item['groups'] == int(trace['Grid_Size_X'])
                and all(trace[f'{dimension}_Size_{axis}'] == '1' for dimension in ('Workgroup', 'Grid')
                        for axis in 'YZ'), 'different kernel/counter trace')
        if SEQUENCE[index] == LAUNCH:
            gemms.append(item)
    require([item['id'] for item in gemms] == list(range(5, 1524, 2)), 'incomplete dispatch map')
    reader.meter.validate_order(gemms)
    return gemms


def packets(case, phase, rows):
    arms = [arm for _ in range(4) for arm in range(5) for _ in range(2)]
    arms.extend(arm for _, _, arm in wire.slots(case, phase) for _ in range(5))
    kernels = {}
    for arm, row in zip(arms, rows, strict=True):
        role = 'shadow' if arm in (2, 3, 4) else 'release'
        require((row['groups'], row['width']) == (case['grid'], case['threads']) and
                kernels.setdefault(role, row['kernel']) == row['kernel'], 'geometry or module identity')
    require(len(set(kernels.values())) == 2, 'ambiguous image')


def check(tag, reader):
    coverage, invalid = {}, []

    def convert(path, report, case, output):
        diagnostic(path)
        output.with_suffix('.stderr').write_bytes(b'')
        rows = joined(path, report, reader)
        packets(case, report['phase'], rows)
        metrics = report['metrics']
        values = [dict(zip(metrics, row['counts'], strict=True)) for row in rows]
        raw = ''.join(json.dumps(dict(ordinal=ordinal, counters=counts), sort_keys=True) + '\n'
                      for ordinal, counts in enumerate(values, 1)).encode()
        output.write_bytes(raw)
        key = report['phase'] + '/' + report['case']
        coverage[key] = dict(dispatches=len(rows), sha256=sha(raw),
                             nonzero={name: sum(item[name] > 0 for item in values) for name in metrics})
        if any(count == 0 for count in coverage[key]['nonzero'].values()):
            invalid.append(key + ': silent event')
        if 'SQ_WAVES' in metrics:
            waves = case['grid'] * case['threads'] // 32
            mismatches = Counter(item['SQ_WAVES'] for item in values if item['SQ_WAVES'] != waves)
            if mismatches:
                coverage[key].update(expected_waves=waves, wave_mismatches=sum(mismatches.values()))
                invalid.append(key + ': inconsistent wave count')

    result = audit(tag, convert)
    result.update(coverage=coverage, failures=invalid, admitted=not invalid,
                  dispatch_id='2 * ordinal + 3, 1 <= ordinal <= 760; joined by API correlation')
    if invalid:
        del result['score']
    return result


if __name__ == '__main__':
    sys.path.append(str(DATA / 'snap3/add11/polymorphic-tensile/tools'))
    from add11 import reader

    print(encode(check(sys.argv[1], reader)).decode(), end='')
