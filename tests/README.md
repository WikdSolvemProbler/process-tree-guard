<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

# Tests

This folder holds the test code of process-tree-guard.

## Contents

- [Rust integration tests](#rust-integration-tests)
- [Python suite](#python-suite)
- [Layout](#layout)

## Rust integration tests

`guard.rs`, `auto.rs`, `battery.rs` and `plugins_antigravity.rs` are Cargo integration targets. They need the `testkit` feature:

```
cargo test --release --locked --features testkit --test guard --test auto --test battery --test plugins_antigravity --no-fail-fast -- --test-threads=1
```

`common/` and `support/` hold their shared code and the test programs.

## Python suite

`run_tests.py` runs every test family in `tests/` and reports the counted-once total. A test that cannot run on the host is reported as skipped, never as passed. Run it from this folder:

```
python run_tests.py --count-only
python run_tests.py --tree-sha <commit-sha>
```

The families that drive the built programs need the programs in a folder named by the `PTG_SUITE_BUILD` environment variable (or in `build/` beside this file). They are skipped when the programs are absent.

A full run writes one certificate per test, and an index, into `certificates/`. That folder is not tracked.

## Layout

- `campaign/` holds the slot plan, the argument templates, the slot runner, the survivor probe, the stub programs and the Windows Job helper used by the benchmark tools.
- `battery/` holds the source-audit battery and its Windows drivers.
- `benchmark/` holds the Windows release benchmark tools. See its README.
- `tests/` holds the Python test families and their shared driver.
- `fixtures/` holds the environment differential set, the scanner corpus summary and the Linux source audit that tests compare against.
- `linux/` and `support/` hold the Linux ordinary-library test programs and their helpers.
- `envcase.py` is the shared case-insensitive environment-setting rule.
