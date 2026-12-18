#!/usr/bin/env python3
"""Q1, pre-specified in steering S50 and committed before it was run: P1 versus the no-fit structural queue as a
removal screen, per machine. Exposed rows only, so the result is descriptive, not a held-out test.

Usage, from polymorphic-tensile/: python3 -B tools/steer12/queue_check.py
Strata, never pooled across machines:
  pool   P01-P16: graph/codex-sweep12p/pNN-{labels.jsonl,release.json}, price rows[case]['P1']
  SG2    pool rows that were fresh at the 09:27 reveal: sg2-{labels.jsonl,release.json}, reported apart
  slurm  the alternate node, S01-S06, S08, S09: graph/codex-sweep12s/sNN-{labels.jsonl,prices.json},
         price rows[case]['predicted_delta'] (the frozen P1)
Rows: removals (natural > 1) whose resolved field is not None. A row is a resolved gain iff resolved is True and
observed < 0. Unresolved rows count in n, never as gains.
Rankers: P1 ascending; queue = natural GSU ascending, then M*N ascending; area = M*N ascending (reference). Ties go by
input order (batch order, then label order); in a bootstrap sample they go by position in the sample.
Budgets 5/10/20%: k = max(1, round(b*n)). For each stratum and each GA within it: gains captured and precision
(gains / k). Interval: paired row bootstrap of the P1 - queue share of gains at 10%, random.Random(12011),
10,000 draws, percentiles 2.5 and 97.5. Draws without a gain are discarded and counted.
Reading: lower > 0 means P1 ranks better on that machine; upper < 0 means the queue does; otherwise no difference is
detected. Nothing is fitted.
"""
import json, random, subprocess

POOL, SLURM = 'origin/pt/codex-sweep12p', 'origin/pt/codex-sweep12s'
BUDGETS = (0.05, 0.10, 0.20)
KEYS = {'P1': lambda r: (r['p'],), 'queue': lambda r: (r['nat'], r['area']), 'area': lambda r: (r['area'],)}


def show(ref, path):
    return subprocess.run(['git', 'show', f'{ref}:polymorphic-tensile/{path}'], capture_output=True, text=True,
                          check=True).stdout


def load(ref, folder, names, suffix, column):
    rows = []
    for name in names:
        prices = json.loads(show(ref, f'graph/{folder}/{name}-{suffix}.json'))['rows']
        for line in show(ref, f'graph/{folder}/{name}-labels.jsonl').splitlines():
            label = json.loads(line)
            if label['natural'] <= 1 or label['resolved'] is None:
                continue
            _, m, n, _, _ = label['problem'].split('|')
            rows.append(dict(p=prices[label['case']][column], nat=label['natural'], area=int(m) * int(n),
                             gain=bool(label['resolved']) and label['observed'] < 0, ga=label['ga']))
    return rows


def captured(rows, ranker, frac):
    key = KEYS[ranker]
    order = sorted(range(len(rows)), key=lambda i: (*key(rows[i]), i))
    k = max(1, round(frac * len(rows)))
    return sum(rows[i]['gain'] for i in order[:k]), k


def report(name, rows):
    gains = sum(r['gain'] for r in rows)
    print(f'{name}: removals n {len(rows)}, resolved gains {gains}')
    if not gains:
        print('  no resolved gain: untestable')
        return
    for frac in BUDGETS:
        cells = []
        for ranker in KEYS:
            x, k = captured(rows, ranker, frac)
            cells.append(f'{ranker} {x}/{gains} (precision {x / k:.3f})')
        print(f'  top {frac:4.0%} (k {k}): ' + ' | '.join(cells))
    rng, diffs, n = random.Random(12011), [], len(rows)
    for _ in range(10000):
        sample = [rows[rng.randrange(n)] for _ in range(n)]
        total = sum(r['gain'] for r in sample)
        if total:
            diffs.append((captured(sample, 'P1', 0.10)[0] - captured(sample, 'queue', 0.10)[0]) / total)
    diffs.sort()
    lo, hi = diffs[int(0.025 * len(diffs))], diffs[int(0.975 * len(diffs)) - 1]
    point = (captured(rows, 'P1', 0.10)[0] - captured(rows, 'queue', 0.10)[0]) / gains
    reading = 'P1 better' if lo > 0 else 'queue better' if hi < 0 else 'no difference detected'
    print(f'  P1 - queue share at 10%: {point:+.4f} [{lo:+.4f}, {hi:+.4f}] ({reading}; draws used {len(diffs)}, '
          f'discarded {10000 - len(diffs)})')
    for ga in sorted({r['ga'] for r in rows}):
        sub = [r for r in rows if r['ga'] == ga]
        g = sum(r['gain'] for r in sub)
        parts = [f"{r} " + '/'.join(str(captured(sub, r, f)[0]) for f in BUDGETS) for r in ('P1', 'queue')]
        print(f'  GA{ga}: n {len(sub)}, gains {g}; captured at 5/10/20%: ' + ', '.join(parts))


def main():
    report('pool P01-P16', load(POOL, 'codex-sweep12p', [f'p{i:02d}' for i in range(1, 17)], 'release', 'P1'))
    report('pool SG2', load(POOL, 'codex-sweep12p', ['sg2'], 'release', 'P1'))
    report('slurm alternate node S01-S06, S08, S09',
           load(SLURM, 'codex-sweep12s', ['s01', 's02', 's03', 's04', 's05', 's06', 's08', 's09'], 'prices',
                'predicted_delta'))


if __name__ == '__main__':
    main()
