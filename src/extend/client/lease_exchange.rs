// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Peter Shiller

//! Bounded native custody for one V1 or V2 extension exchange.

use super::*;
use crate::extend::lease::ClientLease;
use crate::extend::serve::CANCEL_SETTLE_MS;
use crate::sys::windows::{
    checked, raw_handle, CancelIoEx, CreateEventW, ERROR_IO_PENDING, GetOverlappedResult,
    Overlapped, PIPE_READMODE_MESSAGE, ReadFile, ResetEvent, SetNamedPipeHandleState,
    WAIT_OBJECT_0, WaitForSingleObject, WriteFile,
};
use std::cell::UnsafeCell;
use std::os::windows::io::{FromRawHandle, OwnedHandle};
use std::ptr::null_mut;
use std::sync::{MutexGuard, TryLockError};

const SLOTS: usize = 8;
const ERROR_IO_INCOMPLETE: u32 = 996;
const ERROR_INVALID_HANDLE: u32 = 6;
const ERROR_INVALID_PARAMETER: u32 = 87;

#[derive(Clone, Copy, PartialEq, Eq)]
enum Operation { Write, Read }

struct Request {
    overlapped: Overlapped,
    bytes: [u8; 64],
    transferred: u32,
}

const _: () = assert!(std::mem::size_of::<Request>() <= 104);

struct Exchange {
    pipe: OwnedHandle,
    event: OwnedHandle,
    request: Box<UnsafeCell<Request>>,
    write_len: u32,
    read_cap: u32,
    pending: Option<Operation>,
    cancelled: bool,
}

// The allocation remains at a stable address. One locked slot owns and
// borrows it at a time, and only Windows writes it during pending I/O.
unsafe impl Send for Exchange {}

impl Exchange {
    fn new(pipe: OwnedHandle, request: &[u8], reply_capacity: usize) -> Result<Self, GuardError> {
        assert!(reply_capacity <= 64, "reply fits in the native buffer");
        let event = unsafe { CreateEventW(null_mut(), 1, 0, std::ptr::null()) };
        if event.is_null() { return Err(os_error()); }
        let event = unsafe { OwnedHandle::from_raw_handle(event) };
        let mut bytes = [0; 64];
        bytes[..request.len()].copy_from_slice(request);
        let native = Request { overlapped: Overlapped::with_event(raw_handle(&event)), bytes, transferred: 0 };
        Ok(Self { pipe, event, request: Box::new(UnsafeCell::new(native)),
            write_len: request.len() as u32, read_cap: reply_capacity as u32,
            pending: None, cancelled: false })
    }

    fn start(&mut self, operation: Operation, awaiting_lookup: Option<&mut bool>) -> Result<Option<u32>, u32> {
        if unsafe { ResetEvent(raw_handle(&self.event)) } == 0 {
            return Err(unsafe { GetLastError() });
        }
        let native = self.request.get();
        let ready = unsafe {
            (*native).overlapped = Overlapped::with_event(raw_handle(&self.event));
            (*native).transferred = 0;
            self.cancelled = false;
            // Commit both custody states before lending any address to Windows.
            if let Some(awaiting_lookup) = awaiting_lookup { *awaiting_lookup = true; }
            self.pending = Some(operation);
            match operation {
                Operation::Write => WriteFile(raw_handle(&self.pipe), (&raw const (*native).bytes).cast(),
                    self.write_len, &raw mut (*native).transferred, &raw mut (*native).overlapped),
                Operation::Read => ReadFile(raw_handle(&self.pipe), (&raw mut (*native).bytes).cast(),
                    self.read_cap, &raw mut (*native).transferred, &raw mut (*native).overlapped),
            }
        };
        if ready != 0 {
            self.pending = None;
            return Ok(Some(unsafe { (*native).transferred }));
        }
        let status = unsafe { GetLastError() };
        if status == ERROR_IO_PENDING {
            Ok(None)
        } else {
            self.pending = None;
            Err(status)
        }
    }

    fn poll(&mut self) -> Option<Result<u32, u32>> {
        self.pending?;
        if unsafe { WaitForSingleObject(raw_handle(&self.event), 0) } != WAIT_OBJECT_0 {
            return None;
        }
        let native = self.request.get();
        let ready = unsafe { GetOverlappedResult(raw_handle(&self.pipe), &raw mut (*native).overlapped,
            &raw mut (*native).transferred, 0) };
        let result = if ready != 0 {
            Ok(unsafe { (*native).transferred })
        } else {
            let status = unsafe { GetLastError() };
            if matches!(status, ERROR_IO_INCOMPLETE | ERROR_INVALID_HANDLE | ERROR_INVALID_PARAMETER) {
                return None;
            }
            Err(status)
        };
        self.pending = None;
        Some(result)
    }

