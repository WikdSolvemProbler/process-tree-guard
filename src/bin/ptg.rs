// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Peter Shiller

//! `ptg`: the short name of the full role, the same program as `process-tree-guard`.
//! The engine is in the library crate.

#[cfg(not(ptg_linux_separate_service_build))]
fn main() {
    process_tree_guard::cli_exit(process_tree_guard::Role::Full);
}

#[cfg(ptg_linux_separate_service_build)]
include!("process-tree-guard-linux-client.rs");
