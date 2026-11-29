// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Peter Shiller

//! Private A for the enrolled Manual missing-executable case, through the public API.
use process_tree_guard::ordinary_linux::{run_manual, Outcome};
use std::ffi::{c_int, c_long, OsString};
use std::io::{self, Write};
use std::path::Path;

const PROGRAM: &str = "/var/lib/ptg220-ordinary-witness/absent-exec";
const PR_SET_CHILD_SUBREAPER: c_int = 36;
const PR_GET_CHILD_SUBREAPER: c_int = 37;

const ENOENT: c_int = 2;
const ECHILD: c_int = 10;
const P_ALL: c_int = 0;
const WEXITED: c_int = 4;
const WNOHANG: c_int = 1;
const WNOWAIT: c_int = 0x0100_0000;
const WALL: c_int = 0x4000_0000;

// Linux x86-64 siginfo_t, retained writable and never interpreted.
#[repr(C, align(8))]
struct Siginfo([u8; 128]);

unsafe extern "C" {
    fn prctl(option: c_int, ...) -> c_int;
    fn waitid(kind: c_int, id: u32, info: *mut Siginfo, flags: c_int) -> c_int;
}

fn own_children() -> io::Result<()> {
    let mut observed: c_int = 0;
    if unsafe { prctl(PR_SET_CHILD_SUBREAPER, 1 as c_long, 0 as c_long, 0 as c_long, 0 as c_long) } < 0 {
        return Err(io::Error::last_os_error());
    }
    if unsafe {
        prctl(PR_GET_CHILD_SUBREAPER, &mut observed as *mut c_int, 0 as c_long,
              0 as c_long, 0 as c_long)
    } < 0 {
        return Err(io::Error::last_os_error());
    }
    if observed != 1 {
        return Err(io::Error::other("subreaper readback differed"));
    }
    Ok(())
}

fn run() -> io::Result<()> {
    if std::env::args_os().nth(1).is_some() {
        return Err(io::Error::other("ordinary fixture accepts no arguments"));
    }
    own_children()?;
    let args = [OsString::from(PROGRAM)];
    // The enrolled guest starts A by direct exec with default SIGCHLD and no
    // existing children. This single-threaded caller owns all its child waits.
    let result = unsafe { run_manual(Path::new(PROGRAM), &args, 12.0) };
    if !matches!(result, Ok(Outcome::ExecRefused(ENOENT))) {
        return Err(io::Error::other(format!("ordinary public API outcome: {result:?}")));
    }
    let mut info = Siginfo([0; 128]);
    let ret = unsafe { waitid(P_ALL, 0, &mut info, WEXITED | WNOHANG | WNOWAIT | WALL) };
    let errno = if ret < 0 { io::Error::last_os_error().raw_os_error() } else { None };
    if ret != -1 || errno != Some(ECHILD) {
        return Err(io::Error::other(format!("original caller wait: {ret}, {errno:?}")));
    }
    let mut output = io::stdout().lock();
    output.write_all(b"PTG220_PUBLIC_OUTCOME={\"outcome\":\"exec_refused\",\"errno\":2,\"waitid_errno\":10}\n")?;
    output.flush()
}

fn main() {
    if let Err(error) = run() {
        eprintln!("ordinary public API fixture refused: {error}");
    }
    // Exit125 signifies the expected public refusal only with its exact marker.
    std::process::exit(125);
}
