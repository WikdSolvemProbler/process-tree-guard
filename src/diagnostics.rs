// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Peter Shiller

//! Returning APIs own optional output; only the explicit CLI finalizer writes it.

use crate::cli_process::{DiagnosticThread, spawn_diagnostic_thread};
use crate::sys::windows::{
    GetCurrentProcess, GetTickCount64, Handle, INVALID_HANDLE, TerminateProcess,
    WAIT_OBJECT_0, WaitForSingleObject, WriteConsoleW, WriteFile, raw_handle,
};
use std::cell::{Cell, RefCell};
use std::ffi::c_void;
use std::mem::ManuallyDrop;

const GRACE_MS: u64 = 500;
const MAX_BYTES: usize = 1024 * 1024;
const MAX_RECORDS: usize = 256;
const TRUNCATED: &str = "\nPROCESS_GUARD_DIAGNOSTICS_TRUNCATED\n";

/// The standard stream for an optional diagnostic record.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum DiagnosticStream {
    /// The record belongs on standard output.
    Stdout,
    /// The record belongs on standard error.
    Stderr,
}

/// Owned optional output, including its original newlines. Records retain their
/// order even when stdout and stderr refer to the same pipe or file.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct DiagnosticOutput {
    pub stream: DiagnosticStream,
    pub text: String,
}

#[derive(Default)]
struct Pending {
    records: Vec<DiagnosticOutput>,
    bytes: usize,
    truncated: bool,
}

impl Pending {
    /// The borrowed-text form, retained beside `push_owned` for the
    /// tests that hold a line they did not build.
    #[cfg(test)]
    fn push(&mut self, stream: DiagnosticStream, text: &str) {
        self.push_owned(stream, text.to_owned());
    }

    /// `push` with the record's text already owned: the string is
    /// moved into the record, not copied into it. A caller that
    /// built the text itself (a formatted error, a joined trace, a
    /// timing record) hands it over whole.
    fn push_owned(&mut self, stream: DiagnosticStream, mut text: String) {
        if text.is_empty() || self.truncated { return; }
        let room = MAX_BYTES - TRUNCATED.len() - self.bytes;
        if self.records.len() >= MAX_RECORDS - 1 || text.len() > room {
            if self.records.len() < MAX_RECORDS - 1 {
                let mut end = room.min(text.len());
                while !text.is_char_boundary(end) { end -= 1; }
                if end > 0 {
                    text.truncate(end);
                    self.bytes += end;
                    self.records.push(DiagnosticOutput { stream, text });
                }
            }
            self.records.push(DiagnosticOutput { stream: DiagnosticStream::Stderr, text: TRUNCATED.to_owned() });
            self.bytes += TRUNCATED.len();
            self.truncated = true;
        } else {
            self.bytes += text.len();
            self.records.push(DiagnosticOutput { stream, text });
        }
    }
}

thread_local! {
    static PENDING: RefCell<Pending> = RefCell::new(Pending::default());
    static CAPTURE_DEPTH: Cell<usize> = const { Cell::new(0) };
    static PENDING_INITIALIZED: Cell<bool> = const { Cell::new(false) };
}

// Every production access to PENDING goes through this helper. Mark it only
// after the TLS slot itself has initialized, and before any fallible mutation.
fn with_pending<R>(f: impl FnOnce(&RefCell<Pending>) -> R) -> R {
    PENDING.with(|pending| {
        PENDING_INITIALIZED.with(|used| used.set(true));
        f(pending)
    })
}

thread_local! { static PROCESS_OWNERS: std::cell::Cell<usize> = const { std::cell::Cell::new(0) }; }

/// Only cli_exit establishes process ownership. Returning entry points may be
/// nested inside it, but cannot establish that ownership on their own.
pub(crate) struct ProcessOwnership;

impl ProcessOwnership {
    pub(crate) fn begin() -> Self {
        PROCESS_OWNERS.with(|owners| owners.set(owners.get() + 1));
        ProcessOwnership
    }
}

impl Drop for ProcessOwnership {
    fn drop(&mut self) {
        PROCESS_OWNERS.with(|owners| owners.set(owners.get() - 1));
    }
}

