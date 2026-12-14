// SPDX-License-Identifier: Apache-2.0
//! Private candidate adapter for the ordinary native caller, with no default dispatch.

use super::{OriginalInvocation, OwnerMode};
use std::ffi::{CString, OsStr, OsString, c_char, c_int};
use std::os::fd::{AsRawFd, FromRawFd, OwnedFd};
use std::os::unix::ffi::OsStrExt;
use std::ptr;

#[derive(Debug)]
pub(super) enum OrdinaryOutcome {
    Exited(i32),
    Signaled(i32),
    TimedOut,
    OwnerEnded,
    ExecRefused(i32),
    NotStarted(i32),
    Unconfirmed(i32),
}

#[derive(Debug)]
pub(super) struct OrdinaryRun {
    pub(super) outcome: OrdinaryOutcome,
    pub(super) evidence: Option<OwnedFd>,
}

#[repr(C)]
#[derive(Default)]
struct WaitFrame {
    called: u32,
    result: i32,
    call_errno: i32,
    signo: i32,
    signal_errno: i32,
    code: i32,
    pid: i32,
    uid: u32,
    status: i32,
    native_size: u32,
}

#[repr(C)]
#[derive(Default)]
struct NativeResult {
    outcome: c_int,
    value: c_int,
    guard_errno: c_int,
    worker_wait: WaitFrame,
    evidence_fd: c_int,
}

const _: () = assert!(std::mem::size_of::<NativeResult>() == 56);
const _: () = assert!(crate::deadline::MAX_SECONDS == 86_400.0);

impl NativeResult {
    fn decode(&self, code: c_int) -> OrdinaryOutcome {
        const EPROTO: c_int = 71; // x86-64 and AArch64 GNU/Linux
        const NOT_STARTED: c_int = 6; // Local ptg220_run outcome, never a helper message.
        if code != 0 {
            if self.guard_errno <= 0 || self.guard_errno.checked_neg() != Some(code) {
                return OrdinaryOutcome::Unconfirmed(EPROTO);
            }
            return match self.outcome {
                NOT_STARTED if self.value == 0 && self.worker_wait.called == 0 =>
                    OrdinaryOutcome::NotStarted(self.guard_errno),
                0 => OrdinaryOutcome::Unconfirmed(self.guard_errno),
                _ => OrdinaryOutcome::Unconfirmed(EPROTO),
            };
        }
        // A positive result requires the evidence descriptor and the original
        // worker's terminal wait. The C caller validates the sealed record.
        // Check the projection again here without borrowing or closing the fd.
        const SIGCHLD: i32 = 17; // GNU/Linux x86-64 and AArch64
        const CLD_EXITED: i32 = 1;
        const CLD_KILLED: i32 = 2;
        const CLD_DUMPED: i32 = 3;
        let wait = &self.worker_wait;
        if self.guard_errno != 0 || self.evidence_fd < 0 || wait.called != 1
            || wait.native_size != 128 || wait.result != 0 || wait.call_errno != 0
            || wait.signo != SIGCHLD || wait.signal_errno != 0 || wait.pid <= 0
        {
            return OrdinaryOutcome::Unconfirmed(EPROTO);
        }
        let exited = wait.code == CLD_EXITED && (0..=255).contains(&wait.status);
        let signaled = matches!(wait.code, CLD_KILLED | CLD_DUMPED)
            && (1..=64).contains(&wait.status);
        if !exited && !signaled {
            return OrdinaryOutcome::Unconfirmed(EPROTO);
        }
        match self.outcome {
            1 if exited && self.value == wait.status => OrdinaryOutcome::Exited(self.value),
            2 if signaled && self.value == wait.status => OrdinaryOutcome::Signaled(self.value),
            // The first stop decision may race either kind of terminal wait.
            3 if self.value == 0 => OrdinaryOutcome::TimedOut,
            4 if self.value == 0 => OrdinaryOutcome::OwnerEnded,
            5 if self.value > 0 && exited && wait.status == 125 =>
                OrdinaryOutcome::ExecRefused(self.value),
            _ => OrdinaryOutcome::Unconfirmed(EPROTO),
        }
    }
}

