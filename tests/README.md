<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

# Tests

This folder holds the test code of process-tree-guard 1.0.0: the Rust integration tests, the Python suite, the test helper programs, the Linux test programs and the Windows release benchmark tools. The unit tests of the library sit in the source files they test, under `src/`.

## Contents

- [Prerequisites](#prerequisites)
- [Rust integration tests](#rust-integration-tests)
- [Python suite](#python-suite)
- [Run the suites as continuous integration runs them](#run-the-suites-as-continuous-integration-runs-them)
- [Environment variables](#environment-variables)
- [Layout](#layout)

## Prerequisites

The Windows tests need Windows 11, the current stable Rust toolchain, Python 3, and Git Bash, Windows PowerShell and `cmd.exe`, which the automatic mode tests drive. The library builds with the Rust version that `rust-version` in `Cargo.toml` declares, and the tests run on the stable toolchain only. [CONTRIBUTING.md](../CONTRIBUTING.md) states the full setup, the rules for a change and the manual check of the prompts, which no test performs. The tests never show a prompt to the person who runs them.

Every command needs a finite deadline. Start builds and tests under `tests/campaign/windows_slot_job.py`, as the continuous integration workflow does, so that Cargo and its children run in a Windows Job Object of their own that ends them when the run is over.

[↑ Back to Contents](#contents)

## Rust integration tests

The four targets below need the `testkit` feature, which builds the helper programs in `support/`. Each file is a Cargo integration target and a series of named checks.

| File | Series | Covers |
|---|---|---|
| `guard.rs` | G | The guard programs against real process trees: deadlines, descendant cleanup, owner exit, breakaway refusal, the three shells, standard streams, argument quoting, both program names, the deadline role in both install layouts, the version resource of each program, shell resolution, the end of the tree of the deadline role when its owner exits, the calls of the library and its owner rule, extendable runs, and the approval of a hold cap above the default. |
| `auto.rs` | U | Automatic mode: the wrapper a host puts in front of every shell command, with the deadline role and the hook role in both install layouts. It needs Git Bash, Windows PowerShell and `cmd.exe`. |
| `battery.rs` | B | The edge case and efficiency battery: exit codes across the 32-bit range, timeout precision, wide and deep process trees, escape attempts, nested guards, missing standard handles, bulk output, quoting, concurrency, launch overhead, hook mode attacks under both program names, the hook role in both layouts, and the checks that the documents state what the code does. |
| `plugins_antigravity.rs` | A | The Google Antigravity hook vendors: `hook antigravity` rewriting a `run_command` call, `hook antigravity-context`, and the hook role in both install layouts, with files found beside the program and never through `PATH` or the current folder. |

Run all four as continuous integration does:

```
cargo test --release --locked --features testkit --test guard --test auto --test battery --test plugins_antigravity --no-fail-fast -- --test-threads=1
```

The tests take every program from the binaries Cargo built in the run, through `CARGO_BIN_EXE_*`, and never by a file name in a build folder. They copy the guard to the names they need in a temporary folder, so they do not depend on the file name of the built guard. A check that needs a person, a window station or a pseudo console reports NOT ASSERTED where the host cannot give one. The environment variables below switch that behavior.

`common/` holds the module that the four targets share. `support/` holds the test programs and helpers. Four guard tests suspend the guard through a new handle to it, which the guard denies by design, so they can pass only for an elevated caller.

Run the library unit tests with `cargo test --release --locked --lib`. Continuous integration runs them on Windows x86-64 and on Windows 11 Arm64.

[↑ Back to Contents](#contents)

## Python suite

`run_tests.py` runs every test family in `tests/tests/` and reports the counted-once total. Each test method counts once. A test that cannot run on the host is reported as skipped, never as passed. Run it from this folder:

```
python run_tests.py --count-only
python run_tests.py --tree-sha <commit-sha>
```

`--count-only` prints the number of tests the suite finds, which is 212 at this version. The tree identifier, a full 40-character commit hash of the Secure Hash Algorithm (SHA) kind, can also come from `PTG_TREE_SHA`, and the command line wins. A full run writes one certificate for each test and an index into `certificates/`. A certificate states the outcome, the run identity and date, and the tree SHA, and a run with no valid tree SHA writes certificates that say on their face that they certify nothing. The folder is not tracked. The exit code is 0 when no test failed or errored.

The families that drive the built programs need `process-tree-guard.exe`, `process-tree-guard-deadline.exe`, `process-tree-guard-gate.exe`, `process-tree-guard-contain.exe` and `testkit.exe` in the folder that `PTG_SUITE_BUILD` names, or in `build/` beside this file. They are skipped when the programs are absent. The suite never falls back to the `target` folder of Cargo, because a program found there came from some other build.

| File in `tests/` | Family |
|---|---|
| `test_guard_families.py` | The guard families F1 to F6: the fast path, the kill path, hook verdicts, the command-line contract, extendable runs, and automatic mode with the roles. It holds the negative controls that show an absent program is detected for the right reason. |
| `test_coverage_families.py` | The 16 mebibyte payload cap, the context vendors and the rewriting vendors, non-Unicode arguments, pipe ownership and the resolver order of `PATH`, `PATHEXT` and the current folder. |
| `test_scanner_differential.py` | The streaming-scanner differential: the built hook against `scanner_reference.py` over a seeded corpus, and the checks that `fixtures/scanner-corpus-summary.json` matches the regenerated corpus. |
| `test_battery_cases.py` | The battery's source audits, refusals and driver evidence rules, and the check that `fixtures/battery-linux-source-audit.json` matches a fresh run of the audits. |
| `test_campaign_logic.py` | The slot plan, the command templates, the slot runner, the survivor probe and the battery exit codes, against stub programs. |
| `test_output_observation.py` | The runner's observation of the output of the fast path, including the shipped benchmark configuration. |
| `test_release_rule.py` | The release rule of the Windows speed set, the normalized contingent rule for 1.x beside it, and the verdicts that the review record prints, over hand-made intervals and replayed synthetic sessions. |
| `test_windows_slot_job.py` | The failed-close ownership of the Windows Job helper, on real Windows. |

`guard_driver.py` finds and runs the built programs for the guard families. `scanner_reference.py` is the independent parsed-form reference of the scanner.

In continuous integration, the suite check requires exactly the counted certificates, one run identity and tree SHA across them, and exactly two named skips, `test_real_battery_refuses_stale_case_a_without_windows` and `test_missing_binary_raises_binary_missing`.

[↑ Back to Contents](#contents)

## Run the suites as continuous integration runs them

The workflow is [.github/workflows/ci.yml](../.github/workflows/ci.yml). Its jobs run these suites.

| Job | Host | What runs |
|---|---|---|
| `check` | Linux | `cargo check --locked --all-targets` in the debug and release profiles, with warnings denied, for `x86_64-pc-windows-msvc`, `aarch64-pc-windows-msvc`, `i686-pc-windows-msvc` and `x86_64-pc-windows-gnu`. Nothing runs. |
| `minimum-rust` | Linux | The Linux fixture input and output tests as an ordinary user, the check with the declared minimum Rust version, the check that a default Linux build is refused, and the opt-in Linux checks below. |
| `build` | Windows x86-64 | `cargo build --release --locked --target x86_64-pc-windows-msvc --all-targets`, then `cargo test --release --locked --lib`, then the four integration targets with the command above and `--target x86_64-pc-windows-msvc`, then a feature-free build of the five programs for upload, then the complete Python suite with certificates. |
| `build-arm64` | Windows 11 Arm64 | The same build, the library tests and the four integration targets natively, and `.github/scripts/test-windows-arm64.ps1`, which checks that the guard test program is an Arm64 executable and runs six core guard cases. |
| `package-windows`, `test-installer` | Linux, then Windows x86-64 | The first stages the two release ZIPs and `SHA256SUMS` from both Windows builds. The second runs `.github/scripts/test-installer.ps1` on them: `install.ps1` refuses a ZIP that does not match its checksum and installs the documented layout, an installed program runs a command, and `uninstall.ps1` removes the installation and restores the user PATH. |

To run the Windows x64 sequence by hand, from the repository root:

```
cargo build --release --locked --all-targets
cargo test --release --locked --lib
cargo test --release --locked --features testkit --test guard --test auto --test battery --test plugins_antigravity --no-fail-fast -- --test-threads=1
```

Then stage the five programs and the two helpers, `testkit.exe` and `testkit-headless.exe`, from `target/release` into one folder, set `PTG_SUITE_BUILD` to that folder, and run the Python suite from this folder with `python run_tests.py --tree-sha <commit-sha>`.

The opt-in Linux checks of the `minimum-rust` job, on x86-64 GNU's Not Unix (GNU) Linux, are these:

- `cargo install-linux-service`, then `cargo test --release --locked --features linux-separate-service --bin process-tree-guard-client -- --test-threads=1`.
- The refusal of each of the three client entry points before activation, with exit code 125 and the expected diagnostic.
- `tests/linux/ordinary/build_public_deadline_case.sh OUT`, which builds the ordinary library, the helper and the four public Application Programming Interface (API) consumers, `public_deadline_case.rs`, `public_exec_refused_case.rs`, `public_natural_exit_case.rs` and `public_owner_ended_case.rs`, with a build receipt and checksums. It needs the pinned compiler named in the script and an absent output folder.
- The native C checks `check_descriptor_limit.c` and `check_exec_result.c`.

The consumers are built and recorded there but not run, because they need an enrolled host.

The release speed set is a separate tool. See the [benchmark README](benchmark/README.md).

[↑ Back to Contents](#contents)

## Environment variables

| Variable | Effect |
|---|---|
| `PROCESS_TREE_GUARD_EXE` | The guard that the Rust integration tests run, in place of the one Cargo built. The earlier name `PROCESS_GUARD_EXE` also works. |
| `PROCESS_TREE_GUARD_TIMING` | On a busy machine, `info` reports the timing bounds instead of asserting them. Say so in the pull request when you use it. |
| `PROCESS_TREE_GUARD_RUN_DESKTOP_PROMPT_TEST` | Any non-empty text switches on checks G95 and G103, which use the desktop method on a window station that is not visible. Set it by hand where a person is signed in. `CI` alone does not set it. |
| `PROCESS_TREE_GUARD_REQUIRE_WINDOW_STATION`, `PROCESS_TREE_GUARD_REQUIRE_PSEUDO_CONSOLE` | Any non-empty text makes a failure to create a window station or a pseudo console a failed check, not a skipped one. |
| `PTG_SUITE_BUILD` | The folder of built programs for the Python suite. |
| `PTG_TREE_SHA` | The tree SHA of a Python suite run, when `--tree-sha` is not given. |

[↑ Back to Contents](#contents)

## Layout

- `guard.rs`, `auto.rs`, `battery.rs` and `plugins_antigravity.rs` are the four [integration targets](#rust-integration-tests).
- [common/](common/README.md) holds the shared module of the integration tests.
- [support/](support/README.md) holds the test helper programs and their support code.
- [tests/](tests/README.md) holds the Python test families and their shared driver.
- [battery/](battery/README.md) holds the source-audit battery and its Windows drivers.
- [campaign/](campaign/README.md) holds the slot code that the benchmark tools use.
- [benchmark/](benchmark/README.md) holds the Windows release benchmark tools.
- [fixtures/](fixtures/README.md) holds the data that tests read as given.
- `linux/ordinary/` holds the test programs for the opt-in ordinary Linux library: the four public API consumers, the build script and the two native C checks.
- `envcase.py` is the shared case-insensitive environment-setting rule, and the suppression of Windows error dialogs for unattended children.

[↑ Back to Contents](#contents)
