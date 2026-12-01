// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Peter Shiller

//! `process-tree-guard-gate`: the hook role. It takes the vendors and formats
//! of `process-tree-guard hook VENDOR`, with its own envelope set, automatic
//! copy and help handling. The engine is in the library crate.

fn main() {
    #[cfg(ptg_linux_separate_service_build)]
    compile_error!("process-tree-guard-gate is a Windows-only executable. Run `cargo install-linux-service` from the Linux source tree to install its four supported executables.");
    #[cfg(not(ptg_linux_separate_service_build))]
    process_tree_guard::cli_exit(process_tree_guard::Role::Gate);
}
