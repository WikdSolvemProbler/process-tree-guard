// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Peter Shiller

//! Serving the channel: the pipe threads, their overlapped I/O, and the monitor that reports a job exit.

use super::*;


use crate::sys::windows::{

    CancelIoEx, CloseHandle, ConnectNamedPipe, CreateEventW, DisconnectNamedPipe,

    ERROR_IO_PENDING, ERROR_MORE_DATA, ERROR_PIPE_CONNECTED, GetLastError,

    GetNamedPipeClientProcessId, GetOverlappedResult, GetQueuedCompletionStatus, Handle, INFINITE,

    JOB_OBJECT_MSG_ABNORMAL_EXIT_PROCESS, JOB_OBJECT_MSG_EXIT_PROCESS, Overlapped, ReadFile,

    ResetEvent, SetEvent, Sleep, WAIT_OBJECT_0, WAIT_TIMEOUT, WaitForMultipleObjects,

    WaitForSingleObject, WriteFile,

};
mod decide;

pub(super) use decide::*;

// ---------------------------------------------------------------------- the threads

pub(super) fn active_notices(shared: &Shared, stop: Handle) {
    while unsafe { WaitForSingleObject(stop, BACKSTOP_WAKE_MS as u32) } == WAIT_TIMEOUT {
        if !shared.publication.word().active() || shared.stopping.load(Ordering::SeqCst) {
            continue;
        }
        let mut state = shared.lock();
        shared.service_active_notices(&mut state, tick());
    }
}

/// Tell the supervisor when a process in the job exits. While the supervisor
/// uses only the base deadline, also service the rate and audit windows on the
/// existing backstop cadence. The relative port wait schedules audit work, not
/// deadline enforcement. Shutdown posts a packet to wake the wait.
pub(super) fn watch_job(shared: &Shared, port: Handle, stop: Handle) {
    let mut retry_notices_after = 0;
    while !shared.stopping.load(Ordering::SeqCst) {
        let timeout = if shared.uses_base_deadline() {
            shared.prepublication_notices_due.load(Ordering::Relaxed).max(retry_notices_after)
                .saturating_sub(tick()).min(BACKSTOP_WAKE_MS) as u32
        } else {
            10_000
        };
        let (mut message, mut key, mut overlapped) = (0u32, 0usize, std::ptr::null_mut());
        let got = unsafe { GetQueuedCompletionStatus(port, &mut message, &mut key, &mut overlapped, timeout) };
        let error = (got == 0).then(|| unsafe { GetLastError() });
        if got != 0 && (message == JOB_OBJECT_MSG_EXIT_PROCESS || message == JOB_OBJECT_MSG_ABNORMAL_EXIT_PROCESS) {
            unsafe { SetEvent(shared.wake as Handle) };
        }
        // A steady stream of packets is not a reason to skip an audit pass.
        if maintain_after_job_poll(shared, tick(), error, &mut retry_notices_after) {
            // An errored port may return immediately again. Back off on the
            // existing stop event without making the supervisor take State.
            if unsafe { WaitForSingleObject(stop, BACKSTOP_WAKE_MS as u32) } != WAIT_TIMEOUT {
                break;
            }
        }
    }
}

/// Service due notices without transferring deadline authority. Return true
/// when an unexpected port error needs a retry backoff.
pub(super) fn maintain_after_job_poll(shared: &Shared, now: u64, error: Option<u32>, retry_notices_after: &mut u64) -> bool {
    if shared.stopping.load(Ordering::SeqCst) {
        return false;
    }
    if shared.uses_base_deadline()
        && now >= shared.prepublication_notices_due.load(Ordering::Relaxed).max(*retry_notices_after)
        && !shared.try_service_prepublication_notices(now)
    {
        *retry_notices_after = now.saturating_add(BACKSTOP_WAKE_MS);
    }
    error.is_some_and(|error| error != WAIT_TIMEOUT)
}

/// The bytes of one client message, held inline: a message is at
/// most the 64 bytes `Io::read` reads, so it moves from the read
/// buffer into the decision by value, with no heap copy per request.
pub(super) struct MessageBytes {
    buffer: [u8; 64],
    length: u8,
}

