// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Peter Shiller

//! The extension server: a run's settings, and the running channel with its pipes, threads and deadline.

use super::*;


use crate::sys::windows::{

    ASSOCIATE_COMPLETION_PORT_CLASS, AssociateCompletionPort, CancelIoEx, CloseHandle,

    CreateEventW, CreateIoCompletionPort, Handle, INVALID_HANDLE, PostQueuedCompletionStatus,

    SetEvent, SetInformationJobObject, WAIT_OBJECT_0, checked, os_error, raw_handle, secure_random_16,

};
/// What the run asks of its channel: the cap and the audit file. `exception` is set when the
/// cap is over the default, and the run then needs the approval of the signed-in user to start.
pub struct Settings {
    pub max_seconds: f64,
    pub log_path: Option<std::sync::Arc<Path>>,
    pub exception: Option<Exception>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(crate) enum ExtensionShutdown {
    Confirmed,
    PipeIoUnconfirmed,
    WorkersUnconfirmed,
}

pub(super) fn worker_terminal_until(thread: &JoinHandle<()>, deadline: Instant) -> bool {
    let handle = raw_handle(thread);
    crate::engine::wait_with_deadline(|| {
        let left = deadline.saturating_duration_since(Instant::now()).as_millis() as u64;
        (left != 0).then_some(left)
    }, None, &[handle]) == WAIT_OBJECT_0
}

/// A running channel: the instances of the pipe, the threads that serve them and watch the job, and the deadline.
pub struct Extension {
    pub(super) shared: Arc<Shared>,
    pub(super) pipes: [Handle; INSTANCES as usize],
    pub(super) stop: Handle,
    pub(super) port: Handle,
    pub(super) wake: Handle,
    pub(super) servers: Vec<JoinHandle<()>>,
    pub(super) monitor: Option<JoinHandle<()>>,
    pub(super) accountant: Option<JoinHandle<()>>,
    pub(super) started: u64,
    /// The name of the channel, for `PROCESS_TREE_GUARD_CHANNEL`.
    pub channel: String,
    /// Shutdown is attempted once and retains that attempt's outcome.
    pub(super) shutdown_status: Option<ExtensionShutdown>,
}

/// The channel name of a run: the pipe prefix and 32 hexadecimal
/// characters from the system generator, in one string. Building
/// the hex text as its own string first and formatting the name
/// from it made a second allocation and a second copy of the 32
/// characters for a name this one buffer holds as well in place.
/// One string, built from the hex table: formatting each byte into
/// its own string first made sixteen allocations and sixteen
/// copies for a 32-character name.
pub(super) fn channel_name() -> Result<String, GuardError> {
    let mut bytes = [0u8; 16];
    secure_random_16(&mut bytes)?;
    const HEX: &[u8; 16] = b"0123456789abcdef";
    let mut out = String::with_capacity(PIPE_PREFIX.len() + 32);
    out.push_str(PIPE_PREFIX);
    for byte in bytes {
        out.push(HEX[(byte >> 4) as usize] as char);
        out.push(HEX[(byte & 0x0f) as usize] as char);
    }
    Ok(out)
}

/// Create the startup pair, capturing each failure before another native call.
/// Ownership of the first event is released here if the second cannot be made.
pub(super) fn create_events_with(
    mut create: impl FnMut(i32) -> Handle,
    mut close: impl FnMut(Handle),
) -> Result<(Handle, Handle), GuardError> {
    let wake = create(0);
    if wake.is_null() {
        return Err(os_error());
    }
    let stop = create(1);
    if stop.is_null() {
        let error = os_error();
        close(wake);
        return Err(error);
    }
    Ok((wake, stop))
}

impl Extension {
    /// Open the channel of a run whose own deadline is `timeout_seconds` from now.
    /// `job` is the run's job object, which stays open for as long as the extension. `log` is
    /// the log the run has already opened (it records the decision on an exception above the
    /// cap before the job exists); without one it is opened here. The log is finished on every
    /// path out of this function: by the extension when it ends, or here when it cannot start.
    pub fn start(job: Handle, settings: &Settings, timeout_seconds: f64, log: Option<Log>) -> Result<Extension, GuardError> {
        let log = match log {
            Some(log) => log,
            None => open_log(settings)?,
        };
        // A run that holds an approved exception says in the log when it then fails to start, so that the record does not
        // show a cap approved for a command that never ran.
        let announce = settings.exception.is_some();
        let channel = match channel_name() {
            Ok(channel) => channel,
            Err(error) => {
                if announce {
                    log.note(&not_started_text(&error));
                }
                log.finish(LOG_FLUSH_MS);
                return Err(error);
            }
        };
        let started = tick();
        let prestart = crate::cli_process::process_owning_cli();
        let server_count = if prestart { INSTANCES as usize } else { 1 };
        if prestart {
            if let Err(error) = log.prepare_workers() {
                if announce {
                    log.note(&not_started_text(&error));
                }
                log.finish(LOG_FLUSH_MS);
                return Err(error);
            }
        }
        let (wake, stop) = match create_events_with(
            |manual_reset| unsafe { CreateEventW(std::ptr::null_mut(), manual_reset, 0, std::ptr::null()) },
            |event| unsafe { let _ = CloseHandle(event); },
        ) {
            Ok(events) => events,
            Err(error) => {
                if announce {
                    log.note(&not_started_text(&error));
                }
                log.finish(LOG_FLUSH_MS);
                return Err(error);
            }
        };
        let base_deadline = started + millis(timeout_seconds);
        let shared = Arc::new(Shared {
            state: Mutex::new(State::new(base_deadline, settings.max_seconds)),
            base_deadline,
            prepublication_notices_due: AtomicU64::new(started.saturating_add(BACKSTOP_WAKE_MS)),
            cap_seconds: settings.max_seconds,
            log,
            job: job as usize,
            wake: wake as usize,
            publication: snapshot::Publication::new(),
            stopping: AtomicBool::new(false),
            io_unconfirmed: AtomicBool::new(false),
            serving: AtomicUsize::new(server_count),
        });
        // From here on a failure drops the extension, which closes whatever exists.
        let mut extension = Extension {
            shared: shared.clone(), pipes: [std::ptr::null_mut(); INSTANCES as usize], stop, port: std::ptr::null_mut(), wake, servers: Vec::new(), monitor: None, accountant: None, started, channel, shutdown_status: None,
        };
        let for_note = shared.clone();
        let made = (|| -> Result<(), GuardError> {
            extension.pipes = create_pipes(&extension.channel)?;
            unsafe {
                extension.port = CreateIoCompletionPort(INVALID_HANDLE, std::ptr::null_mut(), 0, 1);
                if extension.port.is_null() {
                    return Err(os_error());
                }
                let mut association = AssociateCompletionPort { key: 0, port: extension.port };
                checked(SetInformationJobObject(job, ASSOCIATE_COMPLETION_PORT_CLASS, &mut association as *mut _ as *mut c_void,
                    std::mem::size_of::<AssociateCompletionPort>() as u32))?;
            }
            let (port, stop_event) = (extension.port as usize, stop as usize);
            let mut gates = Vec::with_capacity(server_count + 2);
            let startup = (|| -> Result<(), GuardError> {
                for rank in 0..server_count {
                    let pipe = extension.pipes[rank] as usize;
                    let mut rest = Rest::empty();
                    if !prestart {
                        for pipe in extension.pipes.iter().skip(1) {
                            rest.slots[rest.len] = *pipe as usize;
                            rest.len += 1;
                        }
                    }
                    let serving = shared.clone();
                    let (server, gate) = spawn_gated("extension-server", move || {
                        serve(serving, rank, pipe as Handle, stop_event as Handle, rest);
                    })?;
                    extension.servers.push(server);
                    gates.push(gate);
                }
                let monitor_shared = shared.clone();
                let (monitor, gate) = spawn_gated("extension-monitor", move || {
                    watch_job(&monitor_shared, port as Handle, stop_event as Handle);
                })?;
                extension.monitor = Some(monitor);
                gates.push(gate);
                let account_shared = shared.clone();
                let (accountant, gate) = spawn_gated("extension-accounting", move || {
                    active_notices(&account_shared, stop_event as Handle);
                })?;
                extension.accountant = Some(accountant);
                gates.push(gate);
                extension.servers.iter().chain(extension.monitor.iter()).chain(extension.accountant.iter())
                    .try_for_each(crate::cli_process::harden_worker)
            })();
            for gate in gates {
                gate.release(startup.is_ok());
            }
            startup
        })();
        match made {
            Ok(()) => Ok(extension),
            Err(error) => {
                // The extension is dropped on return, which ends its threads and finishes the log: the line comes first.
                if announce {
                    for_note.log.note(&not_started_text(&error));
                }
                Err(error)
            }
        }
    }

