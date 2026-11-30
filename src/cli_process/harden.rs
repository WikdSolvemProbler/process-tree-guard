// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Peter Shiller

//! Hardening a process-owning invocation: the deny-only access lists on its process and its threads.

use super::*;


use crate::sys::windows::{

    CreateThread, DACL_SECURITY_INFORMATION, GetCurrentProcess, GetCurrentThread,
    GetKernelObjectSecurity, GetLastError, GetSecurityDescriptorDacl, GetTickCount64,
    GetTokenInformation, Handle, InitializeSecurityDescriptor, OpenProcessToken,
    SecurityAttributes, SetKernelObjectSecurity, SetSecurityDescriptorDacl, TOKEN_QUERY,
    WRITE_DAC, checked, error_for, raw_handle,

};
use std::os::windows::io::{FromRawHandle, OwnedHandle};

/// The creating thread already owns this native handle. Apply the worker ACL
/// before any payload exists; no thread-ID reopen or process-wide enumeration.
pub(crate) fn harden_worker<T>(thread: &std::thread::JoinHandle<T>) -> Result<(), GuardError> {
    if REAL_CLI.load(std::sync::atomic::Ordering::Acquire) {
        harden_thread(raw_handle(thread))?;
    }
    Ok(())
}

pub(super) const ACL_REVISION: u32 = 2;
#[cfg(test)]
pub(super) const SE_KERNEL_OBJECT: i32 = 6;
const PROCESS_DUP_HANDLE: u32 = 0x0040;
const PROCESS_SUSPEND_RESUME: u32 = 0x0800;
const PROCESS_VM_OPERATION: u32 = 0x0008;
const PROCESS_VM_WRITE: u32 = 0x0020;
const PROCESS_VM_READ: u32 = 0x0010;
const PROCESS_SET_INFORMATION: u32 = 0x0200;
const PROCESS_SET_QUOTA: u32 = 0x0100;
const PROCESS_CREATE_PROCESS: u32 = 0x0080;
const PROCESS_CREATE_THREAD: u32 = 0x0002;
const PROCESS_SET_LIMITED_INFORMATION: u32 = 0x2000;
pub(super) const PROCESS_TERMINATE: u32 = 0x0001;
const WRITE_OWNER: u32 = 0x0008_0000;
pub(super) const PROCESS_DENY_MASK: u32 = PROCESS_DUP_HANDLE | PROCESS_SUSPEND_RESUME | PROCESS_VM_OPERATION | PROCESS_VM_WRITE | PROCESS_VM_READ
    | PROCESS_SET_INFORMATION | PROCESS_SET_QUOTA | PROCESS_CREATE_PROCESS | PROCESS_CREATE_THREAD
    | PROCESS_SET_LIMITED_INFORMATION | WRITE_DAC | WRITE_OWNER;
const THREAD_SUSPEND_RESUME: u32 = 0x0002;
const THREAD_TERMINATE: u32 = 0x0001;
const THREAD_SET_INFORMATION: u32 = 0x0020;
const THREAD_SET_LIMITED_INFORMATION: u32 = 0x0400;
const THREAD_SET_CONTEXT: u32 = 0x0010;
const THREAD_GET_CONTEXT: u32 = 0x0008;
const THREAD_SET_THREAD_TOKEN: u32 = 0x0080;
const THREAD_DENY_MASK: u32 = THREAD_SUSPEND_RESUME | THREAD_TERMINATE
    | THREAD_SET_INFORMATION | THREAD_SET_LIMITED_INFORMATION | THREAD_SET_CONTEXT | THREAD_GET_CONTEXT
    | THREAD_SET_THREAD_TOKEN | WRITE_DAC | WRITE_OWNER;
pub(super) const GENERIC_ALL: u32 = 0x1000_0000;
/// S-1-1-0, Everyone: revision 1, one subauthority, the world authority,
/// the world RID. Built literally so no well-known-SID lookup is needed.
pub(super) const EVERYONE_SID: [u8; 12] = [1, 1, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0];
/// S-1-5-18, Local System: revision 1, one subauthority, the NT
/// authority (5), the system RID (18). Built literally, as above.
const SYSTEM_SID: [u8; 12] = [1, 1, 0, 0, 0, 0, 0, 5, 18, 0, 0, 0];
/// S-1-3-4, Owner Rights: revision 1, one subauthority, the creator
/// authority (3), the owner-rights RID (4). Built literally, as above.
const OWNER_RIGHTS_SID: [u8; 12] = [1, 1, 0, 0, 0, 0, 0, 3, 4, 0, 0, 0];

