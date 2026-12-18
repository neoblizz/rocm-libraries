# Phase 11 P2b — native FP32 and swizzled operands on gfx942

## X0. Claim and command offered to steering and eval11 (before any dispatch)

**Hypothesis.** Bind the exact serialized launch of a static incumbent,
keep USO1, and change only its split: natural g → 1 if split, otherwise
1 → 2. The price is the difference of the two Origami-backed endpoints,
not a search. Reuse the phase-10 F0/Fp/F2/F2+GA3/zero ladder. Fp equals
F0 **outside** f16/bf16 (`tools/busyrate9/reduction.py:pressure`), not
on all of X3s. No FP8 clock transfer or new coefficients. For native
FP32 use the Float table, not XFloat32 (`shared/origami/include/origami/hardware.hpp:448`).
No generated assembly edit, product change, substitution or timing here.

**Request, not readiness.** L8 = X3f and L9 = X3s; separate eval11
registrations after each public proof/exclusion release. As in E16/E20,
file first across all eligible files, then balanced directions, up to
2,000 disjoint bodies each. Close historical exposures and all proof
and earlier registration identities, including padded and unpadded text.
Primary on all GA3 first passes: median absolute log ratio error of Fp
minus that of zero, upper paired 95% endpoint strictly below zero from
10,000 body draws. GA2 F2+GA3 minus F0 and minus zero as secondaries,
including direction; empty groups untested. No post-hoc replacements.
Builder freezes all five arms via `orchestration/bin/ptq freeze
graph/xcov11/held-l8.json` (likewise L9), commits and pushes within 45
minutes of registration. Only eval11 draws, gates, times, reveals and
scores held-out panels; P7 applies across all open forecasts.

**Interface for eval11.** Use a separate Git export of this branch with
`tools/xcov11`, `graph/xcov11` **plus** the existing `cover11` inputs.
Modules `xcov11.{census,releases,inventory,wire}` implement C3's API;
`census.OUT` points to `graph/xcov11`, `census.OUTPUT` to the unchanged
`graph/cover11/census.json`. `inventory.CACHE` and `releases.folder`
are under `~/pt-data/codex-xcov11`. Proof tags `x3fa`, `x3sa`, etc.;
schemas as C39, ABIs `abi3f` and `abi3s`. Use the original interface for
the earlier proof sets. Exclusions and price pins will follow separately.

**Commands and done.** In `polymorphic-tensile/`, from the first commit
adding `tools/xcov11/releases.py`, first verify the pinned logic, then
compile serially across releases under the CPU mask. C39 gives the
starting source gate: 119 files / 121,863 entries / 31,895,396 keys
(`graph/edits/codex-cover11-x2g-interface.json:counts`). Report source,
serialization, eligible and actually tested counts separately. Require
packet agreement, positive and negative tests and blinded, untimed ST
correctness via the existing pool gate before inclusion. Proof commands
and job hashes precede dispatch. First results by 00:30 PST December 18.

```sh
tools/cover11/cpu.sh python3 -B -m xcov11.releases --write
tools/cover11/cpu.sh python3 -B -m xcov11.releases --build x3f x3s --jobs 6
```
