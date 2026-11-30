// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Peter Shiller

use std::ffi::c_void;
use std::io;
use std::os::windows::io::{AsRawHandle, FromRawHandle, OwnedHandle};

type Handle = *mut c_void;
const WAIT_TIMEOUT: u32 = 258;

fn raw_handle(handle: &OwnedHandle) -> Handle { handle.as_raw_handle() }

const TOKEN_DUPLICATE: u32 = 0x0002;
const TOKEN_IMPERSONATE: u32 = 0x0004;
const TOKEN_QUERY: u32 = 0x0008;
const TOKEN_ADJUST_PRIVILEGES: u32 = 0x0020;
const TOKEN_PRIVILEGES: u32 = 3;
const TOKEN_STATISTICS: u32 = 10;
const ERROR_NO_TOKEN: u32 = 1008;
const ERROR_INSUFFICIENT_BUFFER: u32 = 122;
const SE_PRIVILEGE_ENABLED: u32 = 2;
const SECURITY_IMPERSONATION: u32 = 2;
const TOKEN_IMPERSONATION: u32 = 2;

#[link(name = "kernel32")]
unsafe extern "system" {
    fn OpenThread(access: u32, inherit: i32, id: u32) -> Handle;
    fn GetCurrentProcess() -> Handle;
    fn GetCurrentThread() -> Handle;
    fn GetLastError() -> u32;
    fn SetLastError(error: u32);
    fn WaitForSingleObject(handle: Handle, wait: u32) -> u32;
}

#[link(name = "advapi32")]
unsafe extern "system" {
    fn GetTokenInformation(token: Handle, class: u32, data: *mut c_void, size: u32, returned: *mut u32) -> i32;
    fn OpenProcessToken(process: Handle, rights: u32, token: *mut Handle) -> i32;
    fn OpenThreadToken(thread: Handle, rights: u32, as_self: i32, token: *mut Handle) -> i32;
    fn DuplicateTokenEx(source: Handle, rights: u32, attributes: *mut c_void,
        level: u32, kind: u32, token: *mut Handle) -> i32;
    fn AdjustTokenPrivileges(token: Handle, disable_all: i32, new: *const c_void,
        bytes: u32, previous: *mut c_void, returned: *mut u32) -> i32;
    fn SetThreadToken(thread: *mut Handle, token: Handle) -> i32;
    fn LookupPrivilegeValueW(system: *const u16, name: *const u16, luid: *mut [u32; 2]) -> i32;
}

fn thread_token(rights: u32) -> io::Result<Option<OwnedHandle>> {
    let mut token = std::ptr::null_mut();
    if unsafe { OpenThreadToken(GetCurrentThread(), rights, 1, &mut token) } != 0 {
        return Ok(Some(unsafe { OwnedHandle::from_raw_handle(token) }));
    }
    match unsafe { GetLastError() } {
        ERROR_NO_TOKEN => Ok(None),
        error => Err(io::Error::from_raw_os_error(error as i32)),
    }
}

fn process_token() -> io::Result<OwnedHandle> {
    let mut token = std::ptr::null_mut();
    if unsafe { OpenProcessToken(GetCurrentProcess(), TOKEN_QUERY | TOKEN_DUPLICATE, &mut token) } == 0 {
        return Err(io::Error::last_os_error());
    }
    Ok(unsafe { OwnedHandle::from_raw_handle(token) })
}

fn token_info(token: Handle, class: u32) -> io::Result<Vec<u8>> {
    let mut size = 0;
    let sized = unsafe { GetTokenInformation(token, class, std::ptr::null_mut(), 0, &mut size) };
    let error = unsafe { GetLastError() };
    if sized != 0 || error != ERROR_INSUFFICIENT_BUFFER || size == 0 {
        return Err(io::Error::other(format!("could not size token information class {class}: {error}")));
    }
    let mut data = vec![0u64; (size as usize).div_ceil(8)];
    let mut returned = 0;
    if unsafe { GetTokenInformation(token, class, data.as_mut_ptr().cast(), size, &mut returned) } == 0 {
        return Err(io::Error::last_os_error());
    }
    if returned > size { return Err(io::Error::other("invalid token information extent")); }
    Ok(unsafe { std::slice::from_raw_parts(data.as_ptr().cast::<u8>(), returned as usize) }.to_vec())
}

