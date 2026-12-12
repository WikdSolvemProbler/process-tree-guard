<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

# campaign

## Contents

- [Files](#files)
- [The Job helper](#the-job-helper)

This folder holds the slot code that the benchmark tools use. A slot is one timed outer lifetime: the clock starts before the process of the arm is created and stops after the arm has exited and the cleanup check of the slot has run. The Job helper also contains the builds and the test runs of continuous integration.

**Does not belong here:** Test files. Test files live in `tests/`.

[↑ Back to Contents](#contents)

## Files

| File | Subject |
|---|---|
| `plan.py` | The slot plan: the schedule of controls, warmups and measured slots across the arms and the `NO_WINDOW` and `DETACHED` console contexts, and the `Slot` type that the benchmark runner reads. |
| `arms.py` | The argument template of each arm, with the placeholders `{timeout_s}`, `{timeout_ms}`, `{child}` and `{child_args}`. Products under comparison are used as found: their paths and templates come from configuration, and the module never fetches, patches, wraps or tunes them. |
| `runner.py` | Slot execution and classification, including the observation of the output of the fast path and the cleanup check on the kill path. |
| `probe.py` | The survivor probe. `probe.py PID...` exits 0 when no named process is alive, 1 and one JavaScript Object Notation (JSON) line for the first live process it observes, and 2 for a usage or inspection error. |
| `stubs.py` | Stub programs with the shapes that the harness drives, for logic exercises on any system. A stub is never measured as a rival, and its timings prove nothing. |
| `windows_slot_job.py` | The Windows Job helper. See below. |

The tests of this code are `test_campaign_logic.py`, `test_output_observation.py` and `test_windows_slot_job.py` in [tests/tests](../tests/README.md).

[↑ Back to Contents](#contents)

## The Job helper

`windows_slot_job.py` runs one command inside a Windows Job Object of its own that ends every process of the command when the helper closes, and it ends the whole tree at a finite deadline. Continuous integration runs its builds and test commands through it.

```
python -I -S -B tests/campaign/windows_slot_job.py --run SECONDS PROGRAM ARGUMENT...
```

`--run SECONDS` takes a deadline above the 5 second cleanup allowance and at most 7200 seconds. The exit code is that of the command, or 125 when the helper refused its arguments. The `--build 1800 BASE64` form runs a build command given as Base64 text, and the library function `_run_build(SECONDS, BASE64)` accepts other deadlines.

[↑ Back to Contents](#contents)
