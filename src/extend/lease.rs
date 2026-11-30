// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Peter Shiller

//! A per-call lifetime byte and the server's retained read-only view.

use crate::sys::windows::{
    error_for, os_error, raw_handle, wide, Bool, FreeLibrary, GetCurrentProcess, GetLastError,
    GetProcAddress, GetSecurityInfo, Handle, LoadLibraryExW, LocalFree,
    DACL_SECURITY_INFORMATION, LOAD_LIBRARY_SEARCH_SYSTEM32,
};
use super::descriptor::{current_user_sid, security_descriptor, sid_text};
use crate::sys::windows::{secure_random_16, INVALID_HANDLE, SecurityAttributes, SetLastError};
#[cfg(test)]
use crate::sys::windows::{CreateEventW, SetEvent};
use crate::GuardError;
use std::ffi::c_void;
use std::mem::{size_of, MaybeUninit};
use std::os::windows::io::{FromRawHandle, OwnedHandle};
use std::ptr::{null_mut, NonNull};
use std::sync::atomic::{fence, AtomicU8, Ordering};
use std::sync::OnceLock;

const NAME_PREFIX: &[u8] = b"Local\\process-tree-guard-call-";
const NAME_LEN: usize = NAME_PREFIX.len() + 32 + 1;
const STATE_BYTES: usize = 1;
const RETIRED: u8 = 0;
const LIVE: u8 = 1;

const ERROR_ALREADY_EXISTS: u32 = 183;
const FILE_MAP_WRITE: u32 = 0x0002;
const FILE_MAP_READ: u32 = 0x0004;
const SECTION_READER: u32 = FILE_MAP_READ | 0x0002_0000; // READ_CONTROL
const OWNER_RIGHTS_DENY: u32 = 0x000c_0000; // WRITE_DAC | WRITE_OWNER
const PAGE_READONLY: u32 = 0x02;
const PAGE_READWRITE: u32 = 0x04;
const MEM_COMMIT: u32 = 0x1000;
const MEM_MAPPED: u32 = 0x40000;
const MEMORY_REGION_INFO: i32 = 0;
const MAPPED_PAGE_FILE: u32 = 1 << 3;

// Windows SDK memoryapi.h and winnt.h. The _WIN64-only partition field is
// present on both x64 and ARM64. The memory-region flag is MappedPageFile.
#[repr(C)]
struct MemoryRegion {
    allocation_base: *mut c_void,
    allocation_protect: u32,
    region_flags: u32,
    region_size: usize,
    commit_size: usize,
}

#[repr(C)]
struct MemoryBasic {
    base_address: *mut c_void,
    allocation_base: *mut c_void,
    allocation_protect: u32,
    #[cfg(target_pointer_width = "64")]
    partition_id: u16,
    region_size: usize,
    state: u32,
    protect: u32,
    kind: u32,
}

#[cfg(target_pointer_width = "32")]
const _: () = assert!(size_of::<MemoryRegion>() == 20 && size_of::<MemoryBasic>() == 28);
#[cfg(target_pointer_width = "64")]
const _: () = assert!(size_of::<MemoryRegion>() == 32 && size_of::<MemoryBasic>() == 48);
const _: () = assert!(size_of::<AtomicU8>() == STATE_BYTES && std::mem::align_of::<AtomicU8>() == 1);

type QueryRegion = unsafe extern "system" fn(
    Handle, *const c_void, i32, *mut MemoryRegion, usize, *mut usize,
) -> Bool;

#[cfg(test)]
#[link(name = "kernel32")]
extern "system" {
    fn OpenEventW(access: u32, inherit: Bool, name: *const u16) -> Handle;
}

type CreateMapping = unsafe extern "system" fn(Handle, *const SecurityAttributes, u32, u32, u32, *const u16) -> Handle;
type OpenMapping = unsafe extern "system" fn(u32, Bool, *const u16) -> Handle;
type MapView = unsafe extern "system" fn(Handle, u32, u32, u32, usize) -> *mut c_void;
type UnmapView = unsafe extern "system" fn(*const c_void) -> Bool;
type QueryPage = unsafe extern "system" fn(*const c_void, *mut MemoryBasic, usize) -> usize;

struct MappingApi {
    create: CreateMapping,
    open: OpenMapping,
    map: MapView,
    unmap: UnmapView,
    query: QueryPage,
}

