# Windows speed sessions: review record

Every session below was replayed from its saved rows. Release sessions are listed first; sessions under exploratory/ predate the registered design and carry no verdict.

## Verdicts of this set

The registered release rule is the verdict of record. The contingent rule for 1.x (SPEC_Benchmark.md, section 7) was registered before the final set of 1.0.0 was collected. It applies only when a release session fails the original Nuewframe budget, and it is printed beside the original verdict, never in its place. Its one condition is the same for every comparison program: the guard's median and p95 are within 10% of the other program's, by the simultaneous 95% interval of the ratio, in both launch contexts.

| Session | Arms | Registered rule (verdict of record) | Contingent rule for 1.x: guard within 10% of each program |
|---|---|---|---|
| control | guard, baseline, nuewframe (identical-build control) | {"control": "pass", "nuewframe": "pass"} | {"nuewframe": "within"} |
| release-1 | guard, baseline, nuewframe | {"baseline": "pass", "nuewframe": "pass"} | {"baseline": "within", "nuewframe": "within"} |
| release-2 | guard, baseline, nuewframe | {"baseline": "pass", "nuewframe": "pass"} | {"baseline": "within", "nuewframe": "within"} |
| rivals | guard, sysprims, processkit | {"sysprims": "pass", "processkit": "pass"} | {"sysprims": "within", "processkit": "within"} |

- Nuewframe budget under the registered rule (verdict of record): met in every release session (release-1, release-2).
- Contingent rule for 1.x: not applied, because no release session fails the original Nuewframe budget.

## control (registered design)

- Folder: `../control`
- Arms: guard, baseline, nuewframe; blocks per context: 1032; warmups: 6
- Descriptive only: False
- Subject commit: `0b34d7bb42a2e8b80f4088a7cb1a9b7e68dbb9d5`; controller commit: `5b7cfc740256fa2af063c681e0ddbc1b0f986ae2`
- Power (AC line status): 1; affinity: 0x2222; driver priority: 0x80; slot Job priority: not permitted (privilege not held); arms at default class
- Fresh per-session copies: yes
- Complete: True; rows 6228/6228; forced drains after timing: 24
- Replay: reproduces the saved summary
- Release rule: {"control": "pass", "nuewframe": "pass"}
- Contingent rule for 1.x, guard within 10% of each program in this session: {"nuewframe": "within"}

Images (SHA-256):

- baseline: `87c8c7ed3ee9d8383786f16d71f5c023983598bdf4ef58cd62bea1e0be024711` (873472 bytes)
- guard: `87c8c7ed3ee9d8383786f16d71f5c023983598bdf4ef58cd62bea1e0be024711` (873472 bytes)
- nuewframe: `765a364afd529c10b58b7cfa1cd9f13cf955e7a053f1e4a2d467038f064d16e9` (1276928 bytes)
- testkit: `23f0626d24eda429810102cbde1ef9f49fbb227bc9c653cf288f8a5d333c6ab7` (807936 bytes)

| Context | Arm | n | Elapsed median (ms) | Elapsed p95 (ms) | Wrapper median (ms) | Wrapper p95 (ms) | Cycles median (M) | Cycles p95 (M) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| DETACHED | nuewframe | 1032 | 23.83 | 27.23 | 19.99 | 22.70 | 17.809 | 19.865 |
| DETACHED | guard | 1032 | 25.16 | 28.35 | 21.39 | 23.92 | 17.933 | 20.007 |
| DETACHED | baseline | 1032 | 25.30 | 29.68 | 21.55 | 24.72 | 17.999 | 20.111 |
| NO_WINDOW | nuewframe | 1032 | 36.72 | 42.15 | 32.88 | 37.38 | 21.158 | 23.438 |
| NO_WINDOW | guard | 1032 | 38.10 | 43.81 | 34.33 | 39.27 | 20.631 | 23.170 |
| NO_WINDOW | baseline | 1032 | 38.01 | 44.95 | 34.19 | 39.94 | 20.590 | 23.024 |

Paired elapsed intervals:

