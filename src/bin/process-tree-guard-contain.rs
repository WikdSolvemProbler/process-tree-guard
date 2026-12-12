// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Peter Shiller

//! `process-tree-guard-contain`: the contain role. It runs one command in a job of
//! its own as a child of an extendable run, and its `--timeout` is a request to
//! that run. The engine is in the library crate.

fn main() {
    #[cfg(ptg_linux_separate_service_build)]
    compile_error!("process-tree-guard-contain is a Windows-only executable. Run `cargo install-linux-service` from the Linux source tree to install its four supported executables.");
    #[cfg(windows)]
    process_tree_guard::cli_exit(process_tree_guard::Role::Contain);
    #[cfg(any(ptg_linux_ordinary_build, ptg_macos_build))]
    // SAFETY: the Unix CLI refuses this role at startup on its sole thread.
    unsafe { process_tree_guard::cli_exit(process_tree_guard::Role::Contain) }
}
