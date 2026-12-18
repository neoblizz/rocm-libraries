#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m eval11.extensions COVER_COMMIT [--l4 | --extension x2v|x2i|x2g] [--preview | --write]"""

import argparse
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from detaxis.registry import expand
from eval10 import census, library, panel, strata
from eval11 import registry
from graph_origami.evidence import ROOT, git, parse, require, sha, verified
from perfwave9 import inventory
from perfwave9.panel import IDENTITY, compact
from perfwave9.panel_c import LIMITS
from perfwave9.panel_d import token
from steer8.wave2_sample import size_class


SEED = 9421103
LIMIT = 2000
BRANCH = 'origin/pt/codex-cover11'
PRIOR = 'cd3f096fb2b'
WAVE = {'x1': 'L4', 'x2v': 'L5', 'x2i': 'L6'}
EXTENSIONS = {**WAVE, 'x2g': 'L7'}
SECONDARY = 'e5dd3c8d66456fb98c03d527994c800cb6c139de'
GRADIENT = 'c9ac5a9fdf8fba8ab39114cff83ca56fcefa7115'
GRADIENT_PRICE = 'd90d1e612caa13cf11b6d270876f003536d1dde2'
GRADIENT_SEED = 11017


@lru_cache(maxsize=1)
def api(revision):
    """Load only the published cover11 release and wire interface from an isolated Git export."""
    require(re.fullmatch('[a-f0-9]{40}', revision), 'pin the cover release')
    git('merge-base', '--is-ancestor', revision, BRANCH)
    source = TemporaryDirectory()
    directory = Path(source.name)
    inputs = ['graph/cover11', 'tools/cover11', 'tools/eval10/build.sh', 'tools/eval10/strided.patch',
              'tools/perfwave9', 'tools/split8', 'tools/detaxis/pack.cpp', 'tools/detaxis/pack.sh', 'tools/splitx/probe.cpp']
    archive = subprocess.check_output(['git', 'archive', revision, '--', *inputs], cwd=ROOT)
    subprocess.run(['tar', '-xf', '-'], cwd=directory, input=archive, check=True)
    sys.path.insert(0, str(directory / 'tools'))
    try:
        from cover11 import census as typed, inventory as index, releases, wire
    finally:
        sys.path.pop(0)
    require(all(Path(module.__file__).is_relative_to(directory) for module in (typed, index, releases, wire)),
            'use one typed revision per draw')
    typed.OUT = directory / 'graph/cover11'
    typed.OUTPUT = typed.OUT / 'census.json'
    wire.ROOT = directory
    return SimpleNamespace(revision=revision, source=source, index=index, releases=releases, census=typed, wire=wire)


def proof_inventory(interface, extension='x1'):
    plans, manifests, rows = {}, {}, []
    ready = set()
    for path in sorted(interface.census.OUT.glob(extension + '?-plan.json')):
        raw = path.read_bytes()
        frame = parse(raw)
        tag = frame['cohort']
        require(path.name == tag + '-plan.json' and frame['schema'] == 'cover11/proof/1', 'unknown proof role')
        rows.extend(frame['rows'])
        plans[tag] = dict(plan=sha(raw), rows=len(frame['rows']))
        for name, release in frame['releases'].items():
            require(manifests.setdefault(name, release) == release, 'inconsistent proof libraries')
        gate_path = path.with_name(tag + '-gate.json')
        if not gate_path.exists():
            continue
        gate = parse(gate_path.read_bytes())
        cases = {row['id'] for row in frame['rows']}
        require(gate['rows'].keys() == cases and not gate['replicates'] and all(
            not item['failed'] and not item['pairs'] and item['gates'].keys() == {'S', 'T'}
            and all(len(values) == 4 and all(len(check) == 2 and check[0] == 8 for check in values)
                    for values in item['gates'].values()) for item in gate['rows'].values()), 'invalid proof')
        jobs = path.with_name(tag + '-jobs.json').read_bytes()
        schedule = parse(jobs)
        stream = path.with_name(tag + '-packets.tsv').read_bytes()
        require(gate['run']['jobs_sha256'] == sha(jobs) and schedule['plan_sha256'] == sha(raw)
                and schedule['build']['packets_sha256'] == sha(stream) and not any(gate['run']['codes'])
                and gate['device'].startswith('DEVICE gfx942 304 '), 'unbound proof')
        packets = interface.wire.bind(frame, stream.decode('ascii'))
        require(schedule['jobs'].keys() == cases and all(schedule['jobs'][row['id']]['command'] ==
                interface.wire.command(row, packets[row['id']], ['ST']) for row in frame['rows']), 'proof job drift')
        plans[tag].update(gate=sha(gate_path.read_bytes()), jobs=sha(jobs))
        ready.update(frame['releases'])
    require(rows and ready, 'need at least one admitted release')
    return plans, manifests, rows, ready