#[repr(C)]
struct OwnerIdentity {
    pid: u32,
    ppid: u32,
    start_ticks: u64,
}

#[repr(C)]
#[derive(Default)]
struct FailureDetails {
    retirement_stage: u32,
    watchdog_stage: u32,
    intake_stage: u32,
    watchdog_error: i32,
    drain_error: i32,
    reaper_stop: u32,
    removal: u32,
    fence_reaper: u32,
    post_adoption_stop: u32,
    reaper_stop_errno: i32,
    removal_errno: i32,
    watchdog_stop: u32,
    watchdog_stop_errno: i32,
}

const _: () = assert!(std::mem::offset_of!(FailureDetails, reaper_stop) == 20);
const _: () = assert!(std::mem::offset_of!(FailureDetails, watchdog_stop) == 44);
const _: () = assert!(std::mem::size_of::<FailureDetails>() == 52);

impl FailureDetails {
    fn describe(&self, summary: &str) -> String {
        format!(
            "{summary} retirement_stage={} watchdog_stage={} intake_stage={} \
             watchdog_error={} drain_error={} watchdog_stop_called={} watchdog_stop_errno={} \
             reaper_stop_called={} reaper_stop_errno={} removal_called={} removal_errno={} \
             fence_reaper_called={} post_adoption_stop_called={}",
            self.retirement_stage, self.watchdog_stage, self.intake_stage,
            self.watchdog_error, self.drain_error, self.watchdog_stop, self.watchdog_stop_errno,
            self.reaper_stop, self.reaper_stop_errno, self.removal, self.removal_errno,
            self.fence_reaper, self.post_adoption_stop,
        )
    }
}

impl OrdinaryRun {
    pub(super) fn failure_message(&self) -> Option<String> {
        let OrdinaryOutcome::Unconfirmed(errno) = self.outcome else { return None };
        if !crate::unix_cli::detailed_failure() {
            return None;
        }
        let mut details = FailureDetails::default();
        let summary = format!("Linux cleanup unconfirmed (errno {errno})");
        // SAFETY: this run still owns the descriptor. The native read
        // checks its seals, size, version and original error before copying.
        if !self.evidence.as_ref().is_some_and(|fd| unsafe {
            ptg220_failure_read(fd.as_raw_fd(), errno, &mut details) == 0
        }) {
            return Some(format!("{summary} receipt=unavailable"));
        }
        Some(details.describe(&summary))
    }
}

unsafe extern "C" {
    fn ptg220_failure_read(fd: c_int, error: c_int, out: *mut FailureDetails) -> c_int;
    fn ptg220_run(
        path: *const c_char,
        argv: *const *const c_char,
        envp: *const *const c_char,
        deadline_ns: u64,
        owners: *const c_int,
        count: u32,
        originals: *const OwnerIdentity,
        owner_mode: u32,
        result: *mut NativeResult,
    ) -> c_int;
}

/// Resolve only the CLI's program operand. All lookups happen after the
/// original clock and owner capture, before its final revalidation.
fn cli_program(name: &OsStr, invocation: &OriginalInvocation) -> Result<std::path::PathBuf, String> {
    use std::path::Path;
    let path = Path::new(name);
    let absolute = |p: &Path| -> Result<std::path::PathBuf, String> {
        if p.is_absolute() { return Ok(p.to_owned()); }
        std::env::current_dir().map(|cwd| cwd.join(p)).map_err(|e| e.to_string())
    };
    if name.as_bytes().contains(&b'/') {
        return absolute(path);
    }
    let search = std::env::var_os("PATH").ok_or("caller PATH is missing")?;
    for dir in std::env::split_paths(&search) {
        // Charge lookup to this invocation, including failed PATH entries.
        invocation.revalidate().map_err(|e| format!("{e:?}"))?;
        let candidate = absolute(&dir)?.join(name);
        if !candidate.is_file() {
            continue;
        }
        unsafe extern "C" {
            fn access(path: *const c_char, mode: c_int) -> c_int;
        }
        let bytes = CString::new(candidate.as_os_str().as_bytes()).map_err(|e| e.to_string())?;
        // Real caller privileges. The native exec still decides executability.
        if unsafe { access(bytes.as_ptr(), 1) } == 0 {
            return Ok(candidate);
        }
    }
    Err("program was not found in caller PATH".into())
}