    /// Put a line in the log saying what happened to the run, for the engine: a run with an approved exception whose command could
    /// not be started says so, before the log is finished.
    pub fn note(&self, text: &str) {
        self.shared.log.note(text);
    }

    /// The event the supervisor waits on besides the processes: set when a process
    /// in the job exits, so the deadline is recalculated without waiting for the backstop.
    pub fn wake(&self) -> Handle {
        self.wake
    }


    pub(crate) fn observe_deadline(&self) -> snapshot::Remaining {
        // A pipe fault must wake the supervisor out of even a live hold.
        // The engine checks the fault before classifying the native wait.
        if self.io_unconfirmed() { return snapshot::Remaining::Expired; }
        self.shared.publication.remaining(self.shared.base_deadline, self.shared.job as Handle)
    }

    // The prelaunch check has not published any hold. A changed authority
    // during a later wait is handled by the native owner-window retry.
    pub fn remaining(&self) -> Option<u64> {
        match self.observe_deadline() {
            snapshot::Remaining::Live(left) => Some(left),
            snapshot::Remaining::Expired => None,
            snapshot::Remaining::Changed => Some(1),
        }
    }

    /// A hold of `seconds` on the process `id`, as a request from it would make, for tests of the supervisor.
    #[cfg(test)]
    pub(crate) fn hold_for_test(&self, id: u32, seconds: f64) {
        let process = Process::open(id).expect("open the holder");
        let mut state = self.shared.lock();
        assert_eq!(state.grant(tick(), Some(self.shared.job as Handle), seconds, process, 0, None), Ok(None));
        assert!(self.shared.publish_grant(&state));
    }

