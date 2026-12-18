"""Usage (from polymorphic-tensile/): python3 -B tools/steer12/sg2_replay.py REF LABELS RELEASE METHOD [--against M] [--seed 12006]
[--prior-gates] [--plan PLAN] [--removals]. Checked against graph/eval12/sg-score.json (SG, P1, seed 12001, --removals): exact.
Steering replay of the SG2 primary (sign12 G-1/G-1a), mirroring tools/eval12/score.py:sign_test exactly:
contributions 0 if unresolved or pred >= 0, else +1/-1 by observed sign; 40 chunks of 250 draws from
np.random.default_rng(seed).integers(n, size=(250, n)); np.quantile linear; paired contrast by integer subtraction
before resampling. Usage: REF LABELS RELEASE METHOD [--against M] [--seed S] [--prior-gates]."""
import argparse, json, subprocess, math
import numpy as np
from statistics import median
ap = argparse.ArgumentParser()
ap.add_argument('ref'); ap.add_argument('labels'); ap.add_argument('release'); ap.add_argument('method')
ap.add_argument('--against'); ap.add_argument('--seed', type=int, default=12006); ap.add_argument('--prior-gates', action='store_true')
ap.add_argument('--plan'); ap.add_argument('--removals', action='store_true')
a = ap.parse_args()
show = lambda p: subprocess.run(['git', 'show', f'{a.ref}:polymorphic-tensile/{p}'], capture_output=True, text=True, check=True).stdout
labels = [json.loads(l) for l in show(a.labels).splitlines() if l.strip()]
rel = json.loads(show(a.release))['rows']
if a.removals:
    labels = [l for l in labels if int(l['natural']) > 1]; rel = {l['case']: rel[l['case']] for l in labels}
assert len({l['case'] for l in labels}) == len(labels) == len(rel) and {l['case'] for l in labels} == set(rel), 'coverage'
if a.plan:
    order = [r['id'] for r in json.loads(show(a.plan))['rows']]
    assert [l['case'] for l in labels] == order, 'label order differs from plan order'
def contrib(m):
    return np.array([0 if not l['resolved'] or rel[l['case']][m] >= 0 else (1 if l['observed'] < 0 else -1) for l in labels], dtype=int)
c = contrib(a.method)
calls = sum(rel[l['case']][a.method] < 0 for l in labels)
wins = sum(rel[l['case']][a.method] < 0 and l['resolved'] and l['observed'] < 0 for l in labels)
losses = sum(rel[l['case']][a.method] < 0 and l['resolved'] and l['observed'] > 0 for l in labels)
gains = sum(bool(l['resolved']) and l['observed'] < 0 for l in labels)
net = c.copy()
if a.against:
    net = net - contrib(a.against)
g = np.random.default_rng(a.seed)
n = len(labels)
draws = np.concatenate([net[g.integers(n, size=(250, n))].mean(axis=1) for _ in range(40)])
lo, hi = np.quantile(draws, [.025, .975]).tolist()
out = dict(n=n, method=a.method, against=a.against or 'always-slower', calls=calls, wins=wins, losses=losses,
           unresolved_calls=calls - wins - losses, resolved_gains=gains, raw_net=int(net.sum()), difference=float(net.mean()),
           interval95=[lo, hi], lower_positive=lo > 0)
if a.prior_gates:
    prec = wins / calls if calls else None; rec = wins / gains if gains else None
    out.update(precision=prec, recall=rec, passed=bool(lo > 0 and prec is not None and prec > .51 and rec is not None and rec > .16))
print(json.dumps(out))
