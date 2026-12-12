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
        if self.guard_errno != 0 {
            return OrdinaryOutcome::Unconfirmed(EPROTO);
        }
        match self.outcome {
            1 => OrdinaryOutcome::Exited(self.value),
            2 => OrdinaryOutcome::Signaled(self.value),
            3 => OrdinaryOutcome::TimedOut,
            4 => OrdinaryOutcome::OwnerEnded,
            5 => OrdinaryOutcome::ExecRefused(self.value),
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

unsafe extern "C" {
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
