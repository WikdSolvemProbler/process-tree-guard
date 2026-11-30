// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Peter Shiller

//! Test control through handles acquired before the guard hardens itself.

use std::ffi::c_void;
use std::io::{self, Write};
use std::os::windows::io::{AsHandle, AsRawHandle, BorrowedHandle, FromRawHandle, OwnedHandle};
use std::os::windows::process::CommandExt;
use std::process::{Child, Command, ExitStatus};

use super::common::{kill, refuse_prompt_in, wait_limited};

const CREATE_SUSPENDED: u32 = 0x0000_0004;
const TH32CS_SNAPTHREAD: u32 = 0x0000_0004;
const PROCESS_SUSPEND_RESUME: u32 = 0x0800;
const PROCESS_QUERY_LIMITED_INFORMATION: u32 = 0x1000;
const WRITE_DAC: u32 = 0x0004_0000;
const THREAD_TERMINATE: u32 = 0x0001;
const THREAD_SUSPEND_RESUME: u32 = 0x0002;
const THREAD_QUERY_LIMITED_INFORMATION: u32 = 0x0800;
const SYNCHRONIZE: u32 = 0x0010_0000;
const WAIT_TIMEOUT: u32 = 258;
const ERROR_ACCESS_DENIED: i32 = 5;
const ERROR_NO_MORE_FILES: i32 = 18;

#[repr(C)]
struct ThreadEntry {
    size: u32,
    usage: u32,
    thread_id: u32,
    owner_process_id: u32,
    base_priority: i32,
    delta_priority: i32,
    flags: u32,
}

#[link(name = "kernel32")]
extern "system" {
    fn CreateToolhelp32Snapshot(flags: u32, process_id: u32) -> *mut c_void;
    fn Thread32First(snapshot: *mut c_void, entry: *mut ThreadEntry) -> i32;
    fn Thread32Next(snapshot: *mut c_void, entry: *mut ThreadEntry) -> i32;
    fn OpenThread(access: u32, inherit: i32, thread_id: u32) -> *mut c_void;
    fn OpenProcess(access: u32, inherit: i32, process_id: u32) -> *mut c_void;
    fn GetProcessId(process: *mut c_void) -> u32;
    fn GetThreadId(thread: *mut c_void) -> u32;
    fn GetProcessIdOfThread(thread: *mut c_void) -> u32;
    fn WaitForSingleObject(object: *mut c_void, milliseconds: u32) -> u32;
    fn GetModuleHandleW(name: *const u16) -> *mut c_void;
    fn GetProcAddress(module: *mut c_void, name: *const u8) -> *mut c_void;
    fn LocalFree(memory: *mut c_void) -> *mut c_void;
    fn SuspendThread(thread: *mut c_void) -> u32;
    fn ResumeThread(thread: *mut c_void) -> u32;
}

#[link(name = "ntdll")]
extern "system" {
    fn NtSuspendProcess(process: *mut c_void) -> i32;
    fn NtResumeProcess(process: *mut c_void) -> i32;
}

pub(super) struct TestGuard {
    child: Child,
    supervisor: Option<OwnedHandle>,
}

impl TestGuard {
    pub(super) fn spawn(mut command: Command, retain_supervisor: bool) -> io::Result<Self> {
        refuse_prompt_in(&command);
        if retain_supervisor {
            command.creation_flags(CREATE_SUSPENDED);
        }
        let mut guard = Self { child: command.spawn()?, supervisor: None };
        if retain_supervisor {
            // The sole thread has not entered the guard yet. Keep its handle
            // across the initial resume and subsequent DACL hardening.
            let thread = initial_thread(&guard.child)?;
            let previous = unsafe { ResumeThread(thread.as_raw_handle()) };
            check_suspend_count("initial ResumeThread", previous, 1)?;
            guard.supervisor = Some(thread);
        }
        Ok(guard)
    }

    pub(super) fn release_payload(&mut self) -> io::Result<()> {
        self.child.stdin.take().expect("the payload has a gate pipe").write_all(b"1")
    }