def aliases(items):
    for item in items.values():
        recipe = item['recipe']
        yield dict(abi=dict(body=item['abi']['body']), recipe={key: recipe[key] for key in ('uid', 'index', 'symbol_sha256')},
                   release=item['release'], macro=item['macro'])


def proof_keys(interface, ready, manifests, rows, plans, preview, extension='x1'):
    file = interface.census.OUT / (extension + '-exclusions.json')
    if not file.exists() and preview:
        return {}, None
    raw = file.read_bytes()
    record = parse(raw)
    require(record['schema'] == 'cover11/coverage/1' and record['extension'] == extension
            and record['source'] == sha(interface.census.OUTPUT.read_bytes()) and
            ready == manifests.keys() == record['releases'].keys() == interface.releases.groups(extension).keys()
            and plans.keys() == record['proof_sha256'].keys(), 'incomplete typed exclusion ledger')
    for name, manifest in manifests.items():
        tables = record['releases'][name]['tables']
        require(tables.keys() == manifest['tables'].keys(), 'incomplete proof directory')
        for prefix, header in manifest['tables'].items():
            item = tables[prefix]
            require(all(item[key] == value for key, value in header.items()) and
                    item['index'] == sha((interface.index.CACHE / name / (prefix + '.mpk')).read_bytes()),
                    'proof index changed')
    require({row['id'] for row in rows} == record['proofs'].keys() and all(
        row[field] == record['proofs'][row['id']][field] for row in rows for field in IDENTITY), 'proof row mismatch')
    for tag, hashes in record['proof_sha256'].items():
        for name in ('plan', 'jobs', 'gate'):
            require(hashes[name] == plans[tag][name], 'changed proof')
        stream = (interface.census.OUT / (tag + '-packets.tsv')).read_bytes()
        require(sha(stream) == hashes['packets'], 'proof packets drift')
    require(record['keys'].keys() == set(IDENTITY), 'missing proof identity axis')
    return record['keys'], sha(raw)


def proof_sets(interface, extensions, preview):
    sets = {}
    for extension in extensions:
        plans, manifests, rows, ready = proof_inventory(interface, extension)
        keys, signature = proof_keys(interface, ready, manifests, rows, plans, preview, extension)
        sets[extension] = SimpleNamespace(plans=plans, manifests=manifests, rows=rows, ready=ready, keys=keys,
                                          signature=signature)
    return sets


def closure(interface, sets, predecessors=()):
    blocked, digest = registry.history()
    prior, a_digest = registry.plan('A', PRIOR)
    registry.include(blocked, prior['rows'])
    previous = {}
    graduated = 'x2g' in sets
    for group in predecessors:
        panel_frame, panel_digest = registry.plan(group, 'HEAD' if graduated or group == 'L3' else None)
        previous[group] = dict(plan=panel_digest)
        if graduated or group == 'L3':
            gate_raw = verified(registry.path(group, 'gate.json'), 'HEAD')
            require(parse(gate_raw)['rows'].keys() == {row['id'] for row in panel_frame['rows']}, 'ungated prior panel')
            previous[group]['gate'] = sha(gate_raw)
            if graduated:
                earlier = panel_frame['history']
                require(earlier['proof_ledger_sha256'] == sets[panel_frame.get('extension', 'x1')].signature
                        and (group == 'L3' or earlier['proof_ledgers'] == {name: sets[name].signature for name in WAVE}),
                        'changed proof boundary between L3–6 and L7')
        else:
            require(panel_frame['cover_revision'] == interface.revision and panel_frame['history']['proof_ledgers'] ==
                    {name: proofs.signature for name, proofs in sets.items()}, 'mixed registration wave')
        registry.crosscheck(blocked, panel_frame['rows'])
        registry.include(blocked, panel_frame['rows'])
    for proofs in sets.values():
        registry.include(blocked, proofs.rows)
    before = {field: len(keys) for field, keys in blocked.items()}
    pool = []
    for job in inventory.tables(library.RELEASES):
        header, items, _ = library.source(job)
        require(header == prior['releases'][job[0]]['tables'][job[2]], 'changed A universe')
        pool.extend(aliases(items))
    for proofs in sets.values():
        incremental = []
        for job in interface.index.tables(sorted(proofs.manifests)):
            header, items, _ = interface.index.load(job)
            require(header == proofs.manifests[job[0]]['tables'][job[2]], 'changed extension universe')
            incremental.extend(aliases(items))
        if proofs.keys:
            proof_only = {key: set() for key in registry.FIELDS}
            registry.include(proof_only, proofs.rows)
            expand(incremental, proof_only)
            for key in IDENTITY:
                require(sorted(proof_only[key]) == proofs.keys[key], 'proof closure drift: ' + key)
                blocked[key].update(proofs.keys[key])
        pool.extend(incremental)
    expand(pool, blocked)
    history = dict(registry_sha256=digest, a_plan_sha256=a_digest, predecessors=previous,
                   proof_rows=sum(len(proofs.rows) for proofs in sets.values()), before_closure=before,
                   after_closure={field: len(keys) for field, keys in blocked.items()},
                   closure_sha256=sha(compact(registry.ordered(blocked))), alias_entries=len(pool))
    return blocked, history


