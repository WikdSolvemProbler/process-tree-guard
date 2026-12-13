// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Peter Shiller

//! One-shot entry for the enrolled Unix backends. The native supervisor owns
//! the choice of terminal event and the proof of cleanup.

mod arguments;

use crate::{GuardError, Role};
use arguments::Request;
use std::ffi::OsString;
use std::io::Write;
use std::path::Path;

pub(crate) enum ResultCode {
    Exited(i32),
    Signaled(i32),
    TimedOut,
    OwnerEnded,
}

/// Consulted only on a guard failure after native supervision returns.
/// A payload's own exit 125 is a normal exit and never requests a report.
pub(crate) fn detailed_failure() -> bool {
    std::env::var_os("PROCESS_TREE_GUARD_DIAGNOSTICS").as_deref()
        == Some(std::ffi::OsStr::new("1"))
}

#[cfg(ptg_linux_ordinary_build)]
fn launch(request: Request<'_>) -> Result<ResultCode, GuardError> {
    use crate::ordinary_linux::{self, Outcome};

    ordinary_linux::enable_child_subreaper()
        .map_err(|e| GuardError(format!("cannot establish child wait custody: {e}")))?;
    // The CLI owns the whole process. Native preflight also checks single-thread
    // status, SIGCHLD, absence of existing children and subreaper readback.
    let result =
        unsafe { ordinary_linux::run_cli(&request.argv, request.seconds, request.automatic)? };
    match result {
        Outcome::Exited(code) => Ok(ResultCode::Exited(code)),
        Outcome::Signaled(signal) => Ok(ResultCode::Signaled(signal)),
        Outcome::TimedOut => Ok(ResultCode::TimedOut),
        Outcome::OwnerEnded => Ok(ResultCode::OwnerEnded),
        Outcome::ExecRefused(errno) => Err(GuardError(format!("exec failed (errno {errno})"))),
        Outcome::NotStarted(errno) => Err(GuardError(format!(
            "Linux preflight failed (errno {errno})"
        ))),
        Outcome::Unconfirmed(errno) => Err(GuardError(format!(
            "Linux cleanup unconfirmed (errno {errno})"
        ))),
    }
}

#[cfg(ptg_macos_build)]
fn launch(request: Request<'_>) -> Result<ResultCode, GuardError> {
    crate::sys::macos::run(&request.argv, request.seconds, request.automatic)
}

fn report_and_exit(code: i32, bytes: &[u8]) -> ! {
    unsafe extern "C" {
        fn ptg_cli_finish(code: i32, bytes: *const u8, size: usize) -> !;
    }
    // SAFETY: the one-shot CLI owns its signal state. The output remains
    // live until _exit, including when the destination stops consuming.
    unsafe { ptg_cli_finish(code, bytes.as_ptr(), bytes.len()) }
}

fn dispatch(role: Role) -> Result<ResultCode, GuardError> {
    if !matches!(role, Role::Full | Role::Deadline) {
        return Err(GuardError(
            "this Unix backend supports only the full and deadline roles".into(),
        ));
    }
    let mut args = std::env::args_os();
    let program = args.next().unwrap_or_default();
    let alias = Path::new(&program)
        .file_name()
        .is_some_and(|name| name.as_encoded_bytes().ends_with(b"-auto"));
    let args: Vec<OsString> = args.collect();
    let leased = cfg!(ptg_macos_build);
    if arguments::wants_help(&args, leased, alias) {
        let prefix = if leased {
            "process-tree-guard --leased-uid"
        } else {
            "process-tree-guard"
        };
        let policy = if leased {
            "Experimental macOS mode requires a root custodian, exclusive enrollment and absolute program path."
        } else {
            "Requires an enrolled Linux cgroup and matching ordinary helper."
        };
        let help = format!(
            "{prefix} --timeout SECONDS -- PROGRAM [ARG ...]\n\
                            {prefix} --timeout SECONDS --shell sh|bash --command-b64 BASE64\n\
                            {prefix} auto [--timeout SECONDS] -- PROGRAM [ARG ...]\n\
                            {prefix} auto [--timeout SECONDS] --shell sh|bash --command-b64 BASE64\n{policy}\n"
        );
        report_and_exit(0, help.as_bytes());
    }
    launch(arguments::parse(&args, leased, alias, |name| {
        std::env::var_os(name)
    })?)
}

fn finish(result: Result<ResultCode, GuardError>, mut error: impl Write) -> i32 {
    match result {
        Ok(ResultCode::Exited(code)) if (0..=255).contains(&code) => code,
        Ok(ResultCode::Signaled(signal)) if (1..=127).contains(&signal) => 128 + signal,
        Ok(ResultCode::TimedOut) => {
            let _ = writeln!(error, "PROCESS_TIMEOUT");
            124
        }
        other => {
            let reason = match other {
                Ok(ResultCode::OwnerEnded) => "owner exited".to_owned(),
                Err(error) => error.to_string(),
                _ => "invalid native termination status".to_owned(),
            };
            let _ = writeln!(error, "PROCESS_GUARD_ERROR: {reason}");
            125
        }
    }
}

/// Enter the Unix command in a dedicated process. This consumes the process.
///
/// # Safety
///
/// Invoke once at startup on the sole thread, before creating children or
/// registering signal handlers. The caller must have exclusive child-wait
/// custody and the enrolled host must enforce the selected backend's policy.
pub unsafe fn cli_exit(role: Role) -> ! {
    let result = dispatch(role);
    let mut message = Vec::new();
    let code = finish(result, &mut message);
    report_and_exit(code, &message)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn natural_reserved_statuses_are_silent() {
        for code in [0, 7, 124, 125, 255] {
            let mut bytes = Vec::new();
            assert_eq!(finish(Ok(ResultCode::Exited(code)), &mut bytes), code);
            assert!(bytes.is_empty());
        }
    }

    #[test]
    fn only_confirmed_timeout_uses_timeout_marker() {
        let mut bytes = Vec::new();
        assert_eq!(finish(Ok(ResultCode::TimedOut), &mut bytes), 124);
        assert_eq!(bytes, b"PROCESS_TIMEOUT\n");
        for result in [
            Ok(ResultCode::OwnerEnded),
            Ok(ResultCode::Exited(-1)),
            Ok(ResultCode::Signaled(0)),
            Err(GuardError("unconfirmed".into())),
        ] {
            bytes.clear();
            assert_eq!(finish(result, &mut bytes), 125);
            assert!(bytes.starts_with(b"PROCESS_GUARD_ERROR: "));
        }
        assert_eq!(finish(Ok(ResultCode::Signaled(15)), Vec::new()), 143);
    }
}
