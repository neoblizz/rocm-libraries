"""Usage: tools/cpu11/shadow.sh controls --write|--check. Origami W1 counterfactuals before any timing."""

import argparse
import math
from pathlib import Path
import subprocess

from codex_review_library import read
from cpu11 import native, support, supply, wire
from gfx1201_9.panel import LIB, json_lines
from gfx1201_9.predict import regime, transition
from gfx1201_9.worker import signatures
from gfx1201_10.issue_predict import estimate
from gfx1201_10.predict import NATIVE
from gfx1201_10.traversal_predict import EDIT
from gfx1201_axis.worker import PTQ
from graph_core import ceil_div
from graph_origami import backend, extensions
from graph_origami.evidence import GRAPH, ROOT, encode, parse, publish, require, sha, unique, verified
from graph_origami.panel import local_kernel


WIRE = '642b61c0efad62dd36332b87ec6eaf4a5894719f'
PROBE = support.DATA / 'shadow'
PILOT = supply.OUT / 'w-pilot.json'
PRICES = supply.OUT / 'w-pilot-forecast.jsonl'
EDIT_PATH = ROOT / 'graph/edits/codex-cpu11-w-pilot.json'
METHODS = ('stock', 'issue', 'traffic', 'total')
CHAIN = 3 * (38 + 40 + 38 + 38)
PRIMARY = dict(contrast='B/N', estimator='total', references=['zero', 'issue'], n=96, draws=10000, seed=wire.SEED,
               statistic='median absolute error difference on paired first-pass log latency ratios',
               interval='paired percentile 95%, numpy default_rng integers over bodies with replacement',
               pass_iff='complete gates, two passes and valid controls; both upper bounds strictly below zero')
PROTOCOL = dict(arms='N native 8, B native 1, G guarded 8, H guarded 8 work 1 order, J guarded 1, U N clone',
                gate='exact, rows, columns, mixed, two poisons, bitwise D; same bytes except traversal at offset 8',
                repeat='all gate, all first, all repeat, fresh processes; no substitutions',
                blocks='12 rotated mirrors; 4 checked warmups + 1 checked event in each of 144 slots',
                log='median of paired differences of mirror-mean logarithms; after minus before',
                within='max of U/N SD and median absolute block difference, median absolute mirror gap on each arm',
                between='per contrast max(.035, median absolute first-repeat gap excluding this body)',
                controls='refuse if G/N or J/B clears both floors twice with same sign on a body or panel medians '
                         'both exceed .035 in absolute value with same sign; no equivalence inference',
                resolution='S9.3; for changes under 3% also require the same resolved direction on the repeat',
                secondaries='all contrasts, clone, controls, repeats, sign, rank, S9.3/S9.4, K and work margins',
                dispatch=False)