def logic_file(header):
    family = header.get('family', 'GridBased')
    path = f"gfx942/{family}/{header['file']}"
    require(family in ('GridBased', 'Equality') and header.get('path', path) == path, 'unexpected logic family')
    return path


def scan_file(interface, job, release, blocked, population, seed):
    name, _, prefix = job
    header, items, choices = interface.index.load(job)
    file = logic_file(header)
    meta = population[file]
    require(header == release['tables'][prefix] and header['keys'] == meta['keys'] == len(choices)
            and header['kernels'] == meta['solutions'] == len(items), 'source/release mismatch')
    reasons = {index: interface.index.schedule(item, blocked) for index, item in items.items()}
    macros = {index: census.macro_class(*map(int, item['macro'].split('|')[2:4])) for index, item in items.items()}
    counts, eligible, cells = defaultdict(Counter), Counter(), defaultdict(dict)
    for shape, index in choices:
        height, width, _, depth = shape
        macro = (interface.index.source_macro(shape, items[index]) if hasattr(interface.index, 'source_macro')
                 else macros[index])
        cell = macro + '/' + size_class(height, width, depth)
        reason = reasons[index]
        if reason:
            counts[cell][reason] += 1
            continue
        reason, row = interface.index.candidate(shape, items[index], blocked)
        counts[cell][reason] += 1
        if row is not None:
            row.update(logic_file=file, macro_class=macro, stratum=cell,
                       id='pw11-' + sha(compact([seed, row['uid'], row['problem']]))[:16])
            row['noise_cell'] = panel.category(row)
            eligible[cell + '/' + row['noise_cell']] += 1
            key = row['uid'], row['noise_cell']
            if key not in cells[cell] or row['id'] < cells[cell][key]['id']:
                cells[cell][key] = row
    require({key: sum(values.values()) for key, values in counts.items()} == meta['by_macro_size'],
            'typed stratum counts differ from source')
    info = dict(release=name, dtype=meta['dtype'], layout=meta['layout'], keys=len(choices), solutions=len(items),
                scale_cd=next(iter(items.values()))['scale_cd'], by_stratum=counts, eligible=eligible)
    return file, info, {(file, cell): list(options.values()) for cell, options in cells.items()}


def choose(options, limit):
    """Secure file coverage first, then apply the L2 direction and file × size × macro rotation."""
    files = {key[0] for key in options}
    first = library.choose(options, min(len(files), limit))
    if len(first) == limit:
        return first
    used = {key: {token(row, key) for row in first} for key in IDENTITY}
    rest = {cell: [row for row in rows if all(token(row, key) not in used[key] for key in IDENTITY)]
            for cell, rows in options.items()}
    return first + library.next_incumbents(rest, first, limit - len(first))


