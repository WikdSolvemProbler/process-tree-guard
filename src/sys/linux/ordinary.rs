// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Peter Shiller

//! Opt-in ordinary Linux component for an enrolled, cooperative caller.

use crate::GuardError;
use std::ffi::{c_int, OsString};
use std::path::Path;

#[path = "invocation_native.rs"]
mod invocation_native;

mod invocation {
    use super::invocation_native as native;
    use std::io::Read;

    fn calling_umask() -> Result<u16, String> {
        // The native ordinary path inherits the calling thread's fs context;
        // the Rust umask sample is carried only in shared invocation metadata.
        let status = std::fs::File::open("/proc/thread-self/status").map_err(|error| error.to_string())?;
        // Task names in procfs are bytes. Decode only the requested field.
        let mut bytes = Vec::new();
        status.take(65537).read_to_end(&mut bytes).map_err(|error| error.to_string())?;
        if bytes.len() > 65536 {
            return Err("calling-thread status exceeds its size bound".into());
        }
        let mut fields = bytes.split(|byte| *byte == b'\n')
            .filter_map(|line| line.strip_prefix(b"Umask:"));
        let octal = std::str::from_utf8(fields.next().ok_or("missing calling-thread umask")?)
            .map_err(|_| "stream did not contain valid UTF-8")?.trim();
        if fields.next().is_some() || octal.len() != 4 || !octal.bytes().all(|byte| matches!(byte, b'0'..=b'7')) {
            return Err("invalid calling-thread umask".into());
        }
        u16::from_str_radix(octal, 8).map_err(|error| error.to_string())
    }

    include!("invocation_capture.rs");
}

use invocation::{OriginalInvocation, OwnerMode};

#[path = "../../../tests/linux/ordinary/implementation-007/caller_adapter.rs"]
mod caller_adapter;

#[link(name = "ptg_ordinary_caller", kind = "static")]
unsafe extern "C" {}

/// The ordinary component's observed native result.
#[non_exhaustive]
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Outcome {
    /// The original command returned this native exit status.
    Exited(i32),
    /// The original command ended because of this native signal.
    Signaled(i32),
    /// The component selected and verified deadline settlement.
    TimedOut,
    /// The component selected and verified settlement after owner loss.
    OwnerEnded,
    /// Native execution of the original command was rejected with this error.
    ExecRefused(i32),
    /// Native setup failed before this invocation attempted to create its first child.
    /// Carries the positive Linux errno.
    NotStarted(i32),
    /// The original helper reported a mismatch with the configured cgroup before
    /// command admission. The caller reaped that helper and verified it had no
    /// remaining children. Carries the positive Linux errno (`EXDEV`).
    NotAdmitted(i32),
    /// The component could not establish a complete native outcome.
    Unconfirmed(i32),
}

/// Run one resolved Unix command under a finite Manual deadline. The original
/// owner is the calling process's parent. The caller supplies the absolute
/// executable path and the original argument vector, including its argv[0].
///
/// This experimental component requires an administratively enrolled Linux
/// caller and independently packaged native helper. It inherits the caller's
/// ordinary execution context and does not configure the host. The native
/// component refuses an ineligible caller or environment before payload launch.
///
/// # Safety
///
/// The calling process must remain single-threaded, already be a child
/// subreaper, and retain exclusive custody of its child waits. It must have
/// default SIGCHLD handling, start without existing children, and have no
/// signal handler or other callback that creates, reaps, or transfers child
/// custody while this call owns it. The caller must retain the enrolled policy
/// and descriptor context until the call returns.
///
/// An `Err` occurs during Rust validation or owner capture, before native launch.
/// `Ok(Outcome::NotStarted(_))` identifies a native setup failure before the
/// first child-creation attempt. Both guarantees apply only to this invocation.
/// `Ok(Outcome::NotAdmitted(_))` means the original helper rejected the caller's
/// cgroup and retired before the command was authorized.
/// For `Ok(Outcome::Unconfirmed(_))`, retain the surrounding finite supervision
/// until independent settlement establishes that the helper and descendants
/// have retired and that the caller has recovered exclusive child-wait custody.
pub unsafe fn run_manual(program: &Path, argv: &[OsString], seconds: f64) -> Result<Outcome, GuardError> {
    run(program, argv, seconds, OwnerMode::Manual)
}

/// Run a resolved Unix command under a finite deadline while watching the
/// original parent and every ancestor through PID 1. Pass the absolute
/// executable path and the original argument vector, including argv[0].
/// The caller must be able to capture and verify the entire ancestor chain.
/// A missing ancestor, an inaccessible identity, or more than 248 ancestors
/// causes refusal. This function always uses the supplied timeout.
///
/// # Safety
///
/// The enrollment, single-threaded subreaper, exclusive child-wait custody
/// and independent settlement requirements of [`run_manual`] all apply.
pub unsafe fn run_auto(program: &Path, argv: &[OsString], seconds: f64) -> Result<Outcome, GuardError> {
    run(program, argv, seconds, OwnerMode::Auto)
}

fn run(program: &Path, argv: &[OsString], seconds: f64, mode: OwnerMode) -> Result<Outcome, GuardError> {
    if !program.is_absolute() {
        return Err(GuardError("ordinary Linux requires an absolute executable path".into()));
    }
    let run = caller_adapter::run_ordinary(program.as_os_str(), argv, seconds, mode)
        .map_err(GuardError)?;
    drop(run.evidence);
    use caller_adapter::OrdinaryOutcome as Native;
    Ok(match run.outcome {
        Native::Exited(status) => Outcome::Exited(status),
        Native::Signaled(signal) => Outcome::Signaled(signal),
        Native::TimedOut => Outcome::TimedOut,
        Native::OwnerEnded => Outcome::OwnerEnded,
        Native::ExecRefused(error) => Outcome::ExecRefused(error),
        Native::NotStarted(error) => Outcome::NotStarted(error),
        Native::NotAdmitted(error) => Outcome::NotAdmitted(error),
        Native::Unconfirmed(error) => Outcome::Unconfirmed(error),
    })
}

// Match the LP64 native ABI checked by the C and Rust adapter sources.
const _: () = assert!(std::mem::size_of::<c_int>() == 4);
