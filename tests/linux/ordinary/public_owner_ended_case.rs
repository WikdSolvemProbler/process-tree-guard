//! Private A for the enrolled Manual owner-loss case, through the public API.
use process_tree_guard::ordinary_linux::{enable_child_subreaper, run_manual, Outcome};
use std::ffi::OsString;
use std::io::{self, Write};
use std::path::Path;

const PROGRAM: &str = "/var/lib/ptg220-ordinary-witness/payload";

fn run() -> io::Result<()> {
    if std::env::args_os().nth(1).is_some() {
        return Err(io::Error::other("ordinary fixture accepts no arguments"));
    }
    enable_child_subreaper()?;
    let args = [OsString::from(PROGRAM)];
    // The enrolled guest starts A by direct exec with default SIGCHLD and no
    // existing children. This single-threaded caller owns all its child waits.
    let result = unsafe { run_manual(Path::new(PROGRAM), &args, 12.0) };
    match result {
        Ok(Outcome::OwnerEnded) => {
            let mut output = io::stdout().lock();
            output.write_all(b"PTG220_PUBLIC_OUTCOME={\"outcome\":\"owner_ended\"}\n")?;
            output.flush()
        }
        other => Err(io::Error::other(format!("ordinary public API outcome: {other:?}"))),
    }
}

fn main() {
    match run() {
        Ok(()) => std::process::exit(126),
        Err(error) => {
            eprintln!("ordinary public API fixture refused: {error}");
            std::process::exit(125);
        }
    }
}