fn token_id(token: Handle) -> io::Result<[u8; 8]> {
    // TOKEN_STATISTICS starts with the token object's locally unique LUID.
    token_info(token, TOKEN_STATISTICS)?.get(..8).and_then(|bytes| bytes.try_into().ok())
        .ok_or_else(|| io::Error::other("missing TokenStatistics ID"))
}

fn enabled_privileges(token: Handle) -> io::Result<Vec<[u32; 2]>> {
    let data = token_info(token, TOKEN_PRIVILEGES)?;
    // TOKEN_PRIVILEGES is a DWORD count followed by LUID_AND_ATTRIBUTES
    // entries: the low DWORD, high DWORD and attributes, in that order.
    let word = |bytes: &[u8]| u32::from_ne_bytes(bytes.try_into().unwrap());
    let Some((count, entries)) = data.split_first_chunk::<4>() else {
        return Err(io::Error::other("missing TokenPrivileges count"));
    };
    let entries = entries.chunks_exact(12);
    if !entries.remainder().is_empty() || entries.len() != u32::from_ne_bytes(*count) as usize {
        return Err(io::Error::other("invalid TokenPrivileges entries"));
    }
    let mut enabled: Vec<_> = entries.filter(|entry| word(&entry[8..12]) & SE_PRIVILEGE_ENABLED != 0)
        .map(|entry| [word(&entry[..4]), word(&entry[4..8])]).collect();
    enabled.sort_unstable();
    Ok(enabled)
}

// Each tuple contains the requested rights, the original wait before
// the open, the error if it failed, and the original wait after it.
fn fresh_opens<const N: usize>(original: Handle, tid: u32, rights: [u32; N]) -> FreshOpens<N> {
    rights.map(|right| {
        let before = unsafe { WaitForSingleObject(original, 0) };
        let opened = unsafe { OpenThread(right, 0, tid) };
        let error = if opened.is_null() {
            Some(unsafe { GetLastError() })
        } else {
            drop(unsafe { OwnedHandle::from_raw_handle(opened) });
            None
        };
        (right, before, error, unsafe { WaitForSingleObject(original, 0) })
    })
}

struct RestoreThreadToken(Option<OwnedHandle>);

impl Drop for RestoreThreadToken {
    fn drop(&mut self) {
        let saved = self.0.as_ref().map_or(std::ptr::null_mut(), raw_handle);
        if unsafe { SetThreadToken(std::ptr::null_mut(), saved) } == 0 {
            // Continuing the test process with the wrong effective token is unsafe.
            std::process::abort();
        }
    }
}

type FreshOpens<const N: usize> = [(u32, u32, Option<u32>, u32); N];