fn bind_system<T>(name: &str, bind: impl FnOnce(Handle) -> Result<T, u32>) -> Result<T, u32> {
    let name = wide(name);
    let module = unsafe { LoadLibraryExW(name.as_ptr(), null_mut(), LOAD_LIBRARY_SEARCH_SYSTEM32) };
    if module.is_null() {
        return Err(unsafe { GetLastError() });
    }
    let result = bind(module);
    if result.is_err() {
        unsafe { FreeLibrary(module) };
    }
    // A successful binding retains the system module for these pointers.
    result
}

fn symbol(module: Handle, name: &std::ffi::CStr) -> Result<*const c_void, u32> {
    let address = unsafe { GetProcAddress(module, name.as_ptr().cast()) };
    if address.is_null() { Err(unsafe { GetLastError() }) } else { Ok(address) }
}

fn mapping_api() -> Result<&'static MappingApi, GuardError> {
    static API: OnceLock<Result<MappingApi, u32>> = OnceLock::new();
    API.get_or_init(|| bind_system("kernel32.dll", |module| unsafe {
        Ok(MappingApi {
            create: std::mem::transmute::<*const c_void, CreateMapping>(symbol(module, c"CreateFileMappingW")?),
            open: std::mem::transmute::<*const c_void, OpenMapping>(symbol(module, c"OpenFileMappingW")?),
            map: std::mem::transmute::<*const c_void, MapView>(symbol(module, c"MapViewOfFile")?),
            unmap: std::mem::transmute::<*const c_void, UnmapView>(symbol(module, c"UnmapViewOfFile")?),
            query: std::mem::transmute::<*const c_void, QueryPage>(symbol(module, c"VirtualQuery")?),
        })
    })).as_ref().map_err(|&error| error_for(error))
}

type DescriptorControl = unsafe extern "system" fn(*mut c_void, *mut u16, *mut u32) -> Bool;
type QueryAcl = unsafe extern "system" fn(*mut c_void, *mut c_void, u32, i32) -> Bool;
type GetAce = unsafe extern "system" fn(*mut c_void, u32, *mut *mut c_void) -> Bool;

struct SecurityApi {
    control: DescriptorControl,
    acl: QueryAcl,
    ace: GetAce,
}

fn security_api() -> Result<&'static SecurityApi, GuardError> {
    static API: OnceLock<Result<SecurityApi, u32>> = OnceLock::new();
    API.get_or_init(|| bind_system("advapi32.dll", |module| unsafe {
        Ok(SecurityApi {
            control: std::mem::transmute::<*const c_void, DescriptorControl>(symbol(module, c"GetSecurityDescriptorControl")?),
            acl: std::mem::transmute::<*const c_void, QueryAcl>(symbol(module, c"GetAclInformation")?),
            ace: std::mem::transmute::<*const c_void, GetAce>(symbol(module, c"GetAce")?),
        })
    })).as_ref().map_err(|&error| error_for(error))
}

fn region_query() -> Result<QueryRegion, u32> {
    static QUERY: OnceLock<Result<QueryRegion, u32>> = OnceLock::new();
    *QUERY.get_or_init(|| unsafe {
        let name = wide("api-ms-win-core-memory-l1-1-4.dll");
        let module = LoadLibraryExW(name.as_ptr(), null_mut(), LOAD_LIBRARY_SEARCH_SYSTEM32);
        if module.is_null() {
            return Err(GetLastError());
        }
        let address = GetProcAddress(module, c"QueryVirtualMemoryInformation".as_ptr().cast());
        if address.is_null() {
            let error = GetLastError();
            FreeLibrary(module);
            return Err(error);
        }
        // Retain this one system module reference for the function pointer.
        Ok(std::mem::transmute::<*const c_void, QueryRegion>(address))
    })
}

fn mapping_name(nonce: [u8; 16]) -> [u16; NAME_LEN] {
    const HEX: &[u8; 16] = b"0123456789abcdef";
    let mut name = [0; NAME_LEN];
    for (unit, byte) in name.iter_mut().zip(NAME_PREFIX) {
        *unit = u16::from(*byte);
    }
    for (pair, byte) in name[NAME_PREFIX.len()..NAME_LEN - 1].chunks_exact_mut(2).zip(nonce) {
        pair[0] = u16::from(HEX[(byte >> 4) as usize]);
        pair[1] = u16::from(HEX[(byte & 15) as usize]);
    }
    name
}

