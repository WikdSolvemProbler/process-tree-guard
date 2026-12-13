# Testing and Benchmark
<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

This page guides the testing and benchmark proof for process-tree-guard. The suites are the evidence of the guard. A benchmark is a test. A result that a reader cannot read is evidence with no use.

## Contents

- [What the suites are](#what-the-suites-are)
- [Build and run](#build-and-run)
- [Where the suites run](#where-the-suites-run)
- [The benchmark tools](#the-benchmark-tools)
- [Read a benchmark result](#read-a-benchmark-result)
- [Counts](#counts)

## What the suites are

The suites hold in-tree Rust unit tests, four Rust integration targets, and one Python suite. The in-tree unit tests cover the guard code in the tree. The integration targets are `tests/guard.rs`, `tests/auto.rs`, `tests/battery.rs` and `tests/plugins_antigravity.rs`. They run the built programs against real process trees, automatic mode, the source and document audit battery, and the hook programs. The Python suite holds the test families for the scanner, the battery drivers, the benchmark slot logic, the output observation and the coverage families. [Tests](../tests/README.md) describes the layout.

No test shows a prompt to the person who runs the suites. The manual check of the prompts, with a real password and a real request, stands in [CONTRIBUTING.md](../CONTRIBUTING.md).

[↑ Back to Contents](#contents)

## Build and run

Run the Rust integration targets from the tree root with one command:

```
cargo test --release --locked --features testkit --test guard --test auto --test battery --test plugins_antigravity --no-fail-fast -- --test-threads=1
```

Run the library unit tests with `cargo test --release --lib`.

Run the Python suite from the tests folder:

```
python run_tests.py --count-only
python run_tests.py --tree-sha COMMIT_SHA
```

A test that cannot run on its host is reported as skipped, never as passed. A full run writes one certificate for each test, and an index, into `certificates/`, which version control does not track. The families that drive the built programs need the programs in the folder named by `PTG_SUITE_BUILD`, or in `build/` beside `run_tests.py`, and they are skipped when the programs are absent.

On a busy machine, `PROCESS_TREE_GUARD_TIMING=info` reports the timing bounds of the Rust tests instead of asserting them. Say so when you report a result. Give every command a finite deadline.

[↑ Back to Contents](#contents)

## Where the suites run

Continuous Integration (CI) runs the suites on every push to `main` and on every pull request. A release is published only from a commit on `main` whose CI run passed.

| Suite | Where it runs |
|---|---|
| Library unit tests | Windows x64 and Windows 11 Arm64, natively |
| The four Rust integration targets, with the `testkit` feature and one test thread | Windows x64 and Windows 11 Arm64, natively |
| Python suite, with one certificate for each test | Windows x64 |
| Arm64 native checks (the test program is an Arm64 executable, six core guard cases, and the choice of the native Arm64 ZIP by the installer) | Windows 11 Arm64, natively |
| Installer check: `install.ps1` and `uninstall.ps1` on the staged release assets, with a command run through the installed programs | Windows x64 |
| Type and borrow check, debug and release, with warnings denied | A Linux host, for the x64, Arm64 and i686 Microsoft Visual C++ (MSVC) Windows targets and the x64 GNU Windows target |
| Check with the declared minimum Rust version, 1.88 | A Linux host |
| Opt-in Linux checks: the client tests, the refusals of its entry points before activation, and the build of the ordinary library and its consumers | A Linux x64 host |

A check with the type-and-borrow tier proves no execution. [Platform Support](Platform-Support.md) defines each tier.

[↑ Back to Contents](#contents)

## The benchmark tools

The benchmark tools stand in [tests/benchmark/](../tests/benchmark/README.md), and their evaluation contract stands in [SPEC_Benchmark.md](../SPEC_Benchmark.md). They write their output to a folder that the command line names, never into the repository.

| Tool | Job |
|---|---|
| `windows_release_speed.py` | Runs one ordered session of the short-command relay comparison, and replays a saved session with `--replay DIRECTORY`. |
| `windows_release_battery.py` | Runs the full set of sessions on one machine and writes its review record. |
| `windows_data_room.py` | Assembles the review record for a set of sessions, replaying each from its rows. |
| `windows_relay_job.py`, `windows_relay_phases.py` | Observe and analyze the phases of one relay slot. |

Collection runs under `tests/campaign/windows_slot_job.py --run SECONDS`, so that an independent Windows Job deadline contains the driver. The rival release archives and executables stand pinned by Secure Hash Algorithm 256 (SHA-256) hash in `windows-release-inputs.json`.

[↑ Back to Contents](#contents)

## Read a benchmark result

A session compares the guard with pinned rival releases on one short command, in randomized order, and reports each difference between the guard and a rival for the median and for the 95th percentile, with a simultaneous 95 percent interval. A saved session can be replayed without processes from its rows, so a reader can check each reported figure. Speed is stated as a distance above a floor, the time that two minimal tools agree on under one harness on one machine; [Measurement](Measurement.md) states the method and the counted cost of each path. A count settles what a path costs in native calls. It does not settle a wall-clock result.

The final set of 1.0.0 ran on Saturday, 12DEC2026, on one Windows 11 x64 laptop on mains power, with 1,032 blocks per context, and passed every condition of the registered release rule: the identical-build control, no slowdown against the previous shipping guard, the budget against Nuewframe 1.0.0, and a demonstrated lead over SysPrims 0.5.1 and ProcessKit 0.3.4. The contingent rule for 1.x was not applied, because no release session failed the Nuewframe budget. The two release sessions measured the guard against Nuewframe as follows.

| Session | Context | Guard median (ms) | Nuewframe median (ms) | Guard minus Nuewframe, median (ms) | Simultaneous 95% | Guard minus Nuewframe, 95th percentile (ms) | Simultaneous 95% |
|---|---|---:|---:|---:|---|---:|---|
| release-1 | `DETACHED` | 22.13 | 23.20 | -1.072 | [-1.241, -0.901] | -1.175 | [-2.079, 0.223] |
| release-1 | `NO_WINDOW` | 34.90 | 35.79 | -0.892 | [-1.093, -0.698] | 1.037 | [-1.311, 3.549] |
| release-2 | `DETACHED` | 21.63 | 22.86 | -1.236 | [-1.434, -1.031] | -1.593 | [-2.219, -0.846] |
| release-2 | `NO_WINDOW` | 34.26 | 35.54 | -1.277 | [-1.480, -1.047] | -1.872 | [-4.628, 1.432] |

Against the previous shipping guard the guard's median was lower by 2.260 to 2.581 ms, every interval below zero. Against SysPrims its median was lower by 7.328 ms (`DETACHED`) and 7.372 ms (`NO_WINDOW`), and against ProcessKit by 15.934 and 16.087 ms. Every session, with its rows, its intervals and the SHA-256 of every program, is in [the release 1.0.0 review record](https://github.com/WikdSolvemProbler/process-tree-guard/blob/main/tests/benchmark/release-1.0.0/data-room/README.md).

[↑ Back to Contents](#contents)

## Counts

The Python suite holds 212 tests, each counted once. `python run_tests.py --count-only` prints that census, and a full run reports each test as passed, failed or skipped. No count in this set counts one test twice across two harnesses. The Rust suites state their own counts in the log of each CI run. A count from a Linux host is a harness fact, not a Windows backend fact.

[↑ Back to Contents](#contents)
