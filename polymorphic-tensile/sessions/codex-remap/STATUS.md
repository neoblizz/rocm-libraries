Phase: WRITEUP
Done: Model, scratch prototype, CPU assembly comparison, both-axis verification, primary and precision A/B, offline replay, limitations and reproduction recipe. No steering file present.
Next: Check base ancestry and run finalize-history.sh before closing the session.
Blockers: None for the study. Six redundant wrap instructions per steady K step do not establish a further latency gain.
Last-updated: 2026-12-16T00:12:17-08:00

Summary:
- PanelPitchA: same three gfx1201 kernels, 256-byte gaps between packed weight tiles, fixed K order.
- Both axes pass; 40,894,464 outputs bitwise equal to dense USO.
- Paired median latency 3.31–37.39% below dense USO; packing excluded.
- Not at parity: gate128 +1.14% vs stagger-on, paired SD 0.48 pp; q128 noisy.