impl MessageBytes {
    /// The form the decision's unit tests construct a message with;
    /// production messages move out of `Io::read`'s buffer directly.
    #[cfg(test)]
    pub(super) fn from_slice(bytes: &[u8]) -> Self {
        let mut buffer = [0u8; 64];
        buffer[..bytes.len()].copy_from_slice(bytes);
        MessageBytes { buffer, length: bytes.len() as u8 }
    }

    pub(super) fn as_slice(&self) -> &[u8] {
        &self.buffer[..self.length as usize]
    }
}

pub(super) enum Message {
    Bytes(MessageBytes),
    TooLong,
    Silent,
}

/// The pipe, the event its operations signal, and the event that ends the service.
pub(super) struct Io {
    pub(super) pipe: Handle,
    pub(super) event: Handle,
    pub(super) stop: Handle,
}

pub(super) enum ReplySubmission<R> {
    Ungated(R),
    Submitted(PermittedGrant, R),
    Unsubmitted(Withdraw, Refusal),
    Stale(Refusal),
}

// The permission point is immediately before the submission. A successful
// grant permit can overlap a later seal. Sealing never revokes an operation
// that already won permission to submit.
pub(super) fn submit_reply<R>(shared: &Shared, grant: Option<Withdraw>, submit: impl FnOnce() -> R) -> ReplySubmission<R> {
    match grant {
        None => ReplySubmission::Ungated(submit()),
        Some(back) => match shared.authorize_grant_reply(back) {
            GrantPermission::Permitted(permit) => ReplySubmission::Submitted(permit, submit()),
            GrantPermission::Unsubmitted(back, refusal) => ReplySubmission::Unsubmitted(back, refusal),
            GrantPermission::Stale(refusal) => ReplySubmission::Stale(refusal),
        },
    }
}

/// Finish an overlapped operation of the returning client:
/// wait for it at most `timeout_ms`, the
/// first handle of `wait` being the event it signals and any other a reason to stop
/// waiting, and cancel it and wait for the cancellation otherwise. The bytes moved, or
/// the Windows error (`WAIT_TIMEOUT` when it was cancelled). `started` is true when
/// the call completed at once, and the call is the last one made before this.
/// `observed` is the count that call itself wrote into its caller's out-variable:
/// when `started` is true the operation is already complete and counted, so that
/// count is the answer and no reap is paid to learn it again.
pub(super) fn finish_io(pipe: Handle, overlapped: &mut Overlapped, started: bool, observed: u32, wait: &[Handle], timeout_ms: u32) -> Result<u32, u32> {
    let mut transferred = 0u32;
    if !started {
        let error = unsafe { GetLastError() };
        if error != ERROR_IO_PENDING {
            return Err(error);
        }
        if unsafe { WaitForMultipleObjects(wait.len() as u32, wait.as_ptr(), 0, timeout_ms) } != WAIT_OBJECT_0 {
            // The operation may have completed in the instant before it was cancelled, and then it is done.
            let completed = unsafe {
                CancelIoEx(pipe, overlapped);
                GetOverlappedResult(pipe, overlapped, &mut transferred, 1)
            };
            return if completed != 0 { Ok(transferred) } else { Err(WAIT_TIMEOUT) };
        }
    }
    if started {
        return Ok(observed);
    }
    if unsafe { GetOverlappedResult(pipe, overlapped, &mut transferred, 0) } == 0 {
        return Err(unsafe { GetLastError() });
    }
    Ok(transferred)
}

// A cancellation request has a short, separate settlement reserve. It does
// not renew the connection's read/reply allowance or the guard's Job deadline.
pub(super) const CANCEL_SETTLE_MS: u64 = 50;
const ERROR_IO_INCOMPLETE: u32 = 996;

#[derive(Debug)]
pub(super) enum IoFailure {
    Native(u32),
    Unconfirmed,
}

struct NativeRequest {
    overlapped: Overlapped,
    bytes: [u8; 64],
    transferred: u32,
}

// Four service instances, each with at most 104 bytes of native request
// storage, one event and one original pipe. No replacement after uncertainty.
const _: () = assert!(std::mem::size_of::<NativeRequest>() <= 104);

/// One stable native request and exclusive manual-reset event per serve
/// thread. The allocation stays at the same address even when its Rust owner
/// moves. Only this worker starts requests and accesses completed buffers.
pub(super) struct ServerRequest<'a> {
    event: Handle,
    native: Option<Box<std::cell::UnsafeCell<NativeRequest>>>,
    pending: std::cell::Cell<bool>,
    service: Option<(&'a Shared, Handle)>,
}