| Context | Other arm | Quantile | Guard minus other (ms) | Simultaneous 95% | Ratio | Direction |
|---|---|---|---:|---|---:|---|
| DETACHED | baseline | median | -0.149 | [-0.349, 0.068] | 0.994 | unresolved |
| DETACHED | baseline | p95 | -1.332 | [-3.252, 0.484] | 0.955 | unresolved |
| DETACHED | nuewframe | median | 1.329 | [1.142, 1.551] | 1.056 | rival lower |
| DETACHED | nuewframe | p95 | 1.123 | [-0.084, 2.278] | 1.041 | unresolved |
| NO_WINDOW | baseline | median | 0.089 | [-0.142, 0.312] | 1.002 | unresolved |
| NO_WINDOW | baseline | p95 | -1.137 | [-3.658, 1.901] | 0.975 | unresolved |
| NO_WINDOW | nuewframe | median | 1.387 | [1.175, 1.613] | 1.038 | rival lower |
| NO_WINDOW | nuewframe | p95 | 1.662 | [-0.631, 4.004] | 1.039 | unresolved |

Paired processor cycle intervals (secondary, reported only):

| Context | Other arm | Quantile | Guard minus other (megacycles) | Simultaneous 95% | Ratio | Direction |
|---|---|---|---:|---|---:|---|
| DETACHED | baseline | median | -0.066 | [-0.264, 0.128] | 0.996 | unresolved |
| DETACHED | baseline | p95 | -0.104 | [-0.384, 0.191] | 0.995 | unresolved |
| DETACHED | nuewframe | median | 0.124 | [-0.035, 0.265] | 1.007 | unresolved |
| DETACHED | nuewframe | p95 | 0.142 | [-0.145, 0.429] | 1.007 | unresolved |
| NO_WINDOW | baseline | median | 0.041 | [-0.122, 0.254] | 1.002 | unresolved |
| NO_WINDOW | baseline | p95 | 0.147 | [-0.275, 0.477] | 1.006 | unresolved |
| NO_WINDOW | nuewframe | median | -0.527 | [-0.689, -0.282] | 0.975 | guard lower |
| NO_WINDOW | nuewframe | p95 | -0.268 | [-0.713, 0.082] | 0.989 | unresolved |

## release-1 (registered design)

- Folder: `../release-1`
- Arms: guard, baseline, nuewframe; blocks per context: 1032; warmups: 6
- Descriptive only: False
- Subject commit: `5b7cfc740256fa2af063c681e0ddbc1b0f986ae2`; controller commit: `5b7cfc740256fa2af063c681e0ddbc1b0f986ae2`
- Power (AC line status): 1; affinity: 0x2222; driver priority: 0x80; slot Job priority: not permitted (privilege not held); arms at default class
- Fresh per-session copies: yes
- Complete: True; rows 6228/6228; forced drains after timing: 10
- Replay: reproduces the saved summary
- Release rule: {"baseline": "pass", "nuewframe": "pass"}
- Contingent rule for 1.x, guard within 10% of each program in this session: {"baseline": "within", "nuewframe": "within"}

Images (SHA-256):

- baseline: `87c8c7ed3ee9d8383786f16d71f5c023983598bdf4ef58cd62bea1e0be024711` (873472 bytes)
- guard: `1e548e1c7cf70ebcb74f054e40ae2cb2905b52a3bac37b22af46d0487d75228d` (980992 bytes)
- nuewframe: `765a364afd529c10b58b7cfa1cd9f13cf955e7a053f1e4a2d467038f064d16e9` (1276928 bytes)
- testkit: `23f0626d24eda429810102cbde1ef9f49fbb227bc9c653cf288f8a5d333c6ab7` (807936 bytes)

