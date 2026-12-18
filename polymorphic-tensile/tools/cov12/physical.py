#!/usr/bin/env python3
"""Usage: git fetch origin; tools/cover11/cpu.sh python3 -B -m cov12.physical [--write]. X1 F, not registration."""

import argparse
from collections import Counter, defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory

from cover11 import coverage, inventory, wire
from eval10 import library, panel, strata
from eval12 import census, history, plan, preflight, screen
from graph_origami.evidence import ROOT, encode, git, parse, require, sha, verified
from model12 import pricing
from perfwave9 import inline
from perfwave9.panel import compact, save, uid_number
from sk11 import fresh

from cov12 import census as residual, history as exclusions, supply


OUT = residual.OUT / 'supply-x1f.json'
EDIT = ROOT / 'graph/edits/codex-cov12-x1f.json'
RULE = ROOT / 'graph/edits/codex-cov12-x1f-rule.json'
PIN = '4f8659fc5d8'


def above_cap(shape, parent, denied):
    reason, row = inventory.candidate(shape, parent, denied)
    if reason != 'allocation_bound':
        return ('ordinary' if row is not None else reason), None
    rows, cols, batch, depth = shape
    require(batch == 1 and 4 * ((rows + cols) * depth + rows * cols) > library.LIMITS['allocation'],
            'not an allocation-only candidate')
    reason, row = strata.candidate(shape, parent, denied)
    if row is None:
        return 'physical:' + reason, None
    parts = max(row['natural'], row['parts'])
    if row['ga'] == 3 and row['tiles'] * parent['sync_per_wg'] > 409600 * 16:
        return 'synchronizer_capacity', None
    if parts not in ((2,) if row['ga'] == 2 else (2, 4, 8)):
        return 'outside_frozen_split_counts', None
    refusal = inline.refusal(row, parts)
    if refusal:
        return refusal, None
    row['cell']['dtypeB'] = parent['dtypeB']
    row.update(scale_ab=parent['scale_ab'], scale_cd=parent['scale_cd'],
               band='/'.join([parent['dtype'], parent['dtypeB'], parent['out'], row['layout']]))
    return 'physical', row


def scan(manifests, blocked, entries):
    aliases = screen.components(entries)
    codes = {body: code for _, _, body, code in entries}
    expected = parse(verified(history.path('x1', 'census.json'), residual.EVAL))['files']
    ordinary, files, options = set(), {}, defaultdict(list)
    for job in census.tables('x1', manifests):
        file, header, items, keys = census.read('x1', job, manifests)
        require(file not in files and header['source'] == expected[file]['source'] and
                header['table'] == expected[file]['table'], 'changed or repeated X1 table')
        guards = {index: inventory.schedule(parent, blocked) for index, parent in items.items()}
        groups = {index: aliases[str(uid_number(parent['recipe']['uid']))] for index, parent in items.items()}
        counts = Counter()
        for shape, index in keys:
            if guards[index] or shape[2] != 1:
                counts[guards[index] or 'batch'] += 1
                continue
            component = groups[index]
            if component in ordinary:
                counts['ordinary_component'] += 1
                continue
            reason, row = above_cap(shape, items[index], blocked)
            counts[reason] += 1
            if reason == 'ordinary':
                ordinary.add(component)
                options.pop(component, None)
            elif row is not None:
                priority = sha(compact([9421205, file, row['uid'], row['problem']]))
                choices = options[component]
                if len(choices) < 16 or priority < choices[-1][0]:
                    row.update(id='cov12-' + priority[:16], logic_file=file, code=codes[row['body']], wire='x1',
                               stratum='X1-F')
                    row['noise_cell'] = panel.category(row)
                    require(fresh.fresh(row, blocked), 'unclosed code alias')
                    choices.append((priority, row))
                    choices.sort(key=lambda choice: choice[0])
                    del choices[16:]
        require(sum(counts.values()) == len(keys) == expected[file]['keys'], 'lost source keys')
        files[file] = dict(source=header['source'], table=header['table'], keys=len(keys), first=counts,
                           **residual.partition(file))
    require(files.keys() == expected.keys() and ordinary.isdisjoint(options), 'incomplete X1 partition')
    selected = choose(options)
    return files, selected, dict(ordinary_components=len(ordinary), extra_components=len(options),
                                 preflight=len(selected), selected_sha256=sha(compact(selected)))


def choose(options):
    """Before D27, take one per component, scarce first, avoiding repeated problems on either side."""
    selected, problems = [], set()
    for group in sorted(options, key=lambda key: (len(options[key]), options[key][0][0])):
        for _, row in options[group]:
            if row['problem'] not in problems:
                selected.append(row)
                problems.add(row['problem'])
                break
    return selected


