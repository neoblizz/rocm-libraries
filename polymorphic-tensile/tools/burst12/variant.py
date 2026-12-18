"""Usage: tools/gfx1201_10/cpu.sh -m burst12.variant roster|jobs; masked -m burst12.variant forecast (C10)."""

from collections import Counter
from math import ceil, log
from statistics import median, stdev
import sys

import numpy as np

from burst12 import controls
from cpu11 import contrast, evaluate, resolution, wire
from eval11 import local_history as history, shadow
from graph_core import wgm_tile
from graph_origami.evidence import ROOT, encode, parse, require, sha
from perfwave9.panel import compact


PUBLIC = controls.PUBLIC
WGM = dict(N=8, B=1, G=2, H=4, J=1, U=8)
PAIRS = ('J/G', 'J/H')
PRIMARY = dict(pairs=list(PAIRS), methods=['total'], references=['zero', 'issue'], draws=10000, seed=1201202,
               minimum=32, controls=['U/N', 'J/B'], criterion='C10 all four paired 95% upper bounds < 0 and nulls clear')


def permutations(case):
    height, width, _ = case['mt']
    tiles = ceil(case['M'] / height), ceil(case['N'] / width)
    require(tiles[0] * tiles[1] == case['grid'], 'inconsistent geometry')
    paths = {value: [wgm_tile(index, *tiles, value) for index in range(case['grid'])] for value in (8, 4, 2, 1)}
    require(all(len(set(path)) == case['grid'] and sorted(path) == sorted(paths[1]) for path in paths.values()),
            'not a permutation')
    return {str(value): sha(encode(path)) for value, path in paths.items()}


def draw():
    from burst12 import panel

    support = parse(shadow.peer('support.json'))
    raw, paths = shadow.peer('supply.jsonl'), shadow.peer('paths.jsonl')
    require(sha(raw) == support['roster_sha256'] and sha(paths) == support['paths_sha256'], 'W support changed')
    directory, blocked, digest = shadow.closure(shadow.controls(support), support)
    _, prior, _, _ = panel.inputs('w')
    history.include(blocked, history.keys(prior.values(), directory))
    history.prior.expand(blocked, directory)
    proofs = {row['index']: row for row in map(parse, paths.splitlines())}
    initial = history.summary(blocked)
    require(len(proofs) == 439 and len(raw.splitlines()) == 837, 'basis')
    selected, schedules, cuts = [], {}, Counter()
    for row in sorted(map(parse, raw.splitlines()), key=lambda item: sha(('burst12-v1:' + item['id']).encode())):
        identity = history.identity(row, directory)
        if any(identity[key] in blocked[key] for key in history.AXES):
            cuts['closure'] += 1
            continue
        paths = permutations(row)
        if len(set(paths.values())) != 4:
            cuts['order_collision'] += 1
            continue
        proof = proofs[row['index']]
        require(row['index'] == row['solution_index'] and row['cohort'] == 'single' and row['starts'] == 1
                and proof['valu_slots'] == 33 and proof['code'] == row['code'] and row['budget'] in ('short', 'original')
                and proof['image'] == support['images'][row['file']]['shadow'], 'not W1 preflight')
        history.check([row], directory, blocked)
        history.include(blocked, history.keys([row], directory))
        history.prior.expand(blocked, directory)
        selected.append(row)
        schedules[row['id']] = paths
        if len(selected) == 48:
            break
    require(len(selected) and all(len(values) == len(selected) for values in history.keys(selected, directory).values()),
            'insufficient distinct launches')
    jobs = [job(row) for row in selected]
    return dict(schema='burst12/v1', history=digest, support=sha(shadow.peer('support.json')),
                order='SHA-256(burst12-v1: + id)', initial=initial, cuts=cuts, permutations=schedules,
                wire_seed=wire.SEED, primary=PRIMARY, WGM=WGM, n=len(selected), rows=selected,
                jobs_sha256=sha(compact(jobs)), repeat=[row['id'] for row in selected])


