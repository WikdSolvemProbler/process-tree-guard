// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Peter Shiller

#![windows_subsystem = "windows"]

#[path = "testkit.rs"]
mod testkit;

fn main() {
    testkit::main();
}
