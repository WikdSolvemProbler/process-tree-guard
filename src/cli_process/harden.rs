// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Peter Shiller

//! Hardening a process-owning invocation: the deny-only access lists on its process and its threads.

use super::*;


use crate::sys::windows::{

    AclSize, DACL_SECURITY_INFORMATION, GetAclInformation, GetCurrentProcess, GetCurrentThread, GetKernelObjectSecurity, Handle,

    CreateThread, GetLastError, GetSecurityDescriptorDacl, GetTickCount64, GetTokenInformation, OpenProcessToken,
    SecurityAttributes, SetKernelObjectSecurity, TOKEN_QUERY, WRITE_DAC, checked, error_for, raw_handle,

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
pub(super) const THREAD_DENY_MASK: u32 = THREAD_SUSPEND_RESUME | THREAD_TERMINATE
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
    /// writes every byte of the ACL's logical length, header, ACEs and
    /// the copied tail, before the pointer reaches the kernel, so no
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

/// Stack bytes for the first read of an object's DACL. An ordinary process
/// or thread descriptor is a few hundred bytes.
const DESCRIPTOR_STACK_BYTES: usize = 1024;
/// A DACL-only descriptor is its 20-byte header and one ACL of at most 65535
/// bytes. A larger reported size is refused.
const DESCRIPTOR_MAX_BYTES: usize = 0x2_0000;

/// The object's current DACL with the guard's deny entries in front.
///
/// The DACL is read with the direct kernel query. `GetSecurityInfo` and
/// `SetSecurityInfo` return and store the same list for a kernel object, but
/// the first call to either one in a process loads the access-control
/// provider library, a cost every ordinary invocation would pay before its
/// command starts. The kernel fills the caller's buffer with a self-relative
/// descriptor; the DACL inside it is checked to lie wholly within that buffer
/// before the builder reads it.
pub(super) fn deny_acl(object: Handle, mask: u32) -> Result<AclOut, GuardError> {
    const INSUFFICIENT_BUFFER: u32 = 122;
    // Zeroed u64 storage: pointer alignment for the descriptor, and every
    // byte the extent check below can admit is initialised.
    let mut stack = [0u64; DESCRIPTOR_STACK_BYTES / 8];
    let mut heap: Vec<u64> = Vec::new();
    let mut descriptor = stack.as_mut_ptr().cast::<c_void>();
    let mut capacity = DESCRIPTOR_STACK_BYTES;
    let mut needed = 0u32;
    if unsafe { GetKernelObjectSecurity(object, DACL_SECURITY_INFORMATION, descriptor, capacity as u32, &mut needed) } == 0 {
        let error = unsafe { GetLastError() };
        let needed = needed as usize;
        if error != INSUFFICIENT_BUFFER || needed <= capacity || needed > DESCRIPTOR_MAX_BYTES {
            return Err(error_for(error));
        }
        heap.resize(needed.div_ceil(8), 0);
        descriptor = heap.as_mut_ptr().cast();
        capacity = heap.len() * 8;
        let mut needed = 0u32;
        // A descriptor that grew between the two reads fails here, and the
        // invocation is refused instead of running unhardened.
        checked(unsafe { GetKernelObjectSecurity(object, DACL_SECURITY_INFORMATION, descriptor, capacity as u32, &mut needed) })?;
    }
    let (mut present, mut defaulted) = (0, 0);
    let mut old_dacl: *mut c_void = std::ptr::null_mut();
    checked(unsafe { GetSecurityDescriptorDacl(descriptor, &mut present, &mut old_dacl, &mut defaulted) })?;
    if present == 0 || old_dacl.is_null() {
        // No DACL, or a null one: the builder's null input.
        return unsafe { prepend_deny_acl(std::ptr::null_mut(), mask) };
    }
    // The ACL header and the size it declares must lie inside the buffer the
    // kernel filled, after the 20-byte self-relative descriptor header, at
    // the ACL's own alignment.
    const RELATIVE_HEADER_BYTES: usize = 20;
    let offset = (old_dacl as usize).checked_sub(descriptor as usize)
        .filter(|&offset| offset.is_multiple_of(4) && offset >= RELATIVE_HEADER_BYTES && offset <= capacity - 8);
    let Some(offset) = offset else {
        return Err(GuardError("existing DACL lies outside its security descriptor".into()));
    };
    let declared = usize::from(unsafe { old_dacl.cast::<u8>().add(2).cast::<u16>().read_unaligned() });
    if declared > capacity - offset {
        return Err(GuardError("existing DACL extends past its security descriptor".into()));
    }
    // `stack` and `heap` outlive this call, which copies the donor entries out.
    unsafe { prepend_deny_acl(old_dacl, mask) }
}

/// Replace the object's DACL with `acl` through the direct kernel call.
///
/// The descriptor names only the DACL: owner, group and SACL are untouched. A process or thread has no
/// parent container, so there are no inherited entries for the provider
/// library to merge, and the list the kernel stores is the list passed here.
/// The kernel validates the ACL before it applies it, so a malformed list
/// still fails closed.
pub(super) fn set_dacl(object: Handle, acl: &mut AclOut) -> Result<(), GuardError> {
    let mut descriptor = AbsoluteSecurityDescriptor {
        revision: 1,
        reserved: 0,
        control: 0x0004, // SE_DACL_PRESENT, absolute format
        owner: std::ptr::null_mut(),
        group: std::ptr::null_mut(),
        sacl: std::ptr::null_mut(),
        dacl: acl.as_mut_ptr(),
    };
    checked(unsafe { SetKernelObjectSecurity(object, DACL_SECURITY_INFORMATION,
        (&mut descriptor as *mut AbsoluteSecurityDescriptor).cast()) })
}

/// The input is null, or points to a live and readable kernel ACL in its entirety.
pub(super) unsafe fn prepend_deny_acl(old_dacl: *mut c_void, mask: u32) -> Result<AclOut, GuardError> {
    let (revision, allocated, old_count) = if old_dacl.is_null() {
        (ACL_REVISION as u8, 0, 0)
    } else {
        let header = unsafe { std::slice::from_raw_parts(old_dacl as *const u8, 8) };
        let allocated = usize::from(u16::from_le_bytes([header[2], header[3]]));
        if allocated < 8 {
            return Err(GuardError("existing DACL header is too short".into()));
        }
        (header[0], allocated, u16::from_le_bytes([header[4], header[5]]))
    };
    // Two deny ACEs, Everyone and SYSTEM (the two built-in
    // SIDs are the same 12-byte length each), plus the
    // OWNER RIGHTS allow ACE (mask 0) that governs the owner's
    // implicit rights. The guard's own user needs no deny ACE
    // of its own: every access token carries Everyone, so the
    // Everyone deny at this same mask already refuses the
    // guard's own user, a user ACE beside it denied nobody
    // the Everyone ACE did not.
    let deny_size = (8 + EVERYONE_SID.len()) + (8 + SYSTEM_SID.len()) + (8 + OWNER_RIGHTS_SID.len());
    // AclSize includes spare capacity. Query its occupied extent only when the
    // allocation is too large to copy with the new prefix.
    let max_donor = u16::MAX as usize - deny_size;
    let old_size = if allocated > max_donor {
        unsafe { compact_acl_size(old_dacl, allocated, old_count, max_donor)? }
    } else {
        allocated
    };
    let total = if old_dacl.is_null() { 8 + deny_size + (8 + EVERYONE_SID.len()) } else { old_size + deny_size };
    let mut out = AclOut::new(total);
    let acl = out.bytes_mut(total);
    if !old_dacl.is_null() {
        // The existing ACE bytes move straight from the fetched
        // descriptor into their place at the new ACL's tail,
        // one copy, no intermediate buffer, while the
        // descriptor that owns them is still alive.
        let at = 8 + deny_size;
        // This copy writes the tail range in full before any read of it.
        unsafe { std::ptr::copy_nonoverlapping((old_dacl as *const u8).add(8), (acl.as_mut_ptr() as *mut u8).add(at), old_size - 8) };
    }
    // The ACL is written byte by byte instead of through the
    // advapi32 formatting helpers (InitializeAcl and the
    // Add*Ace calls): those perform no kernel work, each one
    // appends a documented fixed-layout record to this same
    // buffer, and there were five of them per object. The
    // layout is the documented one, and this function's own
    // size arithmetic above already depends on it exactly:
    // an 8-byte header (revision, total size, ACE count) and,
    // per ACE, a header (type: 0 allowed, 1 denied; flags 0,
    // record size), the mask, and the SID bytes, in the order
    // the helper calls appended them: Everyone deny, SYSTEM
    // deny, OWNER RIGHTS allow, then the existing
    // ACEs (already copied to the tail) or, for a null DACL,
    // the Everyone GENERIC_ALL allow that stands in for them. The
    // validation the helpers performed is not lost: every SID
    // here is kernel-supplied or a compile-time constant, and
    // the kernel validates the finished DACL before applying
    // it, so a malformed result still fails closed.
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
    acl[0].write(revision);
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

/// Return the whole header and ACE region after Windows accounts for all bytes in the donor.
#[cold]
unsafe fn compact_acl_size(acl: *mut c_void, allocated: usize, count: u16, max_donor: usize) -> Result<usize, GuardError> {
    const ACL_SIZE_INFORMATION: i32 = 2;
    let mut size = AclSize::default();
    checked(unsafe { GetAclInformation(acl, (&mut size as *mut AclSize).cast(),
        std::mem::size_of::<AclSize>() as u32, ACL_SIZE_INFORMATION) })?;
    let used = size.used as usize;
    if size.entries != u32::from(count) || !(8..=allocated).contains(&used)
        || !used.is_multiple_of(4) || size.free as usize != allocated - used {
        return Err(GuardError("inconsistent existing DACL size information".into()));
    }
    if used > max_donor {
        return Err(GuardError("hardened DACL would exceed the ACL size limit".into()));
    }
    Ok(used)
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
    // fetching it again between the two would gain nothing, as the value
    // is this process's own constant handle.
    let process = unsafe { GetCurrentProcess() };
    let mut process_acl = deny_acl(process, process_mask)?;
    set_dacl(process, &mut process_acl)?;
    harden_thread(unsafe { GetCurrentThread() })
}

fn harden_thread(thread: Handle) -> Result<(), GuardError> {
    let mut thread_acl = deny_acl(thread, THREAD_DENY_MASK)?;
    set_dacl(thread, &mut thread_acl)
}