    fn cancel(&mut self) {
        if self.pending.is_some() && !self.cancelled {
            self.cancelled = true;
            unsafe { CancelIoEx(raw_handle(&self.pipe), &raw mut (*self.request.get()).overlapped) };
        }
    }

    fn wait_until(&self, deadline: u64) {
        crate::engine::wait_with_deadline(|| deadline.checked_sub(tick()).filter(|left| *left != 0),
            None, &[raw_handle(&self.event)]);
    }

    fn exchange(&mut self, operation: Operation, awaiting_lookup: Option<&mut bool>) -> Result<u32, GuardError> {
        assert!(self.pending.is_none(), "an exchange must complete before its buffer is reused");
        let deadline = tick().saturating_add(u64::from(REPLY_MS));
        if let Some(size) = self.start(operation, awaiting_lookup).map_err(client_error)? {
            return Ok(size);
        }
        self.wait_until(deadline);
        if let Some(result) = self.poll() { return result.map_err(client_error); }
        let settle = tick().min(deadline).saturating_add(CANCEL_SETTLE_MS);
        self.cancel();
        self.wait_until(settle);
        match self.poll() {
            Some(Ok(size)) => Ok(size),
            Some(Err(_)) => Err(client_error(WAIT_TIMEOUT)),
            None => Err(GuardError("extension client I/O completion could not be confirmed".into())),
        }
    }

    fn reply_bytes(&self, length: u32) -> Option<&[u8]> {
        if self.pending.is_some() || length > self.read_cap { return None; }
        let bytes = unsafe { &(*self.request.get()).bytes };
        bytes.get(..length as usize)
    }
}

struct Slot {
    lease: Option<ClientLease>,
    exchange: Option<Exchange>,
    awaiting_lookup: bool,
}

impl Slot {
    const fn empty() -> Self {
        Self { lease: None, exchange: None, awaiting_lookup: false }
    }

    fn reclaim(&mut self) {
        if let Some(exchange) = &mut self.exchange {
            let original = exchange.pending;
            if let (Some(Operation::Read), Some(Ok(length)), Some(lease)) =
                (original, exchange.poll(), &self.lease)
            {
                // A late receipt releases a retired name. It never returns a
                // grant to the abandoned caller or starts another operation.
                if exchange.reply_bytes(length).and_then(|bytes| decode_lease_reply(bytes, lease.nonce())).is_some() {
                    self.awaiting_lookup = false;
                }
            }
            if exchange.pending.is_some() { return; }
            self.exchange = None;
        }
        if !self.awaiting_lookup { self.lease = None; }
    }
}

// Some slots can remain occupied until host exit. Eight bound the number of
// retained named views, stable buffers, original pipes and original events.
static ARENA: [Mutex<Slot>; SLOTS] = [const { Mutex::new(Slot::empty()) }; SLOTS];

struct Attempt<'a>(MutexGuard<'a, Slot>);

impl Attempt<'static> {
    fn reserve() -> Result<Self, GuardError> {
        for entry in &ARENA {
            let mut slot = match entry.try_lock() {
                Ok(slot) => slot,
                Err(TryLockError::Poisoned(guard)) => guard.into_inner(),
                Err(TryLockError::WouldBlock) => continue,
            };
            // A poisoned occupant has already retired while its lock was
            // owned. Recovery only polls original state until both proofs.
            slot.reclaim();
            if slot.lease.is_none() && slot.exchange.is_none() && !slot.awaiting_lookup {
                entry.clear_poison();
                return Ok(Self(slot));
            }
        }
        Err(GuardError("extension client custody slots are unavailable".into()))
    }
}

impl Attempt<'_> {
    fn send(&mut self, pipe: OwnedHandle, seconds: f64) -> Result<ClientLease, GuardError> {
        message_mode(&pipe)?;
        let token = next_token()?;
        let lease = ClientLease::new()?;
        let nonce = lease.nonce();
        self.0.lease = Some(lease);
        self.0.exchange = Some(Exchange::new(pipe, &encode_lease_request(token, seconds, nonce), 64)?);
        let Slot { lease, exchange, awaiting_lookup } = &mut *self.0;
        let exchange = exchange.as_mut().expect("the original exchange");
        let written = exchange.exchange(Operation::Write, Some(awaiting_lookup))?;
        if written != LEASE_REQUEST_SIZE as u32 { return Err(not_understood()); }
        let read = exchange.exchange(Operation::Read, None)?;
        let reply = exchange.reply_bytes(read).and_then(|bytes| decode_lease_reply(bytes, nonce)).ok_or_else(not_understood)?;
        *awaiting_lookup = false;
        match reply {
            Reply::Granted { .. } => Ok(lease.take().expect("the original live lease")),
            Reply::Refused { refusal, cap } => Err(GuardError(format!("extension refused: {}", refusal.describe(cap)))),
        }
    }
}

