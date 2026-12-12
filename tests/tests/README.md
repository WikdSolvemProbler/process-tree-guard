<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

# tests

## Contents

- [tests](#tests)
- [Files](#files)

This folder holds the test files of the Python suite. Each test file holds one family or one subject. The suite runner `../run_tests.py` discovers every `test_*.py` file here.

**Belongs here:** The test files of the suite and the two helper files that they read.

**Does not belong here:** Slot or battery code. The test files read that code; they do not hold it.

[↑ Back to Contents](#contents)

## Files

| File | Subject |
|---|---|
| `test_guard_families.py` | The guard families F1 to F6, driven through the command-line surfaces of the built programs, and their negative controls. |
| `test_coverage_families.py` | The payload cap, the vendors that print the policy or rewrite a command, non-Unicode arguments, pipe ownership and the resolver order. |
| `test_scanner_differential.py` | The streaming scanner against the independent reference, over a seeded corpus. |
| `test_battery_cases.py` | The battery's cases, source audits, refusals and driver evidence rules. |
| `test_campaign_logic.py` | The plan, the templates, the slot runner and the battery exit codes, against stubs. |
| `test_output_observation.py` | The observation of the output of the fast path by the slot runner. |
| `test_release_rule.py` | The release rule of the Windows speed set, the normalized contingent rule for 1.x beside it, and the verdicts that the review record prints. |
| `test_windows_slot_job.py` | The failed-close ownership of the Windows Job helper. |
| `guard_driver.py` | Finds and runs the built guard programs for the guard families. A program is taken from the folder in `PTG_SUITE_BUILD`, then from `build/` beside the suite, and never from the `target` folder of Cargo. A missing program raises `BinaryMissing` so that its tests skip for the right reason. |
| `scanner_reference.py` | The reference form of the streaming scanner, written from the documented semantics of the envelope. It imports no guard logic. |

**Next:** The [suite manual](../README.md) states how to run the suite.

[↑ Back to Contents](#contents)
