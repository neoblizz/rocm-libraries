#!/usr/bin/env bash
# Usage: tools/steer12/metrics.sh [PANEL=REF:PATH ...]
# Steering's STATUS numbers in one place (run from polymorphic-tensile/): sampled pool inactivity from the first sample
# of this phase to the latest sample (explicit cutoffs printed, 1-min samples, not bounds), KFD-owned zero-use share,
# workstation disk headroom, and phase-12 held-out MI300X coverage for the timed PANELs given (base = phase-10 L/L2
# coverage + the 12 timed phase-11 MI300X plans). PT_SINCE=HH:MM (local, today) adds the same figure from that time.
# Reads only the untracked sampler file and git objects.
set -uo pipefail
data=$HOME/pt-data/claude-steer-12/pool-use.jsonl
python3 - "$data" "${PT_SINCE:-}" <<'PY'
import json, sys, time
recs=[json.loads(l) for l in open(sys.argv[1]) if l.strip()]
recs=[r for r in recs if r.get('ok')]
if len(recs) < 2: sys.exit('need two samples')
gaps=sorted(b['t']-a['t'] for a,b in zip(recs,recs[1:])); cap=3*gaps[len(gaps)//2]
def span(rs):
    busy=kfd0=total=0.0
    for a,b in zip(rs,rs[1:]):
        w=min(cap,b['t']-a['t'])
        for g in range(8):
            u=(a['use'][g] or 0)>0; k=g in a['kfd']
            busy+=w*(u or k); kfd0+=w*(k and not u)
        total+=8*w
    return 100*(1-busy/total), 100*kfd0/total
f=lambda t: time.strftime('%H:%M:%S',time.localtime(t))
idle,kfd0=span(recs)
print(f"pool sampled inactivity {f(recs[0]['t'])}-{f(recs[-1]['t'])}: {idle:.2f}% "
      f"({len(recs)} samples); KFD-owned zero-use share of GPU samples: {kfd0:.2f}%")
first=next((i for i,r in enumerate(recs) if any((x or 0)>0 for x in r['use']) or r['kfd']), None)
if first is not None and len(recs)-first>=2:
    idle2,_=span(recs[first:])
    print(f"  from the first sample with any work {f(recs[first]['t'])}-{f(recs[-1]['t'])}: {idle2:.2f}% "
          f"({len(recs)-first} samples)")
if sys.argv[2]:
    h,m=map(int,sys.argv[2].split(':')); lt=time.localtime(recs[-1]['t'])
    t0=time.mktime((lt.tm_year,lt.tm_mon,lt.tm_mday,h,m,0,0,0,-1))
    sub=[r for r in recs if r['t']>=t0]
    if len(sub)>=2:
        idle3,_=span(sub)
        print(f"  since {sys.argv[2]} {f(sub[0]['t'])}-{f(sub[-1]['t'])}: {idle3:.2f}% ({len(sub)} samples)")
PY
echo "disk free: $(df -B1G --output=avail / | tail -1 | tr -d ' ') GB"
if [ $# -gt 0 ]; then
  base=(graph/eval10/l-coverage.json graph/eval10/l2-coverage.json)
  for x in a l3 l4 l5 l6 l7 l8 l9 l11 l13 l14 l15; do base+=("graph/eval11/$x-plan.json"); done
  python3 -B tools/steer11/coverage.py --base "${base[@]}" -- "$@" | python3 -c "import json,sys; d=json.load(sys.stdin); p=d['phase']; print(f\"phase-12 timed held-out MI300X incumbents {p['bodies']} in {p['files']} files ({p['new_files']} new); cumulative files {d['cumulative_files']}/{d['denominator']}\")"
fi