def validate(manifests, files, leads):
    original = parse(verified('graph/eval11/l4-plan.json', residual.EVAL))['releases']
    executable, receipt = preflight.probe('x1')
    grouped, selected, kernels = defaultdict(list), [], {}
    for row in leads:
        grouped[row['logic_file']].append(row)
    with TemporaryDirectory() as directory:
        for job in census.tables('x1', manifests):
            name, folder, prefix = job
            file = 'gfx942/GridBased/' + original[name]['tables'][prefix]['file']
            batch = grouped.pop(file, [])
            if not batch:
                continue
            actual, header, items, _ = census.read('x1', job, manifests)
            require(actual == file and header == original[name]['tables'][prefix], 'not the exposed X1 release')
            link = Path(directory) / name
            if not link.exists():
                link.symlink_to(folder, target_is_directory=True)
            candidates = {row['uid']: items[row['index']] for row in batch}
            survivors, record = preflight.eligible(dict(rows=batch, kernels=candidates), 'x1', executable, directory)
            files[file].update(d27=record, candidates=len(batch), accepted=len(survivors))
            for row in survivors:
                kernel = candidates[row['uid']]
                method = pricing.default(row, kernel, abi='abi1', power_cap_w=750, cus=304)
                require(method == ('Fp8' if row['ga'] == 3 else 'F0'), 'no P1 on a surviving packet')
                kernels[row['uid']] = kernel
                selected.append(row)
    require(not grouped and len(kernels) == len(selected) and selected, 'missing predicate or repeated UID')
    frame = dict(cohort='X1-F', extension='x1', abi='abi1', rows=selected, kernels=kernels,
                 releases={row['release']: original[row['release']] for row in selected})
    raw, build, tasks = plan.serialize(frame, 'x1', False)
    packets = wire.bind(frame, raw.decode('ascii'))
    require(all(sha(compact(arms)) == tasks[case]['packets_sha256'] for case, arms in packets.items()),
            'different packet serialization')
    return selected, dict(selector=receipt, build=build, packet_hashes={case: task['packets_sha256']
                                                                        for case, task in tasks.items()})


def before_d27(tips):
    blocked, entries, manifests, proof = exclusions.closure(tips)
    prior = {}
    for name in ('x4e', 'x4p'):
        raw = verified(supply.path(name), PIN)
        prior[name] = sha(raw)
        fresh.include(blocked, parse(raw)['rows'])
    fresh.close(blocked, entries)
    proof['also_protect'] = prior
    proof['expanded'] = history.digest({key: blocked[key] for key in fresh.packets.KEYS})
    receipt = parse(verified(history.ARTIFACT, residual.EVAL))
    exposed = verified('graph/cover11/x1-exclusions.json', residual.EVAL)
    require(sha(exposed) == receipt['prior']['proofs']['x1'] and parse(exposed)['releases'] == manifests['x1'],
            'different scalar ABI closure')
    gates = sorted((ROOT / 'graph/cover11').glob('x1?-gate.json'))
    require(len(gates) == 5, 'incomplete scalar proof set')
    gate_inputs = {}
    for gate in gates:
        source = gate.name.removesuffix('gate.json')
        rows = parse(verified(gate.with_name(source + 'plan.json'), residual.EVAL))['rows']
        jobs = parse(verified(gate.with_name(source + 'jobs.json'), residual.EVAL))
        coverage.check_gate(rows, parse(verified(gate, residual.EVAL)), jobs)
        gate_inputs[gate.name] = sha(gate.read_bytes())
    files, eligible, counts = scan(manifests['x1'], blocked, entries)
    rule = dict(schema='cov12/input/1', id='codex-cov12-x1f-rule', regime='X1 F, 304 CU, 750 W, batch=1, USO=1',
                ops=['require an allocation-bound X1 key on a non-L component', 'test the same incumbent GSU edit'],
                nodes=['GlobalSplitU', 'GRID_FILL', 'WORKSPACE', 'TIME'], structural_changes=[],
                edges=['perf:SummationSplit->GRID_FILL', 'perf:GRID_FILL->TIME'],
                graph_path='GSU -> grid fill and warm reuse -> P1 GA2 F0 / GA3 Fp8 -> TIME',
                predicted_delta='Origami(T) - Origami(S) after sweep registration and live gate', measured_delta=None,
                order='Sorted releases and deterministic table order. Keep the first 16 distinct candidate IDs by '
                      'SHA256(compact([9421205,file,uid,problem])). Fewest retained options then smallest digest. '
                      'One per component and problem, skip occupied problems. No redraw after D27.',
                guards=['cover11.inventory.schedule (including zero A/B hints)', 'batch=1',
                        'cover11.inventory.candidate == allocation_bound', 'eval10.strata.candidate',
                        'GA3 synchronizer capacity', 'GA2 1/2; GA3 1/2/4/8', 'perfwave9.inline.refusal',
                        'remove every ordinary component, E4 including quarantine and LK, SG2, proofs, controls, '
                        'sweep plans, C3 supply; UID, symbol, padded and stripped text closure, problem'],
                evidence=dict(closure=proof, counts=counts, files=sha(compact(files)), eval=residual.EVAL,
                              model=residual.MODEL, gates=gate_inputs, abi=sha(exposed), catalog=receipt['catalog'],
                              builder={name: sha((ROOT / 'tools/cov12' / name).read_bytes()) for name in
                                       ('census.py', 'history.py', 'physical.py')}))
    return rule, blocked, entries, manifests['x1'], files, eligible


