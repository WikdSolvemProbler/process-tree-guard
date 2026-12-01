// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Peter Shiller

//! `process-tree-guard-deadline`: the deadline role. It is `process-tree-guard`
//! with `--timeout` (and `--extendable`), `extend` or automatic mode, and no
//! hook mode. The engine is in the library crate.

fn main() {
    #[cfg(ptg_linux_separate_service_build)]
    compile_error!("process-tree-guard-deadline is a Windows-only executable. Run `cargo install-linux-service` from the Linux source tree to install its four supported executables.");
    #[cfg(not(ptg_linux_separate_service_build))]
    process_tree_guard::cli_exit(process_tree_guard::Role::Deadline);
}
