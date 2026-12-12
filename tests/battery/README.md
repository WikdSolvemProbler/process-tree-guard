<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

# battery

## Contents

- [battery](#battery)
- [The five cases](#the-five-cases)
- [Run the battery](#run-the-battery)

This folder holds the battery of the suite. The battery holds five decision cases. Each case states one design question about a change to the Windows code, carries its adoption conditions as its pass criteria, and ends in a verdict. A case never passes on the strength of its runnable parts alone: adoption requires every condition.

**Belongs here:** The case runner and the environment fixture code of the battery.

**Does not belong here:** Slot and benchmark code. That code lives in `campaign/` and `benchmark/`.

`battery.py` runs the five cases and records the verdict of each. `env_fixtures.py` loads the environment fixture set of case l: the named shapes from `fixtures/env-fixtures.json` and a 500-entry case that a deterministic generator produces, so the generated case is byte-stable across runs and machines.

[↑ Back to Contents](#contents)

## The five cases

| Case | Question |
|---|---|
| a | Does a wait on the signalled-when-empty job handle replace the `Sleep(10)` poll of the teardown wait, within the single teardown budget? |
| l | Is the environment block from `GetEnvironmentStringsW` on extendable starts equal to the block of the current builder, judged by a differential over the fixtures? |
| m | Can a pseudo-handle constant replace the fetch of the current process or thread handle at each of the four counted fetch sites? |
| n | Are the console verdicts, taken lazily, equal before and after the `Console::finish` cycle for every standard handle shape? |
| o | Is a completion port a sound proof of job teardown, under the six-item burden and the forged-packet case? |

Two kinds of condition decide a case. Source audits run on any system. Each audit is anchored to a function-scoped extraction: the needle must occur inside the named function, and the audit names the file and function it read. A driver in [drivers](drivers/README.md) runs the charged runs, which only a Windows run can evidence.

[↑ Back to Contents](#contents)

## Run the battery

```
python battery.py [--tree PATH] [--json] [--results-dir DIR]
```

`--tree` names the source tree to audit and defaults to the repository root. `--results-dir` receives `battery.json` and the evidence record of each driver. On Windows the battery builds and runs the charged runs, which takes longer than a short check, so run it under a finite deadline.

A verdict is one of these.

| Verdict | Meaning |
|---|---|
| PASS | Every condition is evidenced. |
| FAIL | A condition is evidenced false. FAIL is an adoption decision, do not adopt, and not an execution failure. |
| BLOCKED-WINDOWS | Conditions remain that only a Windows run can evidence. This is what each case stands at on a system that is not Windows. |
| BLOCKED-ERROR | A driver or its evidence is missing, or withheld. |

The exit code is 0 when no case is FAIL or BLOCKED-ERROR, 2 when any case is BLOCKED-ERROR (this takes precedence), and 3 when the battery executed and at least one case is FAIL with none BLOCKED-ERROR. Any other exit code is not a verdict. At this version case a reports FAIL, because its fixed `Sleep(10)` probe does not model the deadline-clamped poll of production, and the other cases stand at BLOCKED-WINDOWS until their drivers run. `fixtures/battery-linux-source-audit.json` records the audit on the Linux tier, and the suite checks that a fresh run reproduces it.

**Next:** The [driver files](drivers/README.md) hold the driver of each case.

[↑ Back to Contents](#contents)