def job(case):
    streams = {}
    for phase in ('gate', *wire.EVENTS):
        argv, raw = wire.launch(case, wire.design(case), None, phase in wire.EVENTS)
        header, *lines = raw.decode().splitlines()
        require([line.split()[0] for line in lines] == list(wire.ARMS) and all(line.endswith(' - -') for line in lines),
                'non-native arm')
        streams[phase] = '\n'.join([header, *lines, ' '.join(map(str, wire.order(case, phase))), ''])
    return dict(id=case['id'], argv=argv[1:], image='-', stdin=streams,
                order={phase: wire.order(case, phase) for phase in streams})


def inputs():
    frame = parse((PUBLIC / 'v-roster.json').read_bytes())
    cases = {row['id']: row for row in frame['rows']}
    jobs = [job(row) for row in cases.values()]
    require(0 < len(cases) == frame['n'] <= 48 and frame['repeat'] == list(cases) and frame['primary'] == PRIMARY
            and frame['WGM'] == WGM and frame['jobs_sha256'] == sha(compact(jobs)), 'C10 registration')
    paths = {row['index']: row for row in map(parse, shadow.peer('paths.jsonl').splitlines())}
    return frame, cases, {case['index']: paths[case['index']] for case in cases.values()}, jobs


def artifacts(gpu):
    folder, record = controls.inventory('r12-variant2')
    require(record['node_sha256'] == gpu['node_sha256'] and record['cpu_only'] and not record['returncode'], 'build')
    files = {name: digest for digest, name in (line.split() for line in (folder / 'variant.sha256').read_text().splitlines())}
    source = (folder / 'events.cpp').read_bytes()
    header = (folder / 'staging.hpp').read_bytes()
    original = (controls.DATA / 'jobs/r12-variant/out/events.cpp').read_bytes()
    require(len(files) == 4 and files['variant2/events.cpp'] == sha(source) == sha(original) and b'0x08010002, 0x08010004' in source
            and b'trials[2]' not in source and b'arm >= 2' not in source and b'!trial.module' in source
            and files['variant2/staging.hpp'] == sha(header) and b'hipModuleLoad' not in header
            and b'require(filename == "-" && image == "-", "unrequested module")' in header
            and files['stage/variant2.sh'] == sha((ROOT / 'tools/burst12/variant.sh').read_bytes()), 'variant compile')
    files['jobs/r12-variant2/receipt.json'] = sha((folder / 'receipt.json').read_bytes())
    return files


def receive(case, phase, stdout, stderr):
    timed = phase in wire.EVENTS
    require((timed or phase == 'gate') and stdout.endswith(b'\nEND\n'), 'missing V end')
    header, separator, continuation = stdout[:-4].partition(b'SLOT ')
    rows = wire.BIND.findall(header)
    require(len(rows) == 5, 'missing native bindings')
    natural = bytes.fromhex(rows[0][-1].decode())
    design = wire.design(case)
    digests = {}
    for index, (row, tag) in enumerate(zip(rows, wire.ARMS, strict=True)):
        number, grid, threads, image, payload = row
        require(int(number) == index and int(threads) == case['threads'] and int(grid) == case['grid'] * int(threads)
                and image == b'-', 'geometry or module substitution')
        raw = bytes.fromhex(payload.decode())
        wire.packet(case, dict(design, traversal=0x08010000 | WGM[tag]), tag, payload.decode())
        require(raw == natural[:8] + bytes([WGM[tag]]) + natural[9:], 'changed non-WGM field')
        digests[tag] = sha(raw)
    canonical = wire.BIND.sub(lambda match: b' '.join([b'BIND', *match.groups()[:3], b'-', rows[0][-1]]), header)
    lines = (separator + continuation).splitlines(keepends=True)
    require(len(lines) == (len(wire.SLOTS) if timed else 0), 'incomplete event blocks')
    if timed:
        for line, observed, nominal in zip(lines, wire.slots(case, phase), wire.SLOTS, strict=True):
            prefix = b'SLOT %d %d %d ' % observed
            require(line.startswith(prefix), 'event permutation')
            canonical += (b'SLOT %d %d %d ' % nominal) + line[len(prefix):]
    verdict = wire.decode(case, design, None, canonical + b'END\n', stderr, timed)
    require(all(all(results[tag] == results['N'] for tag in wire.ARMS) for results in verdict['gates'].values()),
            'different D hashes')
    verdict.pop('images')
    verdict.pop('normalized')
    return dict(id=case['id'], uid=case['uid'], index=case['index'], phase=phase, image='-', packets=digests,
                header=header.decode(), transcript=sha(stdout + b'\nSTDERR\n' + stderr), **verdict)