pub(crate) fn owns_process() -> bool { PROCESS_OWNERS.with(|owners| owners.get() > 0) }

/// A new outer invocation replaces output from the previous invocation on this
/// thread. Nested public calls append to the same capture without resetting it.
pub(crate) struct Invocation;

impl Invocation {
    pub(crate) fn begin() -> Self {
        CAPTURE_DEPTH.with(|depth| {
            let prior = depth.get();
            if PENDING_INITIALIZED.with(Cell::get) {
                // Every initialized invocation borrows before incrementing depth.
                // A failed nested borrow must leave depth unchanged too.
                with_pending(|pending| {
                    let mut pending = pending.borrow_mut();
                    if prior == 0 {
                        pending.records.clear();
                        pending.bytes = 0;
                        pending.truncated = false;
                    }
                });
            }
            depth.set(prior + 1);
        });
        Invocation
    }
}

impl Drop for Invocation {
    fn drop(&mut self) {
        if PENDING_INITIALIZED.with(Cell::get) {
            with_pending(|pending| {
                let _borrow = pending.borrow_mut();
                CAPTURE_DEPTH.with(|depth| depth.set(depth.get() - 1));
            });
        } else {
            CAPTURE_DEPTH.with(|depth| depth.set(depth.get() - 1));
        }
    }
}

/// The borrowed-text form, retained beside `stderr_owned` for
/// the tests that hold a line they did not build.
#[cfg(test)]
pub(crate) fn stderr_line(text: &str) {
    // The formatted line is already owned: it moves into its record
    // through `push_owned`, where routing it through `push` copied it
    // into a second string first.
    with_pending(|pending| pending.borrow_mut().push_owned(DiagnosticStream::Stderr, format!("{}\n", text)));
}

/// `stderr_line` for a text the caller built and owns: the newline
/// is appended to that string and the string itself becomes the
/// record, where `stderr_line` would format a second string from
/// it and copy that into the record.
pub(crate) fn stderr_owned(text: String) {
    let mut text = text;
    text.push('\n');
    with_pending(|pending| pending.borrow_mut().push_owned(DiagnosticStream::Stderr, text));
}

pub(crate) fn stdout_line(text: &str) {
    with_pending(|pending| pending.borrow_mut().push_owned(DiagnosticStream::Stdout, format!("{}\n", text)));
}

/// Take optional diagnostics from the most recent outer API call on this thread.
/// Returning APIs perform no optional diagnostic I/O and start no diagnostic
/// writer. Call this after each call, before starting the next outer invocation.
/// Nested calls retain their records in order. The queue is capped at one MiB
/// and 256 records; an explicit truncation record reports a reached cap.
/// Mandatory hook protocol output and grant receipts remain on stdout.
pub fn take_diagnostics() -> Vec<DiagnosticOutput> {
    if !PENDING_INITIALIZED.with(Cell::get) { return Vec::new(); }
    with_pending(|pending| {
        let mut pending = pending.borrow_mut();
        pending.bytes = 0;
        pending.truncated = false;
        std::mem::take(&mut pending.records)
    })
}

/// A standard stream captured on the invocation thread, before its writer starts.
/// The worker never resolves a later standard handle or decodes arbitrary chunks.
struct EntryStream {
    handle: Handle,
    console: bool,
}

impl EntryStream {
    fn of(which: u32) -> Self {
        let (handle, console) = crate::cli_process::std_line_target(which);
        Self { handle, console }
    }
}

enum OutputUnits {
    Bytes(String),
    Console(Vec<u16>),
}

struct OutputRecord {
    target: Handle,
    units: OutputUnits,
}

struct OutputBatch {
    records: Vec<OutputRecord>,
    #[cfg(test)]
    gate: Option<std::os::windows::io::OwnedHandle>,
}

