#!/usr/bin/env python3
"""Usage: codex_review_viz3.py TRUSTED_VIEWER_REV [--menus] [--cut] [--mag MAG_REV] — temporary builds from Git."""

import argparse
from base64 import b64encode
from collections import Counter, defaultdict
from contextlib import contextmanager
from hashlib import sha256
from io import BytesIO
import json
import math
from pathlib import Path
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory

from codex_review_corefolds import cell_of, load
from codex_review_graphrows import Snapshot
from codex_review_library import unique
from codex_review_offline3 import inspect
from codex_review_queue import require
from codex_review_vizcases import CALIBRATION, CANONICAL


VIEWER = 'tools/graph_viz'
MODULES = ('graph_core', 'graph_core_records', 'graph_core_ingest', 'feature_enable', 'streamk_corpus',
           'logic_param_stats')
START = '<script id="graph-data" type="application/json">'
END = '</script>'
EXAMPLE = 'example:remove-streamk'
INPUT_PIN = 'a0c34bf1a4879a3a65f3c6199e39fd7324dcf710f608e0805ba7a52fe5c615eb'
EVALUATOR_PIN = '85bd6a92b362d0a7dd9464706941f6ce08a1fbd11934399c6d8044feb44c6762'
MAG_INPUT_PIN = '02db70f0aa286084221c823fb8e7b8381b124a7a026ae7456a04688f7d2cde42'
MAG_EVALUATOR_PIN = '61c1f1ba0f7abad7347a42c94328b5e57d371c35d326a90832730c0ceffcb8d9'
LEGACY_EXAMPLE = '728f3bd6a7c869249c282cef36f1283246425976cfe2316a81e25c27264af090'


@contextmanager
def workspace(snapshot):
    files = ['graph', VIEWER, *(f'tools/{name}.py' for name in MODULES)]
    archive = subprocess.check_output(['git', 'archive', snapshot.rev + ':polymorphic-tensile', *files],
                                      cwd=Path(__file__).resolve().parents[2])
    with TemporaryDirectory() as directory, tarfile.open(fileobj=BytesIO(archive)) as tree:
        require(all(item.isfile() or item.isdir() for item in tree), 'nonregular archive')
        tree.extractall(directory, filter='data')
        yield Path(directory)


def generate(root):
    result = root / 'viewer.html'
    result.unlink(missing_ok=True)
    invocation = [sys.executable, '-B', VIEWER + '/generate.py', '-o', result.name]
    process = subprocess.run(invocation, cwd=root, capture_output=True)
    require(process.returncode == 0 and result.is_file(), ('generator failed', process.returncode))
    return result.read_bytes()


def encode(value):
    return json.dumps(value, sort_keys=True, allow_nan=False, separators=(',', ':'))


def equal(actual, expected, label):
    require(encode(actual) == encode(expected), ('mismatch', label))


def parse(document, root):
    text = document.decode('utf-8', errors='strict')
    require(text.count(START) == 1 and text.count(END) == 2, 'document envelope')
    data = text.split(START, 1)[1].split(END, 1)[0]
    require('<' not in data, 'unsafe markup in payload')
    payload = json.loads(data, object_pairs_hook=unique)
    code = '\n'.join((root / VIEWER / name).read_text() for name in ('diagram.js', 'details.js', 'viewer.js'))
    policy = "script-src 'sha256-" + b64encode(sha256(code.encode()).digest()).decode() + "'"
    require(all(value in text[:text.index('<style>')] for value in
                (policy, "default-src 'none'", "base-uri 'none'", "form-action 'none'", "connect-src 'none'")), 'CSP')
    assessment = inspect(text)
    require(not assessment.issues and assessment.inline == [code], ('offline document', dict(assessment.issues)))
    print('HTML bytes', len(document), 'sha256', sha256(document).hexdigest(), 'one bound script, static flags 0')
    return payload