#[repr(C, align(4))]
pub(super) struct AclStack([std::mem::MaybeUninit<u8>; 1024]);

#[allow(clippy::large_enum_variant)]
pub(super) enum AclOut {
    /// Uninitialised storage with a DWORD-aligned payload. The builder
    /// writes every byte of the ACL's logical length — header, ACEs and
    /// the copied tail — before the pointer reaches the kernel, so no
    /// byte is read before it is written and none needs pre-zeroing.
    Stack(AclStack),
    // u32 storage guarantees DWORD alignment even though ACLs are written
    // byte by byte; the allocator need not over-align a Vec<u8>.
    Heap(Vec<std::mem::MaybeUninit<u32>>),
}

impl AclOut {
    pub(super) fn new(total: usize) -> Self {
        if total <= 1024 {
            Self::Stack(AclStack([std::mem::MaybeUninit::uninit(); 1024]))
        } else {
            let words = total / 4 + usize::from(!total.is_multiple_of(4));
            Self::Heap(vec![std::mem::MaybeUninit::uninit(); words])
        }
    }

    pub(super) fn as_mut_ptr(&mut self) -> *mut c_void {
        match self {
            AclOut::Stack(bytes) => bytes.0.as_mut_ptr() as *mut c_void,
            AclOut::Heap(vec) => vec.as_mut_ptr() as *mut c_void,
        }
    }

    pub(super) fn bytes_mut(&mut self, total: usize) -> &mut [std::mem::MaybeUninit<u8>] {
        let capacity = match self {
            Self::Stack(_) => 1024,
            Self::Heap(words) => words.len() * 4,
        };
        assert!(total <= capacity);
        unsafe { std::slice::from_raw_parts_mut(self.as_mut_ptr() as *mut std::mem::MaybeUninit<u8>, total) }
    }
}

fn query_dacl(object: Handle, storage: &mut [u32], bytes: u32, needed: &mut u32) -> Result<(), u32> {
    debug_assert!(bytes as usize <= std::mem::size_of_val(storage));
    if unsafe { GetKernelObjectSecurity(
        object, DACL_SECURITY_INFORMATION, storage.as_mut_ptr().cast(), bytes, needed,
    ) } == 0 {
        return Err(unsafe { GetLastError() });
    }
    Ok(())
}

pub(super) fn deny_acl(object: Handle, mask: u32) -> Result<AclOut, GuardError> {
    const ERROR_INSUFFICIENT_BUFFER: u32 = 122;
    const RELATIVE_HEADER: usize = 20;
    const ACL_HEADER: usize = 8;
    const STACK_WORDS: usize = 128;
    const STACK_BYTES: u32 = (STACK_WORDS * std::mem::size_of::<u32>()) as u32;

    let mut stack = [0u32; STACK_WORDS];
    let mut needed = 0;
    let mut heap;
    let (storage, capacity) = match query_dacl(object, &mut stack, STACK_BYTES, &mut needed) {
        Ok(()) => (&mut stack[..], STACK_BYTES),
        Err(ERROR_INSUFFICIENT_BUFFER) if needed > STACK_BYTES => {
            let capacity = needed;
            let words = usize::try_from(capacity.div_ceil(4))
                .map_err(|_| GuardError("cannot size existing DACL descriptor".into()))?;
            heap = Vec::new();
            heap.try_reserve_exact(words)
                .map_err(|_| GuardError("cannot allocate existing DACL descriptor".into()))?;
            heap.resize(words, 0);
            // DWORD rounding applies only to the backing storage. The native
            // call receives the exact byte count reported by the first call.
            needed = 0;
            query_dacl(object, &mut heap, capacity, &mut needed).map_err(error_for)?;
            (&mut heap[..], capacity)
        }
        Err(error) => return Err(error_for(error)),
    };
    let invalid_descriptor = || GuardError("invalid existing DACL descriptor extent".into());
    let length = needed as usize;
    if !(RELATIVE_HEADER..=capacity as usize).contains(&length) {
        return Err(invalid_descriptor());
    }
    let base = storage.as_mut_ptr();
    // The query supplies a self-relative descriptor in initialized storage.
    let bytes = unsafe { std::slice::from_raw_parts(base.cast::<u8>(), length) };
    if bytes[0] != 1 || bytes[3] & 0x80 == 0 {
        return Err(invalid_descriptor());
    }

    let mut dacl = std::ptr::null_mut();
    let mut present = 0;
    let mut defaulted = 0;
    checked(unsafe {
        GetSecurityDescriptorDacl(base.cast(), &mut present, &mut dacl, &mut defaulted)
    })?;
    if present == 0 || dacl.is_null() {
        return unsafe { prepend_deny_acl(std::ptr::null_mut(), mask) };
    }

    let offset = (dacl as usize).checked_sub(base as usize)
        .filter(|offset| *offset >= RELATIVE_HEADER && offset.is_multiple_of(4))
        .ok_or_else(invalid_descriptor)?;
    let acl = bytes.get(offset..).filter(|tail| tail.len() >= ACL_HEADER)
        .ok_or_else(invalid_descriptor)?;
    let size = u16::from_le_bytes([acl[2], acl[3]]) as usize;
    if !(ACL_HEADER..=acl.len()).contains(&size) {
        return Err(invalid_descriptor());
    }
    // The entire ACL lies within the queried descriptor, which remains live
    // until the unchanged splicer has copied the original ACE bytes.
    unsafe { prepend_deny_acl(base.cast::<u8>().add(offset).cast(), mask) }
}

