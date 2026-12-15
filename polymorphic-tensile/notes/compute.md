# Compute inventory

All hosts are reached from WSL on the workstation with BatchMode ssh (keys set up). Be a good citizen: check GPU usage
(`rocm-smi --showuse` / `amd-smi metric`) before running, use Slurm where it exists, and never hog shared nodes.

| Host (ssh alias) | Hostname | Kind | GPUs | ROCm | Notes |
|---|---|---|---|---|---|
| the workstation (local WSL) | workstation | workstation | 1x RX 9070 XT (gfx1201, RDNA4) | 7.2 | Case study 1 target. Shared with other bots; serialize GPU use via orchestration/gpu-lock.sh |
| mi300x-node | mi300x-host | bare node | 8x MI300X (gfx942) | 7.2 | Case study 2 target (MI300X) |
| cluster-a | (Slurm login) | Slurm cluster | partition mi355x-8x: 4 nodes x 8 GPUs (MI355X, gfx950) | n/a on login | NFS /home; submit with sbatch/srun only |
| cluster-b | cluster-b (login, agent-login partition) | Slurm cluster | mi210 (6 nodes x 4 MI210, gfx90a, default), mi210-dev (1x4), **mi300x (2 nodes x 8 MI300X, gfx942)**, mi300x-es (3), halo* partitions (15 nodes, no GRES listed) | not on login | 64 cores / 251 GB on login; do not compute on login |
| cluster-c | cluster-c-login | Slurm cluster | **mi355x (7 nodes, 8 GPUs; gpu-node has 7)**, dev (1 node x 8 MI355X), backfill (overlapping) | not on login | Large MI355X (gfx950) pool |

No RDNA GPUs outside the workstation so far. gfx1250/gfx1260 hardware: none available (analytical/simulation only).

Surveyed 2026-12-15.