| Context | Arm | n | Elapsed median (ms) | Elapsed p95 (ms) | Wrapper median (ms) | Wrapper p95 (ms) | Cycles median (M) | Cycles p95 (M) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| DETACHED | guard | 1032 | 22.13 | 24.92 | 18.43 | 20.96 | 12.683 | 14.411 |
| DETACHED | nuewframe | 1032 | 23.20 | 26.10 | 19.47 | 22.13 | 17.546 | 19.577 |
| DETACHED | baseline | 1032 | 24.66 | 27.45 | 20.96 | 23.49 | 17.581 | 19.726 |
| NO_WINDOW | nuewframe | 1032 | 35.79 | 39.79 | 32.00 | 35.65 | 20.838 | 23.047 |
| NO_WINDOW | guard | 1032 | 34.90 | 40.82 | 31.12 | 36.34 | 15.649 | 17.836 |
| NO_WINDOW | baseline | 1032 | 37.16 | 42.86 | 33.40 | 38.82 | 20.315 | 22.836 |

Paired elapsed intervals:

| Context | Other arm | Quantile | Guard minus other (ms) | Simultaneous 95% | Ratio | Direction |
|---|---|---|---:|---|---:|---|
| DETACHED | baseline | median | -2.527 | [-2.681, -2.318] | 0.898 | guard lower |
| DETACHED | baseline | p95 | -2.533 | [-4.225, -1.171] | 0.908 | guard lower |
| DETACHED | nuewframe | median | -1.072 | [-1.241, -0.901] | 0.954 | guard lower |
| DETACHED | nuewframe | p95 | -1.175 | [-2.079, 0.223] | 0.955 | unresolved |
| NO_WINDOW | baseline | median | -2.260 | [-2.472, -2.071] | 0.939 | guard lower |
| NO_WINDOW | baseline | p95 | -2.030 | [-5.613, 1.087] | 0.953 | unresolved |
| NO_WINDOW | nuewframe | median | -0.892 | [-1.093, -0.698] | 0.975 | guard lower |
| NO_WINDOW | nuewframe | p95 | 1.037 | [-1.311, 3.549] | 1.026 | unresolved |

Paired processor cycle intervals (secondary, reported only):

| Context | Other arm | Quantile | Guard minus other (megacycles) | Simultaneous 95% | Ratio | Direction |
|---|---|---|---:|---|---:|---|
| DETACHED | baseline | median | -4.898 | [-5.071, -4.744] | 0.721 | guard lower |
| DETACHED | baseline | p95 | -5.315 | [-5.586, -5.036] | 0.731 | guard lower |
| DETACHED | nuewframe | median | -4.863 | [-5.011, -4.735] | 0.723 | guard lower |
| DETACHED | nuewframe | p95 | -5.166 | [-5.444, -4.919] | 0.736 | guard lower |
| NO_WINDOW | baseline | median | -4.667 | [-4.829, -4.521] | 0.770 | guard lower |
| NO_WINDOW | baseline | p95 | -5.000 | [-5.403, -4.590] | 0.781 | guard lower |
| NO_WINDOW | nuewframe | median | -5.190 | [-5.326, -5.008] | 0.751 | guard lower |
| NO_WINDOW | nuewframe | p95 | -5.210 | [-5.743, -4.857] | 0.774 | guard lower |

## release-2 (registered design)

- Folder: `../release-2`
- Arms: guard, baseline, nuewframe; blocks per context: 1032; warmups: 6
- Descriptive only: False
- Subject commit: `5b7cfc740256fa2af063c681e0ddbc1b0f986ae2`; controller commit: `5b7cfc740256fa2af063c681e0ddbc1b0f986ae2`
- Power (AC line status): 1; affinity: 0x2222; driver priority: 0x80; slot Job priority: not permitted (privilege not held); arms at default class
- Fresh per-session copies: yes
- Complete: True; rows 6228/6228; forced drains after timing: 63
- Replay: reproduces the saved summary
- Release rule: {"baseline": "pass", "nuewframe": "pass"}
- Contingent rule for 1.x, guard within 10% of each program in this session: {"baseline": "within", "nuewframe": "within"}

Images (SHA-256):

- baseline: `87c8c7ed3ee9d8383786f16d71f5c023983598bdf4ef58cd62bea1e0be024711` (873472 bytes)
- guard: `1e548e1c7cf70ebcb74f054e40ae2cb2905b52a3bac37b22af46d0487d75228d` (980992 bytes)
- nuewframe: `765a364afd529c10b58b7cfa1cd9f13cf955e7a053f1e4a2d467038f064d16e9` (1276928 bytes)
- testkit: `23f0626d24eda429810102cbde1ef9f49fbb227bc9c653cf288f8a5d333c6ab7` (807936 bytes)

