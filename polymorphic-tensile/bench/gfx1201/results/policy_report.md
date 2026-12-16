### Noise floor

Arm A against a second copy of arm A, same ABBA machinery, 64 cells. A ratio inside the band for its M is not reported as a win or a regression.

| M | 1 | 3 | 16 | 17 | 100 | 128 | 512 | 1000 | 2048 | 8192 |
|---|---|---|---|---|---|---|---|---|---|---|
| band | ±2.6% | ±25.5% | ±1.6% | ±13.8% | ±45.2% | ±14.2% | ±2.1% | ±1.9% | ±1.8% | ±0.7% |
| cells | 4 | 10 | 4 | 10 | 10 | 10 | 4 | 4 | 4 | 4 |

### Policy (uniform summation order + invariant-class filter) vs the shipped default

Arms: A = `default`, B = `policy`; ratio = B/A, so >1 means B is slower. Metric: `us`.

**policy / default**

| M | n | geomean | median | worst | noise band |
|---:|---:|---:|---:|---:|---:|
| 1 | 14 | 1.606 | 1.514 | 2.932 | +-2.6% |
| 3 | 14 | 1.479 | 1.246 | 2.727 | +-25.5% |
| 16 | 14 | 1.195 | 1.193 | 1.430 | +-1.6% |
| 17 | 14 | 1.236 | 1.217 | 1.727 | +-13.8% |
| 100 | 14 | 1.193 | 1.149 | 1.690 | +-45.2% |
| 128 | 14 | 1.184 | 1.144 | 1.674 | +-14.2% |
| 512 | 14 | 1.055 | 1.041 | 1.189 | +-2.1% |
| 1000 | 14 | 1.042 | 1.000 | 1.310 | +-1.9% |
| 2048 | 14 | 1.013 | 0.993 | 1.306 | +-1.8% |
| 8192 | 14 | 0.997 | 1.001 | 1.136 | +-0.7% |
| **all** | 140 | **1.186** | 1.109 | 2.932 | |

The two arms selected a different solution in 38 of 140 cells, at M ∈ {1, 3, 16, 17}.

### Uniform summation order alone: the SAME pinned solution, mode off vs on

Arms: A = `uso_off`, B = `uso_on`; ratio = B/A, so >1 means B is slower. Metric: `us`.

**uso_on / uso_off**

| M | n | geomean | median | worst | noise band |
|---:|---:|---:|---:|---:|---:|
| 1 | 6 | 1.055 | 1.055 | 1.112 | +-2.6% |
| 3 | 6 | 1.043 | 1.035 | 1.326 | +-25.5% |
| 16 | 6 | 0.997 | 1.036 | 1.099 | +-1.6% |
| 17 | 6 | 0.998 | 1.040 | 1.125 | +-13.8% |
| 100 | 6 | 1.175 | 1.082 | 1.928 | +-45.2% |
| 128 | 6 | 1.149 | 1.062 | 1.808 | +-14.2% |
| 512 | 6 | 0.990 | 1.006 | 1.452 | +-2.1% |
| 1000 | 6 | 0.954 | 1.002 | 1.299 | +-1.9% |
| 2048 | 6 | 0.925 | 0.986 | 1.012 | +-1.8% |
| 8192 | 6 | 0.978 | 0.998 | 1.006 | +-0.7% |
| **all** | 60 | **1.024** | 1.011 | 1.928 | |

The two arms selected the identical solution in every cell, so the whole difference is the mode, not the pick.

### One pinned solution per (N,K), StaggerU as shipped, vs the shipped default

Arms: A = `default`, B = `pinned`; ratio = B/A, so >1 means B is slower. Metric: `us`.

**pinned / default**

| M | n | geomean | median | worst | noise band |
|---:|---:|---:|---:|---:|---:|
| 1 | 6 | 2.884 | 3.255 | 5.875 | +-2.6% |
| 3 | 6 | 2.572 | 2.767 | 5.561 | +-25.5% |
| 16 | 6 | 1.721 | 1.737 | 2.558 | +-1.6% |
| 17 | 6 | 1.829 | 1.936 | 2.527 | +-13.8% |
| 100 | 6 | 1.484 | 1.543 | 1.893 | +-45.2% |
| 128 | 6 | 1.509 | 1.708 | 1.839 | +-14.2% |
| 512 | 6 | 1.018 | 1.015 | 1.048 | +-2.1% |
| 1000 | 6 | 1.058 | 1.077 | 1.225 | +-1.9% |
| 2048 | 6 | 1.070 | 1.035 | 1.448 | +-1.8% |
| 8192 | 6 | 0.948 | 1.021 | 1.115 | +-0.7% |
| **all** | 60 | **1.499** | 1.282 | 5.875 | |

The two arms selected a different solution in 54 of 60 cells, at M ∈ {1, 3, 16, 17, 100, 128, 1000, 2048, 8192}.

### End-to-end invariance of the policy's picks

| arm | (shape,row) series checked | invariant over M | not invariant |
|---|---:|---:|---:|
| default | 70 | 14 | 56 |
| policy | 70 | 70 | 0 |

_wrote bench/gfx1201/results/policy_cost_summary.csv_
