#!/usr/bin/env python3
"""Usage: ROCISA_BACKEND=rocisa PYTHONPATH=<build>/tensilelite/rocisa codex_review_s0.py RUN950V4 PHASE2_DIR.

CPU-only. Re-emit the fixed gfx950 S0 controls from the archived, pruned logic.
"""

import argparse
import re
from pathlib import Path
from statistics import mean

from codex_review_queue import BASE, ceildiv, require
from codex_review_remote import groups, keyed, ordered_times, paired, read, table, verify_log


def emit_panel(directory, source, log, arms, isa, assembler):
    import feature_enable_p2 as phase
    from emit_test_helpers import emit_asm

    cell = source['cell']
    logic = directory / ('fixlogic950' if cell == '2' else 'logic950')
    entry = keyed(read(logic / 'manifest.csv'), 'cell')[cell,]
    require(entry['src_solution'] == source['solution'] and entry['src_file'] == source['file'], 'logic')
    problem, arch, states = phase.fe.load_states(logic / entry['out_file'])
    require(arch == 'gfx950', 'arch')
    evidence = {}
    for arm in arms:
        state = states[int(entry[arm + '_built_index'])]
        kernel, text = emit_asm(isa, assembler, phase.fe.edited_params(state, problem, None))
        require(text and kernel['Valid'] and kernel['GlobalSplitU'] == int(arm == 'inc'), (cell, arm, 'closure'))
        symbol, = re.findall(r'^\.globl (\w+)$', text, re.M)
        if arm == 'inc':
            require(re.search(rf"--Solution UID:\s*{state['SolutionUID']}\s+--Solution name:\s*\w+\s+"
                              rf'--kernel name:\s*{symbol}\s', log), (cell, arm, 'discovery'))
        else:
            section = log.split(f'## summary {arm} rc=0\n')[1].split('## ')[0]
            require(re.findall(r"LAUNCH SUMMARY  kernel='(\w+)'", section) == [symbol], (cell, arm, 'summary'))
        geometry = tuple(kernel[key] for key in ('MacroTile0', 'MacroTile1', 'DepthU', 'NumThreads', 'StaggerU',
                                                  'WorkGroupMapping', 'WorkGroupMappingXCC'))
        require(geometry[:3] == tuple(int(source[key]) for key in ('mt0', 'mt1', 'depthu')), 'tile')
        require(('// Local iteration start' in text) == (arm != 'inc'), (cell, arm, 'local iteration'))
        evidence[arm] = dict(geometry=geometry, occupancy=kernel['CUOccupancy'], **phase.fe.kernel_cost(text))
    for key in ('geometry', 'lds', 'occupancy'):
        require(evidence['inc'][key] == evidence['sk3'][key], (cell, key))
    return evidence


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run', type=Path)
    parser.add_argument('phase2', type=Path)
    args = parser.parse_args()
    import feature_enable_p2 as phase

    phase.fe._setup_generator_paths()
    from toolchain_test_helpers import shared_assembler, shared_full_isa_info_map

    isa, assembler = shared_full_isa_info_map(), shared_assembler()
    frozen = keyed(table(BASE, 'data/feature_enable_p2_frozen_gfx950.csv'), 'cell')
    measured = [row for row in table(BASE, 'data/feature_enable_p2_measured_gfx950.csv')
                if row['stratum'].startswith('S0') and row['blocks']]
    reports = groups(measured, 'cell')
    cells = ['2', '5', '6', '7', '8', '9', '10']
    require(set(reports) == {(cell,) for cell in cells} and len(measured) == 13, 'control set')
    meta = keyed(read(args.run / 'meta.csv'), 'cell')
    times = groups(read(args.run / 'timing.csv'), 'cell')
    for cell in cells:
        source, record = frozen[cell,], meta[cell,]
        entries = reports[cell,]
        arms = ['inc', 'sk3'] + ([] if cell == '2' else ['sk5_ws'])
        require([row['arm'] for row in entries] == arms[1:] and record['arms'].split() == arms, 'arms')
        logfile = args.run / 'logs' / f'cell{cell}.log'
        verify_log(logfile, source, record, {row['arm']: row for row in entries})
        timings = ordered_times(times[cell,], arms, 6, record['iters'])
        evidence = emit_panel(args.phase2, source, logfile.read_text(), arms, isa, assembler)
        occupied = evidence['sk3']['occupancy']
        rounds = ceildiv(int(source['tiles']), int(source['cu']) * occupied)
        delta = [evidence['sk3'][key] - evidence['inc'][key] for key in ('sgpr', 'vgpr', 'instructions')]
        print(cell, 'iters', source['iters'], 'resident', occupied, 'rounds', rounds, 'SGPR/VGPR/lines', *delta)
        for row in entries:
            require(row['tiles'] == row['edit_final'] == row['edit_skTiles'] and row['edit_dpOnly'] == 'no'
                    and row['edit_partials'] == 'yes' and int(row['edit_required'].split()[0]) == 0, 'not whole tiles')
            incumbent, edited = timings['inc'], timings[row['arm']]
            metrics, _ = paired(incumbent, edited)
            differences = [mean(edited[pos:pos + 2]) - mean(incumbent[pos:pos + 2]) for pos in range(0, 12, 2)]
            for key in ('meas_delta_mean', 'meas_delta_min', 'floor_used'):
                require(float(row[key.replace('_min', '_mincall')]) == round(metrics[key], 4), key)
            print(' ', row['arm'], 'mean/min/floor %',
                  *(f'{metrics[key] * 100:+.3f}' for key in ('meas_delta_mean', 'meas_delta_min', 'floor_used')),
                  'paired us mean [min,max]', f'{mean(differences):+.4f} [{min(differences):+.4f},{max(differences):+.4f}]')


if __name__ == '__main__':
    main()