| Context | Arm | n | Elapsed median (ms) | Elapsed p95 (ms) | Wrapper median (ms) | Wrapper p95 (ms) | Cycles median (M) | Cycles p95 (M) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| DETACHED | guard | 1032 | 21.63 | 24.28 | 17.90 | 20.30 | 12.095 | 14.204 |
| DETACHED | nuewframe | 1032 | 22.86 | 25.87 | 19.08 | 21.84 | 17.018 | 19.446 |
| DETACHED | baseline | 1032 | 24.05 | 27.04 | 20.41 | 23.18 | 17.177 | 19.400 |
| NO_WINDOW | guard | 1032 | 34.26 | 38.83 | 30.43 | 34.81 | 14.896 | 17.101 |
| NO_WINDOW | nuewframe | 1032 | 35.54 | 40.70 | 31.71 | 36.70 | 20.359 | 22.933 |
| NO_WINDOW | baseline | 1032 | 36.84 | 41.40 | 33.05 | 37.46 | 20.096 | 22.554 |

Paired elapsed intervals:

| Context | Other arm | Quantile | Guard minus other (ms) | Simultaneous 95% | Ratio | Direction |
|---|---|---|---:|---|---:|---|
| DETACHED | baseline | median | -2.419 | [-2.623, -2.283] | 0.899 | guard lower |
| DETACHED | baseline | p95 | -2.763 | [-3.589, -1.888] | 0.898 | guard lower |
| DETACHED | nuewframe | median | -1.236 | [-1.434, -1.031] | 0.946 | guard lower |
| DETACHED | nuewframe | p95 | -1.593 | [-2.219, -0.846] | 0.938 | guard lower |
| NO_WINDOW | baseline | median | -2.581 | [-2.777, -2.357] | 0.930 | guard lower |
| NO_WINDOW | baseline | p95 | -2.572 | [-4.907, 0.532] | 0.938 | unresolved |
| NO_WINDOW | nuewframe | median | -1.277 | [-1.480, -1.047] | 0.964 | guard lower |
| NO_WINDOW | nuewframe | p95 | -1.872 | [-4.628, 1.432] | 0.954 | unresolved |

Paired processor cycle intervals (secondary, reported only):

| Context | Other arm | Quantile | Guard minus other (megacycles) | Simultaneous 95% | Ratio | Direction |
|---|---|---|---:|---|---:|---|
| DETACHED | baseline | median | -5.082 | [-5.245, -4.957] | 0.704 | guard lower |
| DETACHED | baseline | p95 | -5.196 | [-5.573, -4.897] | 0.732 | guard lower |
| DETACHED | nuewframe | median | -4.923 | [-5.093, -4.753] | 0.711 | guard lower |
| DETACHED | nuewframe | p95 | -5.243 | [-5.514, -4.939] | 0.730 | guard lower |
| NO_WINDOW | baseline | median | -5.200 | [-5.377, -5.032] | 0.741 | guard lower |
| NO_WINDOW | baseline | p95 | -5.452 | [-5.805, -5.111] | 0.758 | guard lower |
| NO_WINDOW | nuewframe | median | -5.463 | [-5.647, -5.321] | 0.732 | guard lower |
| NO_WINDOW | nuewframe | p95 | -5.832 | [-6.295, -5.417] | 0.746 | guard lower |

## rivals (registered design)

- Folder: `../rivals`
- Arms: guard, sysprims, processkit; blocks per context: 1032; warmups: 6
- Descriptive only: False
- Subject commit: `5b7cfc740256fa2af063c681e0ddbc1b0f986ae2`; controller commit: `5b7cfc740256fa2af063c681e0ddbc1b0f986ae2`
- Power (AC line status): 1; affinity: 0x2222; driver priority: 0x80; slot Job priority: not permitted (privilege not held); arms at default class
- Fresh per-session copies: yes
- Complete: True; rows 6228/6228; forced drains after timing: 68
- Replay: reproduces the saved summary
- Release rule: {"sysprims": "pass", "processkit": "pass"}
- Contingent rule for 1.x, guard within 10% of each program in this session: {"sysprims": "within", "processkit": "within"}