/// The input is null, or points to a live and readable kernel ACL in its entirety.
unsafe fn prepend_deny_acl(old_dacl: *mut c_void, mask: u32) -> Result<AclOut, GuardError> {
    let old_size: usize;
    let old_count: u16;
    if old_dacl.is_null() {
        old_size = 0;
        old_count = 0;
    } else {
        let header = unsafe { std::slice::from_raw_parts(old_dacl as *const u8, 8) };
        old_size = u16::from_le_bytes([header[2], header[3]]) as usize;
        old_count = u16::from_le_bytes([header[4], header[5]]);
        if old_size < 8 {
            return Err(GuardError("existing DACL header is too short".into()));
        }
    }
    // Two deny ACEs — Everyone and SYSTEM (the two built-in
    // SIDs are the same 12-byte length each) — plus the
    // OWNER RIGHTS allow ACE (mask 0) that governs the owner's
    // implicit rights. The guard's own user needs no deny ACE
    // of its own: every access token carries Everyone, so the
    // Everyone deny at this same mask already refuses the
    // guard's own user — a user ACE beside it denied nobody
    // the Everyone ACE did not.
    let deny_size = (8 + EVERYONE_SID.len()) + (8 + SYSTEM_SID.len()) + (8 + OWNER_RIGHTS_SID.len());
    let total = if old_dacl.is_null() { 8 + deny_size + (8 + EVERYONE_SID.len()) } else { 8 + deny_size + (old_size - 8) };
    if total > u16::MAX as usize {
        return Err(GuardError("hardened DACL would exceed the ACL size limit".into()));
    }
    let mut out = AclOut::new(total);
    let acl = out.bytes_mut(total);
    if !old_dacl.is_null() {
        // The old ACE bytes move straight from the fetched
        // descriptor into their place at the new ACL's tail —
        // one copy, no intermediate buffer — while the
        // descriptor that owns them is still alive.
        let at = 8 + deny_size;
        // This copy writes the tail range in full before any read of it.
        unsafe { std::ptr::copy_nonoverlapping((old_dacl as *const u8).add(8), (acl.as_mut_ptr() as *mut u8).add(at), old_size - 8) };
    }
    // The ACL is written byte by byte instead of through the
    // advapi32 formatting helpers (InitializeAcl and the
    // Add*Ace calls): those perform no kernel work — each one
    // appends a documented fixed-layout record to this same
    // buffer — and there were five of them per object. The
    // layout is the documented one, and this function's own
    // size arithmetic above already depends on it exactly:
    // an 8-byte header (revision, total size, ACE count) and,
    // per ACE, a header (type — 0 allowed, 1 denied — flags 0,
    // record size), the mask, and the SID bytes, in the order
    // the helper calls appended them: user deny, Everyone
    // deny, SYSTEM deny, OWNER RIGHTS allow, then the old
    // ACEs (already copied to the tail) or, for a null DACL,
    // the Everyone GENERIC_ALL allow that replaces them. The
    // validation the helpers performed is not lost: every SID
    // here is kernel-supplied or a compile-time constant, and
    // SetSecurityInfo validates the finished DACL before
    // applying it, so a malformed result still fails closed.
    fn write_bytes(acl: &mut [std::mem::MaybeUninit<u8>], at: usize, bytes: &[u8]) {
        for (slot, &byte) in acl[at..at + bytes.len()].iter_mut().zip(bytes) {
            slot.write(byte);
        }
    }
    fn write_ace(acl: &mut [std::mem::MaybeUninit<u8>], at: usize, kind: u8, ace_mask: u32, sid_bytes: &[u8]) -> usize {
        acl[at].write(kind);
        acl[at + 1].write(0);
        write_bytes(acl, at + 2, &((8 + sid_bytes.len()) as u16).to_le_bytes());
        write_bytes(acl, at + 4, &ace_mask.to_le_bytes());
        write_bytes(acl, at + 8, sid_bytes);
        at + 8 + sid_bytes.len()
    }
    let ace_count = if old_dacl.is_null() { 4 } else { 3 + old_count };
    acl[0].write(ACL_REVISION as u8);
    // Write the reserved header fields explicitly: the storage is
    // uninitialised, so every header byte is written here, not inherited.
    acl[1].write(0);
    acl[6].write(0);
    acl[7].write(0);
    write_bytes(acl, 2, &(total as u16).to_le_bytes());
    write_bytes(acl, 4, &ace_count.to_le_bytes());
    let mut at = 8;
    at = write_ace(&mut *acl, at, 1, mask, &EVERYONE_SID);
    at = write_ace(&mut *acl, at, 1, mask, &SYSTEM_SID);
    at = write_ace(&mut *acl, at, 0, 0, &OWNER_RIGHTS_SID);
    if old_dacl.is_null() {
        write_ace(&mut *acl, at, 0, GENERIC_ALL, &EVERYONE_SID);
    }
    Ok(out)
}

