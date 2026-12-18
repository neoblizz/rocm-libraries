"""Usage: tools/model12/cpu.sh handoff [--write | --mechanisms-only]. No launches or labels."""

import argparse
from collections import Counter
import os
from pathlib import Path
import subprocess
import tempfile

from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha


RECORD = ROOT / 'graph/edits/codex-model12-handoff.json'
PRODUCT = ('shared/origami/', 'bindings/python/rocm-origami/')
PUBLISHED = '8ab4e9170f8070c0535366c5313da0e96aa10645'
PRODUCT_TREE = 'b8fe7e64fa0b68fea60aff84bf113d85d0ca96fe'


def patches(name):
    return sorted((ROOT / 'handoff' / name).glob('*.patch'))


def apply(base, steps, payloads):
    """Reconstruct each whole repository tree, never touching the caller's index, files or refs."""
    with tempfile.TemporaryDirectory() as directory:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(directory) / 'index'))

        def run(*args, data=None):
            return subprocess.check_output(['git', '-c', 'core.splitIndex=false', *args],
                                           cwd=ROOT.parent, env=env, input=data).decode().strip()

        run('read-tree', '--no-sparse-checkout', base)
        for step, payload in zip(steps, payloads, strict=True):
            require(sha(payload) == step['sha256'], 'changed patch')
            run('apply', '--cached', '--whitespace=error-all', '-', data=payload)
            require(run('write-tree') == step['tree'], 'tree drift at ' + step['commit'])


def mechanisms_only(route):
    """The recipient needs the public phase-9 tip, not the private tip, Python binding or K4 data."""
    steps = route['steps'][3:]
    files = patches('origami-mechanisms')[3:]
    require(len(steps) == 3 and route['steps'][2]['commit'] == PUBLISHED and steps[-1]['tree'] == PRODUCT_TREE
            and [path.name[:4] for path in files] == ['0004', '0005', '0006'], 'wrong pressure route')
    apply(PUBLISHED, steps, (path.read_bytes() for path in files))
    print('0004-0006 from', PUBLISHED, '->', PRODUCT_TREE)


def route(base, revisions, *, folder=None, sources=None, roots=PRODUCT):
    """Bind a product-only series, or apply the corresponding published diffs to its integrated base."""
    parent = start = git('rev-parse', base)
    files = patches(folder) if folder else []
    if folder:
        require([path.name[:4] for path in files] == [f'{number:04d}' for number in range(1, len(revisions) + 1)],
                'unexpected portable series')
    steps, payloads = [], []
    for index, (revision, source) in enumerate(zip(revisions, sources or revisions, strict=True)):
        commit, previous, tree = git('show', '-s', '--format=%H %P %T', revision).split()
        require(previous == parent, 'nonlinear product route')
        changed = git('diff', '--name-only', parent, commit).splitlines()
        require(changed and all(name.startswith(roots) for name in changed), 'non-product change')
        if folder:
            origin = files[index].relative_to(ROOT).as_posix()
            data = files[index].read_bytes()
        else:
            origin = git('rev-parse', source)
            data = subprocess.check_output(['git', 'diff', '--binary', '--full-index', '--no-ext-diff', '--no-color',
                                            origin + '^', origin], cwd=ROOT.parent)
        steps.append(dict(commit=commit, tree=tree, patch=origin, sha256=sha(data)))
        payloads.append(data)
        parent = commit
    apply(start, steps, payloads)
    return dict(base=start, steps=steps)


def routes():
    from graph_origami import gsu

    original = route('9adc6cf7502', ['3b8e2abde5a', '5735a7c73d2', '7eb3f5c3459', '9c3a479c0f0', 'd4a29fdb585'])
    git('diff', '--exit-code', '8501dd8690b', 'd4a29fdb585', '--', *PRODUCT)
    clocks = route('d4a29fdb585', ['f0fdbe34298', 'c9c273208cd', PUBLISHED, 'c4d9ecfd06f', '826d1c26f39', gsu.PRODUCT],
                   folder='origami-mechanisms')
    mechanisms_only(clocks)
    compiler = route('268675db651', ['f24e55f9856', '9201ef23ec2', '1b34d993faa'], folder='origami-gfx1260')
    serial = route('117f0c31d76', ['87340b5dec4', '35420c285a6', '7bf266b35c7'],
                   sources=['43941be1dd5', 'ea1fd6737e6', 'c0bd93fe403'])
    swizzle = route('9adc6cf7502', ['f0345c9ecef', 'ee0657f88a4'], roots=('projects/hipblaslt/tensilelite/',))
    return dict(original=original, clocks=clocks, gfx1260_unpriced=compiler, gfx1201_serial_l2=serial,
                cell38_correctness=swizzle)


