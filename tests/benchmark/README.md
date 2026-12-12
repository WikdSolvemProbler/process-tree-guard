<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

# benchmark

## Contents

- [Files](#files)
- [How a session is judged](#how-a-session-is-judged)
- [Run one session](#run-one-session)
- [Run the release speed set](#run-the-release-speed-set)
- [The review record](#the-review-record)
- [Replay a saved session](#replay-a-saved-session)
- [Hosted comparison in continuous integration](#hosted-comparison-in-continuous-integration)

This folder holds the Windows release benchmark tools. They measure the whole outer lifetime of a short command under the guard and under other programs that end a process tree, in two console contexts, `DETACHED` and `NO_WINDOW`. Measurement output is written to a folder named on the command line, never here. The tools need native Windows and Python 3, and they use the slot code in [campaign](../campaign/README.md). The [benchmark specification](../../SPEC_Benchmark.md) records the evaluation contract, the registered release rule and the review record, and [MEASUREMENT.md](../../MEASUREMENT.md) states the cost of each path.

[↑ Back to Contents](#contents)

## Files

| File | Subject |
|---|---|
| `windows_release_speed.py` | Runs one ordered session of the short-command relay comparison, and replays a saved session with `--replay DIRECTORY`. |
| `windows_release_battery.py` | Runs the full set of sessions on one machine, with dedicated processors, and writes the review record. |
| `windows_data_room.py` | Assembles the review record for a set of sessions, replaying each from its rows. |
| `windows_relay_job.py` | Observes the phases of one relay slot natively, as a best-effort observer. |
| `windows_relay_phases.py` | Analyzes offline the phase diagnostic of the native x64 `DETACHED` relay. |
| `windows-release-config.json` | The base configuration of the runner: the argument template of each arm for the fast and the kill path, the expected exit codes (0 for a fast command, 124 for a deadline), and the child programs `fast`, `kill` and `floor_spawn`. The runner replaces the relay program and each arm's executable with the images it measures. |
| `windows-release-inputs.json` | Pins the rival release archives and executables by Secure Hash Algorithm 256 (SHA-256) digest, for `x64` and `arm64`: the download address, the archive digest and the executable digest of `timeout.exe` (`x64` only), `sysprims.exe` and `processkit-cli.exe`. A rival is used only when both digests match. |

[↑ Back to Contents](#contents)

## How a session is judged

A session is a fixed schedule of blocks. The order of the arms inside a block is set by a fixed seed, so a replay reproduces it, and each arm runs from a byte-identical fresh copy of its image. The measured quantity is the elapsed time of the outer lifetime, with the wrapper time and the processor cycles reported beside it. Each cell reports the median and the 95th percentile, and the paired differences carry simultaneous 95 percent intervals. A slot whose cleanup check finds a surviving descendant is classified by that fact and not by its time.

The release rule is fixed before collection and is written into the summary of the session. Differences are the guard minus the other arm, in milliseconds.

- Against `timeout.exe`, the fastest rival, the median upper bound must be at most 3.0 ms and the 95th percentile lower bound at most 5.0 ms. That rival accepted no cleanup in its own record, so the guard's work after exit has no counterpart in it.
- Against the shipping guard, the session fails only on a demonstrated regression, a median lower bound above zero, and is void to be rerun when it could not have resolved a regression of 1.5 ms.
- Against the rivals that accept cleanup, `sysprims` and `processkit`, the median upper bound must be below zero: the guard must be faster outright.
- An identical-build control runs the shipping guard against a copy of itself. It passes only when every median interval contains zero, and a failed control voids the set it belongs to.

A session off mains power is descriptive only and reports no verdict.

A contingent rule for 1.x stands beside this rule. It was registered before the final set of 1.0.0 was collected, and section 7 of the [benchmark specification](../../SPEC_Benchmark.md) states it in full. The rule above stays the verdict of record. The contingent rule applies to a set only when a release session fails the budget against `timeout.exe`, and its verdict is printed beside the original one, never in its place. It states one normalized condition, the same for the shipping guard, `sysprims`, `processkit` and `timeout.exe`: the guard's median and 95th percentile are within 10 percent of the other program's, read from the simultaneous 95 percent interval of the ratio in both contexts. A demonstrated miss against the shipping guard, `sysprims` or `processkit` fails the release, and an unresolved ratio against one of them voids the set. A miss against `timeout.exe` is recorded as a disclosed finding and fails nothing, because the workload does not ask that program for the guard's guarantees. The original verdicts against the shipping guard, the control and the two rivals must still pass, and two complete release sessions are required.

[↑ Back to Contents](#contents)

## Run one session

Collect under the Windows Job helper, which ends the whole session tree at a finite deadline:

```
python -I -S -B tests/campaign/windows_slot_job.py --run 660 python -I -B tests/benchmark/windows_release_speed.py --arch x64 --guard GUARD.exe --testkit testkit-headless.exe --sysprims sysprims.exe --processkit processkit-cli.exe --output OUT
```

`--arch` is `x64` or `arm64`. `--testkit` names the headless relay program, built with `cargo build --release --locked --features testkit --bin testkit-headless`. A session takes one roster of arms:

- `--guard`, `--sysprims` and `--processkit`, the rival comparison.
- `--guard` and `--nuewframe`, the comparison with `timeout.exe`, on `x64` only.
- `--guard`, `--baseline` and `--nuewframe`, the release comparison of a candidate against the shipping guard and `timeout.exe`, on `x64` only.
- `--guard`, `--noconsole` and `--noadvapi`, the descriptive attribution session, with one local build, the same build without console cleanup, and the same build with `advapi32.dll` never loaded on an ordinary run.

`--blocks N` sets the measured blocks for each context. The default is 128, and a new design needs a multiple of 6 and of the run length of 4. `--descriptive` allows a session off mains power. `--relay-phases` observes the x64 `DETACHED` relay lifecycle and keeps its registered 128 blocks. Collection with any rival also needs the pinned rival executables, downloaded from the addresses in `windows-release-inputs.json` and checked against both digests.

[↑ Back to Contents](#contents)

## Run the release speed set

`windows_release_battery.py` runs the full set on one machine and writes its review record. The set runs in this order: an identical-build control (the shipping guard against a second copy of itself, with `timeout.exe`), two release sessions (`release-1` and `release-2`: the candidate, the shipping guard and `timeout.exe`), the rival session (`rivals`: the candidate, `sysprims` and `processkit`) and, when its builds are given, the attribution session (`diagnostic`). Sessions are separated by a gap, 300 seconds by default. Each runs under the Job helper with a deadline of 5400 seconds, from fresh per-session copies of the images.

```
python -I -B tests/benchmark/windows_release_battery.py --candidate CANDIDATE.exe --baseline SHIPPING.exe --nuewframe timeout.exe --sysprims sysprims.exe --processkit processkit-cli.exe --testkit testkit-headless.exe --output OUT
```

| Option | Meaning |
|---|---|
| `--candidate`, `--baseline` | The guard under test, and the shipping guard it is compared with. |
| `--nuewframe`, `--sysprims`, `--processkit` | The pinned rival executables. |
| `--testkit` | The headless relay program. |
| `--diagnostic-guard`, `--noconsole`, `--noadvapi` | The three builds of the attribution session. They go together or not at all. |
| `--output` | The folder for the sessions, their logs, `run.log` and the review record. |
| `--blocks` | Measured blocks per context. The default is 1032. |
| `--power` | `mains` (the default) or `battery`. Release sessions require mains power and stop before a session that finds none. `battery` runs one unfenced, descriptive release session that no verdict uses. |
| `--bench-mask`, `--fence-mask` | Hexadecimal processor masks. The default bench mask is `0x2222` and the default fence mask is `0xCCCC`. The masks must not overlap, and a fence mask of 0 runs unfenced. |
| `--gap-seconds` | The gap between sessions. |
| `--only SESSION...` | Run only the named sessions into an output folder that does not hold them yet. This is how a void or unstarted session is run again under the same design. |
| `--include DIR...` | Earlier sessions to place in the record as exploratory. |

The environment variables `PTG_SUBJECT_SHA`, `GITHUB_SHA` and `BUILD_RUN` name the candidate, and `PTG_BASELINE_SHA` and `BASELINE_RUN` name the shipping guard. They are written into the design of each session.

Every session starts suspended, is placed on the bench processors and then resumed, so the whole session tree inherits that mask. While a session runs, a fence moves every other process that it may change, this runner included, to the fence processors every two seconds, and restores each one afterward. Console hosts are exempt, because the console work of the guard waits on them. Processes that fenced parents started are returned to the full system mask at the end. The exit code is 0 only when every planned session produced its folder, and the review record is written in either case.

[↑ Back to Contents](#contents)

## The review record

The record is written to `OUT/data-room`. It holds:

- `README.md`, the index. It opens with the verdicts of the set: the verdicts of every session under the release rule, which are the verdicts of record, the conditions of every session under the contingent rule for 1.x beside them, the contingent verdict of the set and, when that rule is applied, any finding against `timeout.exe` and the ratio of the guard to every comparison program with its interval and state. For each session it then states the folder, the arms, the blocks for each context and the warmups, whether the session is descriptive only, the subject commit and the controller commit, the power state, the processor affinity, the priority classes, whether fresh copies were used, whether the session is complete with its observed and scheduled rows, the number of forced drains after timing, and whether the replay reproduces the saved summary. It then states the release rule and the session's conditions under the contingent rule, the SHA-256 and size of every image, a table of the median and 95th percentile of the elapsed time, the wrapper time and the cycles for each context and arm, the paired elapsed intervals, and the paired cycle intervals, which are secondary and reported only.
- `manifest.json`, the SHA-256 of every file that the record covers, including its own index.
- The folders of the sessions, each with `design.json`, `rows.jsonl` and `summary.json`.
- `exploratory/`, a copy of each session given with `--include`. These are labelled exploratory, carry no verdict and are listed after the release sessions.

Every session in the record is replayed from its saved rows and must reproduce its saved summary. The index says so for each session and says when it differs. To assemble a record for sessions that are already collected, run:

```
python -I tests/benchmark/windows_data_room.py --output ROOM SESSION... [--include DIR...] [--notes FILE]
```

[↑ Back to Contents](#contents)

## Replay a saved session

A session is replayed from its observations without starting any process:

```
python -I -B tests/benchmark/windows_release_speed.py --replay DIRECTORY
```

The replay recomputes the summary, and the exit code is nonzero when the session is not complete. `--replay` cannot be combined with the collection options. The replay refuses a saved design that differs from the fixed schedule.

[↑ Back to Contents](#contents)

## Hosted comparison in continuous integration

The `windows-release-speed` job of [.github/workflows/ci.yml](../../.github/workflows/ci.yml) runs a hosted short-command comparison when the workflow is started by hand. It takes the number of a successful continuous integration run that holds both Windows shipping artifacts, an optional baseline run from `main`, and a comparison of `sysprims-processkit`, `nuewframe` or `nuewframe-phases`. It fetches the rival programs, checks them against `windows-release-inputs.json`, builds the headless relay, and runs `windows_release_speed.py` under the Job helper. The hosted comparison uses the registered 128 blocks and writes its sessions as a workflow artifact. The full set above needs a dedicated machine with mains power and is not run on a hosted runner.

[↑ Back to Contents](#contents)
