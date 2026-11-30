// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Peter Shiller

//! The wire form of an extension exchange: the fixed-size request and reply messages of the channel.

use super::*;

pub(crate) enum Reply {
    /// `held` is the process the hold is on when it is not the one that asked (0 otherwise).
    Granted { seconds: f64, until_unix_ms: u64, held: u32 },
    Refused { refusal: Refusal, cap: f64 },
}

pub(super) fn word(bytes: &[u8], index: usize) -> u64 {
    let mut raw = [0u8; 8];
    raw.copy_from_slice(&bytes[index * 8..index * 8 + 8]);
    u64::from_le_bytes(raw)
}

/// Which hold of a process a request is for. A process has one hold for each token: the
/// calls of the library that overlap in one process (threads of a host) each have a token
/// of their own, so that one call's grant and release never touch another call's hold.
/// Token 0 is the hold of the process itself (the `extend` call, the `extend` program and
/// a guard program). A token is 56 bits: it shares a word of the request with the target.
pub(crate) type Token = u64;

pub(super) const TOKEN_BITS: u32 = 56;

/// A token no other call of this process has used: the next number, from 1.
pub(super) fn next_token() -> Result<Token, GuardError> {
    static NEXT: AtomicU64 = AtomicU64::new(1);
    let mut token = NEXT.load(Ordering::Relaxed);
    while token < (1u64 << TOKEN_BITS) {
        match NEXT.compare_exchange_weak(token, token + 1, Ordering::Relaxed, Ordering::Relaxed) {
            Ok(_) => return Ok(token),
            Err(observed) => token = observed,
        }
    }
    Err(GuardError("extension call tokens exhausted".into()))
}

pub(super) fn encode_request(target: Target, token: Token, seconds: f64) -> [u8; REQUEST_SIZE] {
    let mut out = [0u8; REQUEST_SIZE];
    let kind = target as u64 | ((token & ((1 << TOKEN_BITS) - 1)) << 8);
    for (index, value) in [REQUEST_MAGIC, kind, seconds.to_bits()].into_iter().enumerate() {
        out[index * 8..index * 8 + 8].copy_from_slice(&value.to_le_bytes());
    }
    out
}

pub(super) fn decode_request(bytes: &[u8]) -> Option<(Target, Token, f64)> {
    if bytes.len() != REQUEST_SIZE || word(bytes, 0) != REQUEST_MAGIC {
        return None;
    }
    let kind = word(bytes, 1);
    let target = match kind & 0xff {
        1 => Target::Caller,
        2 => Target::Parent,
        3 => Target::Release,
        _ => return None,
    };
    Some((target, kind >> 8, f64::from_bits(word(bytes, 2))))
}

const LEASE_REQUEST_MAGIC: u64 = u64::from_le_bytes(*b"PTGERQ02");
const LEASE_REPLY_MAGIC: u64 = u64::from_le_bytes(*b"PTGERP02");
pub(super) const LEASE_REQUEST_SIZE: usize = REQUEST_SIZE + 16;
const LEASE_REPLY_SIZE: usize = REPLY_SIZE + 16;

pub(super) fn encode_lease_request(token: Token, seconds: f64, nonce: [u8; 16]) -> [u8; LEASE_REQUEST_SIZE] {
    let mut bytes = [0; LEASE_REQUEST_SIZE];
    bytes[..REQUEST_SIZE].copy_from_slice(&encode_request(Target::Caller, token, seconds));
    bytes[..8].copy_from_slice(&LEASE_REQUEST_MAGIC.to_le_bytes());
    bytes[REQUEST_SIZE..].copy_from_slice(&nonce);
    bytes
}

pub(super) fn decode_lease_reply(bytes: &[u8], nonce: [u8; 16]) -> Option<Reply> {
    if bytes.len() != LEASE_REPLY_SIZE || word(bytes, 0) != LEASE_REPLY_MAGIC
        || bytes[REPLY_SIZE..] != nonce {
        return None;
    }
    let mut v1: [u8; REPLY_SIZE] = bytes[..REPLY_SIZE].try_into().ok()?;
    v1[..8].copy_from_slice(&REPLY_MAGIC.to_le_bytes());
    match decode_reply(&v1)? {
        reply @ Reply::Granted { seconds, held: 0, .. } if seconds > 0.0 => Some(reply),
        reply @ Reply::Refused { .. } if word(bytes, 4) == 0 => Some(reply),
        _ => None,
    }
}

