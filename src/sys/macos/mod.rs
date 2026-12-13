// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Peter Shiller

//! Experimental one-shot command for an exclusively enrolled Darwin account.
//! The C side owns the entire fork, watch, privilege-drop and wait interval.

use crate::{unix_cli::ResultCode, GuardError};
use std::ffi::{c_char, c_int, CString, OsString};
use std::os::unix::ffi::OsStrExt;
use std::path::Path;
use std::time::Duration;

#[repr(C)]
#[derive(Default)]
struct FailureDetails {
    stage: [u8; 24],
    claim_created: u32,
    claim_unlinked: u32,
    rollback_failed: u32,
    rescue_attempted: u32,
    missing_count_wait: u32,
    primary_pending: u32,
    custodian_pending: u32,
}

const _: () = assert!(std::mem::size_of::<FailureDetails>() == 52);

impl FailureDetails {
    fn describe(&self) -> String {
        let name = self.stage.split(|&c| c == 0).next().unwrap_or_default();
        let stage = if !name.is_empty() && name.iter().all(|b| b.is_ascii_lowercase() || *b == b'-') {
            std::str::from_utf8(name).unwrap_or("unknown")
        } else {
            "unknown"
        };
        let claim = match (self.claim_created, self.claim_unlinked) {
            (0, 0) => "no-creation-recorded",
            (1, 1) => "unlinked",
            _ => "release-unconfirmed",
        };
        format!(
            "stage={stage} claim={claim} rollback_failed={} rescue_attempted={} \
             missing_count_wait={} primary_pending={} custodian_pending={}",
            self.rollback_failed, self.rescue_attempted, self.missing_count_wait,
            self.primary_pending, self.custodian_pending,
        )
    }
}

unsafe extern "C" {
    fn ptg_macos_supervise(
        argv: *const *const c_char,
        budget_ns: u64,
        automatic: c_int,
        value: *mut c_int,
        details: *mut FailureDetails,
    ) -> c_int;
}

fn decode(kind: i32, value: i32) -> Result<ResultCode, GuardError> {
    match (kind, value) {
        (1, 0..=255) => Ok(ResultCode::Exited(value)),
        (2, 1..=31) => Ok(ResultCode::Signaled(value)),
        (3, 0) => Ok(ResultCode::TimedOut),
        (4, 0) => Ok(ResultCode::OwnerEnded),
        (5, 1..) => Err(GuardError(format!("exec failed (errno {value})"))),
        (6, 1..) => Err(GuardError(format!(
            "macOS preflight failed (errno {value})"
        ))),
        _ => Err(GuardError(
            "macOS supervision or lease cleanup unconfirmed".into(),
        )),
    }
}

pub(crate) fn run(
    argv: &[OsString],
    seconds: f64,
    automatic: bool,
) -> Result<ResultCode, GuardError> {
    if crate::deadline::invalid_seconds(seconds)
        || !argv.first().is_some_and(|p| Path::new(p).is_absolute())
    {
        return Err(GuardError(
            "macOS requires an absolute path and a finite deadline".into(),
        ));
    }
    let budget = Duration::from_secs_f64(seconds).as_nanos().max(1) as u64;
    let args: Vec<_> = argv
        .iter()
        .map(|arg| CString::new(arg.as_bytes()).map_err(|_| GuardError("NUL in argv".into())))
        .collect::<Result<_, _>>()?;
    let mut pointers: Vec<_> = args.iter().map(|s| s.as_ptr()).collect();
    pointers.push(std::ptr::null());
    let mut value = 0;
    // The CLI enters once on the original thread. Both buffers outlive
    // the synchronous native call and every payload child it can acknowledge.
    let mut details = FailureDetails::default();
    let kind = unsafe {
        ptg_macos_supervise(pointers.as_ptr(), budget, automatic.into(), &mut value, &mut details)
    };
    if matches!(kind, 0 | 6) && crate::unix_cli::detailed_failure() {
        // Owner capture collapses several distinct failures into ESRCH.
        // Do not present that compatibility code as a native observation.
        let reason = if kind == 6 {
            "macOS preflight failed"
        } else {
            "macOS supervision or lease cleanup unconfirmed"
        };
        return Err(GuardError(format!("{reason} {}", details.describe())));
    }
    decode(kind, value)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn failed_open_and_late_unlink_are_distinct() {
        let mut d = FailureDetails { claim_created: 1, ..FailureDetails::default() };
        d.stage[..5].copy_from_slice(b"claim");
        assert!(d.describe().starts_with("stage=claim claim=release-unconfirmed "));
        d.claim_unlinked = 1;
        d.stage[..8].copy_from_slice(b"release\0");
        assert!(d.describe().starts_with("stage=release claim=unlinked "));
        d.stage[0] = b'/';
        assert!(d.describe().starts_with("stage=unknown "));
    }

    #[test]
    fn unknown_or_contradictory_outcomes_cannot_be_reported_as_success() {
        for (kind, value) in [
            (0, 0),
            (1, -1),
            (1, 256),
            (2, 0),
            (2, 32),
            (3, 1),
            (4, -1),
            (5, 0),
            (7, 0),
        ] {
            assert!(decode(kind, value).is_err());
        }
        assert!(matches!(decode(1, 124), Ok(ResultCode::Exited(124))));
        assert!(matches!(decode(2, 31), Ok(ResultCode::Signaled(31))));
        assert!(matches!(decode(3, 0), Ok(ResultCode::TimedOut)));
        assert!(matches!(decode(4, 0), Ok(ResultCode::OwnerEnded)));
    }
}
