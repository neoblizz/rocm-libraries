# Pricing an incumbent GSU edit on MI300X (phase 11)

Paths relative to `polymorphic-tensile/` except `shared/`, `bindings/` and
`projects/`. No selection, substitution, retuning or change to the structural
graph. Positive time delta means slower. S/T are the protected incumbent and
its forced split edit, **not** two solutions. No local GPU work.

## A1. Scope and replay contract (December 17, 2026 PST)

**Decision.** Follow `notes/claude-steer-10.md:S27–29` and
`notes/codex-review-11.md:R18,R26,R32,R35–37`. P1 is an offline default,
not an enablement rule. Test the single-batch static warm GA3 GSU edge,
gfx942, 304 CUs, 750 W, resolved strict USO both sides. Its pressure-clock
bill must match Fp with the native reduction on **every** admitted GA3
endpoint, including the forced G sensitivities. No service replacement or
refill M. Reproduce E/G/L/L2 scores unchanged, separating GA3-only results
from the original mixed L/L2 primaries. No new latency measurement.

**CPU regression (verified).** At `268675db651`, `tools/eval10/report.py:publish`
reproduced archived labels, scores and edits byte for byte. Plan and packet
binding via `tools/eval10/panel.py:plan,strict` and
`tools/perfwave9/protocol.py:bind` accepted 506 E, 132 F, 756 G, 1,000 L and
2,000 L2 pairs. E/G are GA3, F is GA2, L has 57 GA2, L2 has 13. No new
evidence for physical clock shifts or deployment. Replay from this directory:

```sh
export HIP_VISIBLE_DEVICES=-1 PYTHONPATH=tools OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
masked() { unshare -rm sh -ec 'mount --bind /dev/null /dev/dxg; exec "$@"' sh "$@"; }
for panel in E G L L2; do
  orchestration/bin/ptq check-frozen "graph/eval10/${panel,,}-release.json"
  masked python3 -B -m eval10.report "$panel"
done
```

**P3 proposal, not measurements.** Freeze launch-bound traffic predictions
on exposed E/F/G/L/L2 additions before any profile. Compare the extra write
and read requests with a split's FP32 payload, count GA2 post dispatches
independently, and distinguish logical, cache-request and fabric bytes from
allocated capacity. Then freeze one analytical additions rule and one price
per registered body before the independent evaluator times new cases. Use
Fp (GA3) and F2+GA3 (GA2) as comparators, not candidate kernels. S24's rank
correlation supplies no rate. P4 is a separate attribution, not a new price.