    #[cfg(test)]
    pub(crate) fn hold_ledger_for_test(&self) -> impl Drop + '_ { self.shared.lock() }

    // Simulate just the publication of uncertainty, without sealing or waking.
    #[cfg(test)]
    pub(crate) fn set_io_unconfirmed_for_test(&self, unconfirmed: bool) {
        self.shared.io_unconfirmed.store(unconfirmed, Ordering::SeqCst);
    }

    /// Stop authorizing grants before teardown, without waiting on the server.
    pub fn seal_grants(&self) {
        self.shared.seal_grants();
    }

    pub(crate) fn io_unconfirmed(&self) -> bool {
        self.shared.io_unconfirmed.load(Ordering::SeqCst)
    }

    /// Seconds since the run began.
    pub fn elapsed_seconds(&self) -> f64 {
        tick().saturating_sub(self.started) as f64 / 1000.0
    }

    /// Signal stop and use only the remainder of the tree's existing
    /// teardown deadline to join every original worker.
    pub(crate) fn shutdown(&mut self, deadline: Instant) -> ExtensionShutdown {
        if let Some(status) = self.shutdown_status { return status; }
        self.shutdown_status = Some(ExtensionShutdown::WorkersUnconfirmed);
        self.seal_grants();
        self.shared.stopping.store(true, Ordering::SeqCst);
        unsafe {
            if !self.stop.is_null() && SetEvent(self.stop) == 0 {
                // Ordinarily the stop event wakes each worker to cancel its
                // own original request. Try the retained handles if signaling fails.
                for pipe in &self.pipes {
                    if !pipe.is_null() {
                        CancelIoEx(*pipe, std::ptr::null_mut());
                    }
                }
            }
            if !self.port.is_null() {
                PostQueuedCompletionStatus(self.port, 0, 0, std::ptr::null_mut());
            }
        }
        // An original thread handle must signal before its Rust join. A
        // serve thread started by another is joined by the thread that started it.
        for thread in self.servers.iter().chain(self.monitor.iter()).chain(self.accountant.iter()) {
            if !worker_terminal_until(thread, deadline) {
                return ExtensionShutdown::WorkersUnconfirmed;
            }
        }
        for thread in self.servers.drain(..).chain(self.monitor.take()).chain(self.accountant.take()) {
            let _ = thread.join();
        }
        if self.io_unconfirmed() {
            // Worker retirement does not settle its last native I/O.
            self.shutdown_status = Some(ExtensionShutdown::PipeIoUnconfirmed);
            return ExtensionShutdown::PipeIoUnconfirmed;
        }
        {
            let mut state = self.shared.lock();
            self.shared.service_lease_retirements(&mut state);
            for line in state.notices_lazy(tick(), true, &mut || unix_ms_now()) {
                self.shared.log.push(&line);
            }
            state.holds.clear();
        }
        // The last lines get a moment to be written. A destination that does not take
        // them (a standard error nobody reads) is left behind: the process is about to end.
        self.shared.log.finish_before(deadline);
        unsafe {
            for pipe in &mut self.pipes {
                if !pipe.is_null() {
                    CloseHandle(*pipe);
                    *pipe = std::ptr::null_mut();
                }
            }
            for handle in [&mut self.stop, &mut self.port, &mut self.wake] {
                if !handle.is_null() {
                    CloseHandle(*handle);
                    *handle = std::ptr::null_mut();
                }
            }
        }
        self.shutdown_status = Some(ExtensionShutdown::Confirmed);
        ExtensionShutdown::Confirmed
    }
}

impl Drop for Extension {
    fn drop(&mut self) {
        if self.shutdown_status.is_none() {
            // Partial construction releases its gated workers without
            // permission to enter their bodies. There is no launched child.
            let deadline = Instant::now() + Duration::from_millis(u64::from(crate::engine::TEARDOWN_BUDGET_MS));
            if self.shutdown(deadline) != ExtensionShutdown::Confirmed {
                // Retain the partial graph if an original worker does not
                // retire. None of its gated bodies was authorized to run.
                std::mem::forget((
                    self.shared.clone(), self.pipes, self.stop, self.port, self.wake,
                    std::mem::take(&mut self.servers), self.monitor.take(), self.accountant.take(),
                ));
            }
        }
    }
}