impl<'a> ServerRequest<'a> {
    pub(super) fn new(service: Option<(&'a Shared, Handle)>) -> Option<Self> {
        let event = unsafe { CreateEventW(std::ptr::null_mut(), 1, 0, std::ptr::null()) };
        if event.is_null() { return None; }
        Some(Self {
            event,
            native: Some(Box::new(std::cell::UnsafeCell::new(NativeRequest {
                overlapped: Overlapped::with_event(event),
                bytes: [0; 64],
                transferred: 0,
            }))),
            pending: std::cell::Cell::new(false),
            service,
        })
    }

    fn native(&self) -> *mut NativeRequest {
        self.native.as_ref().expect("owned request").get()
    }

    fn prepare(&self) {
        assert!(!self.pending.get(), "request still pending");
        let native = self.native();
        unsafe {
            (*native).overlapped = Overlapped::with_event(self.event);
            (*native).transferred = 0;
        }
        self.pending.set(true);
    }

    // The last call was the native initiation. A false return with an error
    // other than ERROR_IO_PENDING does not leave this request in flight.
    fn started(&self, ready: bool) -> Result<Option<u32>, u32> {
        if ready {
            self.pending.set(false);
            return Ok(Some(unsafe { (*self.native()).transferred }));
        }
        let error = unsafe { GetLastError() };
        if error == ERROR_IO_PENDING {
            Ok(None)
        } else {
            self.pending.set(false);
            Err(error)
        }
    }

    // Called only after the original request's exclusive event signaled.
    fn reap(&self, pipe: Handle) -> Result<u32, IoFailure> {
        let native = self.native();
        let ready = unsafe { GetOverlappedResult(pipe, &raw mut (*native).overlapped, &raw mut (*native).transferred, 0) };
        if ready != 0 {
            self.pending.set(false);
            return Ok(unsafe { (*native).transferred });
        }
        let error = unsafe { GetLastError() };
        if error == ERROR_IO_INCOMPLETE { return Err(IoFailure::Unconfirmed); }
        self.pending.set(false);
        Err(IoFailure::Native(error))
    }

    fn wait_until(deadline: u64, waits: &[Handle]) -> u32 {
        crate::engine::wait_with_deadline(|| deadline.checked_sub(tick()).filter(|left| *left != 0), None, waits)
    }

    fn cancel(&self, pipe: Handle) -> Result<u32, IoFailure> {
        let deadline = tick().saturating_add(CANCEL_SETTLE_MS);
        // Neither a successful cancellation request nor ERROR_NOT_FOUND
        // establishes which outcome the original I/O actually reached.
        unsafe { CancelIoEx(pipe, &raw mut (*self.native()).overlapped) };
        if Self::wait_until(deadline, &[self.event]) != WAIT_OBJECT_0 {
            return Err(IoFailure::Unconfirmed);
        }
        match self.reap(pipe) {
            Err(IoFailure::Native(_)) => Err(IoFailure::Native(WAIT_TIMEOUT)),
            result => result,
        }
    }

    pub(super) fn start_read(&self, pipe: Handle) -> Result<Option<u32>, u32> {
        if unsafe { ResetEvent(self.event) } == 0 { return Err(unsafe { GetLastError() }); }
        self.prepare();
        let native = self.native();
        let ready = unsafe {
            ReadFile(pipe, (&raw mut (*native).bytes).cast(), 64,
                &raw mut (*native).transferred, &raw mut (*native).overlapped) != 0
        };
        self.started(ready)
    }

    pub(super) fn finish(&self, pipe: Handle, stop: Handle, started: Result<Option<u32>, u32>, timeout_ms: u32) -> Result<u32, IoFailure> {
        if let Some(count) = started.map_err(IoFailure::Native)? { return Ok(count); }
        let deadline = tick().saturating_add(u64::from(timeout_ms));
        if Self::wait_until(deadline, &[self.event, stop]) == WAIT_OBJECT_0 {
            match self.reap(pipe) {
                Err(IoFailure::Unconfirmed) => {}
                result => return result,
            }
        }
        self.cancel(pipe)
    }

    /// The time at which this worker first learned of the connection.
    pub(super) fn accept(&self, pipe: Handle, stop: Handle) -> Result<Option<u64>, IoFailure> {
        if unsafe { ResetEvent(self.event) } == 0 { return Ok(None); }
        self.prepare();
        let ready = unsafe { ConnectNamedPipe(pipe, &raw mut (*self.native()).overlapped) } != 0;
        match self.started(ready) {
            Ok(Some(_)) | Err(ERROR_PIPE_CONNECTED) => Ok(Some(filetime_now())),
            Err(_) => Ok(None),
            Ok(None) => {
                let waits = [self.event, stop];
                if unsafe { WaitForMultipleObjects(2, waits.as_ptr(), 0, INFINITE) } == WAIT_OBJECT_0 {
                    let connected_at = filetime_now();
                    match self.reap(pipe) {
                        Ok(_) => return Ok(Some(connected_at)),
                        Err(IoFailure::Native(_)) => return Ok(None),
                        Err(IoFailure::Unconfirmed) => {}
                    }
                }
                match self.cancel(pipe) {
                    Err(IoFailure::Unconfirmed) => Err(IoFailure::Unconfirmed),
                    _ => Ok(None),
                }
            }
        }
    }
}

impl Drop for ServerRequest<'_> {
    fn drop(&mut self) {
        if self.pending.get() {
            // The process-owning CLI retains the original pipe and ends
            // service on this path. Preserve this event and native allocation
            // until its terminal exit. Each instance can reach this only once.
            std::mem::forget(self.native.take());
            if let Some((shared, stop)) = self.service {
                stop_on_unconfirmed(shared, stop);
            }
        } else {
            unsafe { CloseHandle(self.event) };
        }
    }
}

