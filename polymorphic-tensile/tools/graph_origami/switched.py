"""Usage: tools/origami_eval.py {fresh-controls,switched} [--write]. No outcomes or timing inputs."""

from collections import Counter
import math
from pathlib import Path

import graph_core as core
from graph_origami import backend, device, extensions, freeze
from graph_origami.evidence import BASE, GRAPH, OUT, ROOT, encode, git, parse, publish, require, sha, verified


STOCK_ARCHIVE = '11dcdbbaeb18ff87fdd3b652edc9e335405f7705'
P3 = 'graph/graph-mag2-p3-constants.json'
MAPPING = 'graph/origami/mapping.json'
CONTROLS = OUT / 'fresh-controls.json'
SWITCHED = OUT / 'switched.json'
PRIMARY = tuple(name for name in extensions.SWITCHES if name != 'sliding')
CODE = (*freeze.CODE, P3, MAPPING, 'tools/graph_origami/extensions.py', 'tools/graph_origami/switched.py',
        'tools/graph_origami/fresh.py', device.PROBE, device.DRIVER, device.FRESH.relative_to(ROOT).as_posix(),
        device.BUILD.relative_to(ROOT).as_posix())


def metadata(path, write, native, panel):
    previous = None if write else parse(path.read_bytes())['receipt']
    model = git('rev-parse', 'HEAD') if write else previous['model_commit']
    recipe = {name: sha(verified(name, model)) for name in CODE}
    api = backend.binding(native)
    binary = sha(Path(api._pyorigami.__file__).read_bytes())
    if previous and previous['original_binary'] != binary:
        print('Independent build; requiring matching sources and all forecast bytes.')
    return dict(schema='graph-origami/forecast/1', model_commit=model, model_sha256=recipe,
                source_revision=native, native_trees={name: git('rev-parse', f'{native}:{name}') for name in backend.TREES},
                original_binary=previous['original_binary'] if previous else binary,
                frame_sha256=sha(encode(panel)), mapping_sha256=recipe[MAPPING], calibration=[],
                units='cycles and 100*(after-before)/before, positive slower',
                reference='fixed incumbent UID; no dispatch selection or observed time')


def previous_price(before, after, constants):
    """P3 structure, not gated or anchored. The controls do not feed the native model."""
    costs, _ = core.log_cost(before, constants, base_us=None)
    changed, _ = core.log_cost(after, constants, base_us=None)
    terms = [changed.get(key, 0.) - costs.get(key, 0.) for key in sorted(changed.keys() | costs.keys())]
    return 100 * math.expm1(sum(terms))


def controls(write):
    panel, graph = device.frame(), parse(verified(GRAPH))
    receipt = metadata(CONTROLS, write, BASE, panel)
    constants = {key: entry['value'] for key, entry in core.PRIOR_CONSTANTS.items()}
    constants.update(parse(verified(P3))['p3_constants'])
    rows = []
    for case in panel['rows']:
        kernel = panel['kernels'][case['uid']]
        before, after, *_ = backend.close(kernel, case['cell'], case['base'], case['edit'], graph)
        prediction = freeze.forecast(case, panel['kernels'], graph)
        rows.append(dict(prediction, p3_structure=previous_price(before, after, constants), zero=0.))
    publish(CONTROLS, freeze.freeze_bytes(receipt, rows), write)


def switched_row(case, incumbent, graph, stock):
    identity = {key: case[key] for key in ('id', 'uid', 'cohort', 'family', 'source_index', 'edit', 'base')}
    require(all(case[key] == stock[key] for key in ('id', 'uid', 'family', 'cohort')), 'stock join mismatch')
    methods = PRIMARY + (('sliding',) if case['cell']['arch'] == 'gfx1201' else ())
    if case['refusal']:
        require(stock['refusal'] == case['refusal'] and not incumbent, 'priced an excluded incumbent')
        return dict(identity, refusal=case['refusal'], delta_pct=dict.fromkeys(methods),
                    delta_cycles=dict.fromkeys(methods))
    require(incumbent['index'] == case['source_index'] and incumbent['uid'] == case['uid'], 'wrong kernel')
    before, after, *_ = backend.close(incumbent, case['cell'], case['base'], case['edit'], graph,
                                       revision=extensions.NATIVE)
    result = extensions.transition(incumbent, before, after, methods, reference=stock)
    require(result['delta_pct']['stock'] == stock['delta_pct'], 'stock delta drift')
    require(all(result[side]['launch']['stagger']['staggerU'] == stock[side]['effective_su']
                for side in ('before', 'after') if 'launch' in result[side]), 'stagger drift')
    if case['cohort'] == 'F':
        result['delta_pct'].update(p3_structure=stock['p3_structure'], zero=stock['zero'])
    return dict(identity, **result, refusal=stock['refusal'], closure=stock['closure'], changed=stock['changed'])


def assemble(path, write, panel, graph):
    receipt = metadata(path, write, extensions.NATIVE, panel)
    if path == device.PREDICTIONS:
        source = verified(CONTROLS, receipt['model_commit'])
        receipt.update(build_sha256=sha(verified(device.BUILD, receipt['model_commit'])),
                       plan_sha256=sha(encode(device.plan(panel))), protocol=device.REGISTRATION)
    else:
        source = verified(freeze.STOCK, STOCK_ARCHIVE)
    stock = parse(source)
    constants, digest = extensions.constants()
    receipt.update(reference_sha256=sha(source), reference_model=stock['receipt']['model_commit'],
                   native_inputs=constants, native_inputs_sha256=digest,
                   switches=extensions.SWITCHES, sensitivity='sliding on local only',
                   memory='dense; warm local, rotating inputs on CDNA; no fitted capacity',
                   launch='static SK planned grid/reduction, executed queue or DP parts; no autoselection')
    rows = []
    for case, reference in zip(panel['rows'], stock['rows'], strict=True):
        kernel = None if case['refusal'] else panel['kernels'][case['uid']]
        rows.append(switched_row(case, kernel, graph, reference))
    if path == device.PREDICTIONS:
        device.verify_plan(dict(receipt=receipt, rows=rows), panel, verified(device.BUILD, receipt['model_commit']))
    return freeze.freeze_bytes(receipt, rows), Counter((row['cohort'], row['refusal'] or
            ('paired' if all(row['delta_pct'][key] is not None for key in PRIMARY) else 'partial')) for row in rows)


def switched(write):
    historical, graph = freeze.inputs()
    fresh, fresh_support = assemble(device.PREDICTIONS, write, device.frame(), graph)
    old, old_support = assemble(SWITCHED, write, historical, graph)
    print('switched', fresh_support + old_support)
    publish(device.PREDICTIONS, fresh, write)
    publish(SWITCHED, old, write)
