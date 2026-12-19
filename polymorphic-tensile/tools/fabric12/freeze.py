"""Usage: tools/fabric12/cpu.sh freeze [--write] (builder inputs and P3b graph edit)."""

import argparse

from add11 import adapter
from attr11 import released, suite19
from busyrate9 import forecast_c, forecast_d, reduction
from fabric12 import calibrate, control, edge, pricing, probe, replay, sign
from ga3_10 import frontier, roster
from graph_origami import extensions
from graph_origami.evidence import GRAPH, ROOT, encode, git, parse, publish, require, sha, verified
from model12 import pricing as parent


ARM_PIN = '196ccc2432f37e6cca3f69546342bf8461dc7389'
MANIFEST = sign.OUT / 'inputs.json'
EDIT = ROOT / 'graph/edits/codex-fabric12-fabric.json'


def hashes(paths, pin):
    return {str((ROOT / path).relative_to(ROOT)): sha(verified(path, pin)) for path in paths}


def exposed_inputs():
    prior = parse(verified(suite19.FROZEN, released.T19_PIN))['predicted_delta']
    panels = {}
    for group in sign.PANEL_KEYS:
        source = prior[group]
        reveal = source['evidence']['reveal']
        require(reveal == suite19.REVEALS[source['panel']], 'not the T19 release')
        files = [f'graph/eval11/{source["panel"].lower()}-{suffix}' for suffix in ('labels.jsonl', 'score.json')]
        labels = {path: sha(released.read_at(reveal, path)) for path in files}
        require(labels[files[0]] == source['evidence']['hashes']['labels.jsonl'], 'different exposed labels')
        paths = [suite19.OUT / (group.lower() + suffix) for suffix in ('-r.jsonl', '-w.jsonl', '-ranks.json')]
        panels[group] = dict(reveal=reveal, revealed_only=labels, jobs_sha256=source['jobs_sha256'],
                             forecast=hashes([source['path']], released.T19_PIN), reduced=hashes(paths, sign.BASE))
    return dict(panels=panels, registration=released.T19_PIN, t19=hashes([suite19.FROZEN], released.T19_PIN),
                runs=hashes([suite19.OUT / 'runs.jsonl'], sign.BASE),
                private='T19 R visits with no invalid flag: receipt.json, stdout and pmc.gz identified by '
                        'run, GPU, case and receipt digest in the corresponding -r.jsonl. No new GEMM counts.',
                sign_pin=probe.PREMISE, sign=hashes([sign.OUT / 'sign.json', *[
                    sign.OUT / (group.lower() + '-visits.jsonl') for group in sign.PANEL_KEYS]], probe.PREMISE))


def backend_inputs():
    ladder = parent.inputs()[0]
    policy = 'graph/edits/codex-model12-p1.json'
    core = hashes([GRAPH, 'graph/eval11/l4-plan.json', 'graph/cover11/fp8-array-rates.json',
                   'tools/add11/adapter.py', 'tools/add11/components.cpp', 'tools/eval10/panel.py',
                   'tools/perfwave9/forecast.py', 'tools/perfwave9/protocol.py', 'tools/ga3_10/forecast.py',
                   'tools/ga3_10/factorial.py', 'tools/ga3_10/roster.py', 'tools/xcov11/price.py',
                   'tools/xcov11/wire.py', 'tools/cover11/wire.py', 'tools/cover11/price.py'], sign.BASE)
    return dict(p1=pricing.PARENT, model=hashes(['tools/model12/pricing.py', parent.CONFIG], pricing.PARENT),
                p1_registration={policy: sha(released.read_at(pricing.PARENT, policy))}, base_inputs=core,
                C=forecast_d.PARENT, ladder=hashes([forecast_c.HELD, *reduction.TABLES, *ladder['sources']],
                                                  forecast_d.PARENT),
                refill_pin=roster.TERM, refill=hashes([frontier.PROFILE], roster.TERM),
                constants={extensions.CONSTANTS: extensions.constants()[1]},
                libraries={key: ladder[key] for key in ('stock', 'ext', 'rate', 'native')},
                breakdown=adapter.native()[1],
                launch='shared/origami/include/origami/heuristics.hpp:POSTGSU_KERNEL_LAUNCH_OVERHEAD at rate revision')


def synthetic_inputs(record):
    pin = record['evidence']['pin']
    prediction = parse(verified(control.FROZEN, pin))
    evidence = [calibrate.CAPTURES, calibrate.LEDGER, calibrate.PROFILE, 'graph/edits/codex-fabric12-control.json']
    return dict(probe=pin, freeze=hashes([control.FROZEN, *prediction['staged']], pin),
                binary=prediction['binary_sha256'], assembly=prediction['assembly_sha256'],
                captures=pricing.CAPTURE, projection=hashes(evidence, pricing.CAPTURE),
                private=record['evidence']['chunks'],
                excluded='2^22 transfer is reported, not a rate, width, cutoff or eligibility input. '
                         'Loader refusal and sampler logs are operational diagnostics only.')