def build():
    branch = 'origin/pt/codex-cov12'
    raw = verified(RULE, branch)
    key = str(RULE.relative_to(ROOT.parent))
    book = parse(git('show', branch + ':polymorphic-tensile/orchestration/ledger/frozen.json'))
    require(book[key]['sha256'] == sha(raw), 'push the C5 decision rule before CPU D27')
    rule, blocked, entries, manifests, files, eligible = before_d27(parse(raw)['evidence']['closure']['tips'])
    require(encode(rule) == raw, 'changed closure, code or pre-D27 input')
    proof, counts = rule['evidence']['closure'], rule['evidence']['counts']
    rows, binding = validate(manifests, files, eligible)
    proof['joint'] = history.check(rows, blocked, entries)
    batches, shards = {}, {}
    for suffix in ('p', 's'):
        owner = 'codex-sweep12' + suffix
        group = [row for row in rows if files[row['logic_file']]['owner'] == owner]
        filename = 'x1f-' + suffix + '.json'
        shards[filename] = compact(group)
        batches[owner] = dict(file=filename, sha256=sha(shards[filename]), pairs=len(group),
                              files=len({row['logic_file'] for row in group}), cells=Counter(map(panel.category, group)))
    counts.update(accepted=len(rows), files=len({row['logic_file'] for row in rows}), new_files=0)
    inputs = dict(eval=residual.EVAL, model=residual.MODEL, x1_abi=rule['evidence']['abi'], rule=sha(raw),
                  catalog=rule['evidence']['catalog'], exposed_gates=rule['evidence']['gates'],
                  x1_census=sha(verified(history.path('x1', 'census.json'), residual.EVAL)),
                  original=sha(verified('graph/eval11/l4-plan.json', residual.EVAL)),
                  builder={name: sha((ROOT / 'tools/cov12' / name).read_bytes()) for name in
                           ('census.py', 'history.py', 'physical.py')},
                  policy=sha(verified('graph/pricing/mi300x.json', residual.MODEL)))
    document = dict(schema='cov12/physical/1', extension='x1', abi='abi1', registration=False, files=files,
                    closure=proof, inputs=inputs, counts=counts, batches=batches, **binding,
                    design='X1 ordinary component exclusion. Lowest 16 SHA256([9421205,file,uid,problem]) per '
                           'component then fewest options, lowest hash, skip used problems; no redraw after D27.',
                    scope='F-envelope only, not new files. Reclose D18 and live gate before forecast or timing.')
    return document, shards


def edit(document):
    return dict(schema='cov12/binding/1', id='codex-cov12-x1f', regime='gfx942 304 CU, 750 W, X1 F envelope, batch=1',
                ops=['lift L allocation guard only to F physical checks', 'same incumbent GSU addition or removal'],
                structural_changes=[], nodes=['GlobalSplitU', 'GRID_FILL', 'WORKSPACE', 'TIME'],
                edges=['perf:SummationSplit->GRID_FILL', 'perf:GRID_FILL->TIME'],
                graph_path='USO=1 -> GSU -> grid fill and warm reuse -> pressure clock / native reduction -> TIME',
                predicted_delta=dict(GA2='F0', GA3='Fp8', delta='Origami(T) - Origami(S)',
                                     percent='100 * (T/S-1)', comparators=['F0', 'zero'],
                                     numeric='sweep freeze after registration and live gates'), measured_delta=None,
                evidence=dict(supply=str(OUT.relative_to(ROOT)), sha256=sha(compact(document)),
                              inputs=document['inputs'], batches=document['batches'], sweep_inputs='identities only'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--prepare', action='store_true', help='emit the immutable pre-D27 input receipt only')
    args = parser.parse_args()
    if args.prepare:
        require(args.write, '--prepare requires --write')
        record = before_d27(exclusions.tips())[0]
        save(RULE, encode(record), True)
        print(sha(encode(record)), record['evidence']['counts'])
        raise SystemExit(0)
    result, batches = build()
    for filename, data in batches.items():
        save(OUT.with_name(filename), data, args.write)
    save(OUT, compact(result), args.write)
    save(EDIT, encode(edit(result)), args.write)
    print(sha(compact(result)), result['batches'])