pub(super) fn run_ordinary(
    program: &OsStr,
    argv: &[OsString],
    seconds: f64,
    mode: OwnerMode,
) -> Result<OrdinaryRun, String> {
    let invocation = OriginalInvocation::capture(mode, seconds).map_err(|e| format!("{e:?}"))?;
    let resolved;
    let program = if std::path::Path::new(program).is_absolute() {
        program
    } else {
        let lookup = cli_program(program, &invocation);
        invocation.revalidate().map_err(|e| format!("{e:?}"))?;
        resolved = lookup?;
        resolved.as_os_str()
    };
    let path = CString::new(program.as_bytes()).map_err(|e| e.to_string())?;
    if argv.is_empty() {
        return Err("ordinary Linux requires argv[0]".into());
    }
    // Include one terminator per argument, even for empty arguments.
    let mut size = argv.len();
    for arg in argv {
        let bytes = arg.as_os_str().as_bytes();
        if bytes.contains(&0) {
            // Preserve CString's original error and byte offset on invalid input.
            CString::new(bytes).map_err(|e| e.to_string())?;
        }
        size = size.checked_add(bytes.len()).ok_or("ordinary Linux argument bytes exceed addressable memory")?;
    }
    let mut args = Vec::new();
    args.try_reserve_exact(size).map_err(|e| e.to_string())?;
    for arg in argv {
        args.extend_from_slice(arg.as_os_str().as_bytes());
        args.push(0);
    }
    // Only take pointers once the backing bytes are complete. Neither buffer
    // is mutated or dropped during the synchronous native call.
    let mut pointers = Vec::new();
    let slots = argv.len().checked_add(1).ok_or("too many ordinary Linux arguments")?;
    pointers.try_reserve_exact(slots).map_err(|e| e.to_string())?;
    let mut offset = 0;
    for arg in argv {
        pointers.push(args[offset..].as_ptr().cast::<c_char>());
        offset += arg.as_os_str().as_bytes().len() + 1;
    }
    pointers.push(ptr::null());
    let owners: Vec<_> = invocation.pidfds().iter().map(AsRawFd::as_raw_fd).collect();
    let identities: Vec<_> = invocation.metadata().identities.iter().map(|entry| OwnerIdentity {
        pid: entry.pid, ppid: entry.ppid, start_ticks: entry.start_ticks,
    }).collect();
    let count = u32::try_from(owners.len()).map_err(|e| e.to_string())?;
    invocation.revalidate().map_err(|e| format!("{e:?}"))?;
    let mut native = NativeResult { evidence_fd: -1, ..NativeResult::default() };
    // The immutable buffers and original OwnedFd values outlive the synchronous call.
    let code = unsafe {
        ptg220_run(path.as_ptr(), pointers.as_ptr(), ptr::null(),
                   invocation.metadata().deadline_ns, owners.as_ptr(), count, identities.as_ptr(),
                   u32::from(mode == OwnerMode::Auto), &mut native)
    };
    let evidence = if native.evidence_fd < 0 {
        None
    } else {
        // The C caller returns a new, sealed CLOEXEC descriptor owned by this result.
        Some(unsafe { OwnedFd::from_raw_fd(native.evidence_fd) })
    };
    let outcome = native.decode(code);
    Ok(OrdinaryRun { outcome, evidence })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn failure_detail_keeps_controller_records_separate() {
        let details = FailureDetails {
            intake_stage: 27,
            watchdog_stop: 1,
            watchdog_stop_errno: 12,
            ..FailureDetails::default()
        };
        let message = details.describe("unconfirmed");
        assert!(message.contains(" intake_stage=27 "));
        assert!(message.contains(" watchdog_stop_called=1 watchdog_stop_errno=12 "));
        assert!(message.contains(" reaper_stop_called=0 reaper_stop_errno=0 "));
    }

    // Only exercise the decoder. No descriptor is created or transferred.
    fn receipt(outcome: i32, value: i32, code: i32, status: i32) -> NativeResult {
        NativeResult {
            outcome,
            value,
            guard_errno: 0,
            evidence_fd: 0, // valid when a standard descriptor was closed
            worker_wait: WaitFrame {
                called: 1, native_size: 128, signo: 17, pid: 42, code, status,
                ..WaitFrame::default()
            },
        }
    }

    #[test]
    fn positive_outcomes_must_match_a_terminal_wait() {
        for status in [0, 124, 125, 255] {
            assert!(matches!(receipt(1, status, 1, status).decode(0),
                OrdinaryOutcome::Exited(n) if n == status));
        }
        for (code, signal) in [(2, 1), (2, 64), (3, 11)] {
            assert!(matches!(receipt(2, signal, code, signal).decode(0),
                OrdinaryOutcome::Signaled(n) if n == signal));
        }
        for (code, status) in [(1, 23), (2, 9)] {
            assert!(matches!(receipt(3, 0, code, status).decode(0), OrdinaryOutcome::TimedOut));
            assert!(matches!(receipt(4, 0, code, status).decode(0), OrdinaryOutcome::OwnerEnded));
        }
        assert!(matches!(receipt(5, 20, 1, 125).decode(0), OrdinaryOutcome::ExecRefused(20)));
        for malformed in [
            receipt(1, -1, 1, -1), receipt(1, 256, 1, 256), receipt(1, 0, 1, 1),
            receipt(1, 9, 2, 9), receipt(2, 9, 1, 9), receipt(2, 9, 2, 11),
            receipt(2, 0, 2, 0), receipt(2, 65, 3, 65), receipt(3, 1, 2, 9),
            receipt(4, -1, 1, 0), receipt(5, 0, 1, 125), receipt(5, 2, 1, 0),
            receipt(5, 2, 2, 9), receipt(6, 0, 1, 0),
        ] {
            assert!(matches!(malformed.decode(0), OrdinaryOutcome::Unconfirmed(71)));
        }
    }

    #[test]
    fn timeout_rejects_missing_or_contradictory_evidence() {
        let mutations: &[fn(&mut NativeResult)] = &[
            |r| r.guard_errno = 5,
            |r| r.evidence_fd = -1,
            |r| r.worker_wait.called = 0,
            |r| r.worker_wait.native_size = 127,
            |r| r.worker_wait.result = -1,
            |r| r.worker_wait.call_errno = 10,
            |r| r.worker_wait.signo = 0,
            |r| r.worker_wait.signal_errno = 5,
            |r| r.worker_wait.pid = 0,
            |r| r.worker_wait.code = 5,
            |r| r.worker_wait.status = 65,
        ];
        for mutate in mutations {
            let mut result = receipt(3, 0, 2, 9);
            mutate(&mut result);
            assert!(matches!(result.decode(0), OrdinaryOutcome::Unconfirmed(71)));
        }
    }

    #[test]
    fn errors_do_not_require_a_positive_receipt() {
        let before = NativeResult {
            outcome: 6, guard_errno: 13, evidence_fd: -1, ..NativeResult::default()
        };
        assert!(matches!(before.decode(-13), OrdinaryOutcome::NotStarted(13)));
        assert!(matches!(before.decode(-5), OrdinaryOutcome::Unconfirmed(71)));
        let mut failed = receipt(0, 23, 1, 23);
        failed.guard_errno = 5;
        failed.evidence_fd = -1;
        assert!(matches!(failed.decode(-5), OrdinaryOutcome::Unconfirmed(5)));
    }
}