impl OutputBatch {
    fn prepare(records: Vec<DiagnosticOutput>, out: EntryStream, err: EntryStream) -> Self {
        let records = records.into_iter().filter_map(|record| {
            let target = match record.stream {
                DiagnosticStream::Stdout => &out,
                DiagnosticStream::Stderr => &err,
            };
            if target.handle.is_null() || target.handle == INVALID_HANDLE { return None; }
            let units = if target.console {
                OutputUnits::Console(record.text.encode_utf16().collect())
            } else {
                OutputUnits::Bytes(record.text)
            };
            Some(OutputRecord { target: target.handle, units })
        }).collect();
        Self {
            records,
            #[cfg(test)]
            gate: None,
        }
    }
}

/// This callback borrows one immutable batch for the lifetime of the original
/// native thread. All text encoding and allocation happened on the owner.
/// It never destroys Rust data, resolves a stream, or accesses Rust TLS.
unsafe extern "system" fn write_native_batch(argument: *mut c_void) -> u32 {
    let batch = unsafe { &*argument.cast::<OutputBatch>() };
    #[cfg(test)]
    if let Some(gate) = &batch.gate {
        // Keep the actual writer alive for a fresh-rights check without
        // relying on the buffer capacity of an anonymous pipe.
        if unsafe { WaitForSingleObject(raw_handle(gate), 5_000) } != WAIT_OBJECT_0 { return 0; }
    }
    for record in &batch.records {
        let (mut data, mut remaining, console) = match &record.units {
            OutputUnits::Bytes(bytes) => (bytes.as_ptr(), bytes.len() as u32, false),
            OutputUnits::Console(units) => (units.as_ptr().cast::<u8>(), units.len() as u32, true),
        };
        // The pending queue caps UTF-8 bytes at 1 MiB. The UTF-16 unit count
        // is no larger. Each iteration advances only by an observed prefix.
        while remaining != 0 {
            let mut written = 0;
            let result = unsafe {
                if console {
                    WriteConsoleW(record.target, data.cast(), remaining, &mut written, std::ptr::null_mut())
                } else {
                    WriteFile(record.target, data.cast(), remaining, &mut written, std::ptr::null_mut())
                }
            };
            if result == 0 || written == 0 || written > remaining { break; }
            remaining = remaining.wrapping_sub(written);
            data = data.wrapping_add((written as usize) << usize::from(console));
        }
    }
    0
}

struct NativeWriter {
    thread: ManuallyDrop<DiagnosticThread>,
    batch: *mut OutputBatch,
}

impl NativeWriter {
    fn original(&self) -> Handle { raw_handle(&self.thread.original) }
}

impl Drop for NativeWriter {
    fn drop(&mut self) {
        if unsafe { WaitForSingleObject(self.original(), 0) } == WAIT_OBJECT_0 {
            unsafe {
                drop(Box::from_raw(self.batch));
                ManuallyDrop::drop(&mut self.thread);
            }
        }
        // Without terminal proof, preserve the original handle, ACL and
        // backing buffers until the owning CLI process exits.
    }
}

fn write_optional_until(batch: OutputBatch, deadline: u64, protected: bool) -> Option<NativeWriter> {
    if batch.records.is_empty() { return None; }
    let batch = Box::into_raw(Box::new(batch));
    let Some(thread) = (unsafe { spawn_diagnostic_thread(protected, deadline, write_native_batch, batch.cast()) }) else {
        // No native thread was created, so there is no outstanding borrower.
        unsafe { drop(Box::from_raw(batch)); }
        return None;
    };
    let writer = NativeWriter { thread: ManuallyDrop::new(thread), batch };
    crate::engine::wait_diagnostic_writer(deadline, writer.original());
    Some(writer)
}