def l4_prerequisites(gradient=False):
    from eval11 import calibration, release

    labels = {}
    for group in (('A', 'L3', *WAVE.values()) if gradient else ('A', 'L3')):
        file = registry.path(group, 'labels.jsonl')
        require(file.is_file(), 'D13: no L4 before both label releases')
        digest = sha(verified(file, release.OWN))
        commitment = parse(verified(registry.path(group, 'commitment.json'), release.OWN))
        require(digest == commitment['labels_sha256'], 'changed public labels')
        labels[group] = digest
    forecast = parse(verified(registry.path('L3', 'release.json'), release.OWN))['peers'][release.COVER]
    return dict(**calibration.definition(forecast), labels_sha256=labels)


def gradient_contract(rows):
    require(rows and all(row['release'] == 'GradB' and row['gradient'] == 'B'
            and (row['ga'], row['natural'], row['parts'], row['cell']['batch']) == (2, 1, 2, 1)
            and row['cell']['dtype'] == row['cell']['dtypeB'] == row['out'] == 'bf16'
            and row['bias_workspace'] == 8 * row['cell']['N'] and row['bias_bytes'] == 2 * row['cell']['N']
            for row in rows), 'D18: not a typed B-gradient addition')


def draw(revision, *, preview=False, extension=None):
    group = EXTENSIONS[extension] if extension else 'L3'
    seed = SEED + int(group[1:]) - 3
    gradient = group == 'L7'
    prerequisite = l4_prerequisites(gradient) if extension else None
    interface = api(revision)
    ledgers = EXTENSIONS if gradient else WAVE
    sets = proof_sets(interface, ledgers if extension else ['x1'], preview and not extension)
    target = sets[extension or 'x1']
    if gradient:
        from eval10.timed import blob

        require(revision == GRADIENT and target.ready == {'GradB'} and len(target.rows) == 2
                and target.signature == '6a3a7ca35a710260d9cb22f6046f6d164a801f2c7fa416180e884138f7d9bbee',
                'D18: require both compound proofs from C39')
        gradient_contract(target.rows)
        git('merge-base', '--is-ancestor', GRADIENT_PRICE, BRANCH)
        prerequisite.update(gradient_definition=GRADIENT_PRICE, gradient_sha256=sha(blob(
            GRADIENT_PRICE, 'polymorphic-tensile/tools/cover11/gradient.py')))
    predecessors = ['L' + str(index) for index in range(3, int(group[1:]))]
    blocked, history = closure(interface, sets, predecessors)
    history['proof_ledger_sha256'] = target.signature
    if extension:
        history['proof_ledgers'] = {name: proofs.signature for name, proofs in sets.items()}
        git('merge-base', '--is-ancestor', SECONDARY, revision)
        require(not git('diff', '--name-only', SECONDARY, revision, '--',
                        'polymorphic-tensile/tools/cover11/secondary.py'), 'changed X2 price definition')
        prerequisite['secondary_definition'] = SECONDARY
    frame, kernels, screen = select(interface, sets, target, blocked, history, group, seed)
    if extension:
        frame.update(extension=extension, abi=interface.wire.abi(frame), prerequisite=prerequisite,
                     forecasts={'codex-cover11': 'all'})
        frame['primary']['seed'] = 11000 + int(group[1:])
        frame['secondary'] = ['all methods vs zero', 'GA2: F2+GA3 minus Fp and F0 overall and on 1->2',
                              'GA x direction', 'dtype triple', 'ScaleCD', 'layout', 'size_class', 'macro_class']
    if group == 'L4':
        from eval11 import calibration

        registered = registry.path(group, 'plan.json')
        control = parse(verified(registered, 'HEAD'))['calibration'] if registered.exists() else calibration.decision()
        frame.update(calibration=control, primary=dict(seed=11004, draws=10000, GA3=[control['primary'], 'F0']))
        frame['secondary'].extend(['GA3: Fp vs zero', 'GA3: Fp-reuse vs F0', 'GA3: Fp8 vs Fp-reuse',
                                   'GA2 by direction: Fp8 vs F0 and Fp-reuse vs F0'])
    if gradient:
        gradient_contract(frame['rows'])
        require(frame['abi'] == 'abi2g' and len(screen['files']) == 1, 'unexpected gradient release')
        frame.update(primary=dict(seed=GRADIENT_SEED, draws=10000, GA2=['F2+GA3', 'Fp']),
                     secondary=['GA2: F2+GA3 minus F0', 'GA2: F2+GA3 minus zero', 'all methods vs zero',
                                'dtype triple', 'ScaleCD', 'layout', 'size_class', 'macro_class'],
                     outputs=['D', 'dBias(B)'], oracle='C37: both outputs mandatory for every pattern and arm')
    return frame, kernels, screen