def bind(root, data, model, *, mag=False):
    folder = root / 'graph'
    files = {'param-graph.json', 'graph-v2.json', 'constants-v2.json', 'edits/codex-graph-recovery.json',
             'eval/folds.json', 'measurements.csv', 'eval/p3_heldout.json'}
    for glob in ('patterns/*.json', 'edits/graph-core-*.json'):
        files.update(str(path.relative_to(folder)) for path in folder.glob(glob))
    hashes = {key: sha256((folder / key).read_bytes()).hexdigest() for key in files}
    inventory = ''.join(f'{hashes[name]}  {name}\n' for name in sorted(files))
    inputs, evaluator = (MAG_INPUT_PIN, MAG_EVALUATOR_PIN) if mag else (INPUT_PIN, EVALUATOR_PIN)
    require(sha256(inventory.encode()).hexdigest() == inputs, 'unexpected graph snapshot')
    require(data['sha256'] == hashes and data['evaluator'] == evaluator ==
            sha256((root / 'tools/graph_core.py').read_bytes()).hexdigest(),
            'source hashes')
    graph = model.Graph(root / CANONICAL, folder / 'param-graph.json')
    base = json.loads((folder / 'param-graph.json').read_bytes(), object_pairs_hook=unique)
    for entry in base['edges']:
        entry['id'] = f"v1:{entry['kind']}:{entry['src']}->{entry['dst']}"
    equal(data['base'], base, 'parameter graph')
    equal(data['graph'], json.loads((root / CANONICAL).read_bytes(), object_pairs_hook=unique), 'overlay')
    codex = json.loads((folder / 'edits/codex-graph-recovery.json').read_bytes(), object_pairs_hook=unique)
    codex['evidence']['join'] = codex['evidence']['join'].replace('raw file:lines', 'raw paths and line numbers')
    equal(data['codex'], codex, 'independent graph')
    patterns = [json.loads(path.read_bytes(), object_pairs_hook=unique) for path in sorted((folder / 'patterns').glob('*.json'))]
    equal(data['patterns'], patterns, 'pattern roster and evidence')
    constants = model.load_constants(root / CALIBRATION)
    equal(data['constants'], constants, 'phase-1 vector')
    require(len(graph.nodes) == 530 and len(graph.edges) == 4231 and len(codex['nodes']) == 33 and
            len(codex['edges']) == 60 and len(patterns) == 15, 'unexpected graph scope')
    print('bound hashes', len(hashes), 'and evaluator; canonical and independent graphs, patterns and constants match')
    return graph, constants


def impact(model, graph, edit):
    aliases = dict(SU='StaggerU', mapping='StaggerUMapping', shift='strideShift', GSU='GlobalSplitU',
                   GSUC='GlobalSplitUCoalesced', prepacked='PREPACKED_WEIGHTS')
    roots = set()
    operations = model.parse_edit(edit)
    for operation, arguments, values in operations:
        if operation in ('add_node', 'remove_node'):
            roots.add(arguments[0])
        elif operation == 'rewire_edge':
            roots.add('StaggerUMapping')
        else:
            require(operation == 'set', 'unknown operation')
            roots.update(aliases.get(key, key) for key in values)
    roots.intersection_update(node['id'] for node in graph.v2['nodes'])
    touched = {'clamp', 'gate', 'requires', 'perf', 'breaks', 'substitution', 'derivation'}
    edges = [edge['id'] for edge in graph.v2['edges'] if edge['kind'] in touched and edge['src'] in roots]
    outgoing = defaultdict(set)
    for edge in graph.edges:
        if edge['kind'] in ('constraint', 'derivation', 'clamp'):
            outgoing[edge['src']].add(edge['dst'])
    reach = set(roots)
    while True:
        more = {target for node in reach for target in outgoing[node]} - reach
        if not more:
            break
        reach.update(more)
    return dict(op=operations[0][0], roots=sorted(roots), edges=sorted(edges), reach=sorted(reach))


def replay_menu(model, graph, constants, folder, base, edit, axis, stored, trigger, counts):
    options = dict(requirement=axis, graph=graph, k=constants)
    ranked = model.compensate(base, edit, **options)
    ranked.pop('trigger_paths')
    for item in ranked['ranked'] + ranked['excluded']:
        item.pop('paths', None)
    matches = model.pattern_lookup(base, edit, **options, pdir=str(folder))
    for item in matches:
        for key in ('costs', 'path', 'measured'):
            item.pop(key, None)
    equal(stored, dict(ranked, patterns=matches), (edit, axis, 'actions'))
    require(stored['trigger_pred_pct'] == trigger, 'menu trigger price')
    for key in ('ranked', 'patterns'):
        for offer in stored[key]:
            estimate = offer.get('pred_delta_vs_base_pct')
            saving = offer.get('recovery_ratio_pct' if key == 'ranked' else 'pred_recovery_ratio_pct')
            if saving is not None:
                require(abs(saving - 100 * (trigger - estimate) / (100 + trigger)) < 1e-9, 'recovery units or sign')
                counts['savings'] += 1
    counts.update(menus=1, ranked=len(stored['ranked']), excluded=len(stored['excluded']), patterns=len(matches))