fn section_policy(sid: &str) -> String {
    // OWNER RIGHTS prevents an independent same-user open from gaining
    // implicit DACL write access. The owner is explicit even when elevated.
    format!("O:{sid}D:P(D;;0x{OWNER_RIGHTS_DENY:08x};;;S-1-3-4)(A;;0x{SECTION_READER:08x};;;{sid})")
}

fn create_section(nonce: [u8; 16], backing: Handle, protection: u32, policy: &str) -> Result<OwnedHandle, GuardError> {
    let api = mapping_api()?;
    let descriptor = security_descriptor(policy)?;
    let attributes = SecurityAttributes {
        length: size_of::<SecurityAttributes>() as u32,
        descriptor,
        inherit: 0,
    };
    let name = mapping_name(nonce);
    unsafe {
        SetLastError(0);
        let handle = (api.create)(backing, &attributes, protection, 0, STATE_BYTES as u32, name.as_ptr());
        let error = GetLastError();
        LocalFree(descriptor);
        if handle.is_null() {
            return Err(error_for(error));
        }
        let owned = OwnedHandle::from_raw_handle(handle);
        if error == ERROR_ALREADY_EXISTS {
            return Err(GuardError("extension lease name already exists".into()));
        }
        Ok(owned)
    }
}

fn open_section(api: &MappingApi, nonce: [u8; 16]) -> Result<OwnedHandle, GuardError> {
    let name = mapping_name(nonce);
    let handle = unsafe { (api.open)(SECTION_READER, 0, name.as_ptr()) };
    if handle.is_null() {
        return Err(os_error());
    }
    Ok(unsafe { OwnedHandle::from_raw_handle(handle) })
}

struct LocalDescriptor(NonNull<c_void>);

impl Drop for LocalDescriptor {
    fn drop(&mut self) {
        unsafe { LocalFree(self.0.as_ptr()) };
    }
}

#[repr(C)]
struct AclSize {
    entries: u32,
    used: u32,
    free: u32,
}

fn validate_section_security(section: &OwnedHandle, expected_sid: &str) -> Result<(), GuardError> {
    const SE_KERNEL_OBJECT: i32 = 6;
    const OWNER_SECURITY_INFORMATION: u32 = 1;
    const DACL_PRESENT: u16 = 0x0004;
    const DACL_DEFAULTED: u16 = 0x0008;
    const DACL_PROTECTED: u16 = 0x1000;
    const ACL_SIZE_INFORMATION: i32 = 2;
    let (mut owner, mut acl, mut descriptor) = (null_mut(), null_mut(), null_mut());
    let status = unsafe { GetSecurityInfo(raw_handle(section), SE_KERNEL_OBJECT,
        OWNER_SECURITY_INFORMATION | DACL_SECURITY_INFORMATION, &mut owner, null_mut(),
        &mut acl, null_mut(), &mut descriptor) };
    if status != 0 { return Err(error_for(status)); }
    let descriptor = LocalDescriptor(NonNull::new(descriptor)
        .ok_or_else(|| GuardError("extension lease has no security descriptor".into()))?);

    // The owner and ACL pointers from GetSecurityInfo borrow this one
    // native descriptor. Neither may escape this validation.
    if owner.is_null() || sid_text(owner)? != expected_sid {
        return Err(GuardError("extension lease owner does not match the original caller's user".into()));
    }
    let invalid_acl = || GuardError("extension lease does not have its required protected DACL".into());
    if acl.is_null() { return Err(invalid_acl()); }
    let api = security_api()?;
    let (mut control, mut revision) = (0, 0);
    if unsafe { (api.control)(descriptor.0.as_ptr(), &mut control, &mut revision) } == 0 {
        return Err(os_error());
    }
    if revision != 1 || control & (DACL_PRESENT | DACL_DEFAULTED | DACL_PROTECTED) != (DACL_PRESENT | DACL_PROTECTED) {
        return Err(invalid_acl());
    }

    let mut size = AclSize { entries: 0, used: 0, free: 0 };
    if unsafe { (api.acl)(acl, (&mut size as *mut AclSize).cast(), size_of::<AclSize>() as u32, ACL_SIZE_INFORMATION) } == 0 {
        return Err(os_error());
    }
    if size.entries != 2 || size.used < 8 || size.free != 0 {
        return Err(invalid_acl());
    }
    // ACL_REVISION 2 for ordinary allow/deny ACEs. The native size query
    // established the extent before any ACE header or SID is inspected.
    if unsafe { *acl.cast::<u8>() } != 2 {
        return Err(invalid_acl());
    }
    let mut next = 8;
    for (index, (kind, mask, sid)) in [(1, OWNER_RIGHTS_DENY, "S-1-3-4"), (0, SECTION_READER, expected_sid)].into_iter().enumerate() {
        let mut ace = null_mut();
        if unsafe { (api.ace)(acl, index as u32, &mut ace) } == 0 {
            return Err(os_error());
        }
        next = checked_ace_end(acl, ace, next, size.used as usize, kind, mask, sid)
            .ok_or_else(invalid_acl)?;
    }
    if next != size.used as usize { return Err(invalid_acl()); }
    Ok(())
}

