// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Peter Shiller

//! Published extension authority. The pipe ledger has one serialized writer.
//! The supervising thread owns the read pin and never acquires that ledger.

use super::state::{HoldKey, ObservationFault, Process};
use super::INSTANCES;
use std::cell::UnsafeCell;
use std::mem::MaybeUninit;
use std::sync::Arc;
use std::sync::atomic::{AtomicBool, AtomicU8, AtomicU16, AtomicU32, Ordering::SeqCst};

const SLOT: u32 = 3;
const ACTIVE: u32 = 1 << 2;
const SEALED: u32 = 1 << 3;
const READY_SHIFT: u32 = 4;
const READY_MASK: u32 = ((1 << INSTANCES) - 1) << READY_SHIFT;
const FACT_SHIFT: u32 = READY_SHIFT + INSTANCES as u32;
const UNPINNED: u8 = 3;

#[derive(Clone, Copy, PartialEq, Eq)]
pub(super) enum Completion {
    Cancel,
    Delivered,
    Failed,
}

#[derive(Clone, Copy, PartialEq, Eq)]
pub(super) enum Disposition {
    Effective,
    AlreadyRetracted,
    Absent,
}

#[derive(Debug)]
pub(super) struct Ticket {
    pub(super) rank: usize,
    completion: AtomicU8,
    disposition: AtomicU8,
}

impl Ticket {
    pub(super) fn new(rank: usize) -> Self {
        assert!(rank < INSTANCES as usize);
        Self { rank, completion: AtomicU8::new(0), disposition: AtomicU8::new(0) }
    }

    pub(super) fn completion(&self) -> Completion {
        match self.completion.load(SeqCst) {
            1 => Completion::Cancel,
            2 => Completion::Delivered,
            3 => Completion::Failed,
            _ => unreachable!("Ready always has its original completion"),
        }
    }

    pub(super) fn settle(&self, result: Disposition) {
        let value = match result {
            Disposition::Effective => 1,
            Disposition::AlreadyRetracted => 2,
            Disposition::Absent => 3,
        };
        assert_eq!(self.disposition.swap(value, SeqCst), 0);
    }

    pub(super) fn disposition(&self) -> Disposition {
        match self.disposition.load(SeqCst) {
            1 => Disposition::Effective,
            2 => Disposition::AlreadyRetracted,
            3 => Disposition::Absent,
            _ => unreachable!("original settlement was not yet reconciled"),
        }
    }
}

// Exact opened generation, kept while any published frame or the ledger owns it.
pub(super) struct Original {
    pub(super) process: Process,
    pub(super) retired: AtomicBool,
    lease: Option<super::lease::ServerLease>,
    pub(super) lease_image: Option<String>,
}

// Process methods borrow a synchronized, query-only Windows handle. The
// original owner is dropped only after every shared immutable reference ends.
unsafe impl Sync for Original {}

impl std::ops::Deref for Original {
    type Target = Process;
    fn deref(&self) -> &Process { &self.process }
}

impl Original {
    pub(super) fn new(process: Process, lease: Option<super::lease::ServerLease>) -> Self {
        let lease_image = lease.as_ref().map(|_| process.image());
        Self { process, retired: AtomicBool::new(false), lease, lease_image }
    }

    pub(super) fn has_lease(&self) -> bool { self.lease.is_some() }

    pub(super) fn lease_is_live(&self) -> bool {
        self.lease.as_ref().is_none_or(super::lease::ServerLease::is_live)
    }

    pub(super) fn lease_retired(&self) -> bool {
        self.lease.as_ref().is_some_and(super::lease::ServerLease::retirement_observed)
    }
}

#[derive(Clone, Copy)]
pub(super) enum Observation {
    Departed,
    Unknown { at: u64, fault: ObservationFault },
}

pub(super) struct StampedFact {
    pub(super) sequence: u16,
    pub(super) ready_before: u32,
    pub(super) observation: Observation,
}

pub(super) struct Fact {
    sequence: AtomicU16,
    ready_before: AtomicU32,
    value: UnsafeCell<MaybeUninit<Observation>>,
}

impl Fact {
    const fn new() -> Self {
        Self { sequence: AtomicU16::new(0), ready_before: AtomicU32::new(0),
            value: UnsafeCell::new(MaybeUninit::uninit()) }
    }

    // The sole reader writes a slot at most once. An uncommitted sequence is
    // invisible even if a concurrent publication retires the whole frame.
    pub(super) fn prepare(&self, after: u16, value: Observation) -> bool {
        if self.sequence.load(SeqCst) != 0 {
            return false;
        }
        unsafe { (*self.value.get()).write(value); }
        self.sequence.store(after, SeqCst);
        true
    }

    // Only scratch facts beyond the last published frontier may be edited.
    // A lost Ready-only CAS will give those same facts a later exact prefix.
    fn set_predecessors(&self, committed: u16, ready: u32) {
        if self.sequence.load(SeqCst) > committed {
            self.ready_before.store(ready, SeqCst);
        }
    }

