"""Usage: tools/gfx1201_10/cpu.sh -m cpu11.resolution --write|--check. D25b: prospective gate only."""

import argparse
import math
from pathlib import Path
from statistics import median

from cpu11 import contrast, forecast, supply, w2, w2_replay, wire
from graph_origami.evidence import encode, git, parse, publish, require, sha, verified


E56 = '5cdc9e092759afb683730560bb3ed26ccd188b22'
D25A = 'c3b8a705536b57300d103a59cdcd04980f75e19b'
D25B = 'c1770f61af7ed037662d3c167dc58bc90970e169'
PATH = supply.OUT / 'w-linux-resolution.json'
IDS = ('s000', 's001', 's002', 's003')
LIMITS = dict(median_absolute_log_per_pass_at_most=.01, median_absolute_paired_log_gap_at_most=.02,
              absolute_gap_of_signed_panel_medians_at_most=.02, median_within_body_block_sample_sd_per_pass_at_most=.02)


def criterion(first, repeat):
    """Numerical condition only; the runner and evaluator also attest venue, chronology and one-shot use."""
    logs, noise = [], []
    for phase, sample in zip(wire.EVENTS, (first, repeat), strict=True):
        require(sample.keys() == set(IDS), 'expected exactly four exposed controls')
        for key in IDS:
            row = sample[key]
            require(row['id'] == key and row['phase'] == phase and row['repeat_count'] == 12 and
                    math.isfinite(row['noise_sd']) and row['noise_sd'] >= 0, 'wrong pass or clone noise')
            for pair in wire.PAIRS:
                delta = row['deltas'][pair]
                require(math.isfinite(delta['log_ratio']) and math.isfinite(delta['floor']) and delta['floor'] >= 0,
                        'invalid contrast')
        logs.append([sample[key]['deltas']['U/N']['log_ratio'] for key in IDS])
        noise.append(median(sample[key]['noise_sd'] for key in IDS))
    absolute = [median(map(abs, values)) for values in logs]
    signed_gap = abs(median(logs[0]) - median(logs[1]))
    paired_gap = median(abs(left - right) for left, right in zip(*logs, strict=True))
    panel = contrast.panel(first, repeat)
    clear = (max(absolute) <= LIMITS['median_absolute_log_per_pass_at_most'] and
             paired_gap <= LIMITS['median_absolute_paired_log_gap_at_most'] and
             signed_gap <= LIMITS['absolute_gap_of_signed_panel_medians_at_most'] and
             max(noise) <= LIMITS['median_within_body_block_sample_sd_per_pass_at_most'] and panel['controls_clear'])
    return dict(median_abs_log=absolute, median_abs_paired_gap=paired_gap, signed_median_gap=signed_gap,
                median_block_sample_sd=noise, endpoint_vetoes=panel['failures'], numerical_gate=clear)


def contract():
    git('merge-base', '--is-ancestor', E56, 'origin/pt/codex-eval11')
    git('merge-base', '--is-ancestor', D25A, 'origin/pt/claude-steer-11')
    git('merge-base', '--is-ancestor', D25B, 'origin/pt/claude-steer-11')
    name = 'graph/eval11/w-qualification.json'
    raw = supply.blob(E56, name)
    rule = parse(raw)
    seals = parse(supply.blob(E56, 'orchestration/ledger/frozen.json'))
    require(sha(raw) == seals['polymorphic-tensile/' + name]['sha256'] and rule['population'] == list(IDS)
            and rule['pilot'] == w2.FREEZE and LIMITS.items() <= rule.items() and rule['contrast'] == 'U/N',
            'different E56 qualification')
    _, plans = w2_replay.gate()
    venue = plans['timed']
    pilot, _, _ = w2.inputs()
    selection = dict(partition='Slurm default (no --partition; PT_SLURM_PARTITION unset)',
                     gpu_type='gfx1201', gres='gpu:gfx1201:1', platform='native Linux',
                     excluded_node_sha256=venue['binding']['node_sha256'], exclude_flag='--exclude',
                     guard=dict(product='AMD Radeon RX 9070 XT', cu=64, power_cap_w=304, rocm='7.1.0',
                                runtime=70125424, hip_sha256=venue['binding']['hip_sha256']),
                     rule='Slurm allocates with B8 excluded; no positive node pin. First allocation passing Q1 '
                          'is the W node. Log pre-timing guard refusals; they are not timed attempts. No shopping.')
    return dict(schema='cpu11/W/D25b/1', authority=D25B, thresholds_authority=D25A,
                evaluator=E56, evaluator_sha256=sha(raw), rule=rule, selection=selection,
                attempt='D25b', attempts=1, owner='codex-burst11', ordinals=venue['ordinals'],
                exclusion_source=w2_replay.B8, source='graph/burst11/w-timed.json',
                source_sha256=sha(supply.blob(w2_replay.B8, 'graph/burst11/w-timed.json')),
                protocol='First Q1-admitted untouched allocation, HIP 0. Exclusive ptslurm with current guards. '
                         'All four gates, all first, all repeat. Independent processes, no counters. '
                         'Require this and E56 plus a distinct runner command freeze pushed before launch.',
                exclusions='Never use the pre-D25 B8 event job, W1 or W1b for qualification. Keep B8 events unread '
                           'until the new trial receipt is sealed. Disclose both as separate exposed descriptions.',
                refusal='Unavailable node, failure, incomplete or late gate: no phase-11 W. No timed retry, other '
                        'node, workstation fallback or threshold change. Bind the node and bus by opaque digest.',
                heldout='Only after gate and sealed receipt by deadline, E49 cites both and admitted node before '
                        'forecast. Same node and device only. Incomplete by 2026-12-18T05:00:00-08:00: descriptive '
                        'only under D23; no continuation on another node. P7 hash first, then D24 release.',
                jobs={job['id']: sha(encode(job)) for job in pilot['jobs']}, phases=['gate', *wire.EVENTS],
                control_veto=forecast.PROTOCOL['controls'], reader_sha256=sha(Path(__file__).read_bytes()),
                observers={module.__name__: sha(verified(Path(module.__file__), rule['method']))
                           for module in (wire, contrast)})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--write', action='store_true')
    mode.add_argument('--check', action='store_true')
    write = parser.parse_args().write
    publish(PATH, encode(contract()), write)
    forecast.freeze([PATH], write)