def select(interface, sets, target, blocked, history, group, seed):
    revision = interface.revision
    raw = interface.census.OUTPUT.read_bytes()
    population = parse(raw)['files']
    releases = {name: target.manifests[name] for name in sorted(target.ready)}
    files, options, totals = {}, {}, Counter()
    for name, release in releases.items():
        actual = {path.name: sha(path.read_bytes()) for path in interface.releases.folder(name).iterdir()}
        require(actual == release['images'], 'typed image drift')
    for job in interface.index.tables(sorted(target.ready)):
        file, info, choices = scan_file(interface, job, releases[job[0]], blocked, population, seed)
        require(file not in files, 'duplicate source table')
        files[file] = info
        options.update(choices)
        for counts in info['by_stratum'].values():
            totals.update(counts)
    require(len(files) == sum(len(item['tables']) for item in releases.values()), 'incomplete typed screen')
    rows = choose(options, LIMIT)
    history.update(proofs={tag: value for proofs in sets.values() for tag, value in proofs.plans.items()},
                   hits=registry.crosscheck(blocked, rows))
    selected = defaultdict(Counter)
    needed = defaultdict(dict)
    for row in rows:
        selected[row['logic_file']][row['stratum'] + '/' + row['noise_cell']] += 1
        needed[row['logic_file']][row['index']] = row['uid']
    kernels = {}
    for job in interface.index.tables(sorted(target.ready)):
        header, items, _ = interface.index.load(job)
        file = logic_file(header)
        files[file]['selected'] = selected[file]
        kernels.update({uid: items[index] for index, uid in needed[file].items()})
    for row in rows:
        interface.wire.identity(row, kernels[row['uid']])
    screen = dict(schema='eval11/extension-screen/1', cover_revision=revision, census_sha256=sha(raw), files=files,
                  reasons=totals, hits=history['hits'], selected=len(rows), directions=Counter(map(panel.category, rows)),
                  selected_files=sum(bool(counts) for counts in selected.values()),
                  selected_triples=len({row['band'].rsplit('/', 1)[0] for row in rows}),
                  eligible_cells=len(options), selected_cells=len({(row['logic_file'], row['stratum']) for row in rows}))
    frame = dict(schema='eval11/incumbents/1', cohort=group, seed=seed, limit=LIMIT, history=history, releases=releases,
                 cover_revision=revision, abi='abi1', census_sha256=sha(raw), edit='gsu_strict',
                 primary=dict(seed=11003, draws=10000, GA3=['Fp', 'zero']),
                 forecasts={'codex-cover11': 'all', 'codex-add11': 'additions'},
                 secondary=['all methods vs zero', 'GA2: F2+GA3 minus Fp and F0', 'PA additions vs GA comparator',
                            'GA x direction', 'dtype triple', 'ScaleCD', 'layout', 'size_class', 'macro_class',
                            'optional Fp-reuse vs F0', 'optional Fp8 vs Fp if calibrated before freeze'],
                 limits=dict(allocation=LIMITS['allocation'], logical=strata.SPACE, padded=strata.PREFERENCE, batch=1),
                 sampling='File-first L; then L2 GA/direction and file x macro x size. Minimum hash per UID/cell/direction.',
                 rows=rows)
    return frame, kernels, screen


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    cohort = parser.add_mutually_exclusive_group()
    cohort.add_argument('--l4', dest='extension', action='store_const', const='x1')
    cohort.add_argument('--extension', choices=('x2v', 'x2i', 'x2g'))
    action = parser.add_mutually_exclusive_group()
    action.add_argument('--write', action='store_true')
    action.add_argument('--preview', action='store_true')
    args = parser.parse_args()
    frame, kernels, screen = draw(git('rev-parse', '--verify', args.revision + '^{commit}'), preview=args.preview,
                                  extension=args.extension)
    print({key: value for key, value in screen.items() if key not in ('files', 'reasons')})
    print(len(kernels), 'kernels', len(compact(kernels)), 'bytes,', len(screen['files']), 'files,',
          sum(screen['reasons'].values()), 'keys')
    if not args.preview:
        registry.publish(frame, kernels, screen, args.write)
