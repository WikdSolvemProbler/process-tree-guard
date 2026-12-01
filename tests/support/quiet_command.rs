// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Peter Shiller

use std::ffi::OsStr;
use std::os::windows::process::CommandExt;
use std::process::Command;

#[link(name = "kernel32")]
extern "system" {
    fn GetConsoleCP() -> u32;
}

/// An ordinary test helper inherits an attached console. From a caller with
/// no console, avoid allocating one unless the run explicitly permits it.
/// Fixtures that test console creation choose their own flags.
pub(crate) fn quiet_command(program: impl AsRef<OsStr>) -> Command {
    const CREATE_NO_WINDOW: u32 = 0x0800_0000;
    let mut command = Command::new(program);
    if std::env::var_os("PTG_TEST_ALLOW_TERMINAL_POPUPS").as_deref() != Some(OsStr::new("1"))
        && unsafe { GetConsoleCP() } == 0
    {
        command.creation_flags(CREATE_NO_WINDOW);
    }
    command
}