// The layout is the SDK's absolute SECURITY_DESCRIPTOR, with native pointer alignment.
#[repr(C)]
struct AbsoluteSecurityDescriptor {
    revision: u8,
    reserved: u8,
    control: u16,
    owner: *mut c_void,
    group: *mut c_void,
    sacl: *mut c_void,
    dacl: *mut c_void,
}

pub(crate) struct DiagnosticThread {
    pub(crate) original: OwnedHandle,
    _acl: Option<AclOut>,
}

/// Apply the usual thread deny prefix to this creation's primary-token DACL.
/// A launcher's explicit initial-thread descriptor is not a valid donor.
fn diagnostic_thread_acl() -> Result<AclOut, GuardError> {
    const TOKEN_DEFAULT_DACL: u32 = 6;
    const INSUFFICIENT_BUFFER: u32 = 122;
    const WORD: usize = std::mem::size_of::<usize>();
    const MAX_TOKEN_DACL: usize = WORD + u16::MAX as usize + 4;

    let mut token = std::ptr::null_mut();
    checked(unsafe { OpenProcessToken(GetCurrentProcess(), TOKEN_QUERY, &mut token) })?;
    let token_owner = unsafe { OwnedHandle::from_raw_handle(token) };
    let token = raw_handle(&token_owner);
    let mut required = 0u32;
    let sized = unsafe { GetTokenInformation(token, TOKEN_DEFAULT_DACL, std::ptr::null_mut(), 0, &mut required) };
    let error = unsafe { GetLastError() };
    if sized != 0 || error != INSUFFICIENT_BUFFER || !(WORD..=MAX_TOKEN_DACL).contains(&(required as usize)) {
        return Err(GuardError("cannot size the primary token default DACL".into()));
    }

    // TOKEN_DEFAULT_DACL is one native pointer followed by the kernel-owned ACL
    // bytes in this buffer. Check the reported extent before following it.
    let mut buffer = vec![0usize; (required as usize).div_ceil(WORD)];
    let mut returned = 0u32;
    checked(unsafe {
        GetTokenInformation(token, TOKEN_DEFAULT_DACL, buffer.as_mut_ptr().cast(), required, &mut returned)
    })?;
    let len = returned as usize;
    let base = buffer.as_ptr().cast::<u8>();
    if !(WORD..=required as usize).contains(&len) {
        return Err(GuardError("invalid primary token DACL extent".into()));
    }
    if buffer[0] == 0 {
        return unsafe { prepend_deny_acl(std::ptr::null_mut(), THREAD_DENY_MASK) };
    }
    let offset = buffer[0].checked_sub(base as usize)
        .filter(|&offset| offset >= WORD && offset % 4 == 0 && offset <= len.saturating_sub(8));
    let Some(offset) = offset else {
        return Err(GuardError("invalid primary token DACL pointer".into()));
    };
    let acl = unsafe { base.add(offset) };
    let size = usize::from(u16::from_le_bytes(unsafe { [*acl.add(2), *acl.add(3)] }));
    if size < 8 || size > len - offset {
        return Err(GuardError("invalid primary token ACL size".into()));
    }
    unsafe { prepend_deny_acl(acl.cast_mut().cast(), THREAD_DENY_MASK) }
}