    pub(super) fn get(&self, word: Word) -> Option<StampedFact> {
        let sequence = self.sequence.load(SeqCst);
        if sequence == 0 || sequence > word.facts() {
            return None;
        }
        Some(StampedFact { sequence, ready_before: self.ready_before.load(SeqCst),
            observation: unsafe { (*self.value.get()).assume_init() } })
    }
}

#[derive(Clone)]
pub(super) struct Pending {
    pub(super) ticket: Arc<Ticket>,
    pub(super) proposed: u64,
    pub(super) previous: Option<u64>,
    pub(super) permitted: bool,
}

pub(super) struct Row {
    pub(super) original: Arc<Original>,
    pub(super) key: HoldKey,
    pub(super) until: u64,
    pub(super) pending: Option<Pending>,
    pub(super) uncertainty: Option<(u64, ObservationFault)>,
    pub(super) departure: Fact,
    pub(super) fault: Fact,
}

impl Row {
    pub(super) fn new(original: Arc<Original>, key: HoldKey, until: u64,
        pending: Option<Pending>, uncertainty: Option<(u64, ObservationFault)>) -> Self {
        Self { original, key, until, pending, uncertainty, departure: Fact::new(), fault: Fact::new() }
    }

    pub(super) fn receipt_until(&self, word: Word) -> Option<u64> {
        match &self.pending {
            Some(pending) if word.ready(&pending.ticket) => match pending.ticket.completion() {
                Completion::Cancel if !pending.permitted => pending.previous,
                Completion::Delivered if pending.permitted => Some(pending.proposed),
                Completion::Failed if pending.permitted => pending.previous,
                _ => Some(self.until),
            },
            _ => Some(self.until),
        }
    }
}

#[derive(Default)]
pub(super) struct Frame {
    pub(super) rows: Vec<Row>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(super) struct Word(u32);

impl Word {
    fn slot(self) -> usize { (self.0 & SLOT) as usize }
    pub(super) fn active(self) -> bool { self.0 & ACTIVE != 0 }
    pub(super) fn sealed(self) -> bool { self.0 & SEALED != 0 }
    pub(super) fn ready(self, ticket: &Ticket) -> bool { self.0 & (1 << (READY_SHIFT + ticket.rank as u32)) != 0 }
    pub(super) fn ready_bits(self) -> u32 { self.0 & READY_MASK }
    pub(super) fn facts(self) -> u16 { (self.0 >> FACT_SHIFT) as u16 }
    pub(super) fn same_frame(self, other: Self) -> bool { self.slot() == other.slot() }
}

pub(super) struct Publication {
    slots: [UnsafeCell<Frame>; 3],
    word: AtomicU32,
    pin: AtomicU8,
}

// Only the serialized worker writes spare slots. The one supervisor reads a
// slot only after its SeqCst pin has been validated. Additional per-row facts
// are single-writer, sequence-gated before readers may borrow their payload.
unsafe impl Sync for Publication {}

impl Publication {
    pub(super) fn new() -> Self {
        Self { slots: std::array::from_fn(|_| UnsafeCell::new(Frame::default())),
            word: AtomicU32::new(0), pin: AtomicU8::new(UNPINNED) }
    }

    pub(super) fn word(&self) -> Word { Word(self.word.load(SeqCst)) }

    // Caller holds the sole writer mutex. The supervisor can read but cannot
    // replace or reclaim the current slot.
    pub(super) fn worker_frame(&self, word: Word) -> &Frame {
        assert!(word.same_frame(self.word()));
        unsafe { &*self.slots[word.slot()].get() }
    }

    // Called with the sole writer mutex and no scratch or old-frame borrows.
    pub(super) fn publish(&self, expected: Word, frame: Frame, activate: bool,
        clear_ready: u32, seal: bool) -> Result<(), Word> {
        let pinned = self.pin.load(SeqCst) as usize;
        let spare = (0..self.slots.len()).find(|&i| i != expected.slot() && i != pinned)
            .expect("one immutable frame spare");
        unsafe { *self.slots[spare].get() = frame; }
        let mut next = expected.0 & !(SLOT | clear_ready | (!0 << FACT_SHIFT));
        next |= spare as u32;
        if activate { next |= ACTIVE; }
        if seal { next |= SEALED; }
        self.compare(expected, Word(next))
    }

    pub(super) fn validate(&self, expected: Word) -> Result<(), Word> {
        self.compare(expected, expected)
    }

    pub(super) fn commit_observation(&self, expected: Word, sequence: u16, seal: bool) -> Result<(), Word> {
        let mut next = (expected.0 & ((1 << FACT_SHIFT) - 1)) | (u32::from(sequence) << FACT_SHIFT);
        if seal { next |= SEALED; }
        self.compare(expected, Word(next))
    }

    fn compare(&self, old: Word, new: Word) -> Result<(), Word> {
        self.word.compare_exchange(old.0, new.0, SeqCst, SeqCst).map(|_| ()).map_err(Word)
    }

    pub(super) fn seal(&self) { self.word.fetch_or(SEALED, SeqCst); }

    pub(super) fn ready_bit(ticket: &Ticket) -> u32 { 1 << (READY_SHIFT + ticket.rank as u32) }