def requirements(row):
    if row['case'] in ('streamk', 'work_stealing'):
        return {'none'}
    if row['edit'] in ('remove_node(StaggerU)', 'add_node(USO,mode=1)'):
        return {'row', 'col', 'both'}
    if row['edit'] == 'rewire_edge(StaggerUMapping,wg1)':
        return {'row'}
    return {'col'} if row['case'] in ('column_mode', 'col_stagger_cap', 'codegen_kring') else {'both'}


def receipts(snapshot, root, data, model, graph, constants, menus):
    source = list(snapshot.csv('graph/measurements.csv').values())
    queue = next(row for row in source if row['edit_id'] == 'ws_SQ' and row['base_us'])
    example = dict(queue, mid=EXAMPLE, edit='remove_node(StreamK)', edit_id='remove_streamk', case='streamk',
                   valid='example', meas_pct='', noise_pct='', noise_kind='', tags='', exclude='', control_mid=queue['mid'],
                   note='Illustration only. Control from ' + queue['mid'] + '; no measured removal.')
    if sha256((root / VIEWER / 'replay.py').read_bytes()).hexdigest() != LEGACY_EXAMPLE:
        example.update(meas_min_pct='', n='', coverage='', mid_a5dd3377f7b='')
    wanted = {row['mid']: row for row in [*source, example]}
    require(len(wanted) == len(data['cases']) == 1027, 'example or ledger count')
    counts, edits = Counter(), set()
    for case in data['cases']:
        mid = case['row']['mid']
        row = wanted.pop(mid)
        equal(case['row'], row, (mid, 'ledger identity'))
        edit = row['edit']
        if edit not in edits:
            equal(data['impacts'][edit], impact(model, graph, edit), (mid, 'structural propagation'))
            edits.add(edit)
        base, trace, refused = model.apply_edit(cell_of(row, True), model.parse_edit(row['base_edit']), graph)
        equal([case['base'], case['base_closure'], case['base_refusals']], [base, trace, refused], (mid, 'base'))
        result = model.predict(base, model.parse_edit(edit), constants, base_us=base.get('base_us'), graph=graph)
        equal(case['prediction'], result, (mid, 'raw Python prediction'))
        require(case['occupancy'] == model.regime(base)['occupancy'], (mid, 'occupancy'))
        partial = any('unpriced' in path for path, _ in result['paths'])
        invalid = bool(refused or result['refusals'] or result.get('error') or result['delta_pct'] is None)
        require(bool(case['abstain']) == (partial or invalid), (mid, 'abstention'))
        withheld = bool(row['exclude'] and not row['edit_id'].startswith('p3_'))
        flagged = (row['case'] == 'kernel_substitution' or row['valid'] not in ('yes', 'example') or
                   'null_failed' in row['tags'] or 'intent_miss' in row['tags'] or withheld)
        require(bool(case['flags']) == flagged, (mid, 'warning'))
        axes = set() if flagged or partial or invalid else requirements(row)
        require(set(case['menus']) == axes, (mid, 'eligibility'))
        if partial or invalid:
            require((partial and row['case'] == 'codegen_kring') or (invalid and mid == EXAMPLE), 'unexpected refusal')
            counts['partial' if partial else 'refused'] += 1
        else:
            price = result['delta_pct']
            require(abs(100 * math.expm1(math.fsum(value for _, value in result['paths'])) - price) < 1e-7,
                    (mid, 'path sum'))
            counts['priced'] += 1
            if menus:
                for axis in sorted(axes):
                    replay_menu(model, graph, constants, root / 'graph/patterns', base, edit, axis, case['menus'][axis],
                                price, counts)
    require(not wanted and edits == data['impacts'].keys() and counts['partial'] == 20 and counts['refused'] == 1,
            'replay coverage')
    print('exact receipt comparison', len(edits), 'edits', dict(counts))
    return counts