/// The caller owns the argument until this original thread is natively
/// terminal, or the process ends. This constructor does not publish an
/// unprotected worker after an ACL error in a real guarded invocation.
pub(crate) unsafe fn spawn_diagnostic_thread(
    protected: bool,
    deadline: u64,
    entry: unsafe extern "system" fn(*mut c_void) -> u32,
    argument: *mut c_void,
) -> Option<DiagnosticThread> {
    let mut acl = protected.then(diagnostic_thread_acl).transpose().ok()?;
    let mut descriptor = AbsoluteSecurityDescriptor {
        revision: 1,
        reserved: 0,
        control: 0x0004, // SE_DACL_PRESENT, absolute format
        owner: std::ptr::null_mut(),
        group: std::ptr::null_mut(),
        sacl: std::ptr::null_mut(),
        dacl: acl.as_mut().map_or(std::ptr::null_mut(), AclOut::as_mut_ptr),
    };
    let mut attributes = SecurityAttributes {
        length: std::mem::size_of::<SecurityAttributes>() as u32,
        descriptor: (&mut descriptor as *mut AbsoluteSecurityDescriptor).cast(),
        inherit: 0,
    };
    let attributes: *mut SecurityAttributes = if protected { &mut attributes } else { std::ptr::null_mut() };
    if unsafe { GetTickCount64() } >= deadline { return None; }
    // The kernel consumes the descriptor during creation. Keep the exact
    // creator handle and the ACL allocation with the supervisor.
    let thread = unsafe { CreateThread(attributes, 0, entry, argument, 0, std::ptr::null_mut()) };
    if thread.is_null() { return None; }
    Some(DiagnosticThread { original: unsafe { OwnedHandle::from_raw_handle(thread) }, _acl: acl })
}

pub(super) fn harden_self(process_mask: u32) -> Result<(), GuardError> {
    // The pseudo-handle is fetched once and used for both the fetch of
    // the current access list and the application of the hardened one:
    // fetching it again between the two bought nothing, as the value
    // is this process's own constant handle.
    let process = unsafe { GetCurrentProcess() };
    harden_object(process, process_mask)?;
    harden_thread(unsafe { GetCurrentThread() })
}

fn harden_thread(thread: Handle) -> Result<(), GuardError> {
    harden_object(thread, THREAD_DENY_MASK)
}

fn harden_object(object: Handle, mask: u32) -> Result<(), GuardError> {
    let mut acl = deny_acl(object, mask)?;
    let mut descriptor = std::mem::MaybeUninit::<AbsoluteSecurityDescriptor>::uninit();
    let descriptor = descriptor.as_mut_ptr().cast();
    checked(unsafe { InitializeSecurityDescriptor(descriptor, 1) })?;
    // Install an explicit, non-defaulted DACL. Both allocations remain live
    // through the call, which requests only the DACL security information.
    checked(unsafe { SetSecurityDescriptorDacl(descriptor, 1, acl.as_mut_ptr(), 0) })?;
    checked(unsafe { SetKernelObjectSecurity(object, DACL_SECURITY_INFORMATION, descriptor) })
}

#[cfg(test)]
pub(super) unsafe fn legacy_deny_acl_for_test(old_dacl: *mut c_void, mask: u32) -> Result<AclOut, GuardError> {
    // The test keeps the Windows-owned descriptor alive for this call.
    unsafe { prepend_deny_acl(old_dacl, mask) }
}

#[cfg(test)]
pub(super) fn harden_object_for_test(object: Handle, mask: u32) -> Result<(), GuardError> {
    harden_object(object, mask)
}

#[cfg(test)]
pub(super) unsafe fn seed_acl_for_test(
    job: Handle, seed: *mut c_void, protected: bool,
) -> Result<(), GuardError> {
    use crate::sys::windows::SetSecurityDescriptorControl;

    const SE_DACL_PROTECTED: u16 = 0x1000;
    // The caller holds the temporary Job and keeps this validated ACL (or a
    // null DACL pointer) live through the synchronous installation.
    let mut descriptor = std::mem::MaybeUninit::<AbsoluteSecurityDescriptor>::uninit();
    let descriptor = descriptor.as_mut_ptr().cast();
    checked(unsafe { InitializeSecurityDescriptor(descriptor, 1) })?;
    checked(unsafe { SetSecurityDescriptorDacl(descriptor, 1, seed, 0) })?;
    let control = if protected { SE_DACL_PROTECTED } else { 0 };
    checked(unsafe { SetSecurityDescriptorControl(descriptor, SE_DACL_PROTECTED, control) })?;
    checked(unsafe { SetKernelObjectSecurity(job, DACL_SECURITY_INFORMATION, descriptor) })
}
