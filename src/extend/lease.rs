// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Peter Shiller

//! The Windows per-call lifetime primitive. The pipe and hold ledger do not use it yet.

use super::descriptor::{current_user_sid, security_descriptor};
use crate::sys::windows::{
    error_for, os_error, raw_handle, secure_random_16, wide, Bool, CreateEventW, FreeLibrary, GetCurrentProcess,
    GetLastError, GetProcAddress, Handle, INVALID_HANDLE, LoadLibraryExW, LocalFree,
    LOAD_LIBRARY_SEARCH_SYSTEM32, SecurityAttributes, SetEvent, SetLastError,
};
use crate::GuardError;
use std::ffi::c_void;
use std::mem::{size_of, MaybeUninit};
use std::os::windows::io::{FromRawHandle, OwnedHandle};
use std::ptr::{null_mut, NonNull};
use std::sync::atomic::{fence, AtomicBool, AtomicU8, Ordering};
use std::sync::OnceLock;

const NAME_PREFIX: &[u8] = b"Local\\process-tree-guard-call-";
const NAME_LEN: usize = NAME_PREFIX.len() + 32 + 1;
const STATE_BYTES: usize = 1;
const RETIRED: u8 = 0;
const LIVE: u8 = 1;

const ERROR_ALREADY_EXISTS: u32 = 183;
const FILE_MAP_WRITE: u32 = 0x0002;
const FILE_MAP_READ: u32 = 0x0004;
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

