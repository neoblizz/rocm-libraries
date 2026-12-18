"""Usage: from ga2r12.decision import qualify, contract  # H−1/H1a/H2a; no trial data."""

from eval12.forecast import P1
from ga2r12 import trial
from ga3_10.frontier import CYCLES_PER_US
from graph_origami.evidence import GRAPH, git, parse, require, sha, verified


def anchors():
    """Validate the independent array probe against both its raw ledger and the P1-era registry."""
    registry = parse(git('show', f'{P1}:polymorphic-tensile/orchestration/ledger/frozen.json'))
    parent = 'graph/edits/codex-model12-p1.json'
    calibration = parse(verified('graph/eval11/l4-plan.json', P1))['calibration']
    profile = 'graph/cover11/fp8-array-rates.json'
    receipt = 'orchestration/ledger/busyrate9-fp8-array.jsonl'
    base = 'graph/busyrate9/clocks.json'
    hashes = {path: sha(verified(path, P1)) for path in (parent, profile, receipt, base, GRAPH,
                                                        'graph/origami/constants-ext.json')}
    require(all(registry['polymorphic-tensile/' + path]['sha256'] == hashes[path] for path in (parent, profile)),
            'unregistered model or clock')
    source = verified(profile, calibration['revision'])
    array = parse(source)
    require(calibration['profile'] == profile and sha(source) == hashes[profile] == calibration['sha256']
            and hashes[receipt] == calibration['receipt_sha256'] == array['receipt_sha256'] == array['receipt']['sha256']
            and array['sku'] == 'M3000100' and array['power_cap_w'] == 750 and array['arch'] == 'gfx942'
            and array['fills'] == calibration['fills'] == [76, 152, 228, 304]
            and [item['pressure'] for item in array['profiles']] == calibration['pressure_knots'] == [0., .5, 1., 4.],
            'different clock calibration')
    return dict(P1=P1, inputs_sha256=hashes, cycles_per_us=CYCLES_PER_US,
                reference='tools/ga3_10/frontier.py:CYCLES_PER_US; only for endpoint diagnostics',
                grid_groups=array['fills'], F0_ghz=parse(verified(base, P1))['compute_clocks_ghz'],
                F0_source='notes/codex-busyrate9.md:R2; graph/busyrate9/clocks.json:ladder',
                Fp8_ghz=array['profiles'], Fp8_revision=calibration['revision'],
                Fp8_source='notes/codex-cover11.md:C14,C23; synthetic FNUZ array, 750 W, no GEMM fit',
                rule='For each serialized endpoint: p = 512 * warm modeled L2 miss bytes / '
                     '(2 * tiles * MT0 * MT1 * ceil(K/DU) * DU). Linear interpolation with endpoint clamping '
                     'in pressure then main grid. Scale compute before overlap, not duration or helper.',
                implementation=['tools/cover11/price.py:pressure,clock', 'tools/busyrate9/neighbors.py:rates',
                                'tools/busyrate9/held.py:price', 'handoff/origami-mechanisms.md:Static MI300X compute rate'])


def qualify(sites, transfer):
    """The two sweeps decide separately. SG and the verification queues have no vote."""
    require(isinstance(transfer, bool), 'missing H1 transfer decision')
    effects = {}
    for site in ('pool', 'slurm'):
        clock = sites[site]['matched']['B']
        joint = sites[site]['support']['AB']
        require(0 < joint['n'] <= clock['n'], 'missing matched support')
        methods = clock['methods']
        effects[site] = dict(clock_n=clock['n'], joint_n=joint['n'],
                             B_minus_P1=methods['B']['absolute'] - methods['P1']['absolute'],
                             B_net_minus_P1=methods['B']['net'] - methods['P1']['net'],
                             C_minus_B=joint['methods']['C']['absolute'] - joint['methods']['B']['absolute'])
    clock_ok = all(row['B_minus_P1'] < 0 for row in effects.values()) and effects['pool']['B_net_minus_P1'] >= 0
    post_ok = transfer and all(row['C_minus_B'] < 0 for row in effects.values())
    require(clock_ok, 'clock premise failed; no B or C freeze')
    return dict(matched=effects, H1_transfer=transfer, choice='C' if post_ok else 'B')


def contract():
    return dict(
        cohort=trial.COHORT, method=trial.METHOD, seeds=trial.SEEDS, minimum=trial.MINIMUM, cap=trial.MAXIMUM,
        status='Preregistered, untested. Independent phase-13 evaluator only. No fresh access in phase 12.',
        population='First blind-designated new stock gfx942 release; all reachable static scalar X1 and X1-F '
                   'FNUZ GA2 natural 2->1, batch 1, protected USO1, single M3000100 pool machine 304 CU 750 W.',
        exclusion='Seal all predecessors, candidates and old+new catalog first. Include every phase-12 registration, '
                  'reserve, parent, rejection, gate, exposure and attempt (timed or not), earlier calibration and '
                  'intervening exposures. Close numeric UID, symbol, padded and stripped main text transitively '
                  'including unselected aliases; block problems separately. See notes/codex-ga2r12.md:H2a.',
        draw='tools/ga2r12/trial.py:draw; SG file-first removals, one per fresh alias component and problem. '
             'No top-up, no price filter. Same-card fresh processes per eval11.registry.replicas, one GA2/g>1 cell.',
        admission='Independently audit exclusions, selector, D27, serialized identity, protected launches and four '
                  'untimed gates per arm. Replay parent.bind and calculate from bytes. Push registration and gate, '
                  'then all prices and packet digests before timing; D13 on both clocks; eval12.audit reveal rules.',
        analysis='tools/ga2r12/trial.py:evaluate; all first.observed in plan order, including unresolved. '
                 'eval10.score.resolve unchanged. P1 for structural abstentions. No repeat pooling.',
        bootstrap=dict(unit='body', draws=10000, percentiles=[2.5, 97.5], paired=True),
        magnitude='Upper CI of median absolute ln-ratio error GA2R minus median absolute ln-ratio error P1 < 0.',
        sign='GA2R unrounded percent < 0 calls a gain. Lower CI of (wins-losses)/N vs always slower > 0; '
             'wins/(wins+losses+unresolved calls) > .51 AND wins/resolved gains > .16. Undefined fails.',
        descriptive='Paired net vs P1; per file and cell; 10% pair budget vs P1, structural, area and random.',
        decline='Both primaries required. Either fails or ties: decline. Insufficient supply, unverifiable history, '
                'incomplete registration, gates, identity, prices or receipts: untested. Retain P1 in either case. '
                'No redraw, tuning, budget rescue or automatic enablement.')