    pub(super) fn check_guard_hardening(&self) -> io::Result<()> {
        let original = self.child.as_raw_handle();
        let supervisor = self.supervisor.as_ref()
            .ok_or_else(|| io::Error::other("the primary thread was not retained before entry"))?
            .as_raw_handle();
        let live = || {
            require_live(original)?;
            require_live(supervisor)
        };
        live()?;
        let pid = self.child.id();
        let tid = unsafe { GetThreadId(supervisor) };
        if tid == 0 || unsafe { GetProcessId(original) } != pid
            || unsafe { GetProcessIdOfThread(supervisor) } != pid
        {
            return Err(io::Error::other("the original process and primary thread identities disagree"));
        }

        let open_process = |rights| unsafe { OpenProcess(rights, 0, pid) };
        let open_thread = |rights| unsafe { OpenThread(rights, 0, tid) };
        let process = fresh_handle(open_process(PROCESS_QUERY_LIMITED_INFORMATION | SYNCHRONIZE))?;
        live()?;
        let thread = fresh_handle(open_thread(THREAD_QUERY_LIMITED_INFORMATION | SYNCHRONIZE))?;
        live()?;
        require_live(process.as_raw_handle())?;
        require_live(thread.as_raw_handle())?;
        if unsafe { GetProcessId(process.as_raw_handle()) } != pid
            || unsafe { GetThreadId(thread.as_raw_handle()) } != tid
            || unsafe { GetProcessIdOfThread(thread.as_raw_handle()) } != pid
        {
            return Err(io::Error::other("fresh query handles do not match the original live identities"));
        }

        for (operation, access) in [("process suspend", PROCESS_SUSPEND_RESUME), ("process WRITE_DAC", WRITE_DAC)] {
            live()?;
            expect_fresh_denial(operation, open_process(access))?;
            live()?;
        }
        for (operation, access) in [("primary thread suspend", THREAD_SUSPEND_RESUME), ("primary thread terminate", THREAD_TERMINATE)] {
            live()?;
            expect_fresh_denial(operation, open_thread(access))?;
            live()?;
        }
        println!("G60 original creator process and pre-entry primary thread live at payload gate: 2 fresh query+sync positives and 4 independent access denials");
        Ok(())
    }

    pub(super) fn check_extension_workers(&self) -> io::Result<()> {
        const ROLES: [(&str, usize); 5] = [
            ("extension-server", 4), ("extension-monitor", 1),
            ("extension-log-stderr", 1), ("extension-log-file", 1), ("extension-accounting", 1),
        ];
        require_live(self.child.as_raw_handle())?;
        let describe = thread_description_reader()?;
        let mut held = Vec::new();
        let pid = self.child.id();
        for tid in thread_ids(pid)? {
            let raw = unsafe { OpenThread(THREAD_QUERY_LIMITED_INFORMATION | SYNCHRONIZE, 0, tid) };
            if raw.is_null() {
                return Err(io::Error::last_os_error());
            }
            let thread = unsafe { OwnedHandle::from_raw_handle(raw) };
            require_live(raw)?;
            if unsafe { GetProcessIdOfThread(raw) } != pid {
                return Err(io::Error::other("a queried thread belongs to another process"));
            }
            held.push((tid, thread));
        }
        // Rust assigns the native description inside the new thread. Allow
        // these same held threads to publish their names while the payload
        // stays gated. A later-created thread cannot enter this census.
        let expected = ROLES.map(|(_, count)| count);
        let names_until = std::time::Instant::now() + std::time::Duration::from_secs(1);
        let workers = loop {
            let mut counts = [0; ROLES.len()];
            let mut workers = Vec::new();
            for (tid, thread) in &held {
                require_live(thread.as_raw_handle())?;
                let name = read_thread_description(describe, thread.as_raw_handle())?;
                if let Some(role) = ROLES.iter().position(|(expected, _)| *expected == name) {
                    counts[role] += 1;
                    workers.push((*tid, ROLES[role].0, thread));
                }
            }
            if counts == expected {
                break workers;
            }
            if held.len() < expected.iter().sum() || std::time::Instant::now() >= names_until {
                return Err(io::Error::other(format!("extension workers before the first request: {counts:?}; expected [4 servers, 1 monitor, 1 stderr, 1 file, 1 accounting]")));
            }
            std::thread::sleep(std::time::Duration::from_millis(20));
        };
        for (tid, name, thread) in workers {
            for (operation, access) in [("suspend", THREAD_SUSPEND_RESUME), ("terminate", THREAD_TERMINATE)] {
                require_live(thread.as_raw_handle())?;
                let opened = unsafe { OpenThread(access, 0, tid) };
                let error = if opened.is_null() {
                    io::Error::last_os_error()
                } else {
                    drop(unsafe { OwnedHandle::from_raw_handle(opened) });
                    return Err(io::Error::other(format!("fresh {operation} access unexpectedly opened for {name}")));
                };
                require_live(thread.as_raw_handle())?;
                if error.raw_os_error() != Some(ERROR_ACCESS_DENIED) {
                    return Err(io::Error::other(format!("fresh {operation} access for {name}: expected access denied, got {error}")));
                }
            }
        }
        require_live(self.child.as_raw_handle())
    }