def classify(row, bill):
    """Independent Double-only restatement of the integer alignment/aspect guard, not a bypass."""
    from graph_origami import backend
    from sk11 import price

    size = row['recipe']['size']
    hints = [size['nonTemporal' + key] for key in 'AB']
    require(not size['hasTemporalHint'] and hints == bill['hints'] and set(hints) <= {0, 4}, 'unbound hint bits')
    height, width, batch, depth = row['shape']
    tile_m, tile_n, tile_k = row['tile']
    require(batch == 1 and min(height, width, depth) > 0, 'not a K4 problem')
    aligned = depth % 16 == tile_k % 16 == 0
    wide = (height <= 2 * tile_m and row['layout'][1] == 'N' and width >= 6 * height
            or width <= 2 * tile_n and row['layout'][0] == 'T' and height >= 6 * width)
    before, after = (bill['endpoints'][arm] for arm in 'ST')
    if any(hints) and not (aligned and wide):
        require(bill['F0'] is None and bill['abstain'] == price.HINT_REFUSAL and all(
            end['sentinel'] == 'DBL_MAX' and end['cycles'] is end['stock_cycles'] is None
            and end['abstain'] == price.HINT_REFUSAL for end in (before, after)), 'missing paired refusal')
        return 'stock_refusal', 'aspect_or_layout' if aligned else 'alignment'
    require(not bill.get('abstain') and all(backend.valid_cost(end[key]) and not end.get('sentinel')
            for end in (before, after) for key in ('cycles', 'stock_cycles')) and bill['F0'] is not None
            and bill['F0']['delta_pct'] == 100 * (after['cycles'] / before['cycles'] - 1), 'not a finite pair')
    return ('finite_hinted', 'wide_aligned') if any(hints) else ('zero_hint', 'zero_hint')


def coverage():
    from graph_origami import gsu
    from perfwave9.panel import compact
    from sk11 import price, project

    proof, rows, bills = project.source()
    freeze = parse(project.original(project.FREEZE, 'freeze.json'))
    raw = project.original(project.FREEZE, 'gate.json')
    gate = parse(raw)
    require(proof['product'] == gsu.PRODUCT and sha(raw) == freeze['gate_sha256'] and gate['passed']
            and len(gate['cases']) == 64 and gate['cases'].keys() == freeze['predictions'].keys() <= rows.keys(),
            'different exposed gate')
    groups = {population: {kind: Counter() for kind in ('tree', 'parallel', 'all')}
              for population in ('supply', 'exposed')}
    diagnostic, keys = Counter(), []
    for case, row in rows.items():
        bill = price.pair(row)
        require(bill == bills[case], 'K4 replay drift')
        status, cause = classify(row, bill)
        diagnostic[cause] += 1
        keys.append([case, row['kind'], bill['hints'], status, cause, bill['F0']])
        live = case in gate['cases']
        if live:
            require(not gate['cases'][case]['failed'] and freeze['predictions'][case] == bill, 'changed live gate')
        for population in (('supply', 'exposed') if live else ('supply',)):
            for kind in (row['kind'], 'all'):
                groups[population][kind][status] += 1
    counts = parse(project.original(project.FREEZE, 'prices.json'))
    for population, strata in groups.items():
        for kind, tally in strata.items():
            reference = counts[population][kind]
            total, priced, unhinted = reference['cases'], reference['priced'], reference['no_ab_hints']
            require(tally == dict(stock_refusal=total - priced, finite_hinted=priced - unhinted, zero_hint=unhinted),
                    'coverage drift')
            tally.update(total=total, priced=priced)
    return dict(k4=proof, gate_sha256=sha(raw), groups=groups, reasons=diagnostic, cases_sha256=sha(compact(keys)))


def audit():
    checked = coverage()
    return dict(schema='model12/handoff/1', deployment=False, structural_changes=[], regime=checked['k4']['regime'],
                ops=['Remove workspace on the same protected incumbent. Preserve A/B hints on both launches.'],
                nodes=['WorkspaceBudget', 'StaticGrid', 'PartialReduction', 'OutputConversion', 'CacheHints', 'TIME'],
                edges=['perf:StaticGrid->TIME', 'perf:PartialReduction->TIME', 'perf:OutputConversion->TIME'],
                decision='Keep stock hint feasibility. Paired DBL_MAX = no price. Finite hinted outside zero-hint study.',
                predicted_delta=dict(path=checked['k4']['path'], units='100*(T/S - 1)',
                                     finite='original K4 F0 only', stock_refusal=None, zero='separate comparator'),
                measured_delta=None, evidence=dict(coverage=checked, routes=routes()))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--mechanisms-only', action='store_true')
    mode.add_argument('--write', action='store_true')
    args = parser.parse_args()
    if args.mechanisms_only:
        mechanisms_only(parse(RECORD.read_bytes())['evidence']['routes']['clocks'])
    else:
        result = audit()
        publish(RECORD, encode(result), args.write)
        print('K4', dict(result['evidence']['coverage']['groups']['supply']['all']))
