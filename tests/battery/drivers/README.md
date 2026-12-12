<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

# drivers
<!-- ste-exceptions: drivers, probe -->

## Contents

- [drivers](#drivers)
- [Files](#files)
- [Modes](#modes)

This folder holds the driver of each battery case. A driver runs its case. For each condition of the case, the driver states if the condition stands or does not stand, and it decides from the observed output alone. Every command a driver runs is kept as an evidence record: the command line, its exit code and its raw standard output and standard error.

**Belongs here:** One driver file per case, the Windows probe of each case, and the shared driver code.

**Does not belong here:** The case set itself. The case set lives in `battery.py`, one folder up.

[↑ Back to Contents](#contents)

## Files

| File | Subject |
|---|---|
| `driver_common.py` | The code that all drivers share: the modes, the evidence records and the exit codes. |
| `case_a.py`, `probe_win_a.py` | Case a: the job-handle signalled-when-empty wait against the `Sleep(10)` poll, for tree sizes 0, 1, 2, 64 and 65 and a member that never dies, under the single 5,000 ms budget. |
| `case_l.py`, `probe_win_l.py` | Case l: the environment block through `GetEnvironmentStringsW`, judged by a differential over the fixtures, as-is and with one set entry whose case variants must all be replaced. |
| `case_m.py` | Case m: the pseudo-handle constants at the four counted fetch sites, one site at a time, with the full test run of the variant. |
| `case_n.py`, `probe_win_n.py` | Case n: the console verdicts across the standard handle shapes, every role program, and runs with and without output pending after the finish cycle. |
| `case_o.py`, `probe_win_o.py` | Case o: the completion-port teardown proof: packets for a job that empties before, at and after association, the never-dies member, the fallback when association fails, and forged packets. |
| `stub_probe.py` | The probe that the drivers use in stub mode. For one case it emits the observation record that the Windows probe would emit, in the same form, for a good variant and for broken variants that each violate one condition. |

[↑ Back to Contents](#contents)

## Modes

A driver runs in `windows` mode, with the real charged runs, which is valid only on Windows. On any other system the driver reports its conditions as blocked and never as evidenced. In `stub` mode a driver runs against `stub_probe.py`. That form proves the driver logic on any system. It proves nothing about Windows.

**Next:** The [battery folder](../README.md) states the battery as a whole.

[↑ Back to Contents](#contents)