impl Io {
    pub(super) fn read(&self, request: &ServerRequest<'_>, timeout_ms: u32) -> Result<Message, IoFailure> {
        let started = request.start_read(self.pipe);
        match request.finish(self.pipe, self.stop, started, timeout_ms) {
            Ok(n) if n <= 64 => Ok(Message::Bytes(MessageBytes { buffer: unsafe { (*request.native()).bytes }, length: n as u8 })),
            Err(IoFailure::Native(ERROR_MORE_DATA)) => Ok(Message::TooLong),
            Err(IoFailure::Unconfirmed) => Err(IoFailure::Unconfirmed),
            _ => Ok(Message::Silent),
        }
    }

    /// Only completion of the original write can establish delivery of its
    /// reply. A late success racing cancellation still carries that authority.
    fn write(&self, request: &ServerRequest<'_>, shared: &Shared, route: &mut Option<ReplyRoute>, reply: &Reply, timeout_ms: u32, grant: Option<Withdraw>) -> ReplySubmission<Result<bool, IoFailure>> {
        self.submit_write(shared, grant, |reset| {
            let route = route.take().expect("one authorized reply per connection");
            reset.map_err(IoFailure::Native)?;
            request.prepare();
            let native = request.native();
            let length = unsafe { route.encode(reply, &mut (*native).bytes) } as u32;
            let ready = unsafe {
                WriteFile(self.pipe, (&raw const (*native).bytes).cast(), length,
                    &raw mut (*native).transferred, &raw mut (*native).overlapped) != 0
            };
            match request.finish(self.pipe, self.stop, request.started(ready), timeout_ms) {
                Ok(n) => Ok(n == length),
                Err(IoFailure::Native(_)) => Ok(false),
                Err(IoFailure::Unconfirmed) => Err(IoFailure::Unconfirmed),
            }
        })
    }

    pub(super) fn submit_write<R>(&self, shared: &Shared, grant: Option<Withdraw>, write: impl FnOnce(Result<(), u32>) -> R) -> ReplySubmission<R> {
        submit_reply(shared, grant, || {
            // Only an authorized submission may clear its completion event.
            let reset = if unsafe { ResetEvent(self.event) } != 0 { Ok(()) } else { Err(unsafe { GetLastError() }) };
            write(reset)
        })
    }
}

/// One instance of the pipe can no longer be served. When it was the last, the channel is
/// gone: nothing more is granted, and the log says so. The holds already granted stand, and
/// the run ends at its deadline as it would have.
pub(super) fn stopped_serving(shared: &Shared) {
    if shared.serving.fetch_sub(1, Ordering::SeqCst) != 1 {
        return;
    }
    shared.lock().closed = true;
    let line = log_line(unix_ms_now(), &Entry {
        pid: std::process::id(), image: &image_of(std::process::id()), requested: None, granted: None, reason: "the channel stopped serving; no further request is granted",
    });
    // A decision line, not a notice: the decision entry point, with
    // its waited standard-error fallback when the audit file's sink
    // refused it.
    shared.log.push_decision_waited(&line, RECORD_MS);
}