/// Harden the owned CLI process and supervising thread before dispatch, then
/// run one guard CLI entry point and terminate this process with its selected
/// 32-bit status. This is deliberately separate from all returning APIs.
/// After entry cleanup, every nonempty optional backlog uses a hardened writer
/// with one total 500 ms suspend-inclusive grace. Empty output starts no writer.
/// Native self-termination ends a blocked writer without Rust/CRT flushing or
/// DLL detach handlers. Required stdout must have been delivered by the entry
/// point before it returns; hook output does so.
pub fn cli_exit(kind: crate::Role) -> ! {
    let _process = ProcessOwnership::begin();
    let _invocation = Invocation::begin();
    let mut cached_args_unwind_guard = None;
    let status = match crate::cli_process::enter(kind) {
        Ok(()) => {
            cached_args_unwind_guard = Some(crate::cli_process::CachedArgumentsUnwindGuard::new());
            match kind {
                crate::Role::Full => crate::main_full(),
                crate::Role::Deadline => crate::main_deadline(),
                crate::Role::Gate => crate::main_gate(),
                crate::Role::Contain => crate::main_contain(),
            }
        },
        Err((error, hook)) => {
            stderr_owned(format!("PROCESS_GUARD_ERROR: {}", error));
            if hook { crate::EXIT_HOOK_DENY } else { crate::EXIT_GUARD_ERROR }
        }
    };
    let records = take_diagnostics();
    let _writer = if records.is_empty() { None } else {
        let deadline = unsafe { GetTickCount64() }.saturating_add(GRACE_MS);
        // Resolve both original targets on the invocation thread, after assigning
        // the one grace deadline and before any writer can receive its records.
        let out = EntryStream::of(crate::sys::windows::STD_OUTPUT_HANDLE);
        let err = EntryStream::of(crate::sys::windows::STD_ERROR_HANDLE);
        write_optional_until(OutputBatch::prepare(records, out, err), deadline, crate::cli_process::process_owning_cli())
    };
    std::mem::forget(cached_args_unwind_guard);
    unsafe { TerminateProcess(GetCurrentProcess(), status as u32); }
    // Native self-termination does not return on success. An unexpected API
    // failure must still fail fast without a panic hook or blocking flush.
    std::process::abort()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn no_output_invocation_leaves_pending_tls_uninitialized() {
        std::thread::spawn(|| {
            assert!(!PENDING_INITIALIZED.with(Cell::get));
            let _owner = ProcessOwnership::begin();
            { let _call = Invocation::begin(); }
            assert!(take_diagnostics().is_empty());
            assert!(!PENDING_INITIALIZED.with(Cell::get));
        }).join().unwrap();
    }

    #[test]
    fn notice_still_initializes_optional_output_with_one_newline() {
        std::thread::spawn(|| {
            let _call = Invocation::begin();
            assert!(!PENDING_INITIALIZED.with(Cell::get));
            crate::engine::flush_trace(Some("notice".into()));
            assert!(PENDING_INITIALIZED.with(Cell::get));
            assert_eq!(take_diagnostics(), vec![
                DiagnosticOutput { stream: DiagnosticStream::Stderr, text: "notice\n".into() },
            ]);
        }).join().unwrap();
    }

    #[test]
    fn actual_output_initializes_pending_and_nested_calls_keep_order() {
        std::thread::spawn(|| {
            assert!(!PENDING_INITIALIZED.with(Cell::get));
            let outer = Invocation::begin();
            stderr_line("first");
            { let _nested = Invocation::begin(); stdout_line("second"); }
            drop(outer);
            assert!(PENDING_INITIALIZED.with(Cell::get));
            assert_eq!(take_diagnostics(), vec![
                DiagnosticOutput { stream: DiagnosticStream::Stderr, text: "first\n".into() },
                DiagnosticOutput { stream: DiagnosticStream::Stdout, text: "second\n".into() },
            ]);
            assert!(PENDING_INITIALIZED.with(Cell::get));
        }).join().unwrap();
    }

    #[test]
    fn failed_nested_borrow_preserves_outer_capture_depth() {
        std::thread::spawn(|| {
            let outer = Invocation::begin();
            stderr_line("outer");
            let outer_depth = CAPTURE_DEPTH.with(Cell::get);
            with_pending(|pending| {
                let _borrow = pending.borrow_mut();
                let result = std::panic::catch_unwind(std::panic::AssertUnwindSafe(Invocation::begin));
                assert!(result.is_err());
            });
            assert_eq!(CAPTURE_DEPTH.with(Cell::get), outer_depth);
            drop(outer);
            assert_eq!(take_diagnostics(), vec![
                DiagnosticOutput { stream: DiagnosticStream::Stderr, text: "outer\n".into() },
            ]);
        }).join().unwrap();
    }

    #[test]
    fn failed_outer_clear_preserves_depth_and_next_call_replaces_output() {
        std::thread::spawn(|| {
            { let _prior = Invocation::begin(); stderr_line("prior"); }
            let prior_depth = CAPTURE_DEPTH.with(Cell::get);
            with_pending(|pending| {
                let _borrow = pending.borrow_mut();
                let result = std::panic::catch_unwind(std::panic::AssertUnwindSafe(Invocation::begin));
                assert!(result.is_err());
            });
            assert_eq!(CAPTURE_DEPTH.with(Cell::get), prior_depth);
            { let _next = Invocation::begin(); stderr_line("next"); }
            assert_eq!(take_diagnostics(), vec![
                DiagnosticOutput { stream: DiagnosticStream::Stderr, text: "next\n".into() },
            ]);
        }).join().unwrap();
    }

    #[test]
    fn invocation_capture_does_not_grant_or_reset_process_ownership() {
        assert!(!owns_process());
        let outer = Invocation::begin();
        stderr_line("outer");
        { let _inner = Invocation::begin(); assert!(!owns_process()); stderr_line("inner"); }
        let owner = ProcessOwnership::begin();
        { let _inner = Invocation::begin(); assert!(owns_process()); }
        assert!(owns_process());
        drop(owner);
        assert!(!owns_process());
        drop(outer);
        assert_eq!(take_diagnostics().len(), 2, "nested capture preserves output without acquiring ownership");
    }

    #[test]
    fn ownership_and_capture_depth_are_released_when_a_call_unwinds() {
        assert!(!owns_process());
        let result = std::panic::catch_unwind(|| {
            let _owner = ProcessOwnership::begin();
            let _call = Invocation::begin();
            stderr_line("aborted call");
            panic!("simulate a returning caller's unwind");
        });
        assert!(result.is_err());
        assert!(!owns_process());
        { let _next = Invocation::begin(); stdout_line("next call"); }
        assert_eq!(take_diagnostics(), vec![DiagnosticOutput { stream: DiagnosticStream::Stdout, text: "next call\n".into() }]);
    }

    #[test]
    fn returning_capture_preserves_nested_record_order_and_owned_output() {
        let outer = Invocation::begin();
        stderr_line("first é😀");
        { let _nested = Invocation::begin(); stdout_line("help"); stderr_line("last"); }
        drop(outer);
        let records = take_diagnostics();
        assert_eq!(records, vec![
            DiagnosticOutput { stream: DiagnosticStream::Stderr, text: "first é😀\n".into() },
            DiagnosticOutput { stream: DiagnosticStream::Stdout, text: "help\n".into() },
            DiagnosticOutput { stream: DiagnosticStream::Stderr, text: "last\n".into() },
        ]);
        assert!(take_diagnostics().is_empty());
    }

    #[test]
    fn next_outer_invocation_replaces_previous_optional_output() {
        { let _call = Invocation::begin(); stderr_line("previous"); }
        { let _call = Invocation::begin(); stdout_line("current"); }
        assert_eq!(take_diagnostics(), vec![DiagnosticOutput { stream: DiagnosticStream::Stdout, text: "current\n".into() }]);
    }

    #[test]
    fn optional_queue_caps_are_explicit_and_preserve_utf8() {
        let mut pending = Pending::default();
        pending.push(DiagnosticStream::Stderr, &"界".repeat(MAX_BYTES / 3 + 1));
        pending.push(DiagnosticStream::Stdout, "no second marker");
        assert!(pending.truncated && pending.bytes <= MAX_BYTES);
        assert_eq!(pending.records.last().unwrap().text, TRUNCATED);
        assert!(pending.records.iter().all(|record| std::str::from_utf8(record.text.as_bytes()).is_ok()));
        let mut pending = Pending::default();
        for _ in 0..MAX_RECORDS + 2 { pending.push(DiagnosticStream::Stderr, "a"); }
        assert_eq!(pending.records.len(), MAX_RECORDS);
        assert_eq!(pending.records.last().unwrap().text, TRUNCATED);
    }

    #[test]
    fn optional_stream_error_does_not_drop_later_records() {
        use crate::sys::windows::{CreateEventW, SetEvent, WAIT_TIMEOUT};
        use std::os::windows::io::{FromRawHandle, OwnedHandle};

        #[link(name = "kernel32")]
        unsafe extern "system" {
            fn GetThreadId(thread: Handle) -> u32;
            fn OpenThread(access: u32, inherit: i32, id: u32) -> Handle;
        }

        let directory = crate::test_temp::fresh_dir("ptg-optional-writer");
        let path = directory.join("optional.txt");
        let file = std::fs::File::create(&path).expect("create owned output fixture");
        let readonly_path = directory.join("unwritable.txt");
        std::fs::write(&readonly_path, b"original").expect("create input fixture");
        let readonly = std::fs::File::open(&readonly_path).expect("open input fixture for reading");
        let out = || EntryStream { handle: raw_handle(&file), console: false };
        let err = || EntryStream { handle: raw_handle(&readonly), console: false };

        assert!(write_optional_until(OutputBatch::prepare(Vec::new(), out(), err()), 0, true).is_none());
        let unicode = "held é😀\n";
        let wide = OutputBatch::prepare(
            vec![DiagnosticOutput { stream: DiagnosticStream::Stdout, text: unicode.into() }],
            EntryStream { handle: raw_handle(&file), console: true }, err(),
        );
        assert!(matches!(&wide.records[0].units, OutputUnits::Console(units) if units == &unicode.encode_utf16().collect::<Vec<_>>()));

        let mut batch = OutputBatch::prepare(vec![
            DiagnosticOutput { stream: DiagnosticStream::Stdout, text: unicode.into() },
            DiagnosticOutput { stream: DiagnosticStream::Stderr, text: "cannot write to a read handle\n".into() },
            DiagnosticOutput { stream: DiagnosticStream::Stdout, text: "last\n".into() },
        ], out(), err());
        let raw_gate = unsafe { CreateEventW(std::ptr::null_mut(), 1, 0, std::ptr::null()) };
        assert!(!raw_gate.is_null(), "create original writer gate");
        batch.gate = Some(unsafe { OwnedHandle::from_raw_handle(raw_gate) });

        let deadline = unsafe { GetTickCount64() }.saturating_add(GRACE_MS);
        let writer = write_optional_until(batch, deadline, true).expect("create a protected native writer");
        let original = writer.original();
        let live = unsafe { WaitForSingleObject(original, 0) };
        let tid = unsafe { GetThreadId(original) };
        let denied = [0x0002, 0x0001, 0x0004_0000].map(|right| {
            let opened = unsafe { OpenThread(right, 0, tid) };
            if !opened.is_null() {
                drop(unsafe { OwnedHandle::from_raw_handle(opened) });
                return false;
            }
            std::io::Error::last_os_error().raw_os_error() == Some(5)
                && unsafe { WaitForSingleObject(original, 0) } == WAIT_TIMEOUT
        });
        let released = unsafe { SetEvent(raw_gate) };
        let terminal = unsafe { WaitForSingleObject(original, 2_000) };
        if terminal != WAIT_OBJECT_0 {
            // Failed test teardown must not let a live native writer see a
            // closed or reused destination. The test process owns these.
            std::mem::forget(file);
            std::mem::forget(readonly);
            panic!("original writer did not reach native terminal state: {terminal}");
        }
        assert_eq!(live, WAIT_TIMEOUT, "the grace elapsed while its native writer was held");
        assert_ne!(tid, 0, "identify the original writer through its creator handle");
        assert_eq!(denied, [true, true, true], "deny fresh suspend, terminate and DACL-write access before any record");
        assert_ne!(released, 0, "release the original worker to write");
        drop(writer);
        drop(file);
        drop(readonly);
        assert_eq!(std::fs::read(&path).unwrap(), format!("{unicode}last\n").into_bytes());
        assert_eq!(std::fs::read(&readonly_path).unwrap(), b"original");
        std::fs::remove_file(&path).unwrap();
        std::fs::remove_file(&readonly_path).unwrap();
        std::fs::remove_dir(&directory).unwrap();
    }
}