fn checked_ace_end(acl: *mut c_void, ace: *mut c_void, start: usize, used: usize,
    kind: u8, mask: u32, expected_sid: &str) -> Option<usize> {
    const ACE_PREFIX: usize = 16; // header, mask and fixed SID header
    if ace.is_null() || (ace as usize).checked_sub(acl as usize)? != start
        || start.checked_add(ACE_PREFIX)? > used {
        return None;
    }
    // Read only the native header until the ACE is known to have this
    // ordinary layout and a complete fixed-size prefix.
    let header = unsafe { *ace.cast::<[u8; 4]>() };
    let bytes = usize::from(u16::from_le_bytes([header[2], header[3]]));
    let end = start.checked_add(bytes)?;
    if header[0] != kind || header[1] != 0 || bytes < ACE_PREFIX || end > used {
        return None;
    }
    let ace = ace.cast::<u8>();
    let rights = unsafe { *ace.add(4).cast::<[u8; 4]>() };
    let sid_header = unsafe { *ace.add(8).cast::<[u8; 8]>() };
    let subauthorities = usize::from(sid_header[1]);
    if rights != mask.to_le_bytes() || sid_header[0] != 1
        || subauthorities > 15 || bytes != ACE_PREFIX + 4 * subauthorities {
        return None;
    }
    let sid = unsafe { ace.add(8).cast() };
    (sid_text(sid).ok()?.as_str() == expected_sid).then_some(end)
}

struct View {
    address: NonNull<c_void>,
    api: &'static MappingApi,
    // Keep the exact section handle as well as the view. The name cannot be
    // reused while a peer may still open this original.
    _section: OwnedHandle,
}

impl View {
    fn map(api: &'static MappingApi, section: OwnedHandle, access: u32) -> Result<Self, GuardError> {
        let address = unsafe { (api.map)(raw_handle(&section), access, 0, 0, STATE_BYTES) };
        let address = NonNull::new(address).ok_or_else(os_error)?;
        Ok(Self { address, api, _section: section })
    }

    fn validate_reader(&self) -> Result<(), GuardError> {
        let address = self.address.as_ptr();
        let query = region_query().map_err(error_for)?;
        let mut region = MaybeUninit::<MemoryRegion>::zeroed();
        let mut bytes = 0;
        let ok = unsafe { query(GetCurrentProcess(), address, MEMORY_REGION_INFO, region.as_mut_ptr(), size_of::<MemoryRegion>(), &mut bytes) };
        if ok == 0 {
            return Err(os_error());
        }
        if bytes != size_of::<MemoryRegion>() {
            return Err(GuardError("unexpected extension lease region ABI".into()));
        }
        let region = unsafe { region.assume_init() };
        if region.allocation_base != address || region.region_size < STATE_BYTES
            || region.region_flags != MAPPED_PAGE_FILE
            || !matches!(region.allocation_protect, PAGE_READONLY | PAGE_READWRITE)
        {
            return Err(GuardError("extension lease is not a plain pagefile-backed view".into()));
        }

        let mut basic = MaybeUninit::<MemoryBasic>::zeroed();
        let bytes = unsafe { (self.api.query)(address, basic.as_mut_ptr(), size_of::<MemoryBasic>()) };
        if bytes == 0 {
            return Err(os_error());
        }
        if bytes != size_of::<MemoryBasic>() {
            return Err(GuardError("unexpected extension lease page ABI".into()));
        }
        let basic = unsafe { basic.assume_init() };
        if basic.base_address != address || basic.allocation_base != address
            || basic.region_size < STATE_BYTES || basic.state != MEM_COMMIT
            || basic.kind != MEM_MAPPED || basic.protect != PAGE_READONLY
            || !matches!(basic.allocation_protect, PAGE_READONLY | PAGE_READWRITE)
        {
            return Err(GuardError("extension lease has no committed read-only byte".into()));
        }
        Ok(())
    }
}