def prices():
    from burst12 import panel
    from cpu11 import forecast as model
    from gfx1201_10.predict import endpoint
    from graph_core import correctness

    frame, cases, proofs, jobs = inputs()
    gates, records = panel.replay('v', 'gate')
    require(encode(gates) == (PUBLIC / 'v-gates.json').read_bytes() and frame == parse(encode(draw())), 'unverified V draw')
    basis = model.forecasts(list(cases.values()), proofs)
    graph = parse(model.verified(model.GRAPH, model.supply.BASE))
    tables = parse(model.verified(model.support.SINGLE / 'inventory.json', model.supply.BASE))['tables']
    solutions = {}
    for name in sorted({case['file'] for case in cases.values()}):
        solutions.update(model.unique((item['index'], item) for item in model.read(model.LIB / tables[name]['release'])['solutions']))
    rows = {}
    for (key, case), original, command in zip(cases.items(), basis, jobs, strict=True):
        solution = solutions[case['index']]
        kernel = model.local_kernel(solution)
        require(key == original['id'] and original['dependent_cycles'] == 462 * ceil(case['grid'] / original['resident'])
                and original['setup_cycles'] == max(original['issue_cycles'], original['dependent_cycles']), 'W1 setup')
        paths = frame['permutations'][key]
        require(original['dispatch_sha256'] == [paths['8'], paths['1']], 'W1 permutation')
        arms = {tag: original['arms'][tag] for tag in ('N', 'B', 'U', 'J')}
        traces = {'1': original['graph_trace']}
        for tag in ('G', 'H'):
            value = WGM[tag]
            before, after, _, trace = model.backend.close(kernel, model.regime(case), '', f'set(WorkGroupMapping={value})',
                                                         graph, revision=model.NATIVE)
            require(before['WGM'] == 8 and after['WGM'] == value and model.backend.resolved_stagger(after) == 0
                    and all(before[field] == after[field] for field in ('MT0', 'MT1', 'DU', 'PGR', 'GA', 'GSU', 'SU',
                                                                      'shift', 'mapping', 'occupancy')),
                    'not just WGM')
            verdict = correctness(after)
            require(verdict['ROW_UNIFORM'] and verdict['COL_UNIFORM'] and verdict['ACCUMULATION'] == 'single', 'not USO')
            priced = endpoint(kernel, after)
            spec = model.backend.arguments(kernel, after)
            api = model.backend.binding(model.NATIVE)
            args = model.backend.native(spec, revision=model.NATIVE)
            launch, flags = model.extensions.resolved_launch(after, kernel)
            options = model.extensions.options(api, launch, 'traffic')
            traffic = api.estimate_with_mechanisms(*args, options)
            observations = model.extensions.observations(traffic, after, 'traffic', launch)
            require(not flags and priced['grid'] == case['grid'] and launch['mapping']['wgm'] == value
                    and observations['resident_workers'] == original['resident']
                    and observations['l2_read_bytes'] == sum(original['requested'])
                    and priced['cycles']['stock'] == arms['N']['cycles']['stock'], 'changed live grid or work')
            cycles = dict(stock=priced['cycles']['stock'], traffic=priced['cycles']['traffic'],
                          issue=priced['cycles']['stock'] + original['issue_cycles'],
                          total=priced['cycles']['traffic'] + original['setup_cycles'])
            arms[tag] = dict(traversal=0x08010000 | value, word=case['words'][0], axes=['rows', 'cols'], order=value,
                             positive=True, cycles=cycles, valu_slots=33, traffic=priced['traffic'],
                             input_sha256=priced['input_sha256'])
            traces[str(value)] = [edge for edge, _ in trace]
        predictions = {pair: model.transition(arms, pair, model.METHODS) for pair in wire.PAIRS}
        for prediction in predictions.values():
            prediction['delta_cycles']['zero'] = 0
        require(all(not any(predictions[pair]['log_ratio'].values()) for pair in ('U/N', 'J/B'))
                and predictions['B/N']['log_ratio'] == original['contrasts']['B/N']['log_ratio'], 'not the W1 baseline')
        rows[key] = dict(id=key, index=case['index'], uid=case['uid'], code=case['code'], arms=arms, contrasts=predictions,
                         command_sha256=sha(encode(command)), packets=records['gate'][key]['packets'], traces=traces,
                         resident=original['resident'], issue=original['issue_cycles'], dependent=original['dependent_cycles'],
                         positive_setup=original['setup_cycles'], dispatch_sha256=paths)
    return dict(rows=rows, method='W1 on native orders, positive iff WGM > 1', primary=PRIMARY,
                roster=sha(encode(frame)), gates=sha(encode(gates)))