Images (SHA-256):

- guard: `1e548e1c7cf70ebcb74f054e40ae2cb2905b52a3bac37b22af46d0487d75228d` (980992 bytes)
- processkit: `a79542cfe449f6916921845c2d7e02ea425c496c1a12d6359f7ca6b5f75141bb` (3508736 bytes)
- sysprims: `1663257bbfae52b9207e1f4a05a2a978d4e083b5183a0e11784d4e135008797b` (7119925 bytes)
- testkit: `23f0626d24eda429810102cbde1ef9f49fbb227bc9c653cf288f8a5d333c6ab7` (807936 bytes)

| Context | Arm | n | Elapsed median (ms) | Elapsed p95 (ms) | Wrapper median (ms) | Wrapper p95 (ms) | Cycles median (M) | Cycles p95 (M) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| DETACHED | guard | 1032 | 21.57 | 24.44 | 17.88 | 20.50 | 12.143 | 14.162 |
| DETACHED | sysprims | 1032 | 28.90 | 30.88 | 25.11 | 26.99 | 20.909 | 23.133 |
| DETACHED | processkit | 1032 | 37.50 | 41.86 | 33.89 | 37.79 | 55.198 | 59.181 |
| NO_WINDOW | guard | 1032 | 34.26 | 38.84 | 30.47 | 34.66 | 15.023 | 17.265 |
| NO_WINDOW | sysprims | 1032 | 41.63 | 45.20 | 37.82 | 41.11 | 23.997 | 26.763 |
| NO_WINDOW | processkit | 1032 | 50.35 | 56.63 | 46.71 | 52.80 | 58.447 | 62.840 |

Paired elapsed intervals:

| Context | Other arm | Quantile | Guard minus other (ms) | Simultaneous 95% | Ratio | Direction |
|---|---|---|---:|---|---:|---|
| DETACHED | sysprims | median | -7.328 | [-7.452, -7.197] | 0.746 | guard lower |
| DETACHED | sysprims | p95 | -6.438 | [-6.983, -5.850] | 0.792 | guard lower |
| DETACHED | processkit | median | -15.934 | [-16.145, -15.767] | 0.575 | guard lower |
| DETACHED | processkit | p95 | -17.415 | [-19.639, -16.087] | 0.584 | guard lower |
| NO_WINDOW | sysprims | median | -7.372 | [-7.559, -7.164] | 0.823 | guard lower |
| NO_WINDOW | sysprims | p95 | -6.351 | [-8.687, -4.561] | 0.859 | guard lower |
| NO_WINDOW | processkit | median | -16.087 | [-16.303, -15.864] | 0.680 | guard lower |
| NO_WINDOW | processkit | p95 | -17.781 | [-21.553, -15.334] | 0.686 | guard lower |

Paired processor cycle intervals (secondary, reported only):

| Context | Other arm | Quantile | Guard minus other (megacycles) | Simultaneous 95% | Ratio | Direction |
|---|---|---|---:|---|---:|---|
| DETACHED | sysprims | median | -8.767 | [-8.908, -8.572] | 0.581 | guard lower |
| DETACHED | sysprims | p95 | -8.971 | [-9.395, -8.641] | 0.612 | guard lower |
| DETACHED | processkit | median | -43.055 | [-43.236, -42.777] | 0.220 | guard lower |
| DETACHED | processkit | p95 | -45.019 | [-45.914, -44.522] | 0.239 | guard lower |
| NO_WINDOW | sysprims | median | -8.973 | [-9.228, -8.800] | 0.626 | guard lower |
| NO_WINDOW | sysprims | p95 | -9.498 | [-9.868, -9.155] | 0.645 | guard lower |
| NO_WINDOW | processkit | median | -43.424 | [-43.658, -43.186] | 0.257 | guard lower |
| NO_WINDOW | processkit | p95 | -45.575 | [-46.152, -44.705] | 0.275 | guard lower |