impl Drop for View {
    fn drop(&mut self) {
        unsafe { (self.api.unmap)(self.address.as_ptr()) };
    }
}

pub(crate) struct ClientLease {
    nonce: [u8; 16],
    view: View,
}

// Moving the unique owner leaves the mapped atomic byte at its native address.
unsafe impl Send for ClientLease {}

impl ClientLease {
    pub(super) fn new() -> Result<Self, GuardError> {
        let mut nonce = [0; 16];
        secure_random_16(&mut nonce)?;
        Self::create(nonce)
    }

    fn create(nonce: [u8; 16]) -> Result<Self, GuardError> {
        let policy = section_policy(&current_user_sid()?);
        let view = View::map(mapping_api()?, create_section(nonce, INVALID_HANDLE, PAGE_READWRITE, &policy)?, FILE_MAP_WRITE)?;
        let lease = Self { nonce, view };
        lease.store(LIVE);
        Ok(lease)
    }

    pub(super) fn nonce(&self) -> [u8; 16] { self.nonce }

    fn store(&self, state: u8) {
        // The new pagefile section contains an initialized, aligned byte.
        // This view was mapped writable and remains owned here.
        let byte = unsafe { self.view.address.cast::<AtomicU8>().as_ref() };
        byte.store(state, Ordering::Release);
    }

    /// May be called before handing the exact section to retained custody.
    /// After initialization the only public transition is retirement.
    pub(super) fn retire(&self) {
        self.store(RETIRED);
    }
}

impl Drop for ClientLease {
    fn drop(&mut self) {
        self.retire();
    }
}

pub(super) struct ServerLease {
    view: View,
    observed: AtomicU8,
}

// This owner can move between workers. Its validated mapping stays read-only,
// it exposes only atomic byte reads and the atomic latch, and the last owner
// unmaps it after every reader has stopped borrowing it.
unsafe impl Send for ServerLease {}
unsafe impl Sync for ServerLease {}

impl ServerLease {
    pub(super) fn open(nonce: [u8; 16], expected_sid: &str) -> Result<Self, GuardError> {
        let api = mapping_api()?;
        let section = open_section(api, nonce)?;
        // This checks the security on the exact mapped object. The original
        // authenticated caller provides the capability nonce and keeps its
        // creator handle. Matching an owner SID does not identify a creator PID.
        validate_section_security(&section, expected_sid)?;
        let view = View::map(api, section, FILE_MAP_READ)?;
        view.validate_reader()?;
        Ok(Self { view, observed: AtomicU8::new(LIVE) })
    }

    #[cfg(test)]
    pub(super) fn open_local_for_test(nonce: [u8; 16]) -> Result<Self, GuardError> {
        Self::open(nonce, &current_user_sid()?)
    }

    fn load_state(&self) -> u8 {
        // This view was validated and is still owned. Only the documented
        // small Relaxed load is allowed on its read-only page. The fence
        // supplies acquisition. Neither view accesses mixed widths.
        let byte = unsafe { self.view.address.cast::<AtomicU8>().as_ref() };
        let state = byte.load(Ordering::Relaxed);
        fence(Ordering::Acquire);
        state
    }

    fn observe(&self) -> u8 {
        let previous = self.observed.load(Ordering::Acquire);
        if previous != LIVE { return previous; }
        let state = self.load_state();
        if state != LIVE {
            let _ = self.observed.compare_exchange(LIVE, state, Ordering::AcqRel, Ordering::Acquire);
        }
        self.observed.load(Ordering::Acquire)
    }

    pub(super) fn is_live(&self) -> bool { self.observe() == LIVE }