def null(logs, noise):
    absolute = [median(map(abs, values)) for values in logs]
    paired = median(abs(left - right) for left, right in zip(*logs, strict=True))
    signed = abs(median(logs[0]) - median(logs[1]))
    limits = resolution.LIMITS
    passed = (max(absolute) <= limits['median_absolute_log_per_pass_at_most']
              and paired <= limits['median_absolute_paired_log_gap_at_most']
              and signed <= limits['absolute_gap_of_signed_panel_medians_at_most']
              and max(noise) <= limits['median_within_body_block_sample_sd_per_pass_at_most'])
    return dict(median_abs_log=absolute, median_abs_paired_gap=paired, signed_median_gap=signed,
                median_block_sample_sd=noise, passed=passed)


def score(cases, predictions, records, passes):
    count = len(cases)
    require(count and all(sample.keys() == cases.keys() for sample in passes) and predictions.keys() == cases.keys(),
            'incomplete V passes')
    draws = np.random.default_rng(PRIMARY['seed']).integers(count, size=(PRIMARY['draws'], count))
    controls, scores = {}, {}
    for pair in wire.PAIRS:
        logs = [[sample[key]['deltas'][pair]['log_ratio'] for key in cases] for sample in passes]
        if pair in PRIMARY['controls']:
            noise = [median(stdev(contrast.mirrors(case, phase, map(log, records[phase][key]['event_us']))[2][pair])
                            for key, case in cases.items()) for phase in wire.EVENTS]
            controls[pair] = null(logs, noise)
        observed = np.array(logs[0])
        forecasts = {method: [predictions[key]['contrasts'][pair]['log_ratio'][method] for key in cases]
                     for method in ('zero', 'issue', 'total')}
        statistics = dict(median_log=[median(values) for values in logs],
                          median_predicted_log={name: median(values) for name, values in forecasts.items()},
                          median_abs_log_error={name: median(abs(observed - values)).item()
                                                for name, values in forecasts.items()})
        if pair in PAIRS:
            statistics['tests'] = {name: evaluate.paired_gap(observed, forecasts['total'], forecasts[name], draws)
                                   for name in PRIMARY['references']}
        scores[pair] = statistics
    eligible = count >= PRIMARY['minimum'] and all(report['passed'] for report in controls.values())
    passed = eligible and all(test['passed'] for pair in PAIRS for test in scores[pair]['tests'].values())
    return dict(n=count, decision=PRIMARY, nulls=controls, scores=scores, eligible=eligible, joint_transfer=passed)


if __name__ == '__main__':
    action = sys.argv[1]
    if action == 'roster':
        sys.stdout.buffer.write(encode(draw()))
    elif action == 'jobs':
        sys.stdout.buffer.write(compact(inputs()[-1]))
    elif action == 'forecast':
        sys.stdout.buffer.write(encode(prices()))
    else:
        raise ValueError(action)
