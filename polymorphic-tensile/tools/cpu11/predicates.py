"""Usage: tools/cpu11/predicates.sh --write|--check. W5 necessary checks, no selection or launch."""

import argparse
from collections import Counter
from pathlib import Path
import subprocess

from codex_review_library import read
from cpu11 import forecast, supply, support, w2
from detaxis.packet import uid_number
from gfx1201_9 import panel
from graph_origami.evidence import ROOT, encode, parse, publish, require, sha, unique, verified


OUT = supply.OUT / 'w-predicates.json'
XCC = 'WorkgroupMappingXCCCheck'
AXES = {'BoundSizeMultiple': 'K', 'Free0SizeMultiple': 'M', 'Free1SizeMultiple': 'N'}


def inspect(case, solution, line):
    key, index, uid, name, hardware, task, *terms = line.split()
    require(key == case['id'] and int(index) == solution['index'] == case['solution_index'] and
            int(uid) == solution['solutionUid'] == uid_number(case['uid']) and name == solution['kernelName'] and
            sha(name.encode()) == case['symbol'], 'wrong W incumbent')
    tree = solution['problemPredicate']
    require(tree['type'] == 'And' and hardware in ('0', '1') and task in ('0', '1'), 'wrong W predicate tree')
    failed = [label for label, flag in [('hardware', hardware), ('task', task)] if flag == '0']
    names = []
    for term, result in zip(tree['value'], terms, strict=True):
        kind, flag = result.split(':')
        require(kind == term['type'], 'different predicate or order: ' + kind + ' vs ' + term['type'])
        names.append(kind)
        if kind == XCC:
            require(flag == 'positive_count' and term['value'] == [1, -1], 'unknown XCC rule')
            continue
        require(flag in ('0', '1'), 'missing native evaluation')
        if kind in AXES:
            divisor = term['value']
            require(isinstance(divisor, int) and not isinstance(divisor, bool) and divisor > 0 and
                    term['index'] in (-1, 0) and (flag == '1') == (case[AXES[kind]] % divisor == 0),
                    'multiple disagreement')
        if flag == '0':
            failed.append(kind)
    require(names.count(XCC) == 1, 'missing XCC predicate')
    return names, failed


def replay(binary, cases, tables):
    records, selectors, fields, lines = {}, {}, [], []
    for file in sorted({case['file'] for case in cases}):
        proof = tables[file]
        path = panel.LIB / proof['release']
        data = read(path)
        row, = data['library']['rows']
        require(row['predicate']['type'] == 'GridBasedMatching', 'not W GridBased')
        records[file] = unique((item['index'], item) for item in data['solutions'])
        selectors[file] = unique((tuple(item['key']), item['index']) for item in row['library']['table'])
    for case in cases:
        file = case['file']
        shape = (case['M'], case['N'], 1, case['K'])
        index = selectors[file][shape]
        solution = records[file][index]
        require(case['solution_index'] == index and case['dtype'] in ('bf16', 'f16') and
                case['dest'] in ('f32', case['dtype']) and case['layout'] in ('NN', 'NT', 'TN', 'TT'), 'wrong key')
        fields.append([case['id'], file, shape, index, *[solution[key + 'Predicate']
                       for key in ('problem', 'hardware', 'task')]])
        lines.append(' '.join(map(str, [case['id'], tables[file]['release'], *shape[:2], shape[-1],
                                        case['layout'], case['dtype'], case['dest'], index])))
    request = ('\n'.join(lines) + '\n').encode()
    output = subprocess.check_output([binary, panel.LIB], input=request)
    counts, conflicts = Counter(), {}
    for case, line in zip(cases, output.decode().splitlines(), strict=True):
        names, failed = inspect(case, records[case['file']][case['solution_index']], line)
        counts.update(names)
        if failed:
            conflicts[case['id']] = failed
    return dict(keys=len(cases), tables=len(records), serialized_sha256=sha(encode(fields)),
                input_sha256=sha(request), output_sha256=sha(output), checked=counts, conflicts=conflicts)


def report(binary):
    device = Path('/dev/dxg')
    require(not device.exists() or device.samefile('/dev/null'), 'hide GPU during W5')
    pilot, controls, _ = w2.inputs()
    host = 'tensilelite/libtensilelite-host.so'
    digest = sha((panel.BUILD / host).read_bytes())
    links = subprocess.check_output(['ldd', '-r', binary], text=True)
    require(digest == pilot['local']['host'][host] and str(panel.BUILD / host) + '.1 ' in links
            and 'not found' not in links and 'undefined symbol' not in links, 'different release host')
    raw = verified(support.CASES, forecast.WIRE)
    tables = parse(verified(support.SINGLE / 'inventory.json', supply.BASE))['tables']
    require(len(tables) == 12 and all(sha((panel.LIB / item['release']).read_bytes()) == item['release_sha256']
                                      for item in tables.values()), 'changed W table')
    require(sha(raw) == parse(verified(support.SUPPORT, forecast.WIRE))['roster_sha256'], 'different W roster')
    sources = [Path(__file__).with_suffix(extension) for extension in ('.sh', '.cpp', '.py')]
    return dict(schema='cpu11/W5/1', roster_sha256=sha(raw), controls_pin=w2.FREEZE, host_sha256=digest,
                sources={str(path.relative_to(ROOT)): sha(path.read_bytes()) for path in sources},
                tables={key: item['release_sha256'] for key, item in tables.items()},
                controls=replay(binary, list(controls.values()), tables),
                roster=replay(binary, list(map(parse, raw.splitlines())), tables),
                scope='Native mock per problem term except XCC [1,-1] conditional on a positive unit count. '
                      'Hardware and task predicates on mock gfx1201. No selector, live admission or draw.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('binary', type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--write', action='store_true')
    mode.add_argument('--check', action='store_true')
    args = parser.parse_args()
    result = report(args.binary)
    for sample in ('controls', 'roster'):
        record = result[sample]
        print(sample, record['keys'], 'conflicts:', len(record['conflicts']))
    publish(OUT, encode(result), args.write)