fn probe_without_privileges<const N: usize>(original: Handle, tid: u32, rights: [u32; N], previous: Option<OwnedHandle>,
    primary: Option<OwnedHandle>, original_id: [u8; 8], original_enabled: &[[u32; 2]],
) -> io::Result<FreshOpens<N>> {
    let effective = raw_handle(previous.as_ref().or(primary.as_ref()).expect("original effective token"));
    let mut copy = std::ptr::null_mut();
    if unsafe { DuplicateTokenEx(effective, TOKEN_QUERY | TOKEN_IMPERSONATE | TOKEN_ADJUST_PRIVILEGES,
        std::ptr::null_mut(), SECURITY_IMPERSONATION, TOKEN_IMPERSONATION, &mut copy) } == 0 {
        return Err(io::Error::last_os_error());
    }
    let copy = unsafe { OwnedHandle::from_raw_handle(copy) };
    let copy_id = token_id(raw_handle(&copy))?;
    if copy_id == original_id { return Err(io::Error::other("access token was not duplicated")); }
    let (adjusted, error) = unsafe {
        SetLastError(0);
        let ok = AdjustTokenPrivileges(raw_handle(&copy), 1, std::ptr::null(), 0,
            std::ptr::null_mut(), std::ptr::null_mut());
        (ok, GetLastError())
    };
    if adjusted == 0 || error != 0 { return Err(io::Error::from_raw_os_error(error as i32)); }

    let had_thread_token = previous.is_some();
    let restore = RestoreThreadToken(previous);
    let observed = (|| {
        if unsafe { SetThreadToken(std::ptr::null_mut(), raw_handle(&copy)) } == 0 {
            return Err(io::Error::last_os_error());
        }
        let active = thread_token(TOKEN_QUERY)?.ok_or_else(|| io::Error::other("no installed test token"))?;
        if token_id(raw_handle(&active))? != copy_id || !enabled_privileges(raw_handle(&active))?.is_empty() {
            return Err(io::Error::other("installed test token identity or privilege state differs"));
        }
        Ok(fresh_opens(original, tid, rights))
    })();
    drop(restore);
    let restored = thread_token(TOKEN_QUERY)?;
    let restored_effective = restored.as_ref().or(primary.as_ref())
        .ok_or_else(|| io::Error::other("no restored effective token"))?;
    if restored.is_some() != had_thread_token || token_id(raw_handle(restored_effective))? != original_id ||
        enabled_privileges(raw_handle(restored_effective))? != original_enabled {
        return Err(io::Error::other("effective token or privilege state was not restored"));
    }
    observed
}

pub(super) fn check<const N: usize>(original: Handle, tid: u32, rights: [u32; N]) -> io::Result<(String, io::Result<(bool, String)>)> {
    let previous = thread_token(TOKEN_QUERY | TOKEN_DUPLICATE | TOKEN_IMPERSONATE)?;
    let primary = if previous.is_none() { Some(process_token()?) } else { None };
    let effective = raw_handle(previous.as_ref().or(primary.as_ref()).expect("original effective token"));
    let original_id = token_id(effective)?;
    let original_enabled = enabled_privileges(effective)?;
    let mut debug_luid = [0u32; 2];
    let debug_name: Vec<_> = "SeDebugPrivilege".encode_utf16().chain([0]).collect();
    if unsafe { LookupPrivilegeValueW(std::ptr::null(), debug_name.as_ptr(), &mut debug_luid) } == 0 {
        return Err(io::Error::last_os_error());
    }
    let original_opens = fresh_opens(original, tid, rights);
    let ambient_live = original_opens.iter().all(|&(_, before, _, after)|
        before == WAIT_TIMEOUT && after == WAIT_TIMEOUT);
    let require_ambient_denial = !original_enabled.contains(&debug_luid);
    let ambient_ok = ambient_live && (!require_ambient_denial || original_opens.iter()
        .all(|&(_, _, error, _)| error == Some(5)));
    let ambient = format!("ambient enabled LUIDs={original_enabled:?}, SeDebugPrivilege enabled={}, ambient denial required={require_ambient_denial}, ambient checks passed={ambient_ok}, original fresh opens={original_opens:?}",
        original_enabled.contains(&debug_luid));
    let restricted = probe_without_privileges(original, tid, rights, previous, primary, original_id, &original_enabled)
        .map(|opens| {
            let denied = opens.iter().all(|&(_, before, error, after)|
                before == WAIT_TIMEOUT && error == Some(5) && after == WAIT_TIMEOUT);
            (ambient_ok && denied, format!("privileges disabled on verified test thread token, fresh opens={opens:?}"))
        });
    Ok((ambient, restricted))
}
