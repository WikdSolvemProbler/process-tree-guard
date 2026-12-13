# Testing
<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

This page answers what the suites are, how to run them and what they cover. The suites are the evidence of the guard. The folder [`tests/`](https://github.com/WikdSolvemProbler/process-tree-guard/blob/main/tests/README.md) holds their code for process-tree-guard 1.0.0, together with the Windows release benchmark tools.

## Contents

- [The suites](#the-suites)
- [Run the suites](#run-the-suites)
- [Where the suites run](#where-the-suites-run)
- [Layout of `tests/`](#layout-of-tests)
- [The battery](#the-battery)
- [The campaign tools](#the-campaign-tools)
- [Environment variables](#environment-variables)
- [What the tests cover](#what-the-tests-cover)
- [Counts](#counts)

## The suites

The suites hold in-tree Rust unit tests, four Rust integration targets and one Python suite. The unit tests of the library sit in the source files they test, under `src/`. They cover the guard code in the tree.

The integration targets run the built programs against real process trees, automatic mode, the source and document audit battery, and the hook programs. The Python suite holds the test families for the scanner, the battery drivers, the benchmark slot logic, the output observation and the coverage families. The test helper programs, the Linux test programs and the Windows release benchmark tools stand in the same folder. [Layout of `tests/`](#layout-of-tests) lists them.

### Rust integration targets

The four targets below need the `testkit` feature, which builds the helper programs in `support/`. Each file is a Cargo integration target and a series of named checks.

| File | Series | Covers |
|---|---|---|
| `guard.rs` | G | The guard programs against real process trees: deadlines, descendant cleanup, owner exit, breakaway refusal, the three shells, standard streams, argument quoting, both program names, the deadline role in both install layouts, the version resource of each program, shell resolution, the end of the tree of the deadline role when its owner exits, the calls of the library and its owner rule, extendable runs, and the approval of a hold cap above the default. |
| `auto.rs` | U | Automatic mode: the wrapper a host puts in front of every shell command, with the deadline role and the hook role in both install layouts. It needs Git Bash, Windows PowerShell and `cmd.exe`. |
| `battery.rs` | B | The edge case and efficiency battery: exit codes across the 32-bit range, timeout precision, wide and deep process trees, escape attempts, nested guards, missing standard handles, bulk output, quoting, concurrency, launch overhead, hook mode attacks under both program names, the hook role in both layouts, and the checks that the documents state what the code does. |
| `plugins_antigravity.rs` | A | The Google Antigravity hook vendors: `hook antigravity` rewriting a `run_command` call, `hook antigravity-context`, and the hook role in both install layouts, with files found beside the program and never through `PATH` or the current folder. |

The tests take every program from the binaries that Cargo built in the run, through `CARGO_BIN_EXE_*`. They never take a program by a file name in a build folder. They copy the guard to the names they need in a temporary folder. So they do not depend on the file name of the built guard.

A check that needs a person, a window station or a pseudo console reports NOT ASSERTED where the host cannot give one. The [environment variables](#environment-variables) below switch that behaviour. Four guard tests suspend the guard through a new handle to it, which the guard denies by design. They can pass only for an elevated caller.

### The Python suite

`run_tests.py` runs every test family in `tests/tests/` and reports the counted-once total. Each test method counts once. A test that cannot run on the host is reported as skipped, never as passed. The families are listed under [`tests/tests`](#teststests).

[↑ Back to Contents](#contents)

## Run the suites

### Prerequisites

The Windows tests need Windows 11, the current stable Rust toolchain and Python 3. They also need Git Bash, Windows PowerShell and `cmd.exe`, which the automatic mode tests drive. The library builds with the Rust version that `rust-version` in `Cargo.toml` declares. The tests run on the stable toolchain only. The page [Contributing and Release](Contributing-and-Release.md) states the full setup and the rules for a change. The page [Manual Prompt Check](Manual-Prompt-Check.md) states the manual check of the prompts, which no test performs.

Every command needs a finite deadline. Start builds and tests under `tests/campaign/windows_slot_job.py`, as the continuous integration (CI) workflow does. Then Cargo and its children run in a Windows Job Object of their own that ends them when the run is over. Start them in a terminal outside every guard under comparison. From the repository root, this command gives Cargo and its children an independent Windows Job deadline:

```
python -I -S -B tests/campaign/windows_slot_job.py --run 1800 cargo.exe test --release --locked
```

### Rust

Build the programs, then run the library tests and the four integration targets, from the repository root:

```
cargo build --release --locked
cargo test --release --locked --lib
cargo test --release --locked --features testkit --test guard --test auto --test battery --test plugins_antigravity --no-fail-fast -- --test-threads=1
```

`cargo test --release --lib` also runs the library tests, without the check of the lockfile. The integration targets need the `testkit` feature, which builds the test helper programs. A plain `cargo build` or `cargo install` does not build them. The targets run one test at a time. The checks share one machine, one Windows session and the lock that the prompts of the guard share. CI uses the same command line for the four targets.

### Python

Run the Python suite from the folder `tests/`:

```
python run_tests.py --count-only
python run_tests.py --tree-sha COMMIT_SHA
```

`--count-only` prints the number of tests the suite finds, which is 212 at this version. The tree identifier is a full 40-character commit hash of the Secure Hash Algorithm (SHA) kind. It can also come from `PTG_TREE_SHA`, and the command line wins. A full run writes one certificate for each test and an index into `certificates/`. The folder is not tracked by version control.

A certificate states the outcome, the run identity and date, and the tree SHA. A run with no valid tree SHA writes certificates that say on their face that they certify nothing. The exit code is 0 when no test failed or errored.

The families that drive the built programs need `process-tree-guard.exe`, `process-tree-guard-deadline.exe`, `process-tree-guard-gate.exe`, `process-tree-guard-contain.exe` and `testkit.exe`. They must stand in the folder that `PTG_SUITE_BUILD` names, or in `build/` beside `run_tests.py`. The families are skipped when the programs are absent. The suite never falls back to the `target` folder of Cargo, because a program found there came from some other build.

In CI, the suite check requires exactly the counted certificates, and one run identity and tree SHA across them. It also requires exactly two named skips, `test_real_battery_refuses_stale_case_a_without_windows` and `test_missing_binary_raises_binary_missing`.

### The Windows x64 sequence by hand

From the repository root, run the commands of [Rust](#rust), with `cargo build --release --locked --all-targets` in place of the first command. Then run the Python suite on the result:

1. Stage the five programs and the two helpers, `testkit.exe` and `testkit-headless.exe`, from `target/release` into one folder.
2. Set `PTG_SUITE_BUILD` to that folder.
3. Run `python run_tests.py --tree-sha <commit-sha>` from the folder `tests/`.

### Busy machines

On a busy machine, `PROCESS_TREE_GUARD_TIMING=info` reports the timing bounds of the Rust tests instead of asserting them. Say so in the pull request when you use it. Say so when you report a result.

[↑ Back to Contents](#contents)

## Where the suites run

Continuous integration runs the suites on every push to `main` and on every pull request. A release is published only from a commit on `main` whose CI run passed. The suites state their own counts in the log of each run. The jobs of the workflow are listed in [What CI runs](Contributing-and-Release.md#what-ci-runs).

| Suite | Where it runs | What it covers |
|---|---|---|
| Library unit tests, `cargo test --release --lib` | Windows x86-64 and Windows 11 Arm64, natively | The internal logic of the library on each architecture. |
| Rust integration targets `tests/guard.rs`, `tests/auto.rs`, `tests/battery.rs` and `tests/plugins_antigravity.rs`, with the `testkit` feature, one test thread | Windows x86-64 and Windows 11 Arm64, natively | The guard programs against real process trees, automatic mode, the source and document audit battery, and the hook programs. |
| Python suite, `tests/run_tests.py` | Windows x86-64, with one certificate written for each test | Every test family in `tests/`. A test that cannot run on its host is reported as skipped, never as passed. |
| Arm64 native checks, `.github/scripts/test-windows-arm64.ps1` | Windows 11 Arm64, natively | That the guard test program is an Arm64 executable, six core guard cases (a missing timeout, an invalid timeout, streams and exit code, quoting, the timeout itself, and descendant cleanup), and the choice of the native Arm64 ZIP by the installer. |
| Installer check, `.github/scripts/test-installer.ps1` | Windows x86-64, on the staged release assets | That `install.ps1` refuses a ZIP that does not match its checksum, installs the documented layout from the staged ZIPs, and that an installed program runs a command. Also that `uninstall.ps1` removes what the installer wrote, restores the user `PATH` and refuses a folder that is not an installation. |
| Type and borrow check, debug and release, warnings denied | Linux host, for the targets `x86_64-pc-windows-msvc`, `aarch64-pc-windows-msvc`, `i686-pc-windows-msvc` and `x86_64-pc-windows-gnu` | Every target compiles as types and borrows. No program runs. |
| Check with the declared minimum Rust, 1.88 | Linux host | The minimum toolchain still builds the Windows x86-64 target, and a Linux build still stops with the unsupported-backend error. |
| Opt-in Linux checks | Linux x86-64 host | The client tests of the Linux component, the refusals of its entry points before activation, and the build of the ordinary library, its consumers and its helper. |

A check with the type-and-borrow tier proves no execution. [Platform Support](Platform-Support.md) defines each tier.

### Opt-in Linux checks

The opt-in Linux checks of the `minimum-rust` job run on an x86-64 Linux host. They are these:

- `cargo install-linux-service`, then `cargo test --release --locked --features linux-separate-service --bin process-tree-guard-client -- --test-threads=1`.
- The refusal of each of the three client entry points before activation, with exit code 125 and the expected diagnostic.
- `tests/linux/ordinary/build_public_deadline_case.sh OUT`. It builds the ordinary library, the helper and the four public Application Programming Interface (API) consumers, with a build receipt and checksums. The consumers are `public_deadline_case.rs`, `public_exec_refused_case.rs`, `public_natural_exit_case.rs` and `public_owner_ended_case.rs`. The script needs the pinned compiler named in it and an absent output folder.
- The native C checks `check_descriptor_limit.c` and `check_exec_result.c`.

The consumers are built and recorded there but not run, because they need an enrolled host. The release speed set is a separate tool. See [Benchmark](Benchmark.md).

[↑ Back to Contents](#contents)

## Layout of `tests/`

- `guard.rs`, `auto.rs`, `battery.rs` and `plugins_antigravity.rs` are the four [integration targets](#rust-integration-targets).
- [`common/`](https://github.com/WikdSolvemProbler/process-tree-guard/blob/main/tests/common/README.md) holds the shared module of the integration tests ([`tests/common`](#testscommon)).
- [`support/`](https://github.com/WikdSolvemProbler/process-tree-guard/blob/main/tests/support/README.md) holds the test helper programs and their support code ([`tests/support`](#testssupport)).
- [`tests/`](https://github.com/WikdSolvemProbler/process-tree-guard/blob/main/tests/tests/README.md) holds the Python test families and their shared driver ([`tests/tests`](#teststests)).
- [`battery/`](https://github.com/WikdSolvemProbler/process-tree-guard/blob/main/tests/battery/README.md) holds the source-audit battery and its Windows drivers ([The battery](#the-battery)).
- [`campaign/`](https://github.com/WikdSolvemProbler/process-tree-guard/blob/main/tests/campaign/README.md) holds the slot code that the benchmark tools use ([The campaign tools](#the-campaign-tools)).
- `benchmark/` holds the Windows release benchmark tools ([Benchmark](Benchmark.md)).
- [`fixtures/`](https://github.com/WikdSolvemProbler/process-tree-guard/blob/main/tests/fixtures/README.md) holds the data that tests read as given ([`tests/fixtures`](#testsfixtures)).
- `linux/ordinary/` holds the test programs for the opt-in ordinary Linux library: the four public API consumers, the build script and the two native C checks.
- `envcase.py` is the shared case-insensitive environment-setting rule, and the suppression of Windows error dialogs for unattended children.

### tests/common

This folder holds the shared module of the integration tests. Each integration target includes `mod.rs` for the facts that the targets share:

- the location of the built guard and of the helper program;
- the runner that runs a command under a hard limit with full output capture;
- the small readers and writers of JavaScript Object Notation (JSON) values;
- the named checks that let one run report every failure of a group.

Belongs here: the one shared test module. Does not belong here: checks. A check lives in the test file that states it.

### tests/support

This folder holds the test helper programs and their support code. One helper stands in for every child process the tests need. Cargo builds `testkit` and `testkit-headless` only when a test run turns the `testkit` feature on. `cargo build` and `cargo install` never build them.

Belongs here: the `testkit` helper source, the test code that the integration targets include, and the Linux fixture input and output helper. Does not belong here: product code. The helpers are built only for a test run and never ship as programs.

| File | Subject |
|---|---|
| `testkit.rs` | The helper process of the tests. The first argument selects the subcommand: sleepers, exit codes, standard stream relays, argument reporters, markers that record their process identifier, wide and deep process trees, bulk output, calls of the library, requests to an extendable run, an owner that leaves when told, and a guard run on a window station or in a pseudo console that nobody can see. A usage error exits with 97. |
| `testkit-headless.rs` | The same workloads as a program of the Windows subsystem, which allocates no console. The benchmark tools use it. |
| `shared_process_behavior.rs` | Process behaviour cases that platform-specific test drivers share. |
| `suspension.rs`, `thread_acl_probe.rs` | Test control through handles acquired before the guard hardens itself, and the probe of the access list of a thread. |
| `quiet_command.rs` | Process creation for tests that preserves the console attachment of the caller and allocates no console for a caller without one. The library also includes it for its own tests. |
| `windows-error-mode.ps1` | Dot-source it before an unattended Windows test or build child. It sets the error mode of the process, which children inherit while they load, to suppress error dialogs, and it fails if the mode cannot be set. It changes no registry setting, exit status, captured stream or deadline. |
| `linux_fixture_io.py`, `test_linux_fixture_io.py` | Linux-only input and output for a separately authorized, finite fixture controller, and its offline tests. The descriptor model runs on any system. CI runs the tests as an ordinary Linux user. |

### tests/tests

This folder holds the test files of the Python suite. Each test file holds one family or one subject. The suite runner `../run_tests.py` discovers every `test_*.py` file here.

Belongs here: the test files of the suite and the two helper files that they read. Does not belong here: slot or battery code. The test files read that code. They do not hold it.

| File | Subject |
|---|---|
| `test_guard_families.py` | The guard families F1 to F6, driven through the command-line surfaces of the built programs: the fast path, the kill path, hook verdicts, the command-line contract, extendable runs, and automatic mode with the roles. It holds the negative controls that show an absent program is detected for the right reason. |
| `test_coverage_families.py` | The 16 mebibyte payload cap, the vendors that print the policy or rewrite a command (the context vendors and the rewriting vendors), non-Unicode arguments, pipe ownership and the resolver order of `PATH`, `PATHEXT` and the current folder. |
| `test_scanner_differential.py` | The streaming-scanner differential: the built hook against `scanner_reference.py` over a seeded corpus, and the checks that `fixtures/scanner-corpus-summary.json` matches the regenerated corpus. |
| `test_battery_cases.py` | The cases of the battery, its source audits, refusals and driver evidence rules, and the check that `fixtures/battery-linux-source-audit.json` matches a fresh run of the audits. |
| `test_campaign_logic.py` | The slot plan, the command templates, the slot runner, the survivor probe and the battery exit codes, against stub programs. |
| `test_output_observation.py` | The observation of the output of the fast path by the slot runner, including the shipped benchmark configuration. |
| `test_release_rule.py` | The release rule of the Windows speed set, the normalized contingent rule for 1.x beside it, and the verdicts that the review record prints, over hand-made intervals and replayed synthetic sessions. |
| `test_windows_slot_job.py` | The failed-close ownership of the Windows Job helper, on real Windows. |
| `guard_driver.py` | Finds and runs the built guard programs for the guard families. A program is taken from the folder in `PTG_SUITE_BUILD`, then from `build/` beside the suite, and never from the `target` folder of Cargo. A missing program raises `BinaryMissing` so that its tests skip for the right reason. |
| `scanner_reference.py` | The independent parsed-form reference of the scanner, written from the documented semantics of the envelope. It imports no guard logic. |

### tests/fixtures

This folder holds the fixture data of the suite. A fixture is data that a test reads as given. The exact state of the data is part of the test condition. Belongs here: the environment fixture set, and the recorded data of the same kind. Does not belong here: code. Code that reads a fixture lives with the case or the test that reads it.

| File | Subject | Read by |
|---|---|---|
| `env-fixtures.json` | The named environment shapes of case l: the empty block, an empty value, an equals sign in a value, drive entries, duplicate names that differ in case, Unicode and mixed case names, the channel variable, and a 500-entry case. `battery/env_fixtures.py` generates the 500-entry case deterministically, the file carries it verbatim, and a suite test asserts that the two agree. | `battery/env_fixtures.py`, `test_battery_cases.py` |
| `scanner-corpus-summary.json` | The recorded summary of the seeded corpus of the scanner differential: the seed, the number of cases, the case count of each category, the largest payload, the digest of the payloads, the tallies of the reference verdicts and the number of guard-side comparisons for each Windows run. | `test_scanner_differential.py` |
| `battery-linux-source-audit.json` | The recorded result of the source audits of the battery on the Linux tier, one report for each case. | `test_battery_cases.py` |

The scanner summary and the audit record are held to the data they describe. The suite regenerates the corpus and re-runs the audits. It fails when a recorded field differs, so a fixture cannot drift from its source.

[↑ Back to Contents](#contents)

## The battery

The folder `tests/battery` holds the battery of the suite. The battery holds five decision cases. Each case states one design question about a change to the Windows code. It carries its adoption conditions as its pass criteria, and it ends in a verdict. A case never passes on the strength of its runnable parts alone. Adoption requires every condition.

This battery is not the edge case battery `battery.rs`, which is an integration target.

Belongs here: the case runner and the environment fixture code of the battery. Does not belong here: slot and benchmark code. That code lives in `campaign/` and `benchmark/`.

`battery.py` runs the five cases and records the verdict of each. `env_fixtures.py` loads the environment fixture set of case l: the named shapes from `fixtures/env-fixtures.json` and a 500-entry case that a deterministic generator produces. So the generated case is byte-stable across runs and machines.

### The five cases

| Case | Question |
|---|---|
| a | Does a wait on the signalled-when-empty job handle replace the `Sleep(10)` poll of the teardown wait, within the single teardown budget? |
| l | Is the environment block from `GetEnvironmentStringsW` on extendable starts equal to the block of the current builder, judged by a differential over the fixtures? |
| m | Can a pseudo-handle constant replace the fetch of the current process or thread handle at each of the four counted fetch sites? |
| n | Are the console verdicts, taken lazily, equal before and after the `Console::finish` cycle for every standard handle shape? |
| o | Is a completion port a sound proof of job teardown, under the six-item burden and the forged-packet case? |

Two kinds of condition decide a case. Source audits run on any system. Each audit is anchored to a function-scoped extraction. The needle must occur inside the named function. The audit names the file and function it read. A driver runs the charged runs, which only a Windows run can evidence.

### Run the battery

```
python battery.py [--tree PATH] [--json] [--results-dir DIR]
```

`--tree` names the source tree to audit and defaults to the repository root. `--results-dir` receives `battery.json` and the evidence record of each driver. On Windows the battery builds and runs the charged runs, which takes longer than a short check. Run it under a finite deadline.

A verdict is one of these.

| Verdict | Meaning |
|---|---|
| PASS | Every condition is evidenced. |
| FAIL | A condition is evidenced false. FAIL is an adoption decision, do not adopt, and not an execution failure. |
| `BLOCKED-WINDOWS` | Conditions remain that only a Windows run can evidence. This is what each case stands at on a system that is not Windows. |
| `BLOCKED-ERROR` | A driver or its evidence is missing, or withheld. |

The exit code of the battery is one of these:

- 0 when no case is FAIL or `BLOCKED-ERROR`;
- 2 when any case is `BLOCKED-ERROR`, which takes precedence;
- 3 when the battery executed and at least one case is FAIL with none `BLOCKED-ERROR`.

Any other exit code is not a verdict. At this version case a reports FAIL, because its fixed `Sleep(10)` probe does not model the deadline-clamped poll of production. The other cases stand at `BLOCKED-WINDOWS` until their drivers run. `fixtures/battery-linux-source-audit.json` records the audit on the Linux tier, and the suite checks that a fresh run reproduces it.

### The drivers

The folder [`tests/battery/drivers`](https://github.com/WikdSolvemProbler/process-tree-guard/blob/main/tests/battery/drivers/README.md) holds the driver of each battery case. A driver runs its case. For each condition of the case, the driver states if the condition stands or does not stand, and it decides from the observed output alone. Every command a driver runs is kept as an evidence record: the command line, its exit code and its raw standard output and standard error.

Belongs here: one driver file per case, the Windows probe of each case, and the shared driver code. Does not belong here: the case set itself. The case set lives in `battery.py`, one folder up.

| File | Subject |
|---|---|
| `driver_common.py` | The code that all drivers share: the modes, the evidence records and the exit codes. |
| `case_a.py`, `probe_win_a.py` | Case a: the job-handle signalled-when-empty wait against the `Sleep(10)` poll, for tree sizes 0, 1, 2, 64 and 65 and a member that never dies, under the single 5,000 ms budget. |
| `case_l.py`, `probe_win_l.py` | Case l: the environment block through `GetEnvironmentStringsW`, judged by a differential over the fixtures, as-is and with one set entry whose case variants must all be replaced. |
| `case_m.py` | Case m: the pseudo-handle constants at the four counted fetch sites, one site at a time, with the full test run of the variant. |
| `case_n.py`, `probe_win_n.py` | Case n: the console verdicts across the standard handle shapes, every role program, and runs with and without output pending after the finish cycle. |
| `case_o.py`, `probe_win_o.py` | Case o: the completion-port teardown proof: packets for a job that empties before, at and after association, the never-dies member, the fallback when association fails, and forged packets. |
| `stub_probe.py` | The probe that the drivers use in stub mode. For one case it emits the observation record that the Windows probe would emit, in the same form, for a good variant and for broken variants that each violate one condition. |

A driver runs in `windows` mode, with the real charged runs, which is valid only on Windows. On any other system the driver reports its conditions as blocked and never as evidenced. In `stub` mode a driver runs against `stub_probe.py`. That form proves the driver logic on any system. It proves nothing about Windows.

[↑ Back to Contents](#contents)

## The campaign tools

The folder `tests/campaign` holds the slot code that the benchmark tools use. A slot is one timed outer lifetime. The clock starts before the process of the arm is created. It stops after the arm has exited and the cleanup check of the slot has run. The Job helper also contains the builds and the test runs of CI.

Does not belong here: test files. Test files live in `tests/`.

| File | Subject |
|---|---|
| `plan.py` | The slot plan: the schedule of controls, warmups and measured slots across the arms and the `NO_WINDOW` and `DETACHED` console contexts, and the `Slot` type that the benchmark runner reads. |
| `arms.py` | The argument template of each arm, with the placeholders `{timeout_s}`, `{timeout_ms}`, `{child}` and `{child_args}`. Products under comparison are used as found: their paths and templates come from configuration, and the module never fetches, patches, wraps or tunes them. |
| `runner.py` | Slot execution and classification, including the observation of the output of the fast path and the cleanup check on the kill path. |
| `probe.py` | The survivor probe. `probe.py PID...` exits 0 when no named process is alive, 1 and one JSON line for the first live process it observes, and 2 for a usage or inspection error. |
| `stubs.py` | Stub programs with the shapes that the harness drives, for logic exercises on any system. A stub is never measured as a rival, and its timings prove nothing. |
| `windows_slot_job.py` | The Windows Job helper. See below. |

The tests of this code are `test_campaign_logic.py`, `test_output_observation.py` and `test_windows_slot_job.py` in [`tests/tests`](#teststests).

### The Job helper

`windows_slot_job.py` runs one command inside a Windows Job Object of its own. That Job ends every process of the command when the helper closes. The helper also ends the whole tree at a finite deadline. CI runs its builds and test commands through it.

```
python -I -S -B tests/campaign/windows_slot_job.py --run SECONDS PROGRAM ARGUMENT...
```

`--run SECONDS` takes a deadline above the 5 second cleanup allowance and at most 7200 seconds. The exit code is that of the command, or 125 when the helper refused its arguments. The `--build 1800 BASE64` form runs a build command given as Base64 text. The library function `_run_build(SECONDS, BASE64)` accepts other deadlines.

[↑ Back to Contents](#contents)

## Environment variables

| Variable | Effect |
|---|---|
| `PROCESS_TREE_GUARD_EXE` | The guard that the Rust integration tests run, in place of the one Cargo built. The earlier name `PROCESS_GUARD_EXE` also works. |
| `PROCESS_TREE_GUARD_TIMING` | On a busy machine, `info` reports the timing bounds instead of asserting them. Say so in the pull request when you use it. |
| `PROCESS_TREE_GUARD_REQUIRE_RESOURCES` | Any non-empty text makes check G39 fail where the build does not link version resources. `CI` has the same effect. Set it on your machine, so that the suite covers the resources. |
| `PROCESS_GUARD_PREVIOUS` | The executable of an earlier guard. Check B76 in `battery.rs` compares the launch latency of that guard with the guard under test. The result is reported only and asserts nothing. When the variable is not set, B76 reports that it is skipped. |
| `PTG_SUITE_BUILD` | The folder of built programs for the Python suite. |
| `PTG_TREE_SHA` | The tree SHA of a Python suite run, when `--tree-sha` is not given. |

Three more variables switch on checks that need a window station or a pseudo console:

- `PROCESS_TREE_GUARD_RUN_DESKTOP_PROMPT_TEST` switches on the checks G95 and G103 on a window station that is not visible. It takes any non-empty text, and `CI` alone does not set it.
- `PROCESS_TREE_GUARD_REQUIRE_WINDOW_STATION` makes a failure to make a window station a failed check, not a skipped one. It takes any non-empty text, and `CI` alone does not set it.
- `PROCESS_TREE_GUARD_REQUIRE_PSEUDO_CONSOLE` makes a failure to make a pseudo console a failed check, not a skipped one. It takes any non-empty text, and `CI` alone does not set it.

Set the first one by hand where a person is signed in. No workflow sets any of the three.

[↑ Back to Contents](#contents)

## What the tests cover

The tests never show a prompt to the person who runs them. The page [Manual Prompt Check](Manual-Prompt-Check.md) states the manual check of the prompts, with a real password and a real request.

Not asserted by the tests:

- The keys that cancel or answer the console prompt. [Approval Above the Cap](Approval-Above-the-Cap.md) states what the tests do not assert there.
- A real password or a real request at the sign-in prompt for a cap over the default, and at the prompt of Windows Hello. Three cases are the exceptions. One is the refusal on a window station that is not visible (G95, G103). One is the console prompt in a pseudo console with empty answers (G97). One is the same prompt left unanswered in a pseudo console while its starter exits (G98).

The rules below keep the prompt tests from showing a real prompt.

### Windows Hello and the credential dialog

No test makes a request for Windows Hello or shows the credential dialog. A scripted consent stands in for Windows Hello in the unit tests. Two calls of Windows Hello are made for real. One asks whether Windows Hello is available. One creates its owner window, which shows nothing. The window is made only on a window station that is not visible.

A run over the default cap (`--max-extension` over 21600) in a test says `--authenticate console` on the same line. The run has a standard input that is null, a pipe or a file. Check G93 scans the test sources for one that does not. The helpers that start a guard refuse a cap that a test builds when it runs.

### The desktop method, G95 and G103

G95 and G103 are the tests that use the desktop method. They do so on a window station that is not visible. The test helper makes that station and checks it first. They are also the tests whose failure mode is a real prompt.

If the guard test for a window station that is not visible were defective, a real prompt could appear. The secure prompt could appear on the desktop of whoever runs the suite. The prompt of Windows Hello could appear there. No record establishes where it would appear.

G95 and G103 therefore run only when `PROCESS_TREE_GUARD_RUN_DESKTOP_PROMPT_TEST` is set. Set it by hand where a person is signed in. No workflow sets it. `CI` alone does not set it, because `CI` is also set on machines where a person sits. The two tests report NOT ASSERTED otherwise.

Their helper waits only ten seconds for a refusal that is immediate. Step 11 of the manual check runs each once with the screen watched.

### The console method, G97 and G98

G95, G97, G98 and G103 also report NOT ASSERTED where the host cannot make a window station. They also report it where the host cannot make a pseudo console. They report NOT ASSERTED unless `PROCESS_TREE_GUARD_REQUIRE_WINDOW_STATION` or `PROCESS_TREE_GUARD_REQUIRE_PSEUDO_CONSOLE` is set. Set those two by hand. No workflow sets them.

G97 and G98 are the two tests that use the console method for real. They do it in a pseudo console that the test helper makes. No logon is ever tried in that console. G97 answers every question with an empty line. G98 types nothing while the process that started the guard exits.

Both take the lock that the prompts of a Windows session share, and wait for it. They take a turn that every suite of the session shares. They try again for a minute when a real prompt holds the lock. They also try again when a guard that was refused less than 10 seconds before holds the lock. They are then reported NOT ASSERTED. They fail instead where `PROCESS_TREE_GUARD_REQUIRE_PSEUDO_CONSOLE` is set.

Do not run two test suites at the same time in one Windows session. Do not run a step of the manual check at that time either. The prompts of the guard share one lock per session.

### A guard under a guard

A guard that another guard started is refused before its window station or its console is looked at. The refusal comes by the file names above it or by the job it is in. When the suite is run under a guard (`process-guard -- cargo test`, or a shell wrapped by the automatic wrapper), a refusal rule applies. Four tests report NOT ASSERTED: G95, G97, G98 and G103. They fail instead where their variable is set.

The other runs over the cap are refused for the guard above them. They are not refused for their standard input. G94, G99, G100, U25 and A42 assert that refusal in any surroundings.

Cargo puts the tests it runs in a job. That job kills them when it closes. A guard takes that job for the job of a guard. Each test program therefore puts its own process in a job of its own. That job kills nothing, and it is nested in the job that Cargo made. The test program does this before it starts a guard (`leave_the_job_of_the_runner` in `tests/common/mod.rs`).

### Unit tests of the prompt

Five unit tests in `src/auth/tests.rs` run a copy of the test executable. They make checks that need no prompt. The checks hold under any guard.

- One checks the detection of a window station that is not visible. It also checks the refusal of the seat of the credential dialog there, on one of its own stations.
- One makes a buffer for a secret in a copy that nothing else has set up. It sees a panic zero that buffer.
- One begins the console prompt with a standard input that is not a console. It sees the prompt refused before anything is written.
- One puts a copy in a job of its own, with the limit of a job of the guard and without it. It checks that only the first job is taken for the job of a guard.
- One makes the owner window of the request for Windows Hello. It serves that window and destroys it. It does so on a desktop of a window station of its own that is not visible.

### Temporary folders of the extension log tests

Each extension log test makes a folder named `ptg-<name>-<pid>-<tick>` in the system temporary folder. A guard holds the folder and removes it when the test ends, passed or failed. This holds when an assertion failed, and when a file in the folder is still held open as the test ends. The guard retries while open files close. A folder left by an earlier run can be deleted by hand.

[↑ Back to Contents](#contents)

## Counts

The Python suite holds 212 tests, each counted once. `python run_tests.py --count-only` prints that census, and a full run reports each test as passed, failed or skipped. No count in this set counts one test twice across two harnesses. The Rust suites state their own counts in the log of each CI run. A count from a Linux host is a harness fact, not a Windows backend fact.

[↑ Back to Contents](#contents)