impl Drop for Attempt<'_> {
    fn drop(&mut self) {
        // Never wait for an abandoned native request or a peer receipt. The
        // static slot stays the owner until exact terminal proof is obtained.
        if let Some(lease) = &self.0.lease { lease.retire(); }
        if let Some(exchange) = &mut self.0.exchange { exchange.cancel(); }
        self.0.reclaim();
    }
}

fn message_mode(pipe: &OwnedHandle) -> Result<(), GuardError> {
    let mut mode = PIPE_READMODE_MESSAGE;
    checked(unsafe { SetNamedPipeHandleState(raw_handle(pipe), &mut mode, null_mut(), null_mut()) })
}

pub(super) fn legacy_exchange(pipe: OwnedHandle, request: &[u8; REQUEST_SIZE]) -> Result<Reply, GuardError> {
    message_mode(&pipe)?;
    let mut attempt = Attempt::reserve()?;
    let exchange = attempt.0.exchange.insert(Exchange::new(pipe, request, REPLY_SIZE)?);
    if exchange.exchange(Operation::Write, None)? != REQUEST_SIZE as u32 {
        return Err(not_understood());
    }
    let read = exchange.exchange(Operation::Read, None)?;
    // Once abandoned, this original exchange can only settle its native
    // custody. We make no assertion about an intentional hold on the server.
    exchange.reply_bytes(read).and_then(decode_reply).ok_or_else(not_understood)
}

pub(crate) fn register_library_start(seconds: f64, required: bool) -> Result<Option<ClientLease>, GuardError> {
    let name = match channel_from_environment() {
        Ok(Some(name)) => name,
        Ok(None) if required => return Err(GuardError(format!(
            "this program runs inside an extendable run of process-tree-guard, and none encloses it ({} is not set)", CHANNEL_VARIABLE))),
        Ok(None) => return Ok(None),
        Err(error) if required => return Err(error),
        Err(_) => return Ok(None),
    };
    let Some(pipe) = connect(&name)? else {
        return if required { Err(GuardError(CHANNEL_GONE.into())) } else { Ok(None) };
    };
    let pipe = unsafe { OwnedHandle::from_raw_handle(pipe) };
    Attempt::reserve()?.send(pipe, seconds).map(Some)
}

#[cfg(test)]
pub(in crate::extend) fn assert_cancelled_client_test(pipe: OwnedHandle, leased: bool) {
    use crate::extend::lease::{query_available_for_test, ServerLease};
    if leased && !query_available_for_test().expect("resolve optional lease query") {
        println!("Lease client custody NotQualified: mapping region query unavailable");
        return;
    }
    let lease = leased.then(|| ClientLease::new().expect("create a caller lease"));
    let peer = lease.as_ref().map(|lease|
        ServerLease::open_local_for_test(lease.nonce()).expect("retain original reader"));
    let exchange = match &lease {
        Some(lease) => Exchange::new(pipe, &encode_lease_request(1, 5.0, lease.nonce()), 64),
        None => Exchange::new(pipe, &encode_request(Target::Caller, 0, 5.0), REPLY_SIZE),
    }.expect("own native buffer");
    // Use the production Drop and reaper on a real pending read. The V2 leg
    // models an unresolved lookup separately; neither leg transmits a request.
    static TEST_SLOT: Mutex<Slot> = Mutex::new(Slot::empty());
    let mut attempt = Attempt(TEST_SLOT.try_lock().expect("own the single fixture slot"));
    assert!(attempt.0.exchange.is_none() && attempt.0.lease.is_none() && !attempt.0.awaiting_lookup);
    *attempt.0 = Slot { lease, exchange: Some(exchange), awaiting_lookup: leased };
    let exchange = attempt.0.exchange.as_mut().unwrap();
    assert_eq!(exchange.start(Operation::Read, None), Ok(None));
    assert!(peer.as_ref().is_none_or(ServerLease::is_live));
    drop(attempt);
    assert!(peer.as_ref().is_none_or(|peer| !peer.is_live()), "Drop retires the original byte before returning");
    let mut slot = TEST_SLOT.try_lock().expect("reopen the fixture slot");
    if let Some(exchange) = &slot.exchange {
        exchange.wait_until(tick().saturating_add(5_000));
    }
    slot.reclaim();
    assert!(slot.exchange.is_none(), "the original cancelled native read is terminal");
    if leased {
        assert!(slot.lease.is_some() && slot.awaiting_lookup, "native settlement did not resolve lookup");
        // This fixture never submitted a write, so there is no peer lookup.
        slot.awaiting_lookup = false;
        slot.reclaim();
        println!("Lease client custody Qualified: original cancelled read and lookup retirement are separate");
    } else {
        assert!(slot.lease.is_none() && !slot.awaiting_lookup, "V1 settlement leaves the entire slot reusable");
        println!("V1 client custody Qualified: original cancelled read reclaimed without lookup");
    }
}