def combine(case, endpoints, work):
    """Separate the positive setup from its output coordinates, without doubling the issue bill."""
    resident = work['on']['live']
    require(resident == work['wgm1']['live'] and 0 < resident <= case['grid'] and
            work['on']['requested'] == work['wgm1']['requested'], 'different dispatch work')
    issue = work['on']['extra_cycles']
    dependent = CHAIN * ceil_div(case['grid'], resident)
    setup = max(issue, dependent)
    require(issue > 0 and work['wgm1']['extra_cycles'] == 0 and
            endpoints['on']['cycles']['stock'] == endpoints['wgm1']['cycles']['stock'], 'issue not isolated')
    arms = {}
    for label in wire.LABELS:
        side = 'on' if label in ('N', 'G', 'U') else 'wgm1'
        positive = label in ('N', 'G', 'H', 'U')
        source = endpoints[side]
        cycles = source['cycles']
        totals = dict(stock=cycles['stock'], traffic=cycles['traffic'],
                      issue=cycles['stock'] + (issue if positive else 0),
                      total=cycles['traffic'] + (setup if positive else 0))
        require(all(backend.valid_cost(value) for value in totals.values()) and
                (label == 'H' or totals['issue'] == cycles['issue']), 'unsupported endpoint')
        arms[label] = dict(traversal=wire.TRAVERSAL[label], word=source['word'], axes=source['axes'],
                           order=source['traversal'] & 65535, positive=positive, cycles=totals,
                           valu_slots=33 if positive else 0, traffic=source['traffic'],
                           input_sha256=source['input_sha256'], distinct=work[side]['distinct'])
    contrasts = {}
    for name in wire.PAIRS:
        entry = transition(arms, name, METHODS)
        entry['delta_cycles']['zero'] = 0
        after, before = (arms[tag] for tag in name.split('/'))
        entry['delta_work'] = dict(valu_instructions=(after['valu_slots'] - before['valu_slots']) *
                                   case['grid'] * (case['threads'] // 32),
                                   **{key: after['traffic'][key] - before['traffic'][key]
                                      for key in ('l2_miss_bytes', 'dram_read_bytes')})
        contrasts[name] = entry
    for method in METHODS:
        delta = {pair: contrast['log_ratio'][method] for pair, contrast in contrasts.items()}
        require(delta['B/N'] == delta['J/G'] and not any(delta[key] for key in ('G/N', 'J/B', 'U/N')) and
                math.isclose(delta['J/G'], delta['H/G'] + delta['J/H'], abs_tol=1e-14), 'nonadditive log path')
    return dict(arms=arms, contrasts=contrasts, resident=resident, requested=work['on']['requested'],
                issue_cycles=issue, dependent_cycles=dependent, setup_cycles=setup)


def price(case, proof, record, graph):
    path = dict(proof, id=case['id'], uid=case['uid'])
    natural = estimate(case, record, path, graph)
    kernel = local_kernel(record)
    before, after, _, _ = backend.close(kernel, regime(case), '', EDIT, graph, revision=NATIVE)
    work = {}
    for index, (side, cell) in enumerate((('on', before), ('wgm1', after))):
        work[side] = native.endpoint(case, kernel, cell, side, proof['valu_slots'], natural['ends'][side])
        require(work[side]['dispatch'] == natural['dispatch_sha256'][index], 'different permutation')
    return dict(id=case['id'], uid=case['uid'], index=case['solution_index'], code=case['code'], image=proof['image'],
                recipe_sha256=natural['recipe_sha256'], graph_trace=natural['graph_trace'],
                dispatch_sha256=natural['dispatch_sha256'], command_sha256=sha(encode(wire.job(case, proof))),
                **combine(case, natural['ends'], work))


def forecasts(cases, proofs):
    device = Path('/dev/dxg')
    require(not device.exists() or device.samefile('/dev/null'), 'hide GPU before loading Origami')
    backend.binding(NATIVE)
    import _wgm_issue

    archive = parse(verified(support.SINGLE / 'probe.json', supply.BASE))
    require(sha(Path(_wgm_issue.__file__).read_bytes()) == archive['native_module'] and
            extensions.constants()[1] == sha(verified('graph/origami/constants-ext.json', supply.BASE)),
            'changed issue observer or traffic constants')
    graph = parse(verified(GRAPH, supply.BASE))
    tables = parse(verified(support.SINGLE / 'inventory.json', supply.BASE))['tables']
    records = {}
    for name in sorted({case['file'] for case in cases}):
        info = tables[name]
        path = LIB / info['release']
        require(sha(path.read_bytes()) == info['release_sha256'], 'changed release')
        records.update(unique((item['index'], item) for item in read(path)['solutions']))
    rows = []
    for case in cases:
        index = case['solution_index']
        proof = proofs[index]
        wire.job(case, proof)
        rows.append(price(case, proof, records[index], graph))
    return rows


def seal():
    baseline = parse(verified(support.SINGLE / 'probe.json', supply.BASE))
    source = Path(__file__).parent
    files = [source / name for name in ('wire.py', 'shadow.patch', 'build.sh', 'instrument.py', 'support.py')]
    files.extend(ROOT / 'tools/gfx1201_10' / name for name in ('wgm.patch', 'checked.patch', 'wgm_build.sh'))
    build = signatures(PROBE, ROOT / support.SINGLE / 'inventory.json', files)
    require(all(build[key] == baseline['signatures'][key] for key in ('host', 'device_files', 'device_manifest'))
            and sha((PROBE / 'native/events.cpp').read_bytes()) == baseline['signatures']['assembled'],
            'not the checked WGM base')
    require(all(sha(verified(name, WIRE)) == digest for name, digest in build['sources'].items()), 'source drift')
    return dict(build, staging=sha((PROBE / 'staging.hpp').read_bytes()), baseline=baseline['baseline_commit'])


def graph_edit(population, plan, prices, entries, primary):
    return dict(session='codex-cpu11', edit_ops=[EDIT, 'add_probe(WGM_SHADOW)', 'add_hypothesis(SETUP_DEPENDENCY)'],
                nodes=['WorkGroupMapping', 'WGM_POSITIVE_VALU', 'SETUP_ISSUE', 'RESIDENT_WORKERS',
                       'SETUP_DEPENDENCY', 'TILE_ORDER', 'L2_SERVICE', 'LOWER_SERVICE', 'TIME'],
                edges=['codegen:WorkGroupMapping->WGM_POSITIVE_VALU', 'der:WorkGroupMapping->TILE_ORDER',
                       'perf:TILE_ORDER->L2_SERVICE+LOWER_SERVICE', 'perf:WGM_POSITIVE_VALU->SETUP_ISSUE',
                       'perf:WGM_POSITIVE_VALU,RESIDENT_WORKERS->SETUP_DEPENDENCY',
                       'perf:max(SETUP_ISSUE,SETUP_DEPENDENCY)+TRAFFIC_TIME->TIME'],
                regime=dict(arch='gfx1201', assignment='StaticGrid', batch=1, gsu=1, lsu=1, starts=1,
                            population=population, count=len(entries), wire=WIRE),
                predicted_delta=dict(native=NATIVE, units='cycles and ln(after/before), positive slower',
                                     path='Warm Origami traffic at selected coordinates + positive-path max(issue, '
                                          '462 * ceil(grid/resident)); subtract before on the same kernel',
                                     chain_cycles=CHAIN, contrasts=list(wire.PAIRS), methods=['zero', *METHODS],
                                     primary=primary, prices=str(prices.relative_to(ROOT))),
                measured_delta=None, protocol=PROTOCOL,
                evidence={str(path.relative_to(ROOT)): sha(path.read_bytes()) for path in
                          (plan, prices, support.SUPPORT, Path(__file__), ROOT / GRAPH, ROOT / 'graph/origami/constants-ext.json')})


def freeze(products, write):
    for path in products:
        subprocess.run([PTQ, 'freeze' if write else 'check-frozen', path], check=True)


def controls(write):
    material = parse(verified(support.SUPPORT, WIRE))['exposed']
    cases, proofs, images = support.controls()
    require(material == dict(ids=[row['id'] for row in cases], proofs={str(key): value for key, value in proofs.items()},
                             images=images), 'changed exposed image')
    jobs = [wire.job(row, proofs[row['solution_index']]) for row in cases]
    plan = dict(schema='cpu11/W1/pilot', wire=WIRE, cases=cases, proofs=proofs, images=images, jobs=jobs,
                phases=list(wire.PHASES), protocol=PROTOCOL, local=seal(),
                linux='Require same sources, body, digest-checked private module, gate and order. Pin 7.1 build separately.')
    rows = forecasts(cases, proofs)
    publish(PILOT, encode(plan), write)
    publish(PRICES, json_lines(rows), write)
    record = graph_edit('exposed controls only, no fitting or validation', PILOT, PRICES, rows, PROTOCOL['controls'])
    publish(EDIT_PATH, encode(record), write)
    freeze([PILOT, PRICES, EDIT_PATH], write)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--check', action='store_true')
    mode.add_argument('--write', action='store_true')
    controls(parser.parse_args().write)
