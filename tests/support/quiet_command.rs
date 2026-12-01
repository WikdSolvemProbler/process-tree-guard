// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Peter Shiller

use std::ffi::OsStr;
use std::os::windows::process::CommandExt;
use std::process::Command;

#[link(name = "kernel32")]
extern "system" {
    fn GetConsoleCP() -> u32;
}

/// Preserve existing console attachment. Avoid allocating a console for an
/// ordinary child of a caller without one unless the run explicitly permits it.
pub(crate) fn quiet_creation_flags() -> u32 {
    const CREATE_NO_WINDOW: u32 = 0x0800_0000;
    if std::env::var_os("PTG_TEST_ALLOW_TERMINAL_POPUPS").as_deref() != Some(OsStr::new("1"))
        && unsafe { GetConsoleCP() } == 0
    {
        CREATE_NO_WINDOW
    } else {
        0
    }
}

/// Fixtures that test console creation choose their own flags.
pub(crate) fn quiet_command(program: impl AsRef<OsStr>) -> Command {
    let mut command = Command::new(program);
    command.creation_flags(quiet_creation_flags());
    command
}