    pub(super) fn suspend_supervisor(&self) -> io::Result<Suspension<'_>> {
        let thread = self.supervisor.as_ref()
            .ok_or_else(|| io::Error::other("the supervisor handle was not retained"))?
            .as_handle();
        let previous = unsafe { SuspendThread(thread.as_raw_handle()) };
        if previous == u32::MAX {
            return Err(io::Error::last_os_error());
        }
        let suspension = Suspension { target: Target::Thread(thread), active: true };
        // On an unexpected count, Drop undoes just this call's suspension.
        check_suspend_count("SuspendThread", previous, 0)?;
        Ok(suspension)
    }

    pub(super) fn suspend_process(&self) -> io::Result<Suspension<'_>> {
        // Child owns the original process handle returned by creation.
        let process = self.child.as_handle();
        let status = unsafe { NtSuspendProcess(process.as_raw_handle()) };
        check_ntstatus("NtSuspendProcess", status)?;
        Ok(Suspension { target: Target::Process(process), active: true })
    }

    pub(super) fn wait(&mut self, secs: u64) -> Option<ExitStatus> {
        let status = wait_limited(&mut self.child, secs);
        if status.is_none() {
            kill(&mut self.child);
        }
        status
    }
}

impl Drop for TestGuard {
    fn drop(&mut self) {
        if !matches!(self.child.try_wait(), Ok(Some(_))) {
            kill(&mut self.child);
        }
    }
}

enum Target<'a> {
    Thread(BorrowedHandle<'a>),
    Process(BorrowedHandle<'a>),
}

pub(super) struct Suspension<'a> {
    target: Target<'a>,
    active: bool,
}

impl Suspension<'_> {
    pub(super) fn resume(mut self) -> io::Result<()> {
        self.thaw()
    }

    fn thaw(&mut self) -> io::Result<()> {
        match self.target {
            Target::Thread(thread) => {
                let previous = unsafe { ResumeThread(thread.as_raw_handle()) };
                if previous != u32::MAX {
                    // Even an unexpected count means this call decremented it.
                    self.active = false;
                }
                check_suspend_count("ResumeThread", previous, 1)
            }
            Target::Process(process) => {
                let status = unsafe { NtResumeProcess(process.as_raw_handle()) };
                check_ntstatus("NtResumeProcess", status)?;
                self.active = false;
                Ok(())
            }
        }
    }
}

impl Drop for Suspension<'_> {
    fn drop(&mut self) {
        if self.active {
            let _ = self.thaw();
        }
    }
}

fn check_suspend_count(operation: &str, previous: u32, expected: u32) -> io::Result<()> {
    if previous == u32::MAX {
        return Err(io::Error::last_os_error());
    }
    if previous != expected {
        return Err(io::Error::other(format!("{operation}: expected suspend count {expected}, got {previous}")));
    }
    Ok(())
}

fn check_ntstatus(operation: &str, status: i32) -> io::Result<()> {
    if status < 0 {
        return Err(io::Error::other(format!("{operation} failed with NTSTATUS {:#010x}", status as u32)));
    }
    Ok(())
}

fn fresh_handle(raw: *mut c_void) -> io::Result<OwnedHandle> {
    if raw.is_null() {
        return Err(io::Error::last_os_error());
    }
    Ok(unsafe { OwnedHandle::from_raw_handle(raw) })
}

fn expect_fresh_denial(operation: &str, raw: *mut c_void) -> io::Result<()> {
    match fresh_handle(raw) {
        Err(error) if error.raw_os_error() == Some(ERROR_ACCESS_DENIED) => Ok(()),
        Err(error) => Err(io::Error::other(format!("fresh {operation}: expected access denied, got {error}"))),
        Ok(handle) => {
            drop(handle);
            Err(io::Error::other(format!("fresh {operation} unexpectedly opened")))
        }
    }
}

