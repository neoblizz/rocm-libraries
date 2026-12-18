"""Usage: from ga2r12.decision import qualify, contract  # H−1/H1a/H2a; no trial data."""

from ga2r12 import trial
from graph_origami.evidence import require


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