def cut_queue(root, model, graph, constants, original):
    target = root / CANONICAL
    overlay = json.loads(target.read_bytes(), object_pairs_hook=unique)
    edge, = [item for item in overlay['edges'] if item['id'] == 'perf:QUEUE_ATOMIC->TIME']
    require((edge['source'], edge['target'], edge['type']) == ('QUEUE_ATOMIC', 'TIME', 'perf'), 'edge identity')
    overlay['edges'].remove(edge)
    target.write_text(json.dumps(overlay, allow_nan=False))
    altered = parse(generate(root), root)
    equal(altered['graph'], overlay, 'live topology')
    hashes = original['sha256'] | {'graph-v2.json': sha256(target.read_bytes()).hexdigest()}
    equal(altered['sha256'], hashes, 'only topology changes')
    for key in ('held', 'folds', 'base', 'codex', 'constants', 'patterns', 'evaluator'):
        equal(altered[key], original[key], ('immutable evidence', key))
    changed = Counter()
    suppressed = constants | {'ws_probe_us': 0.}
    require(constants['ws_probe_us'] > 0, 'no active queue term')
    for first, second in zip(original['cases'], altered['cases'], strict=True):
        row = first['row']
        mid = row['mid']
        for key in ('row', 'base', 'base_closure', 'base_refusals', 'flags', 'abstain'):
            equal(second[key], first[key], (mid, key))
        direct = model.predict(first['base'], model.parse_edit(row['edit']), suppressed, graph=graph)
        new = second['prediction']['delta_pct']
        old = first['prediction']['delta_pct']
        require(new == direct['delta_pct'], (mid, 'edge cut vs zeroed coefficient'))
        if row['edit_id'] in ('ws_SQ', 'p3_SQ'):
            require(new == 0 and old > 0, (mid, 'queue increment not removed'))
        if mid == 'mdb59259d62':
            require(abs(new - old + 2.532384) < 5e-7, 'declared queue price')
        if new != old:
            require('QUEUE_ATOMIC' in second['prediction']['cut_terms'] and new < old, (mid, 'undeclared shift'))
            changed[row['edit_id']] += 1
    require(changed['ws_SQ'] + changed['p3_SQ'] == 27, 'queue control coverage')
    print('cut vs original', dict(changed), 'historical changes 0; all equal intact graph with zero probe')


def metadata_control(viewer, peer, original):
    with workspace(viewer) as root:
        for name in MODULES[1:]:
            path = f'tools/{name}.py'
            require(peer.text(path) == viewer.text(path), ('unexpected module change', path))
        source = peer.text('tools/graph_core.py')
        require(sha256(source.encode()).hexdigest() == MAG_EVALUATOR_PIN, 'unreviewed evaluator')
        (root / 'tools/graph_core.py').write_text(source)
        (root / CANONICAL).write_text(peer.text(CANONICAL))
        revised = parse(generate(root), root)
        with load(peer) as model:
            graph, constants = bind(root, revised, model, mag=True)
            receipts(viewer, root, revised, model, graph, constants, True)
        require(original.keys() == revised.keys(), 'payload structure')
        for key in original.keys() - {'graph', 'evaluator', 'sha256'}:
            equal(revised[key], original[key], ('unexpected metadata effect', key))
        terms = ('CHANNEL_CAMPING', 'WG_SPAN_PENALTY', 'SHARED_OPERAND_REUSE', 'REDUCTION_TRAFFIC',
                 'EXTRA_LAUNCH', 'SPLIT_OVERHEAD')
        for key, expected in [('nodes', {'MEMORY_BOUNDNESS'}), ('edges', {f'perf:{term}->TIME' for term in terms})]:
            previous = {item['id']: item for item in original['graph'][key]}
            current = {item['id']: item for item in revised['graph'][key]}
            require(previous.keys() == current.keys(), ('changed IDs', key))
            require({name for name in current if current[name] != previous[name]} == expected, ('changed records', key))
        require(all('resident_wg' not in item['base'] for item in revised['cases']), 'explicit window')
        print('metadata control: one node, six edges updated; all cases, menus, impacts and history identical')


def audit(snapshot, menus, cut=False, mag=None):
    with workspace(snapshot) as root, load(snapshot) as model:
        document = generate(root)
        data = parse(document, root)
        graph, constants = bind(root, data, model)
        receipts(snapshot, root, data, model, graph, constants, menus)
        if cut:
            cut_queue(root, model, graph, constants, data)
    if mag:
        metadata_control(snapshot, Snapshot(mag), data)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('viewer')
    parser.add_argument('--menus', action='store_true')
    parser.add_argument('--cut', action='store_true')
    parser.add_argument('--mag', metavar='MAG_REV')
    args = parser.parse_args()
    audit(Snapshot(args.viewer), args.menus, args.cut, args.mag)