#[derive(Clone, Copy)]
pub(super) struct WireRequest {
    pub(super) target: Target,
    pub(super) token: Token,
    pub(super) seconds: f64,
    pub(super) nonce: Option<[u8; 16]>,
}

pub(super) fn decode_wire_request(bytes: &[u8]) -> Option<WireRequest> {
    if let Some((target, token, seconds)) = decode_request(bytes) {
        return Some(WireRequest { target, token, seconds, nonce: None });
    }
    if bytes.len() != LEASE_REQUEST_SIZE || word(bytes, 0) != LEASE_REQUEST_MAGIC {
        return None;
    }
    let kind = word(bytes, 1);
    let token = kind >> 8;
    if kind & 0xff != Target::Caller as u64 || token == 0 {
        return None;
    }
    let nonce = bytes[REQUEST_SIZE..].try_into().ok()?;
    Some(WireRequest {
        target: Target::Caller, token, seconds: f64::from_bits(word(bytes, 2)), nonce: Some(nonce),
    })
}

/// A V2 reply is also the terminal receipt for this connection's one lookup.
/// Only the decision that resolved or definitively skipped it creates this route.
pub(super) enum ReplyRoute {
    Legacy,
    LookupResolved([u8; 16]),
}

impl ReplyRoute {
    pub(super) fn encode(self, reply: &Reply, buffer: &mut [u8; 64]) -> usize {
        buffer[..REPLY_SIZE].copy_from_slice(&encode_reply(reply));
        match self {
            Self::Legacy => REPLY_SIZE,
            Self::LookupResolved(nonce) => {
                buffer[..8].copy_from_slice(&LEASE_REPLY_MAGIC.to_le_bytes());
                buffer[REPLY_SIZE..LEASE_REPLY_SIZE].copy_from_slice(&nonce);
                LEASE_REPLY_SIZE
            }
        }
    }
}

pub(super) fn encode_reply(reply: &Reply) -> [u8; REPLY_SIZE] {
    let words = match reply {
        Reply::Granted { seconds, until_unix_ms, held } => [REPLY_MAGIC, 0, *held as u64, seconds.to_bits(), *until_unix_ms],
        Reply::Refused { refusal, cap } => [REPLY_MAGIC, 1, *refusal as u64, cap.to_bits(), 0],
    };
    let mut out = [0u8; REPLY_SIZE];
    for (index, value) in words.into_iter().enumerate() {
        out[index * 8..index * 8 + 8].copy_from_slice(&value.to_le_bytes());
    }
    out
}

/// The latest time a reply can name, the end of the year 9999, in milliseconds since 1970.
pub(super) const LATEST_UNTIL_MS: u64 = 253_402_300_799_999;

/// A reply as the client reads it. The client does not know who serves the channel, so it
/// accepts nothing out of range: the seconds (and the cap, in a refusal) are finite numbers
/// from 0 to `MAX_SECONDS`, and the time is one a clock can show.
pub(super) fn decode_reply(bytes: &[u8]) -> Option<Reply> {
    if bytes.len() != REPLY_SIZE || word(bytes, 0) != REPLY_MAGIC {
        return None;
    }
    let seconds = f64::from_bits(word(bytes, 3));
    if !(seconds.is_finite() && (0.0..=crate::MAX_SECONDS).contains(&seconds)) {
        return None;
    }
    match word(bytes, 1) {
        0 if word(bytes, 4) <= LATEST_UNTIL_MS => Some(Reply::Granted { seconds, until_unix_ms: word(bytes, 4), held: u32::try_from(word(bytes, 2)).ok()? }),
        1 => Some(Reply::Refused { refusal: Refusal::from_code(word(bytes, 2))?, cap: seconds }),
        _ => None,
    }
}

pub(super) fn not_understood() -> GuardError {
    GuardError("the extendable run sent a reply that is not understood".into())
}
