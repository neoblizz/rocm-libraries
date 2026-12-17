#!/usr/bin/env python3
"""Usage: python3 tools/codex_struct/recovery.py [--write] — evidence-only amendments, not dispatch rules."""

import argparse

import device
import diagnostics
import score
from panel import CASES, EDITS, MAG, blob, digest, encode, load, publish, require
from topology import binding, snapshot


RECOVERY = EDITS / 'codex-struct-recovery.json'
CAP = 'graph-core-col-band-cap'
START = 'graph-core-uso2-keep-start-count'
SPLIT = 'graph-core-uso1-split'
M4 = 'graph/edits/graph-mag2-m4-cap.json'


def amendment(pattern_id, cases, sign, limit, handoff, correction):
    path = 'graph/patterns/' + pattern_id + '.json'
    raw = blob(MAG, path)
    pattern = load(raw)
    require(pattern['schema'] == 'polymorphic-tensile/graph-v2-pattern/1' and pattern['id'] == pattern_id,
            'wrong source pattern')
    require(all(row['trigger'] == pattern['trigger']['edit'] for row in cases.values()), 'wrong trigger')
    changes = [dict(op='test', path='/expected_recovery/sign', value=pattern['expected_recovery']['sign']),
               dict(op='replace', path='/expected_recovery/sign', value=sign)]
    if pattern_id == CAP:
        changes.extend([dict(op='test', path='/limits/0', value=pattern['limits'][0]),
                        dict(op='replace', path='/limits/0', value=limit)])
    elif 'limits' in pattern:
        changes.append(dict(op='add', path='/limits/-', value=limit))
    else:
        changes.append(dict(op='add', path='/limits', value=[limit]))
    return dict(source=path, sha256=digest(raw), trigger=pattern['trigger'], compensation=pattern['compensation'],
                patch=changes, measured_recovery=list(cases), handoff_note=handoff, requested_note_change=correction)


def counts(case, pin, row, arms):
    tiles = (case.rows // pin.height) * (case.cols // pin.width)
    grid = [tiles, tiles * case.parts]
    bindings = (device.RAW / (row['trial_batch'] + '-measure.txt')).read_text().splitlines()
    launched = [int(line.split()[12]) for line in bindings if line.startswith('BIND ' + case.name + ' ')]
    require(launched == grid, 'wrong launch counts')
    groups = [arm['regime']['groups'] for arm in arms]
    if case.cap:
        cohort = min(tiles, 32 * pin.occupancy)
        require(groups == [cohort, cohort], 'wrong representative cohort')
    else:
        cohort = None
        require(groups == grid, 'wrong split grid')
    return dict(cohort_groups=cohort, launch_groups=grid)


def export_edits(frozen, trials):
    pins = binding()
    cap, split = {}, {}
    with snapshot() as (core, _, _):
        for case in CASES:
            if case.role != 'test':
                continue
            key, pin = case.name, pins[case.index]
            row, forecast = trials['edits'][key], frozen['predictions'][key]
            arms = forecast['arms']
            item = dict(index=pin.index, uid=pin.uid, problem=row['problem'], family=case.family,
                        trigger=case.trigger, edit=case.edit, graph_path=f'predictions.{key}.edge_ids',
                        predicted_delta=row['prices']['model'], measured_delta=row['measured_delta'],
                        evidence=row['evidence'], null_pct=row['null_pct'], sd_pp=row['sd_pp'],
                        words=[f"{arm['word']:08x}" for arm in arms], **counts(case, pin, row, arms))
            if case.cap:
                starts = core.e1_start_count(case.cell(pin))
                require(starts == 2 and pin.uid != pins[10555].uid and case.cols != 512,
                        'not the out-of-guard packet test')
                cap[key] = dict(**item, E1_SU=starts, band_handoff_eligible=False, workspace_bytes=0)
            else:
                scratch = arms[1]['regime']['workspace_bytes']
                require(scratch == 4 * case.parts * case.rows * case.cols, 'scratch mismatch')
                split[key] = dict(**item, workspace_bytes=scratch, logical_partial_bytes=2 * scratch,
                                  post_helper=device.post_name(case.parts))
    require(list(cap | split) == list(trials['edits']), 'missing recovery evidence')
    return cap, split


def document():
    frozen, trials, primary = diagnostics.verified()
    require(not any(entry['passes'] for entry in primary['decision'].values()), 'unexpected acceptance')
    cap, split = export_edits(frozen, trials)
    updates = {
        CAP: amendment(CAP, cap, 'indeterminate: fewer B phases alone cannot price the lost spread',
                       'Original panels separate; later paired M4 on 10555. C1-C6 outside the guard all cost time.',
                       'pt/handoff-col-band-cap:handoff/col-band-cap.md',
                       'Append M4 host F/C separately; no expansion from the three qualified problems on UID '
                       '366143595390346780. The six new forced-word tests do not time the patched host.'),
        START: amendment(START, cap, 'not fixed on the over class; keeping the start count can cost time vs COL',
                         'C1-C6: E1_SU=2 gives the same action as the band cap. Do not stack or infer E1/OFF.',
                         'pt/handoff-uso2-start-count:handoff/uso2-start-count.md',
                         'Add forced-word counterexamples vs COL only. Preserve original E1/OFF measurements '
                         'and the grouped-launch exclusion.'),
        SPLIT: amendment(SPLIT, split, 'underfill can help; full grids mixed; no portable K or pass price',
                         'g2 at 8/40 groups vs clamp supports guarded checks, not parity. Full g2/g8 mixed. '
                         'USO1 and workspace mandatory in these trials.', None,
                         'No separate split handoff or new product fix. Do not enable from these prices.'),
    }
    m4_raw = blob(MAG, M4)
    history = load(m4_raw)
    require(digest(blob(MAG, history['frozen']['path'])) == history['frozen']['sha256'], 'unbound M4 forecast')
    return dict(schema='codex-struct/pattern-amendments/1', session='codex-struct', source_commit=MAG,
                status='advisory JSON patches on native patterns by id; no dispatch, price or guard changes',
                forecast=score.FREEZE, graph_paths='graph/edits/codex-struct-frozen.json',
                measurement=score.ACQUISITION, result=diagnostics.SCORED, heldout_sha256=digest(encode(trials)),
                units='latency percent vs trigger, positive slower; launch_groups and words in reference, edit order',
                regime=frozen['regime'] + '; dense batch 1, WGM8, alpha=1, beta=0, same pinned kernel',
                cost=dict(packing_bytes=0, new_code_objects=0, cap_extra_launches=0, split_extra_launches=1,
                          split_workspace='4gMN FP32 bytes; 8gMN logical write+read bytes, not measured DRAM',
                          host='not priced; see native patterns for host overhead and API scope'),
                gates='exact CPU fill and replicated columns on both arms, also rows for split; not across arms',
                not_measured='shipped baseline, host cap computation, grouped launches, library selection',
                action_aliases=[dict(patterns=[CAP, START], cases=list(cap), count_once=True)],
                pattern_updates=updates, edits=cap | split,
                historical_context_only=dict(source=M4, sha256=digest(m4_raw), index=10555,
                                             scope=history['evidence_scope'], paired=history['edits']['F/C']))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    result = document()
    publish(RECOVERY, result, args.write)
    for name, pattern in result['pattern_updates'].items():
        print(name, pattern['measured_recovery'])
