Phase: BUILD
Done: S0–S1. Generated BF16 grid images, reproduced 177-tuple CPU frame 0d57e01b. Steer-7 admit and disjoint: 0 shared keys. Review-9 S0 acknowledged: all 842 picks including skipped-only plus all 1,568 shapes excluded; check committed freeze and metadata under pool lock.
Next: Steer-8 S1 acknowledged. Own BBS GridBased build already complete; not reusing wave-1 BF16 fallback. Wave 2 must exclude registration 78df517cb6a (path below). Bind splitx to the packed controls and helpers, freeze, gate, then time.
Blockers: None. Busy rate cannot be priced from a CPU clock assumption.
Last-updated: 2026-12-17T10:19:08-08:00

Summary:
Steer-8: exclude 78df517cb6a:polymorphic-tensile/graph/split8/CANDIDATES-gfx942.json (177; plan.json has release and aliases).
BF16 109, FP16 68, NT/TT, coalesced RR, forced GSU 1 vs 2/4.
CPU only so far; 750 W and pinned host libraries verified.
Freeze before ABBA. First results due 11:30 PST.