/// The instances that have no serve thread yet, as a fixed list in
/// stack storage: there are never more than `INSTANCES - 1` of them,
/// so the list a serve thread carries needs no heap vector — the
/// vector form allocated once when the extension started and once
/// more for the tail of the list at the first connection, for a
/// count the constant already bounds.
#[derive(Clone, Copy)]
pub(super) struct Rest {
    pub(super) slots: [usize; (INSTANCES - 1) as usize],
    pub(super) len: usize,
}

impl Rest {
    pub(super) fn empty() -> Rest {
        Rest { slots: [0; (INSTANCES - 1) as usize], len: 0 }
    }

    /// This list without its first instance: the next serve thread's
    /// own unserved instances.
    fn tail(&self) -> Rest {
        let mut rest = Rest { slots: [0; (INSTANCES - 1) as usize], len: self.len - 1 };
        rest.slots[..rest.len].copy_from_slice(&self.slots[1..self.len]);
        rest
    }
}

/// A startup decision has one sender and one slot. Dropping the sender
/// releases the waiter dead, including on partial startup rollback.
pub(super) struct Gate(SyncSender<bool>);

impl Gate {
    pub(super) fn release(self, live: bool) {
        let _ = self.0.send(live);
    }
}

/// Start a thread whose body cannot run until its creator releases the gate.
pub(super) fn spawn_gated(name: &str, body: impl FnOnce() + Send + 'static) -> Result<(JoinHandle<()>, Gate), GuardError> {
    let (go, gate) = sync_channel::<bool>(1);
    let handle = std::thread::Builder::new().name(name.into()).spawn(move || {
        if matches!(gate.recv(), Ok(true)) {
            body();
        }
    }).map_err(|error| GuardError(format!("cannot start the extension thread: {}", error)))?;
    Ok((handle, Gate(go)))
}

/// The returning route starts one successor when this instance first takes
/// a connection. A successfully created but dead-released worker balances
/// its serving count; a failed spawn has no serving count to undo.
fn spawn_next(shared: &Arc<Shared>, rank: usize, pipe: usize, stop: usize, rest: Rest) -> Option<JoinHandle<()>> {
    let (go, gate) = sync_channel::<bool>(1);
    let thread_shared = shared.clone();
    let handle = std::thread::Builder::new().name("extension-server".into()).spawn(move || {
        if matches!(gate.recv(), Ok(true)) {
            serve(thread_shared, rank, pipe as Handle, stop as Handle, rest);
        } else {
            stopped_serving(&thread_shared);
        }
    }).ok()?;
    shared.serving.fetch_add(1, Ordering::SeqCst);
    Gate(go).release(crate::cli_process::harden_worker(&handle).is_ok());
    Some(handle)
}

/// Serve one instance of the pipe. `rest` names the instances that have no
/// thread yet: the first connection this thread takes starts the thread of
/// the next instance, before the connection is handled, and that thread
/// starts the one after in its turn, so the fleet grows by one thread per
/// concurrent connection up to INSTANCES and a run nobody asks keeps only
/// this thread. The thread started here is joined before this one ends, so
/// shutdown's join of the first thread joins them all.
pub(super) fn serve(shared: Arc<Shared>, rank: usize, pipe: Handle, stop: Handle, mut rest: Rest) {
    let Some(request) = ServerRequest::new(Some((&shared, stop))) else {
        stopped_serving(&shared);
        return;
    };
    let io = Io { pipe, event: request.event, stop };
    let mut failures = 0;
    let mut gave_up = false;
    let mut child: Option<JoinHandle<()>> = None;
    while !shared.stopping.load(Ordering::SeqCst) {
        let accepted = match request.accept(pipe, stop) {
            Ok(accepted) => accepted,
            Err(_) => {
                stop_on_unconfirmed(&shared, stop);
                break;
            }
        };
        if let Some(connected_at) = accepted {
            if shared.stopping.load(Ordering::SeqCst) { break; }
            failures = 0;
            if child.is_none() && rest.len > 0 {
                if let Some(started) = spawn_next(&shared, rank + 1, rest.slots[0], stop as usize, rest.tail()) {
                    child = Some(started);
                    rest.len = 0;
                }
            }
            if let Err(permit) = handle_client_ranked(&shared, &io, &request, connected_at, rank) {
                // A submitted write can still complete successfully. Its
                // authority stays unresolved and can neither be spent again
                // nor passed to the withdrawal path.
                std::mem::forget(permit);
                stop_on_unconfirmed(&shared, stop);
                break;
            }
        } else {
            // A wait that ended because the service is stopping has
            // nothing to retry and no client to disconnect: counting
            // it as a failure, sleeping on it and disconnecting an
            // instance no client reached only delayed the join that
            // shutdown is waiting for, on every extendable run's
            // teardown. Genuine failures keep the count, the pause
            // and the disconnect below.
            if shared.stopping.load(Ordering::SeqCst) {
                break;
            }
            failures += 1;
            if failures > 100 {
                gave_up = true;
                break;
            }
            unsafe { Sleep(10) };
        }
        unsafe { DisconnectNamedPipe(pipe) };
    }
    if gave_up {
        stopped_serving(&shared);
    }
    if let Some(child) = child {
        let _ = child.join();
    }
}