    pub(super) fn ready(&self, ticket: &Ticket, completion: Completion) {
        let value = match completion {
            Completion::Cancel => 1,
            Completion::Delivered => 2,
            Completion::Failed => 3,
        };
        assert_eq!(ticket.completion.swap(value, SeqCst), 0);
        let bit = Self::ready_bit(ticket);
        assert_eq!(self.word.fetch_or(bit, SeqCst) & bit, 0);
    }

    #[cfg(test)]
    pub(super) fn observe_single_for_test(&self, observation: Observation) {
        let pinned = self.pin().expect("stable test frame");
        let word = pinned.word;
        let [row] = pinned.frame().rows.as_slice() else { panic!("one original test holder"); };
        let target = match observation {
            Observation::Departed => &row.departure,
            Observation::Unknown { .. } => &row.fault,
        };
        assert!(target.prepare(word.facts() + 1, observation));
        target.set_predecessors(word.facts(), word.ready_bits());
        assert!(self.commit_observation(word, word.facts() + 1, false).is_ok());
        if matches!(observation, Observation::Departed) { row.original.retired.store(true, SeqCst); }
    }

    // Only the supervisor invokes this. Do not borrow even a shared reference
    // to the frame until after the pin has been validated.
    pub(super) fn pin(&self) -> Option<Pinned<'_>> {
        let first = self.word();
        self.pin.store(first.slot() as u8, SeqCst);
        let now = self.word();
        if first.same_frame(now) {
            Some(Pinned { parent: self, word: now })
        } else {
            self.pin.store(UNPINNED, SeqCst);
            None
        }
    }
}

pub(super) struct Pinned<'a> {
    parent: &'a Publication,
    pub(super) word: Word,
}

impl Pinned<'_> {
    pub(super) fn frame(&self) -> &Frame {
        unsafe { &*self.parent.slots[self.word.slot()].get() }
    }
}

impl Drop for Pinned<'_> {
    fn drop(&mut self) { self.parent.pin.store(UNPINNED, SeqCst); }
}

pub(crate) enum Remaining {
    Live(u64),
    Expired,
    Changed,
}

impl Publication {
    pub(super) fn remaining(&self, base: u64, job: crate::sys::windows::Handle) -> Remaining {
        use super::tick;

        let Some(pinned) = self.pin() else { return Remaining::Changed; };
        let first = pinned.word;
        if first.sealed() { return Remaining::Expired; }
        let observed_at = tick();
        let frame = pinned.frame();
        let mut frontier = first.facts();
        if first.active() && !frame.rows.is_empty() {
            crate::engine::with_job_process_ids_sorted(job, |listed| {
                for row in frame.rows.iter().filter(|row| row.until > observed_at) {
                    if row.original.retired.load(SeqCst) || row.departure.get(first).is_some() || !row.original.lease_is_live() {
                        continue;
                    }
                    let process = &row.original.process;
                    let observation = if listed.is_some_and(|pids| pids.binary_search(&(process.id as usize)).is_err()) {
                        Ok(false)
                    } else {
                        match process.observe_alive() {
                            Ok(true) if listed.is_none() => process.observe_in_job(job),
                            answer => answer,
                        }
                    };
                    let prepared = match observation {
                        Ok(false) => row.departure.prepare(frontier + 1, Observation::Departed),
                        Err(fault) if row.uncertainty.is_none() =>
                            row.fault.prepare(frontier + 1, Observation::Unknown { at: observed_at, fault }),
                        _ => false,
                    };
                    if prepared { frontier += 1; }
                }
            });
        }

        let now = tick();
        let mut cut = self.word();
        loop {
            if !first.same_frame(cut) { return Remaining::Changed; }
            if cut.sealed() { return Remaining::Expired; }
            let facts = Word((cut.0 & ((1 << FACT_SHIFT) - 1)) | (u32::from(frontier) << FACT_SHIFT));
            let deadline = frame.rows.iter().filter_map(|row| {
                if row.original.retired.load(SeqCst) || row.departure.get(facts).is_some() || !row.original.lease_is_live() {
                    return None;
                }
                let pending = row.pending.as_ref();
                let awaiting = pending.is_some_and(|p| !p.permitted && !cut.ready(&p.ticket));
                if awaiting && (row.uncertainty.is_some() || row.fault.get(facts).is_some()) {
                    return pending.and_then(|p| p.previous);
                }
                row.receipt_until(cut)
            }).fold(base, u64::max);
            if frontier != first.facts() {
                for row in &frame.rows {
                    row.departure.set_predecessors(first.facts(), cut.ready_bits());
                    row.fault.set_predecessors(first.facts(), cut.ready_bits());
                }
            }
            match self.commit_observation(cut, frontier, deadline <= now) {
                Ok(()) => {
                    for row in &frame.rows {
                        if row.departure.get(facts).is_some() {
                            row.original.retired.store(true, SeqCst);
                        }
                    }
                    return if deadline <= now { Remaining::Expired } else { Remaining::Live(deadline - now) };
                }
                Err(next) => cut = next,
            }
        }
    }
}