    pub(super) fn retirement_observed(&self) -> bool { self.observe() == RETIRED }
}

// These helpers add one observation to the existing exact-test child.
// They are not used by the pipe client or hold ledger.
#[cfg(test)]
pub(super) const IPC_NONCE_ENV: &str = "PTG_UNIT_LEASE_IPC_NONCE";

#[cfg(test)]
pub(super) struct IpcWitness {
    caller: ClientLease,
    ready: OwnedHandle,
    nonce_text: String,
}

#[cfg(test)]
fn ipc_ready_name(nonce: &str) -> Vec<u16> {
    wide(&format!("Local\\process-tree-guard-call-ready-{nonce}"))
}

#[cfg(test)]
pub(super) fn query_available_for_test() -> Result<bool, GuardError> {
    const ERROR_MOD_NOT_FOUND: u32 = 126;
    const ERROR_PROC_NOT_FOUND: u32 = 127;
    match region_query() {
        Ok(_) => Ok(true),
        Err(ERROR_MOD_NOT_FOUND | ERROR_PROC_NOT_FOUND) => Ok(false),
        Err(error) => Err(error_for(error)),
    }
}

#[cfg(test)]
impl IpcWitness {
    pub(super) fn new() -> Result<Option<Self>, GuardError> {
        if !query_available_for_test()? { return Ok(None); }
        let caller = ClientLease::new()?;
        let name = mapping_name(caller.nonce());
        let nonce_text = String::from_utf16(&name[NAME_PREFIX.len()..NAME_LEN - 1])
            .expect("mapping nonce is ASCII");
        let event_name = ipc_ready_name(&nonce_text);
        let ready = unsafe {
            SetLastError(0);
            let handle = CreateEventW(null_mut(), 1, 0, event_name.as_ptr());
            let error = GetLastError();
            if handle.is_null() { return Err(error_for(error)); }
            let event = OwnedHandle::from_raw_handle(handle);
            if error == ERROR_ALREADY_EXISTS {
                return Err(GuardError("extension lease test readiness event already exists".into()));
            }
            event
        };
        Ok(Some(Self { caller, ready, nonce_text }))
    }

    pub(super) fn nonce_text(&self) -> &str { &self.nonce_text }

    pub(super) fn ready(&self) -> Handle { raw_handle(&self.ready) }

    pub(super) fn retire(self) {
        // Drop retires and unmaps the writer. The child retains its own view.
        drop(self.caller);
    }
}

#[cfg(test)]
pub(super) fn observe_ipc_retirement(nonce_text: &str, deadline: u64) {
    const EVENT_MODIFY_STATE: u32 = 0x0002;
    assert!(nonce_text.len() == 32 && nonce_text.bytes().all(|byte| matches!(byte, b'0'..=b'9' | b'a'..=b'f')),
        "strict lease test nonce");
    let mut nonce = [0; 16];
    for (index, byte) in nonce.iter_mut().enumerate() {
        *byte = u8::from_str_radix(&nonce_text[2 * index..2 * index + 2], 16).expect("hex nonce byte");
    }

    let lease = ServerLease::open_local_for_test(nonce).expect("child opens the original read-only lease");
    assert!(lease.is_live(), "child observes the published live byte before readiness");
    let name = ipc_ready_name(nonce_text);
    let ready = unsafe { OpenEventW(EVENT_MODIFY_STATE, 0, name.as_ptr()) };
    assert!(!ready.is_null(), "open original readiness event: {}", os_error());
    let ready = unsafe { OwnedHandle::from_raw_handle(ready) };
    assert_ne!(unsafe { SetEvent(raw_handle(&ready)) }, 0, "signal original readiness event");
    while lease.is_live() {
        assert!(super::tick() < deadline, "child view did not observe retirement before its deadline");
        std::thread::sleep(std::time::Duration::from_millis(10));
    }
    assert!(super::tick() < deadline, "retirement was observed before the child deadline");
    assert_eq!(lease.load_state(), RETIRED, "child observes retirement on the same mapped byte");
    assert!(!lease.is_live(), "child retains its retired observation");
}