fn stop_on_unconfirmed(shared: &Shared, stop: Handle) {
    shared.io_unconfirmed.store(true, Ordering::SeqCst);
    shared.seal_grants();
    shared.stopping.store(true, Ordering::SeqCst);
    unsafe {
        SetEvent(stop);
        SetEvent(shared.wake as Handle);
    }
}

pub(super) fn settle_submitted(
    shared: &Shared, permit: PermittedGrant, result: Result<bool, IoFailure>,
) -> Result<(bool, SettledGrant), PermittedGrant> {
    match result {
        Err(IoFailure::Unconfirmed) => Err(permit),
        result => {
            let delivered = result.unwrap_or(false);
            Ok((delivered, shared.complete_original(permit, delivered)))
        }
    }
}

/// Serve one connection. Who the client is, and what the run makes of it, is settled before
/// a byte of its message is waited for, and the time spent on a connection is bounded: a
/// client that stalls costs this instance at most a few hundred milliseconds, is charged
/// to its share of the rate limit like any request, and cannot keep the other instances
/// from serving the rest.
fn handle_client_ranked(shared: &Shared, io: &Io, request: &ServerRequest<'_>, connected_at: u64, rank: usize) -> Result<(), Option<PermittedGrant>> {
    let mut id = 0u32;
    if unsafe { GetNamedPipeClientProcessId(io.pipe, &mut id) } == 0 {
        id = 0;
    }
    let mut arrival = arrive(shared, id);
    let (read_ms, take_ms) = match (&arrival.shut, arrival.in_job) {
        (Some(_), false) => {
            // A client outside the job whose allowance is used up (or whose run has ended) is
            // disconnected at once: its message is not waited for and it is not answered.
            let (_, _, line, _) = decide_ranked(shared, arrival, connected_at, &Message::Silent, rank);
            if let Some(line) = line {
                shared.log.push_decision_waited(&line, RECORD_MS);
            }
            return Ok(());
        }
        (Some(_), true) => (REFUSED_READ_MS, REFUSED_TAKE_MS),
        (None, _) => (READ_MS, TAKE_MS),
    };
    let message = io.read(request, read_ms).map_err(|_| None)?;
    if shared.stopping.load(Ordering::SeqCst) {
        return Ok(());
    }
    if let (Message::Silent, None) = (&message, &arrival.shut) {
        // The client was let in and sent nothing: it has used a request of its share, and the
        // log says so (as a refusal, within the budget of refusal lines). There is nothing to answer.
        // The budget is asked first, as in `decide_ranked`: a line the
        // budget withholds is never built — building it first (the reason text, the
        // escaped line, and a wall-clock sample for its time) was work paid for
        // every silent client in a flood only to be thrown away.
        // The budget's answer is taken into a value first, so the
        // state lock is released before the line is built and
        // queued: a lock guard formed in the `if` condition itself
        // would live for the whole body, holding the state lock
        // across the format, the wall-clock sample and the log
        // queue's own locks on every silent client.
        let allowed = shared.allow_refusal();
        if allowed {
            let reason = format!("no request arrived within {} milliseconds", READ_MS);
            let line = log_line(unix_ms_now(), &Entry { pid: arrival.id, image: arrival.image.as_str(), requested: None, granted: None, reason: &reason });
            // A refusal line, not a notice: it travels by the decision
            // entry point, with its waited standard-error fallback when
            // the audit file's sink refused it, as every other refusal
            // line of this server does.
            shared.log.push_decision_waited(&line, RECORD_MS);
        }
        return Ok(());
    }
    // The client is still there, with its end open, or it is refused as not verified.
    // The peek is paid only for a message the decision can read the
    // answer of: a message that is not bytes (nothing arrived, or too
    // much of it) decodes to no request, and `evaluate` returns for
    // that — on the refusal its `shut` already carries, or as
    // malformed — before it ever reads `gone`, so asking the pipe
    // about those connections bought a call no verdict used.
    arrival.gone = matches!(message, Message::Bytes(_)) && client_gone(io.pipe);
    let (route, mut reply, line, mut back) = decide_ranked(shared, arrival, connected_at, &message, rank);
    let mut route = Some(route);
    // The line is queued, never written here: nothing the log is written to can hold up
    // the answers, and so nothing it is written to can hold up the deadline. The one
    // exception is a grant in a run with no audit file: standard error is then the only
    // record, and the grant stands only once its line is written (see `Log::record`).
    if let Some(line) = line {
        let stands = if back.is_some() { shared.log.record(&line, RECORD_MS) } else { shared.log.push_decision_waited(&line, RECORD_MS) };
        if !stands {
            if let Some(back) = back.take() {
                // The withdraw's answer is taken into a value first,
                // as at the silent-client budget above: the wake and
                // the log queue run after the state lock is released,
                // not under a condition-formed guard.
                let settled = shared.settle_original(back, snapshot::Completion::Cancel);
                if settled.disposition == GrantDisposition::Effective {
                    unsafe { SetEvent(shared.wake as Handle) };
                }
                if settled.disposition != GrantDisposition::Absent {
                    shared.log.push_decision_waited(&unrecorded_line(unix_ms_now(), settled.details(), RECORD_MS), RECORD_MS);
                }
                // The cap is read from the shared copy that is
                // fixed for the run's life (see `Shared`), the copy
                // `evaluate` already reads without the lock: taking
                // the state lock for this one field again, straight
                // after the withdraw's lock above, bought a second
                // serialisation with the supervisor for a value that
                // cannot change under the run.
                let cap = shared.cap_seconds;
                reply = Reply::Refused { refusal: Refusal::AuditBlocked, cap };
            }
        }
    }
    match io.write(request, shared, &mut route, &reply, take_ms, back) {
        ReplySubmission::Submitted(permit, result) => {
            // Until delivery a shorter renewal leaves the old deadline in effect.
            let (delivered, settled) = settle_submitted(shared, permit, result).map_err(Some)?;
            let back = settled.details();
            if settled.disposition == GrantDisposition::Effective {
                if !delivered || back.shortens_on_delivery() {
                    unsafe { SetEvent(shared.wake as Handle) };
                }
                if !delivered && !shared.stopping.load(Ordering::SeqCst) {
                    shared.log.push_decision_waited(&withdrawn_line(unix_ms_now(), back, take_ms), RECORD_MS);
                }
            }
        }
        ReplySubmission::Unsubmitted(back, refusal) => {
            let settled = shared.settle_original(back, snapshot::Completion::Cancel);
            if settled.disposition == GrantDisposition::Effective {
                unsafe { SetEvent(shared.wake as Handle) };
            }
            // The audit accepted the provisional grant. Account for its
            // withdrawal even if the matching hold was already released.
            let withdrawn = withdrawn_before_reply_line(unix_ms_now(), settled.details());
            shared.log.push_decision_waited(&withdrawn, RECORD_MS);
            let refusal = Reply::Refused { refusal, cap: shared.cap_seconds };
            if let ReplySubmission::Ungated(Err(IoFailure::Unconfirmed)) = io.write(request, shared, &mut route, &refusal, take_ms, None) {
                return Err(None);
            }
        }
        // A stale attempt has no authority over the original connection.
        ReplySubmission::Ungated(Err(IoFailure::Unconfirmed)) => return Err(None),
        ReplySubmission::Ungated(_) => {}
        ReplySubmission::Stale(_refusal) => {}
    }
    Ok(())
}