def manifest(replayed, measured):
    tools = ['tools/fabric12/' + name for name in ('cpu.sh', 'freeze.py', 'replay.py', 'test_pricing.py',
                                                 'test_edge.py', 'test_sign.py')]
    return dict(schema='fabric12/inputs/1', base=sign.BASE, base_tools_tree=git('rev-parse',
                sign.BASE + ':polymorphic-tensile/tools'), pricing_pin=ARM_PIN,
                arm=hashes(['tools/fabric12/' + name for name in ('pricing.py', 'edge.py', 'sign.py')], ARM_PIN),
                checks={path: sha((ROOT / path).read_bytes()) for path in tools},
                exposed_sign=exposed_inputs(), parent=backend_inputs(), synthetic=synthetic_inputs(measured),
                replay={group: info['sources'] for group, info in replayed['panels'].items()},
                phase12_label_inputs=[], phase12_score_inputs=[], phase12_panel_inputs=[],
                context_only=[
                    'User directives, untracked session steering through R25–26, private pool routing only',
                    'Base README.md, AGENTS.md, CLAUDE.md, notes/* (including claude-steer-11, codex-attr11, '
                    'codex-review-12, decisions, existing-agentic-flows), handoff/origami-mechanisms.md',
                    'Base graph/attr11/hypotheses.json; orchestration/specs/{_common,practices,codex-fabric12}.md',
                    'Base orchestration/bin/{ptgate,ptpool,ptq}, ptpool.sh, finalize-history.sh and smoke suites',
                    'Repository and hipBLASLt/TensileLite guidance, skills, testing and harness docs; '
                    'StinkyTofu harness methodology; Origami code and documentation',
                    'Background only: PR 17802 and prior Stream-K campaign and work-stealing branches',
                    'notes/claude-steer-12.md:S1-S5 (c0abdd81c2a, 035c6419226)',
                    'notes/codex-model12.md:M0-M2 and graph/edits/codex-model12-p1.json (671aebfb541)',
                    'notes/codex-eval12.md:structural supply and protocol only (0276921fb1e, e5b70d78179)',
                    'notes/codex-fabric12.md:F0-F5; prior loader refusal receipt, HOLD checks and ptq idle samples'])


def freeze():
    profile, pins = pricing.inputs()
    measured = parse(verified(calibrate.PROFILE, pricing.CAPTURE))
    replayed = parse(replay.PATH.read_bytes())
    require(all(replayed[key] == value for key, value in pins.items()), 'wrong replay inputs')
    sign_report = parse(verified(sign.OUT / 'sign.json', probe.PREMISE))
    require(sign_report['panels']['L8A']['sign']['positive'], 'native Float sign premise failed')
    sources = encode(manifest(replayed, measured))
    record = dict(schema='fabric12/pricing-freeze/1', deployment=False, edit='gsu_strict', method=edge.METHOD,
        ops=['Keep incumbent and USO1. Force GlobalSplitU 1 -> 2; propagate the existing GA2 post closure.',
             'Add OUTPUT_EA_REQUESTS and one joint incremental service floor beneath F2; leave refill alone.'],
        nodes=['GlobalSplitU', 'GlobalAccumulation', 'POSTGSU', 'REDUCTION_TRAFFIC', 'OUTPUT_EA_REQUESTS', 'TIME'],
        edges=['perf:REDUCTION_TRAFFIC->OUTPUT_EA_REQUESTS', 'perf:POSTGSU->OUTPUT_EA_REQUESTS',
               'perf:OUTPUT_EA_REQUESTS->TIME'], structural_changes=[],
        regime='gfx942 MI300X 304 CU 750 W; static protected GA2 batch-one additions only; X3f native Float. '
               'No selection, replacement, tuning or fallback to another kernel.',
        predicted_delta=dict(path='GSU -> two FP32 partial planes + one post -> outside-main-read EA requests -> '
                             'joint output service less amount already paid in F2 -> TIME',
            requests='2*ceil(4*M*N/write_width) + 2*ceil(4*M*N/read_width)', profile=profile,
            paid='weighted T epilogue + incremental F2 store + one active T post - weighted S epilogue',
            active_post='profiled replacement or native fallback, never both; zero incremental store on fallback',
            gap='max(0, launch_cycles + cycles_per_request * requests - paid)', launch_cycles=edge.LAUNCH,
            S='Origami F2+GA3(S)', T='Origami F2+GA3(T) + gap', cycles='T - S', pct='100*(T/S-1); positive slower',
            command='tools/fabric12/cpu.sh pricing PLAN KERNELS PACKETS --power-cap-w 750 --cus 304',
            field='rows[id].delta_pct["F2+GA3+fabric"]', default_changed=False),
        evaluation=dict(owner='codex-eval12', panel='FB', seed=12004, primary='F2+GA3+fabric minus F2+GA3',
            metric='difference of median absolute log(T/S) errors; paired body bootstrap 95% upper < 0',
            controls=['F0', 'zero'], prerequisites='fresh disjoint panel, D27, own committed and pushed forecast'),
        measured_delta=None, evidence=dict(inputs='graph/fabric12/inputs.json', inputs_sha256=sha(sources),
            sign='graph/fabric12/sign.json:panels.L8A; exposed association only, not a calibration',
            calibration='graph/edits/codex-fabric12-control.json; 2^24 synthetic only; 2^22 check underprices by 29.04%',
            replay='graph/fabric12/replay.json; activation only, no new outcomes', replay_sha256=sha(replay.PATH.read_bytes()),
            phase12_label_inputs=[], phase12_score_inputs=[], **pins))
    return sources, encode(record)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    for path, content in zip((MANIFEST, EDIT), freeze(), strict=True):
        publish(path, content, args.write)
