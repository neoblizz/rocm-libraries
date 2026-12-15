# Compute inventory (host-agnostic)

Host names and ssh aliases are confidential and are kept only in the untracked file ~/pt-local/compute.md on the
workstation (see shared/stinkytofu/harness/HARNESS.md rule 4). Summary of available hardware classes:

| Class | GPUs | Use |
|---|---|---|
| Local workstation | 1x RX 9070 XT (gfx1201, RDNA4), ROCm 7.2 | Case study 1 target; shared, serialize via orchestration/gpu-lock.sh |
| MI300X node | 8x MI300X (gfx942), ROCm 7.2 | Case study 2 |
| Slurm cluster A | MI355X (gfx950), 4 nodes x 8 | gfx950 comparison |
| Slurm cluster B | MI210 (gfx90a) 6x4, MI300X 2x8, misc | extra gfx942 capacity |
| Slurm cluster C | MI355X (gfx950), ~7 nodes x 8 | large gfx950 pool |

No RDNA GPUs outside the workstation; no gfx1250/gfx1260 hardware (analytical/simulation only).
