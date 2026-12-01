// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Peter Shiller

//! `process-tree-guard`: the full command. Every mode runs in this process, with
//! no extra process hop. The engine is in the library crate.

#[cfg(not(ptg_linux_separate_service_build))]
fn main() {
    process_tree_guard::cli_exit(process_tree_guard::Role::Full);
}

#[cfg(ptg_linux_separate_service_build)]
include!("bin/process-tree-guard-linux-client.rs");
