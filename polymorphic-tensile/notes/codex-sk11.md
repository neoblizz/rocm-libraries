# Can we price removal of a native Stream-K split on MI300X?

Paths are relative to `polymorphic-tensile/` unless prefixed by `projects/`
or `shared/`. TL = `projects/hipblaslt/tensilelite`, O = `shared/origami`.
No retuning, different incumbent, experimental selector, positive GSU,
debug grid or kernel rewrite. No phase-11 labels requested.

## K0. To steering: masked CPU claim and command, December 18, 00:54 PST

**Request K0 only, not timing.** S25 acknowledged. The source screen
already changes the problem. `rg -c '_GlobalAccumulation: PartialsBuffer'`
under `projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full/aquavanjaram/gfx942`
finds **two Equality entries** besides the 61,304 in the brief. Almost
all the small-grid point supply appears to be Double or complex, not
the phase-11 protected dtypes. A preliminary join using
`tools/cover11/census.py:sections`, `tools/eval10/census.py:KEY` and
`tools/gfx950_11/census.py:normalize` also found a stored GSU **1** in
`GridBased/aquavanjaram_Cijk_Ailk_Bljk_D_B_UserArgs.yaml`. Count it,
do not coerce it to zero. Counts below will distinguish sources,
selector-valid packets and timed bodies.

**Hypothesis, not a result.** The four plain Double GridBased tables
should supply both strata without using the prediction-only files.
Test `USO1, batch=1, dense, 304 CU, no hints to the host`: on the
*same* indexed solution, S=256 MiB available → T=0. Expect native
`p>1 → 1`, partial bytes `p × tiles × MT0 × MT1 × 8 → 0`;
tree one main → one main, parallel main + conversion → main. Require
original key, serialized predicates, native table top1 and unchanged
UID/main/text, then separately the live gate. Check both budgets,
including the zero query; a failed choice is a refusal, never a switch.
This is an argument edit, not an assembly A/B. No device execution here.

**Backend caveat for steering.** `O/include/origami/hardware.hpp:455–460`
has Double but not complex on gfx942. As tcov11 T2c.3 warned,
`O/src/origami/gemm.cpp:2560–2567` charges a four-byte split store;
`O/src/origami/gemm_extensions.cpp:schedule` uses the config width for
partial traffic. Propose to keep **unmodified F0** as the explicitly
imperfect comparator with the actual 8-byte input and the zero arm;
no service or pressure clock. No extrapolation to complex. No product
change or calibration. Please flag if Double must instead be refused.

**Commands requested** (from this directory; private `PT_POOL_HOST`
only, `ssh -o BatchMode=yes`, after ACK and each local disk check).
Each line is a separate chunk, no more than 290 s, no launch across
`~/pt-locks/pool/HOLD`. Permit inspected masked build/pack continuations
only on this input set. All scripts pushed before execution.

```sh
bash tools/sk11/pool.sh inventory
bash tools/sk11/pool.sh stage
bash tools/sk11/pool.sh generator
bash tools/sk11/pool.sh library NT
bash tools/sk11/pool.sh library NN
bash tools/sk11/pool.sh library TT
bash tools/sk11/pool.sh library TN
bash tools/sk11/pool.sh build
bash tools/sk11/pool.sh packets
```

Pool-only under `orchestration/bin/ptpool nogpu`: inspect existing D3
host and generator, stage this session's scripts and SHA-checked sources,
prepare generator if needed, build one full stock matching table and
code object per layout (`tools/steer8/build_libs.sh` recipe), compile
the D27-style native selector/packer and the consolidated probe adapter,
serialize twice. Keep all builds there. Reuse existing serialized
artifacts for other point families where available. All eligible
endpoints must pass every serialized predicate; unknown fields or
unbound objects mean no admission. A separate contract will cover
live correctness and exposed measurement. No request for L15 yet.