fn require_live(original: *mut c_void) -> io::Result<()> {
    let wait = unsafe { WaitForSingleObject(original, 0) };
    if wait != WAIT_TIMEOUT {
        return Err(io::Error::other(format!("the original process or thread did not remain live: wait {wait}")));
    }
    Ok(())
}

type GetThreadDescription = unsafe extern "system" fn(*mut c_void, *mut *mut u16) -> i32;

fn thread_description_reader() -> io::Result<GetThreadDescription> {
    for module in ["kernel32.dll", "kernelbase.dll"] {
        let module: Vec<u16> = module.encode_utf16().chain(std::iter::once(0)).collect();
        let handle = unsafe { GetModuleHandleW(module.as_ptr()) };
        if !handle.is_null() {
            let address = unsafe { GetProcAddress(handle, b"GetThreadDescription\0".as_ptr()) };
            if !address.is_null() {
                return Ok(unsafe { std::mem::transmute::<*mut c_void, GetThreadDescription>(address) });
            }
        }
    }
    Err(io::Error::other("GetThreadDescription is unavailable"))
}

fn read_thread_description(describe: GetThreadDescription, thread: *mut c_void) -> io::Result<String> {
    let mut text = std::ptr::null_mut();
    let status = unsafe { describe(thread, &mut text) };
    if status < 0 || text.is_null() {
        return Err(io::Error::other(format!("GetThreadDescription failed: {status:#010x}")));
    }
    let len = (0..128).find(|offset| unsafe { *text.add(*offset) == 0 });
    let description = len.map(|len| unsafe { String::from_utf16_lossy(std::slice::from_raw_parts(text, len)) });
    unsafe { LocalFree(text.cast()); }
    description.ok_or_else(|| io::Error::other("a thread description is longer than 127 UTF-16 units"))
}

fn thread_ids(pid: u32) -> io::Result<Vec<u32>> {
    let raw = unsafe { CreateToolhelp32Snapshot(TH32CS_SNAPTHREAD, 0) };
    if raw.is_null() || raw as isize == -1 {
        return Err(io::Error::last_os_error());
    }
    let snapshot = unsafe { OwnedHandle::from_raw_handle(raw) };
    let mut entry: ThreadEntry = unsafe { std::mem::zeroed() };
    let size = std::mem::size_of::<ThreadEntry>() as u32;
    entry.size = size;
    let mut found = Vec::new();
    let mut more = unsafe { Thread32First(snapshot.as_raw_handle(), &mut entry) };
    while more != 0 {
        // Toolhelp may report a shorter record than the buffer it receives.
        if entry.size < 4 * std::mem::size_of::<u32>() as u32 {
            return Err(io::Error::other("thread snapshot omitted the owner process identifier"));
        }
        if entry.owner_process_id == pid {
            found.push(entry.thread_id);
        }
        entry.size = size;
        more = unsafe { Thread32Next(snapshot.as_raw_handle(), &mut entry) };
    }
    let error = io::Error::last_os_error();
    if error.raw_os_error() != Some(ERROR_NO_MORE_FILES) {
        return Err(error);
    }
    Ok(found)
}

fn initial_thread(child: &Child) -> io::Result<OwnedHandle> {
    let threads = thread_ids(child.id())?;
    let tid = match threads.as_slice() {
        [tid] => *tid,
        [] => return Err(io::Error::other("no primary thread for the suspended guard")),
        _ => return Err(io::Error::other("new suspended guard has more than one thread")),
    };
    let raw = unsafe { OpenThread(THREAD_SUSPEND_RESUME | THREAD_QUERY_LIMITED_INFORMATION | SYNCHRONIZE, 0, tid) };
    if raw.is_null() {
        return Err(io::Error::last_os_error());
    }
    let thread = unsafe { OwnedHandle::from_raw_handle(raw) };
    let owner = unsafe { GetProcessIdOfThread(thread.as_raw_handle()) };
    if owner == 0 {
        return Err(io::Error::last_os_error());
    }
    if owner != child.id() {
        return Err(io::Error::other("primary thread does not belong to the suspended guard"));
    }
    Ok(thread)
}