#[test]
fn lease_retirement_is_observed_and_latched_on_the_original_read_only_view() {
    let caller = ClientLease::new().expect("create local lease");
    let peer = ServerLease::open_local_for_test(caller.nonce()).expect("open exact original read-only view");
    let other = ClientLease::new().expect("create independent local lease");
    let other_peer = ServerLease::open_local_for_test(other.nonce()).expect("open independent read-only view");

    assert!(peer.is_live() && other_peer.is_live());
    caller.retire();
    assert!(!peer.is_live());
    assert!(other_peer.is_live(), "retiring one call does not retire another");

    // A cooperative caller never does this. The observer's retired latch
    // still must not accept a later live byte on the original view.
    caller.store(LIVE);
    assert!(!peer.is_live());

    let nonce = caller.nonce();
    drop(caller);
    let late = ServerLease::open_local_for_test(nonce).expect("the original peer retained its kernel section");
    assert!(!late.is_live(), "Drop retires before unmapping");
    let invalid = ClientLease::new().expect("create invalid-state test lease");
    let invalid_peer = ServerLease::open_local_for_test(invalid.nonce()).expect("open invalid-state test lease");
    invalid.store(2);
    assert!(!invalid_peer.is_live(), "unknown state cannot supply authority");

    drop(other);
    assert!(!other_peer.is_live(), "the independent call retires on its own Drop");
}

#[test]
fn lease_name_collision_and_same_user_write_opens_are_refused() {
    const ERROR_ACCESS_DENIED: u32 = 5;
    const WRITE_DAC: u32 = 0x00040000;
    const WRITE_OWNER: u32 = 0x00080000;
    let caller = ClientLease::new().expect("create local lease");
    let peer = ServerLease::open_local_for_test(caller.nonce()).expect("open exact original read-only view");
    assert!(ClientLease::create(caller.nonce()).is_err(), "never accept an existing name");

    let wrong_user = ServerLease::open(caller.nonce(), "S-1-1-0").err()
        .expect("the same readable section is refused for a different expected caller owner");
    assert!(wrong_user.message().contains("owner does not match"), "{wrong_user}");
    let mut wrong_nonce = [0; 16];
    secure_random_16(&mut wrong_nonce).expect("choose another section name");
    let sid = current_user_sid().expect("this user's SID");
    let policy = format!("{}(A;;0x4;;;WD)", section_policy(&sid));
    let _section = create_section(wrong_nonce, INVALID_HANDLE, PAGE_READWRITE, &policy)
        .expect("create a distinct readable section with an extra ACE");
    let wrong_acl = ServerLease::open(wrong_nonce, &sid).err().expect("refuse the extra ACE");
    assert!(wrong_acl.message().contains("required protected DACL"), "{wrong_acl}");
    let name = mapping_name(caller.nonce());
    for rights in [FILE_MAP_WRITE, WRITE_DAC, WRITE_OWNER] {
        let handle = unsafe { (mapping_api().expect("bind mapping APIs").open)(rights, 0, name.as_ptr()) };
        let error = unsafe { GetLastError() };
        if !handle.is_null() {
            drop(unsafe { OwnedHandle::from_raw_handle(handle) });
        }
        assert!(handle.is_null(), "unexpected access: {rights:#x}");
        assert_eq!(error, ERROR_ACCESS_DENIED, "rights {rights:#x}");
    }
    assert!(peer.is_live(), "failed creation and opens left the original untouched");
}

#[test]
fn lease_server_refuses_a_file_backed_read_only_view() {
    let dir = crate::test_temp::fresh_dir("ptg-lease");
    let path = dir.join("backing");
    let file = std::fs::OpenOptions::new().read(true).write(true).create_new(true)
        .open(&path).expect("make owned test backing");
    file.set_len(STATE_BYTES as u64).expect("size test backing");
    let mut nonce = [0; 16];
    secure_random_16(&mut nonce).expect("choose unique test mapping");
    let policy = section_policy(&current_user_sid().expect("this user's SID"));
    let section = create_section(nonce, raw_handle(&file), PAGE_READONLY, &policy).expect("make file-backed section");
    let error = ServerLease::open_local_for_test(nonce).err();
    drop(section);
    drop(file);
    std::fs::remove_file(&path).expect("remove owned test backing");
    std::fs::remove_dir(&dir).expect("remove owned test directory");
    let error = error.expect("the server must reject a file-backed view");
    assert!(error.message().contains("not a plain pagefile-backed view"), "{error}");
}
