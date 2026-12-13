// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Peter Shiller

//! Opt-in ordinary Linux component for an enrolled, cooperative caller.

use crate::GuardError;
use std::ffi::{c_int, c_ulong, OsString};
use std::io;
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

#[path = "ordinary/caller_adapter.rs"]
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
    /// The component could not establish a complete native outcome.
    Unconfirmed(i32),
}

/// Enable child-subreaper status for the calling process and verify it with Linux.
///
/// Call this once during startup of a dedicated caller, before it creates children.
/// The setting survives exec. When an orphaned descendant is reparented to this
/// process, the caller becomes responsible for waiting on it. The caller must
/// still meet the enrollment and child-wait custody requirements of [`run_manual`]
/// or [`run_auto`].
///
/// A failed `prctl` returns its OS error. If verification fails after setting the
/// flag, the process may already be a subreaper.
pub fn enable_child_subreaper() -> io::Result<()> {
    const PR_SET_CHILD_SUBREAPER: c_int = 36;
    const PR_GET_CHILD_SUBREAPER: c_int = 37;
    unsafe extern "C" {
        fn prctl(option: c_int, ...) -> c_int;
    }

    let zero: c_ulong = 0;
    // The GNU/Linux prctl wrapper reads its four variadic slots as unsigned long.
    if unsafe { prctl(PR_SET_CHILD_SUBREAPER, 1 as c_ulong, zero, zero, zero) } < 0 {
        return Err(io::Error::last_os_error());
    }
    let mut observed: c_int = 0;
    let address = (&raw mut observed).expose_provenance() as c_ulong;
    if unsafe { prctl(PR_GET_CHILD_SUBREAPER, address, zero, zero, zero) } < 0 {
        return Err(io::Error::last_os_error());
    }
    if observed != 1 {
        return Err(io::Error::other("subreaper readback differed"));
    }
    Ok(())
}

/// Run one resolved Unix command under a finite Manual deadline. The original
/// owner is the calling process's parent. The caller supplies the absolute
/// executable path and the original argument vector, including its argv[0].
/// Pass a positive finite timeout of at most [`crate::MAX_SECONDS`] seconds.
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
/// and descriptor context until the call returns. See [`enable_child_subreaper`] for
/// setting the subreaper flag during caller startup.
///
/// An `Err` occurs during Rust validation or owner capture, before native launch.
/// `Ok(Outcome::NotStarted(_))` identifies a native setup failure before the
/// first child-creation attempt. Both guarantees apply only to this invocation.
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
/// causes refusal. The explicit timeout has the same range as [`run_manual`].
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
    finish(caller_adapter::run_ordinary(program.as_os_str(), argv, seconds, mode))
}

/// Dedicated executable only. The caller must satisfy run_manual's safety contract.
pub(crate) unsafe fn run_cli(
    argv: &[OsString], seconds: f64, automatic: bool,
) -> Result<Outcome, GuardError> {
    let mode = if automatic { OwnerMode::Auto } else { OwnerMode::Manual };
    let name = argv.first().ok_or_else(|| GuardError("missing executable".into()))?;
    unsafe extern "C" {
        fn ptg220_cli_sigpipe(ignore: c_int) -> c_int;
    }
    // SAFETY: the CLI owns the only thread and all signal policy. Restore
    // the Rust disposition before writing diagnostics to a possibly closed pipe.
    if unsafe { ptg220_cli_sigpipe(0) } != 0 {
        return Err(GuardError("cannot restore SIGPIPE for launch".into()));
    }
    let result = caller_adapter::run_ordinary(name, argv, seconds, mode);
    if unsafe { ptg220_cli_sigpipe(1) } != 0 {
        return Err(GuardError("cannot restore SIGPIPE after cleanup".into()));
    }
    if let Ok(run) = &result {
        if let Some(message) = run.failure_message() {
            return Err(GuardError(message));
        }
    }
    finish(result)
}

fn finish(result: Result<caller_adapter::OrdinaryRun, String>) -> Result<Outcome, GuardError> {
    let run = result.map_err(GuardError)?;
    drop(run.evidence);
    use caller_adapter::OrdinaryOutcome as Native;
    Ok(match run.outcome {
        Native::Exited(status) => Outcome::Exited(status),
        Native::Signaled(signal) => Outcome::Signaled(signal),
        Native::TimedOut => Outcome::TimedOut,
        Native::OwnerEnded => Outcome::OwnerEnded,
        Native::ExecRefused(error) => Outcome::ExecRefused(error),
        Native::NotStarted(error) => Outcome::NotStarted(error),
        Native::Unconfirmed(error) => Outcome::Unconfirmed(error),
    })
}

// Match the LP64 native ABI checked by the C and Rust adapter sources.
const _: () = assert!(std::mem::size_of::<c_int>() == 4);
