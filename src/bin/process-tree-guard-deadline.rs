// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Peter Shiller

//! `process-tree-guard-deadline`: the deadline role. It is `process-tree-guard`
//! with `--timeout` (and `--extendable`), `extend` or automatic mode, and no
//! hook mode. The engine is in the library crate.

fn main() {
    #[cfg(ptg_linux_separate_service_build)]
    compile_error!("process-tree-guard-deadline is unavailable with linux-separate-service. Run `cargo install-linux-service` from the Linux source tree to install its four supported executables.");
    #[cfg(windows)]
    process_tree_guard::cli_exit(process_tree_guard::Role::Deadline);
    #[cfg(any(ptg_linux_ordinary_build, ptg_macos_build))]
    // SAFETY: this executable enters the guard immediately on its sole thread.
    unsafe { process_tree_guard::cli_exit(process_tree_guard::Role::Deadline) }
}