#[link(name = "kernel32")]
extern "system" {
    fn CreateFileMappingW(file: Handle, attributes: *const SecurityAttributes, protect: u32, high: u32, low: u32, name: *const u16) -> Handle;
    fn OpenFileMappingW(access: u32, inherit: Bool, name: *const u16) -> Handle;
    fn MapViewOfFile(mapping: Handle, access: u32, high_offset: u32, low_offset: u32, bytes: usize) -> *mut c_void;
    fn UnmapViewOfFile(address: *const c_void) -> Bool;
    fn OpenEventW(access: u32, inherit: Bool, name: *const u16) -> Handle;
    fn VirtualQuery(address: *const c_void, info: *mut MemoryBasic, bytes: usize) -> usize;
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

fn create_section(nonce: [u8; 16], backing: Handle, protection: u32) -> Result<OwnedHandle, GuardError> {
    let sid = current_user_sid()?;
    // Match the channel's current user policy. OWNER RIGHTS prevents an
    // independent same-user open from gaining implicit DACL write access.
    let descriptor = security_descriptor(&format!("D:P(D;;0x000c0000;;;S-1-3-4)(A;;0x4;;;{sid})"))?;
    let attributes = SecurityAttributes {
        length: size_of::<SecurityAttributes>() as u32,
        descriptor,
        inherit: 0,
    };
    let name = mapping_name(nonce);
    unsafe {
        SetLastError(0);
        let handle = CreateFileMappingW(backing, &attributes, protection, 0, STATE_BYTES as u32, name.as_ptr());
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

fn open_section(nonce: [u8; 16]) -> Result<OwnedHandle, GuardError> {
    let name = mapping_name(nonce);
    let handle = unsafe { OpenFileMappingW(FILE_MAP_READ, 0, name.as_ptr()) };
    if handle.is_null() {
        return Err(os_error());
    }
    Ok(unsafe { OwnedHandle::from_raw_handle(handle) })
}

struct View {
    address: NonNull<c_void>,
    // Keep the exact section handle as well as the view. The name cannot be
    // reused while a peer may still open this original.
    _section: OwnedHandle,
}

impl View {
    fn map(section: OwnedHandle, access: u32) -> Result<Self, GuardError> {
        let address = unsafe { MapViewOfFile(raw_handle(&section), access, 0, 0, STATE_BYTES) };
        let address = NonNull::new(address).ok_or_else(os_error)?;
        Ok(Self { address, _section: section })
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
        let bytes = unsafe { VirtualQuery(address, basic.as_mut_ptr(), size_of::<MemoryBasic>()) };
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
        unsafe { UnmapViewOfFile(self.address.as_ptr()) };
    }
}

pub(super) struct ClientLease {
    nonce: [u8; 16],
    view: View,
}

impl ClientLease {
    pub(super) fn new() -> Result<Self, GuardError> {
        let mut nonce = [0; 16];
        secure_random_16(&mut nonce)?;
        Self::create(nonce)
    }

    fn create(nonce: [u8; 16]) -> Result<Self, GuardError> {
        let view = View::map(create_section(nonce, INVALID_HANDLE, PAGE_READWRITE)?, FILE_MAP_WRITE)?;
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
    retired: AtomicBool,
}

impl ServerLease {
    pub(super) fn open(nonce: [u8; 16]) -> Result<Self, GuardError> {
        let view = View::map(open_section(nonce)?, FILE_MAP_READ)?;
        view.validate_reader()?;
        Ok(Self { view, retired: AtomicBool::new(false) })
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

    pub(super) fn is_live(&self) -> bool {
        if self.retired.load(Ordering::Acquire) {
            return false;
        }
        if self.load_state() != LIVE {
            self.retired.store(true, Ordering::Release);
            return false;
        }
        !self.retired.load(Ordering::Acquire)
    }
}

// These helpers add one observation to the existing exact-test child.
// They are not used by the pipe client or hold ledger.
pub(super) const IPC_NONCE_ENV: &str = "PTG_UNIT_LEASE_IPC_NONCE";

pub(super) struct IpcWitness {
    caller: ClientLease,
    ready: OwnedHandle,
    nonce_text: String,
}

fn ipc_ready_name(nonce: &str) -> Vec<u16> {
    wide(&format!("Local\\process-tree-guard-call-ready-{nonce}"))
}

impl IpcWitness {
    pub(super) fn new() -> Result<Option<Self>, GuardError> {
        const ERROR_MOD_NOT_FOUND: u32 = 126;
        const ERROR_PROC_NOT_FOUND: u32 = 127;
        match region_query() {
            Ok(_) => {}
            Err(ERROR_MOD_NOT_FOUND | ERROR_PROC_NOT_FOUND) => return Ok(None),
            Err(error) => return Err(error_for(error)),
        }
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

pub(super) fn observe_ipc_retirement(nonce_text: &str, deadline: u64) {
    const EVENT_MODIFY_STATE: u32 = 0x0002;
    assert!(nonce_text.len() == 32 && nonce_text.bytes().all(|byte| matches!(byte, b'0'..=b'9' | b'a'..=b'f')),
        "strict lease test nonce");
    let mut nonce = [0; 16];
    for (index, byte) in nonce.iter_mut().enumerate() {
        *byte = u8::from_str_radix(&nonce_text[2 * index..2 * index + 2], 16).expect("hex nonce byte");
    }

    let lease = ServerLease::open(nonce).expect("child opens the original read-only lease");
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
    let peer = ServerLease::open(caller.nonce()).expect("open exact original read-only view");
    let other = ClientLease::new().expect("create independent local lease");
    let other_peer = ServerLease::open(other.nonce()).expect("open independent read-only view");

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
    let late = ServerLease::open(nonce).expect("the original peer retained its kernel section");
    assert!(!late.is_live(), "Drop retires before unmapping");
    let invalid = ClientLease::new().expect("create invalid-state test lease");
    let invalid_peer = ServerLease::open(invalid.nonce()).expect("open invalid-state test lease");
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
    let peer = ServerLease::open(caller.nonce()).expect("open exact original read-only view");
    assert!(ClientLease::create(caller.nonce()).is_err(), "never accept an existing name");
    let name = mapping_name(caller.nonce());
    for rights in [FILE_MAP_WRITE, WRITE_DAC, WRITE_OWNER] {
        let handle = unsafe { OpenFileMappingW(rights, 0, name.as_ptr()) };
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
    let section = create_section(nonce, raw_handle(&file), PAGE_READONLY).expect("make file-backed section");
    let error = ServerLease::open(nonce).err();
    drop(section);
    drop(file);
    std::fs::remove_file(&path).expect("remove owned test backing");
    std::fs::remove_dir(&dir).expect("remove owned test directory");
    let error = error.expect("the server must reject a file-backed view");
    assert!(error.message().contains("not a plain pagefile-backed view"), "{error}");
}
